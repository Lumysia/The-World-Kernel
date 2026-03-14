# tests/mock_engine.py
# Mock Godot engine simulator for integration tests per TDD-6-Integration.md.
# Provides configurable latency, failure injection, and physics validation.
"""Mock engine simulator for The World Kernel integration tests."""

import asyncio
import random
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from kernel_api.schemas import (
    ActionType,
    EntityType,
    LLMIntent,
    Position3D,
    ValidationResult,
)


@dataclass
class MockEngineConfig:
    """Configuration for MockEngine behavior."""

    latency_ms: int = 50
    failure_rate: float = 0.0
    timeout_rate: float = 0.0
    validation_delay_ms: int = 10
    stream_chunk_ms: int = 20
    world_bounds_min: float = -1000000.0
    world_bounds_max: float = 1000000.0
    default_interaction_range: float = 5.0


@dataclass
class MockEntity:
    """Mock entity state for engine simulation."""

    entity_id: str
    entity_type: EntityType
    position: Position3D
    velocity: Position3D = field(default_factory=lambda: Position3D(x=0, y=0, z=0))
    is_grounded: bool = True
    health: float = 100.0
    inventory: list[dict[str, Any]] = field(default_factory=list)
    cooldowns: dict[str, float] = field(default_factory=dict)
    permissions: list[str] = field(default_factory=list)
    state: str = "idle"


