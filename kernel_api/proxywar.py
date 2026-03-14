# kernel_api/proxywar.py
# ProxyWar validation logic for LLM-generated action intents.
# Implements 10 validation rules from TDD-1-Bridge.md Section 4.2.
"""ProxyWar Validator for action intent validation against physical game rules."""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any

from kernel_api.schemas import (
    ActionType,
    EntitySnapshot,
    InventoryState,
    LLMIntent,
    Position3D,
    ValidationResult,
    WorldContext,
)

logger = logging.getLogger(__name__)


class RuleResult(str, Enum):
    """Validation rule result types."""

    PASS = "pass"
    FAIL = "fail"
    REJECTION = "rejection"


@dataclass
class RuleValidationRequest:
    """Request schema for rule validation."""

    rule_id: str
    entity_id: str
    action_type: ActionType
    parameters: dict[str, Any]
    context: dict[str, Any]


@dataclass
class RuleValidationResponse:
    """Response schema for rule validation."""

    rule_id: str
    result: RuleResult
    reason: str = ""
    data: dict[str, Any] = field(default_factory=lambda: {})
    fallback_hint: str = ""


@dataclass
class ValidationConfig:
    """Configuration for enabling/disabling specific validation rules."""

    spatial_enabled: bool = True
    collision_enabled: bool = True
    resource_enabled: bool = True
    cooldown_enabled: bool = True
    permission_enabled: bool = True
    state_enabled: bool = True
    distance_enabled: bool = True
    visibility_enabled: bool = True
    temporal_enabled: bool = True
    semantic_enabled: bool = True

    world_bounds_min: float = -1000000.0
    world_bounds_max: float = 1000000.0
    default_interaction_range: float = 5.0
    default_visibility_range: float = 100.0


class ProxyWarValidator:
    """Validates LLM-generated action intents against physical game rules."""

    RULE_SPATIAL = "RULE-001"
    RULE_COLLISION = "RULE-002"
    RULE_RESOURCE = "RULE-003"
    RULE_COOLDOWN = "RULE-004"
    RULE_PERMISSION = "RULE-005"
    RULE_STATE = "RULE-006"
    RULE_DISTANCE = "RULE-007"
    RULE_VISIBILITY = "RULE-008"
    RULE_TEMPORAL = "RULE-009"
    RULE_SEMANTIC = "RULE-010"

    def __init__(self, config: ValidationConfig | None = None) -> None:
        """Initialize validator with optional configuration."""
        self.config = config or ValidationConfig()
        self._cooldowns: dict[str, dict[str, datetime]] = {}
        self._entity_states: dict[str, dict[str, Any]] = {}
        self._zone_permissions: dict[str, list[str]] = {}

    def set_entity_state(self, entity_id: str, state: dict[str, Any]) -> None:
        """Set entity state for validation context."""
        self._entity_states[entity_id] = state

    def set_cooldown(self, entity_id: str, action_type: str, until: datetime) -> None:
        """Set cooldown for entity action."""
        if entity_id not in self._cooldowns:
            self._cooldowns[entity_id] = {}
        self._cooldowns[entity_id][action_type] = until

    def set_zone_permissions(self, zone_id: str, permissions: list[str]) -> None:
        """Set required permissions for a zone."""
        self._zone_permissions[zone_id] = permissions

    async def validate(
        self,
        intent: LLMIntent,
        entity: EntitySnapshot,
        inventory: InventoryState | None = None,
        world_context: WorldContext | None = None,
        visible_entities: list[EntitySnapshot] | None = None,
    ) -> ValidationResult:
        """Validate intent against all enabled rules."""
        results: list[RuleValidationResponse] = []
        entity_state = self._entity_states.get(entity.entity_id, {})

        if self.config.spatial_enabled:
            results.append(await self._validate_spatial(intent, entity))

        if self.config.collision_enabled:
            results.append(await self._validate_collision(intent, entity))

        if self.config.resource_enabled:
            results.append(await self._validate_resource(intent, entity, inventory))

        if self.config.cooldown_enabled:
            results.append(await self._validate_cooldown(intent, entity))

        if self.config.permission_enabled:
            results.append(
                await self._validate_permission(intent, entity, entity_state)
            )

        if self.config.state_enabled:
            results.append(await self._validate_state(intent, entity, entity_state))

        if self.config.distance_enabled:
            results.append(
                await self._validate_distance(intent, entity, visible_entities)
            )

        if self.config.visibility_enabled:
            results.append(
                await self._validate_visibility(intent, entity, visible_entities)
            )

        if self.config.temporal_enabled:
            results.append(await self._validate_temporal(intent, entity, world_context))

        if self.config.semantic_enabled:
            results.append(await self._validate_semantic(intent, entity, entity_state))

        failed_rules = [r for r in results if r.result != RuleResult.PASS]
        if not failed_rules:
            logger.info(
                "Validation passed",
                extra={
                    "entity_id": entity.entity_id,
                    "action_type": intent.action_type.value,
                },
            )
            return ValidationResult(valid=True, reason="All validation rules passed")

        first_failure = failed_rules[0]
        fallback = self._generate_fallback(intent, first_failure)
        logger.warning(
            "Validation failed",
            extra={
                "entity_id": entity.entity_id,
                "action_type": intent.action_type.value,
                "rule_id": first_failure.rule_id,
                "reason": first_failure.reason,
            },
        )
        return ValidationResult(
            valid=False,
            reason=first_failure.reason,
            corrected_action=fallback,
        )

    async def _validate_spatial(
        self, intent: LLMIntent, entity: EntitySnapshot
    ) -> RuleValidationResponse:
        """RULE-001: Validate target position is within world boundaries."""
        if intent.action_type != ActionType.MOVE:
            return RuleValidationResponse(
                rule_id=self.RULE_SPATIAL, result=RuleResult.PASS
            )

        params = intent.parameters
        destination = params.get("destination")
        if not destination:
            return RuleValidationResponse(
                rule_id=self.RULE_SPATIAL, result=RuleResult.PASS
            )

        pos: Position3D
        if isinstance(destination, dict):
            pos = Position3D(
                x=float(destination.get("x", 0)),
                y=float(destination.get("y", 0)),
                z=float(destination.get("z", 0)),
            )
        elif isinstance(destination, Position3D):
            pos = destination
        else:
            return RuleValidationResponse(
                rule_id=self.RULE_SPATIAL,
                result=RuleResult.FAIL,
                reason="Invalid destination format",
                fallback_hint="Stay in current position",
            )

        bounds_min = self.config.world_bounds_min
        bounds_max = self.config.world_bounds_max

        if not (bounds_min <= pos.x <= bounds_max):
            return RuleValidationResponse(
                rule_id=self.RULE_SPATIAL,
                result=RuleResult.REJECTION,
                reason=f"X coordinate {pos.x} out of bounds [{bounds_min}, {bounds_max}]",
                data={"boundary_axis": "x", "value": pos.x},
                fallback_hint="Move to nearest valid position",
            )

        if not (bounds_min <= pos.y <= bounds_max):
            return RuleValidationResponse(
                rule_id=self.RULE_SPATIAL,
                result=RuleResult.REJECTION,
                reason=f"Y coordinate {pos.y} out of bounds [{bounds_min}, {bounds_max}]",
                data={"boundary_axis": "y", "value": pos.y},
                fallback_hint="Move to nearest valid position",
            )

        if not (bounds_min <= pos.z <= bounds_max):
            return RuleValidationResponse(
                rule_id=self.RULE_SPATIAL,
                result=RuleResult.REJECTION,
                reason=f"Z coordinate {pos.z} out of bounds [{bounds_min}, {bounds_max}]",
                data={"boundary_axis": "z", "value": pos.z},
                fallback_hint="Move to nearest valid position",
            )

        return RuleValidationResponse(rule_id=self.RULE_SPATIAL, result=RuleResult.PASS)

    async def _validate_collision(
        self, intent: LLMIntent, entity: EntitySnapshot
    ) -> RuleValidationResponse:
        """RULE-002: Verify path is not blocked by obstacles."""
        if intent.action_type != ActionType.MOVE:
            return RuleValidationResponse(
                rule_id=self.RULE_COLLISION, result=RuleResult.PASS
            )

        params = getattr(intent, "parameters", {}) or {}
        obstacles = params.get("obstacles", [])
        if obstacles:
            return RuleValidationResponse(
                rule_id=self.RULE_COLLISION,
                result=RuleResult.FAIL,
                reason="Path blocked by obstacle",
                data={"obstacle_positions": obstacles},
                fallback_hint="Find alternative path around obstacle",
            )

        return RuleValidationResponse(
            rule_id=self.RULE_COLLISION, result=RuleResult.PASS
        )

    async def _validate_resource(
        self,
        intent: LLMIntent,
        entity: EntitySnapshot,
        inventory: InventoryState | None,
    ) -> RuleValidationResponse:
        """RULE-003: Confirm required items/resources exist in inventory."""
        if intent.action_type != ActionType.USE_ITEM:
            return RuleValidationResponse(
                rule_id=self.RULE_RESOURCE, result=RuleResult.PASS
            )

        if not inventory:
            return RuleValidationResponse(
                rule_id=self.RULE_RESOURCE,
                result=RuleResult.FAIL,
                reason="No inventory available",
                fallback_hint="Cannot use item without inventory",
            )

        params = getattr(intent, "parameters", {}) or {}
        required_item_id = params.get("item_id") or intent.target

        if not required_item_id:
            return RuleValidationResponse(
                rule_id=self.RULE_RESOURCE,
                result=RuleResult.FAIL,
                reason="No item specified for use_item action",
                fallback_hint="Specify an item to use",
            )

        has_item = any(item.item_id == required_item_id for item in inventory.items)
        if not has_item:
            return RuleValidationResponse(
                rule_id=self.RULE_RESOURCE,
                result=RuleResult.FAIL,
                reason=f"Item {required_item_id} not found in inventory",
                data={"missing_item": required_item_id},
                fallback_hint="Acquire the required item first",
            )

        return RuleValidationResponse(
            rule_id=self.RULE_RESOURCE, result=RuleResult.PASS
        )

    async def _validate_cooldown(
        self, intent: LLMIntent, entity: EntitySnapshot
    ) -> RuleValidationResponse:
        """RULE-004: Check if action is on cooldown for entity."""
        entity_cooldowns = self._cooldowns.get(entity.entity_id, {})
        action_key = intent.action_type.value
        cooldown_until = entity_cooldowns.get(action_key)

        if not cooldown_until:
            return RuleValidationResponse(
                rule_id=self.RULE_COOLDOWN, result=RuleResult.PASS
            )

        now = datetime.now()
        if now < cooldown_until:
            remaining = (cooldown_until - now).total_seconds()
            return RuleValidationResponse(
                rule_id=self.RULE_COOLDOWN,
                result=RuleResult.FAIL,
                reason=f"Action {action_key} on cooldown for {remaining:.1f}s",
                data={
                    "remaining_seconds": remaining,
                    "cooldown_until": cooldown_until.isoformat(),
                },
                fallback_hint="Wait for cooldown to expire",
            )

        return RuleValidationResponse(
            rule_id=self.RULE_COOLDOWN, result=RuleResult.PASS
        )

    async def _validate_permission(
        self,
        intent: LLMIntent,
        entity: EntitySnapshot,
        entity_state: dict[str, Any],
    ) -> RuleValidationResponse:
        """RULE-005: Verify entity has permission for action in zone."""
        zone_id = entity_state.get("zone_id", "default")
        required_permissions = self._zone_permissions.get(zone_id, [])
        entity_permissions = entity_state.get("permissions", [])

        if not required_permissions:
            return RuleValidationResponse(
                rule_id=self.RULE_PERMISSION, result=RuleResult.PASS
            )

        action_permission = f"action_{intent.action_type.value}"
        if (
            action_permission in required_permissions
            and action_permission not in entity_permissions
        ):
            return RuleValidationResponse(
                rule_id=self.RULE_PERMISSION,
                result=RuleResult.REJECTION,
                reason=f"Permission {action_permission} required in zone {zone_id}",
                data={"required_permission": action_permission, "zone_id": zone_id},
                fallback_hint="Obtain required permission or leave zone",
            )

        return RuleValidationResponse(
            rule_id=self.RULE_PERMISSION, result=RuleResult.PASS
        )

    async def _validate_state(
        self,
        intent: LLMIntent,
        entity: EntitySnapshot,
        entity_state: dict[str, Any],
    ) -> RuleValidationResponse:
        """RULE-006: Check required state conditions are met."""
        is_dead = entity_state.get("is_dead", False)
        if is_dead:
            return RuleValidationResponse(
                rule_id=self.RULE_STATE,
                result=RuleResult.REJECTION,
                reason="Entity is dead and cannot perform actions",
                data={"state": "dead"},
                fallback_hint="Respawn or revive to perform actions",
            )

        is_stunned = entity_state.get("is_stunned", False)
        if is_stunned:
            return RuleValidationResponse(
                rule_id=self.RULE_STATE,
                result=RuleResult.FAIL,
                reason="Entity is stunned and cannot act",
                data={"state": "stunned"},
                fallback_hint="Wait for stun to wear off",
            )

        is_frozen = entity_state.get("is_frozen", False)
        if is_frozen:
            return RuleValidationResponse(
                rule_id=self.RULE_STATE,
                result=RuleResult.FAIL,
                reason="Entity is frozen and cannot move",
                data={"state": "frozen"},
                fallback_hint="Wait to unfreeze",
            )

        return RuleValidationResponse(rule_id=self.RULE_STATE, result=RuleResult.PASS)

    async def _validate_distance(
        self,
        intent: LLMIntent,
        entity: EntitySnapshot,
        visible_entities: list[EntitySnapshot] | None,
    ) -> RuleValidationResponse:
        """RULE-007: Verify target is within action range."""
        if intent.action_type not in (
            ActionType.INTERACT,
            ActionType.ATTACK,
            ActionType.SPEAK,
        ):
            return RuleValidationResponse(
                rule_id=self.RULE_DISTANCE, result=RuleResult.PASS
            )

        if not intent.target:
            return RuleValidationResponse(
                rule_id=self.RULE_DISTANCE, result=RuleResult.PASS
            )

        if not visible_entities:
            return RuleValidationResponse(
                rule_id=self.RULE_DISTANCE,
                result=RuleResult.FAIL,
                reason="No visible entities to interact with",
                fallback_hint="Get closer to target",
            )

        target_entity = next(
            (e for e in visible_entities if e.entity_id == intent.target), None
        )
        if not target_entity:
            return RuleValidationResponse(
                rule_id=self.RULE_DISTANCE,
                result=RuleResult.FAIL,
                reason=f"Target {intent.target} not visible",
                data={"target_id": intent.target},
                fallback_hint="Approach the target",
            )

        max_range = self.config.default_interaction_range
        if target_entity.distance > max_range:
            return RuleValidationResponse(
                rule_id=self.RULE_DISTANCE,
                result=RuleResult.FAIL,
                reason=f"Target {intent.target} is {target_entity.distance:.1f}m away (max: {max_range}m)",
                data={"distance": target_entity.distance, "max_range": max_range},
                fallback_hint=f"Move within {max_range}m of target",
            )

        return RuleValidationResponse(
            rule_id=self.RULE_DISTANCE, result=RuleResult.PASS
        )

    async def _validate_visibility(
        self,
        intent: LLMIntent,
        entity: EntitySnapshot,
        visible_entities: list[EntitySnapshot] | None,
    ) -> RuleValidationResponse:
        """RULE-008: Confirm target is visible from entity position."""
        if intent.action_type not in (ActionType.INTERACT, ActionType.ATTACK):
            return RuleValidationResponse(
                rule_id=self.RULE_VISIBILITY, result=RuleResult.PASS
            )

        if not intent.target:
            return RuleValidationResponse(
                rule_id=self.RULE_VISIBILITY, result=RuleResult.PASS
            )

        if not visible_entities:
            return RuleValidationResponse(
                rule_id=self.RULE_VISIBILITY,
                result=RuleResult.FAIL,
                reason="No visible entities",
                fallback_hint="Look around for targets",
            )

        target_entity = next(
            (e for e in visible_entities if e.entity_id == intent.target), None
        )
        if not target_entity:
            return RuleValidationResponse(
                rule_id=self.RULE_VISIBILITY,
                result=RuleResult.FAIL,
                reason=f"Target {intent.target} is not visible",
                data={"target_id": intent.target},
                fallback_hint="Move to line of sight with target",
            )

        max_visibility = self.config.default_visibility_range
        if target_entity.distance > max_visibility:
            return RuleValidationResponse(
                rule_id=self.RULE_VISIBILITY,
                result=RuleResult.FAIL,
                reason=f"Target {intent.target} outside visibility range",
                data={
                    "distance": target_entity.distance,
                    "max_visibility": max_visibility,
                },
                fallback_hint="Move closer to see target",
            )

        return RuleValidationResponse(
            rule_id=self.RULE_VISIBILITY, result=RuleResult.PASS
        )

    async def _validate_temporal(
        self,
        intent: LLMIntent,
        entity: EntitySnapshot,
        world_context: WorldContext | None,
    ) -> RuleValidationResponse:
        """RULE-009: Validate action occurs at valid game time."""
        if not world_context:
            return RuleValidationResponse(
                rule_id=self.RULE_TEMPORAL, result=RuleResult.PASS
            )

        time_of_day = world_context.time_of_day

        if intent.action_type == ActionType.ATTACK:
            if time_of_day < 6 or time_of_day > 22:
                return RuleValidationResponse(
                    rule_id=self.RULE_TEMPORAL,
                    result=RuleResult.FAIL,
                    reason="Combat not allowed during night hours (22:00-06:00)",
                    data={"time_of_day": time_of_day},
                    fallback_hint="Wait until daylight for combat",
                )

        if intent.action_type == ActionType.SPEAK:
            if time_of_day < 8 or time_of_day > 20:
                return RuleValidationResponse(
                    rule_id=self.RULE_TEMPORAL,
                    result=RuleResult.FAIL,
                    reason="NPCs are sleeping during night hours",
                    data={"time_of_day": time_of_day},
                    fallback_hint="Return during business hours",
                )

        return RuleValidationResponse(
            rule_id=self.RULE_TEMPORAL, result=RuleResult.PASS
        )

    async def _validate_semantic(
        self,
        intent: LLMIntent,
        entity: EntitySnapshot,
        entity_state: dict[str, Any],
    ) -> RuleValidationResponse:
        """RULE-010: Validate action is semantically valid for entity type."""
        entity_type = entity_state.get("entity_type", "player")
        entity_capabilities = entity_state.get("capabilities", [])

        action_capability_map = {
            ActionType.MOVE: "can_move",
            ActionType.ATTACK: "can_attack",
            ActionType.SPEAK: "can_speak",
            ActionType.INTERACT: "can_interact",
            ActionType.USE_ITEM: "can_use_items",
        }

        required_capability = action_capability_map.get(intent.action_type)
        if required_capability and required_capability not in entity_capabilities:
            default_capabilities = ["can_move", "can_interact"]
            if entity_type == "player":
                default_capabilities.extend(
                    ["can_attack", "can_speak", "can_use_items"]
                )

            if required_capability not in default_capabilities:
                return RuleValidationResponse(
                    rule_id=self.RULE_SEMANTIC,
                    result=RuleResult.REJECTION,
                    reason=f"Entity type {entity_type} cannot perform {intent.action_type.value}",
                    data={
                        "entity_type": entity_type,
                        "missing_capability": required_capability,
                    },
                    fallback_hint="Use an entity that can perform this action",
                )

        return RuleValidationResponse(
            rule_id=self.RULE_SEMANTIC, result=RuleResult.PASS
        )

    def _generate_fallback(
        self, intent: LLMIntent, failure: RuleValidationResponse
    ) -> dict[str, Any]:
        """Generate fallback action for failed validation."""
        if intent.action_type == ActionType.MOVE:
            return self._generate_move_fallback(intent, failure)
        elif intent.action_type == ActionType.INTERACT:
            return self._generate_interact_fallback(intent, failure)
        elif intent.action_type == ActionType.SPEAK:
            return self._generate_speak_fallback(intent, failure)
        elif intent.action_type == ActionType.ATTACK:
            return self._generate_attack_fallback(intent, failure)
        elif intent.action_type == ActionType.USE_ITEM:
            return self._generate_use_item_fallback(intent, failure)
        return {
            "action_type": "idle",
            "reason": failure.reason,
            "original_intent": intent.model_dump(),
        }

    def _generate_move_fallback(
        self, intent: LLMIntent, failure: RuleValidationResponse
    ) -> dict[str, Any]:
        """Generate fallback for move action."""
        return {
            "action_type": "idle",
            "reason": failure.reason,
            "suggestion": failure.fallback_hint,
        }

    def _generate_interact_fallback(
        self, intent: LLMIntent, failure: RuleValidationResponse
    ) -> dict[str, Any]:
        """Generate fallback for interact action."""
        return {
            "action_type": "idle",
            "reason": failure.reason,
            "suggestion": "You cannot interact with that right now.",
        }

    def _generate_speak_fallback(
        self, intent: LLMIntent, failure: RuleValidationResponse
    ) -> dict[str, Any]:
        """Generate fallback for speak action."""
        return {
            "action_type": "idle",
            "reason": failure.reason,
            "suggestion": "The NPC has nothing to say right now.",
        }

    def _generate_attack_fallback(
        self, intent: LLMIntent, failure: RuleValidationResponse
    ) -> dict[str, Any]:
        """Generate fallback for attack action."""
        return {
            "action_type": "idle",
            "reason": failure.reason,
            "suggestion": "The attack cannot be performed.",
        }

    def _generate_use_item_fallback(
        self, intent: LLMIntent, failure: RuleValidationResponse
    ) -> dict[str, Any]:
        """Generate fallback for use_item action."""
        return {
            "action_type": "idle",
            "reason": failure.reason,
            "suggestion": "The item cannot be used right now.",
        }