class MockEngine:
    """Simulates Godot engine for integration testing."""

    def __init__(self, config: MockEngineConfig | None = None) -> None:
        """Initialize mock engine with configuration."""
        self.config = config or MockEngineConfig()
        self._entities: dict[str, MockEntity] = {}
        self._obstacles: list[Position3D] = []
        self._zone_permissions: dict[str, list[str]] = {}
        self._websocket_connected = False
        self._websocket_messages: list[dict[str, Any]] = []
        self._request_count = 0
        self._error_count = 0
        self._validation_history: list[dict[str, Any]] = []

    def _simulate_latency(self) -> None:
        """Simulate response latency."""
        time.sleep(self.config.latency_ms / 1000.0)

    def _should_fail(self) -> bool:
        """Determine if request should fail based on failure rate."""
        return random.random() < self.config.failure_rate

    def _should_timeout(self) -> bool:
        """Determine if request should timeout based on timeout rate."""
        return random.random() < self.config.timeout_rate

    def register_entity(self, entity: MockEntity) -> None:
        """Register an entity in the mock engine."""
        self._entities[entity.entity_id] = entity

    def register_obstacle(self, position: Position3D) -> None:
        """Register an obstacle position."""
        self._obstacles.append(position)

    def set_zone_permissions(self, zone_id: str, permissions: list[str]) -> None:
        """Set required permissions for a zone."""
        self._zone_permissions[zone_id] = permissions

    async def validate_action(
        self,
        intent: LLMIntent,
        entity_id: str,
    ) -> ValidationResult:
        """Validate an action intent against physics rules."""
        self._request_count += 1

        if self._should_timeout():
            self._error_count += 1
            raise TimeoutError("Engine validation timeout")

        if self._should_fail():
            self._error_count += 1
            raise ConnectionError("Engine connection failed")

        await asyncio.sleep(self.config.validation_delay_ms / 1000.0)

        entity = self._entities.get(entity_id)
        if not entity:
            return ValidationResult(
                valid=False,
                reason=f"Entity {entity_id} not found",
                corrected_action=None,
            )

        validation_result = await self._run_validation_rules(intent, entity)
        self._validation_history.append(
            {
                "timestamp": datetime.now(UTC).isoformat(),
                "entity_id": entity_id,
                "intent": intent.model_dump(),
                "result": validation_result.model_dump(),
            }
        )

        return validation_result

    async def _run_validation_rules(
        self,
        intent: LLMIntent,
        entity: MockEntity,
    ) -> ValidationResult:
        """Run all validation rules for an intent."""
        rules = [
            self._validate_spatial,
            self._validate_collision,
            self._validate_resource,
            self._validate_cooldown,
            self._validate_permission,
            self._validate_distance,
        ]

        for rule in rules:
            result = await rule(intent, entity)
            if not result.valid:
                return result

        return ValidationResult(
            valid=True,
            reason="All validation rules passed",
            corrected_action=None,
        )

    async def _validate_spatial(
        self, intent: LLMIntent, entity: MockEntity
    ) -> ValidationResult:
        """RULE-001: Validate target position within world boundaries."""
        if intent.action_type != ActionType.MOVE:
            return ValidationResult(valid=True, reason="N/A", corrected_action=None)

        params = intent.parameters
        dest = params.get("destination", {})
        x = dest.get("x", 0)
        y = dest.get("y", 0)
        z = dest.get("z", 0)

        if not (
            self.config.world_bounds_min <= x <= self.config.world_bounds_max
            and self.config.world_bounds_min <= y <= self.config.world_bounds_max
            and self.config.world_bounds_min <= z <= self.config.world_bounds_max
        ):
            return ValidationResult(
                valid=False,
                reason="Target position outside world boundaries",
                corrected_action={
                    "action_type": "move",
                    "target": "position_clamped",
                    "parameters": {
                        "destination": {
                            "x": max(
                                self.config.world_bounds_min,
                                min(self.config.world_bounds_max, x),
                            ),
                            "y": max(
                                self.config.world_bounds_min,
                                min(self.config.world_bounds_max, y),
                            ),
                            "z": max(
                                self.config.world_bounds_min,
                                min(self.config.world_bounds_max, z),
                            ),
                        }
                    },
                },
            )

        return ValidationResult(valid=True, reason="Within bounds", corrected_action=None)

    async def _validate_collision(
        self, intent: LLMIntent, entity: MockEntity
    ) -> ValidationResult:
        """RULE-002: Validate path not blocked by obstacles."""
        if intent.action_type != ActionType.MOVE:
            return ValidationResult(valid=True, reason="N/A", corrected_action=None)

        params = intent.parameters
        dest = params.get("destination", {})
        target_pos = Position3D(
            x=dest.get("x", 0),
            y=dest.get("y", 0),
            z=dest.get("z", 0),
        )

        for obstacle in self._obstacles:
            distance = (
                (obstacle.x - target_pos.x) ** 2
                + (obstacle.y - target_pos.y) ** 2
                + (obstacle.z - target_pos.z) ** 2
            ) ** 0.5
            if distance < 1.0:
                return ValidationResult(
                    valid=False,
                    reason="Path blocked by obstacle",
                    corrected_action={
                        "action_type": "move",
                        "target": "alternative_path",
                        "parameters": {
                            "destination": {
                                "x": target_pos.x + 2.0,
                                "y": target_pos.y,
                                "z": target_pos.z,
                            }
                        },
                    },
                )

        return ValidationResult(valid=True, reason="Path clear", corrected_action=None)

    async def _validate_resource(
        self, intent: LLMIntent, entity: MockEntity
    ) -> ValidationResult:
        """RULE-003: Validate required items in inventory."""
        if intent.action_type != ActionType.USE_ITEM:
            return ValidationResult(valid=True, reason="N/A", corrected_action=None)

        target_item = intent.target
        has_item = any(
            item.get("item_id") == target_item for item in entity.inventory
        )

        if not has_item:
            return ValidationResult(
                valid=False,
                reason=f"Item {target_item} not in inventory",
                corrected_action={
                    "action_type": "speak",
                    "target": entity.entity_id,
                    "parameters": {"message": "I don't have that item."},
                },
            )

        return ValidationResult(
            valid=True, reason="Item available", corrected_action=None
        )

    async def _validate_cooldown(
        self, intent: LLMIntent, entity: MockEntity
    ) -> ValidationResult:
        """RULE-004: Validate action not on cooldown."""
        action_key = intent.action_type.value
        current_time = time.time()

        if action_key in entity.cooldowns:
            cooldown_end = entity.cooldowns[action_key]
            if current_time < cooldown_end:
                remaining = cooldown_end - current_time
                return ValidationResult(
                    valid=False,
                    reason=f"Action on cooldown for {remaining:.1f}s",
                    corrected_action={
                        "action_type": "idle",
                        "target": "",
                        "parameters": {"duration_ms": int(remaining * 1000)},
                    },
                )

        return ValidationResult(
            valid=True, reason="Not on cooldown", corrected_action=None
        )

    async def _validate_permission(
        self, intent: LLMIntent, entity: MockEntity
    ) -> ValidationResult:
        """RULE-005: Validate entity has zone permission."""
        zone_id = intent.parameters.get("zone_id", "")
        if not zone_id:
            return ValidationResult(
                valid=True, reason="No zone restriction", corrected_action=None
            )

        required = self._zone_permissions.get(zone_id, [])
        missing = [p for p in required if p not in entity.permissions]

        if missing:
            return ValidationResult(
                valid=False,
                reason=f"Missing permissions: {missing}",
                corrected_action={
                    "action_type": "speak",
                    "target": entity.entity_id,
                    "parameters": {"message": "I cannot access that area."},
                },
            )

        return ValidationResult(
            valid=True, reason="Has permission", corrected_action=None
        )

    async def _validate_distance(
        self, intent: LLMIntent, entity: MockEntity
    ) -> ValidationResult:
        """RULE-007: Validate target within action range."""
        if intent.action_type not in (
            ActionType.INTERACT,
            ActionType.ATTACK,
            ActionType.SPEAK,
        ):
            return ValidationResult(valid=True, reason="N/A", corrected_action=None)

        target_id = intent.target
        target_entity = self._entities.get(target_id)

        if not target_entity:
            return ValidationResult(
                valid=True, reason="Target not tracked", corrected_action=None
            )

        distance = (
            (target_entity.position.x - entity.position.x) ** 2
            + (target_entity.position.y - entity.position.y) ** 2
            + (target_entity.position.z - entity.position.z) ** 2
        ) ** 0.5

        if distance > self.config.default_interaction_range:
            return ValidationResult(
                valid=False,
                reason=f"Target too far: {distance:.1f}m",
                corrected_action={
                    "action_type": "move",
                    "target": f"approach_{target_id}",
                    "parameters": {
                        "destination": {
                            "x": target_entity.position.x
                            - (self.config.default_interaction_range - 0.5),
                            "y": target_entity.position.y,
                            "z": target_entity.position.z,
                        }
                    },
                },
            )

        return ValidationResult(
            valid=True, reason="Within range", corrected_action=None
        )

    async def get_entity_state(self, entity_id: str) -> dict[str, Any] | None:
        """Get current state of an entity."""
        self._simulate_latency()

        if self._should_fail():
            return None

        entity = self._entities.get(entity_id)
        if not entity:
            return None

        return {
            "entity_id": entity.entity_id,
            "entity_type": entity.entity_type.value,
            "position": {
                "x": entity.position.x,
                "y": entity.position.y,
                "z": entity.position.z,
            },
            "velocity": {
                "x": entity.velocity.x,
                "y": entity.velocity.y,
                "z": entity.velocity.z,
            },
            "is_grounded": entity.is_grounded,
            "health": entity.health,
            "state": entity.state,
            "timestamp": datetime.now(UTC).isoformat(),
        }

    async def execute_action(
        self, intent: LLMIntent, entity_id: str
    ) -> dict[str, Any]:
        """Execute a validated action."""
        self._simulate_latency()

        if self._should_fail():
            raise RuntimeError("Action execution failed")

        entity = self._entities.get(entity_id)
        if not entity:
            return {"success": False, "reason": "Entity not found"}

        if intent.action_type == ActionType.MOVE:
            dest = intent.parameters.get("destination", {})
            entity.position = Position3D(
                x=dest.get("x", entity.position.x),
                y=dest.get("y", entity.position.y),
                z=dest.get("z", entity.position.z),
            )
            entity.state = "moving"

        return {
            "success": True,
            "entity_id": entity_id,
            "action_type": intent.action_type.value,
            "new_state": entity.state,
            "timestamp": datetime.now(UTC).isoformat(),
        }

    def connect_websocket(self) -> bool:
        """Simulate WebSocket connection."""
        if self._should_fail():
            return False
        self._websocket_connected = True
        return True

    def disconnect_websocket(self) -> None:
        """Simulate WebSocket disconnection."""
        self._websocket_connected = False

    async def send_websocket_message(self, message: dict[str, Any]) -> bool:
        """Send a message through WebSocket."""
        if not self._websocket_connected:
            return False

        if self._should_fail():
            self._websocket_connected = False
            return False

        self._websocket_messages.append(message)
        return True

    async def receive_websocket_messages(self) -> list[dict[str, Any]]:
        """Receive pending WebSocket messages."""
        messages = self._websocket_messages.copy()
        self._websocket_messages.clear()
        return messages

    async def stream_dialogue(
        self,
        npc_id: str,
        tokens: list[str],
        dialogue_id: str,
    ) -> list[dict[str, Any]]:
        """Stream dialogue tokens as WebSocket events."""
        events = []
        for i, token in enumerate(tokens):
            await asyncio.sleep(self.config.stream_chunk_ms / 1000.0)
            events.append(
                {
                    "event": "dialogue_stream",
                    "npc_id": npc_id,
                    "token": token,
                    "is_final": i == len(tokens) - 1,
                    "token_index": i,
                    "dialogue_id": dialogue_id,
                }
            )
        return events

    def get_stats(self) -> dict[str, Any]:
        """Get engine statistics."""
        return {
            "request_count": self._request_count,
            "error_count": self._error_count,
            "error_rate": self._error_count / max(1, self._request_count),
            "validation_count": len(self._validation_history),
            "websocket_connected": self._websocket_connected,
            "entity_count": len(self._entities),
        }

    def reset(self) -> None:
        """Reset engine state."""
        self._entities.clear()
        self._obstacles.clear()
        self._zone_permissions.clear()
        self._websocket_messages.clear()
        self._validation_history.clear()
        self._request_count = 0
        self._error_count = 0
        self._websocket_connected = False
