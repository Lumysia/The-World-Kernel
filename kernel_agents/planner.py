# kernel_agents/planner.py
# Hybrid AP Planning system for NPC goal-directed behavior.
# Implements TDD-3-Agents.md Section 5 specifications.
"""Goal planner with LLM generation and GOAP A* pathfinding."""

from __future__ import annotations

import heapq
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from kernel_api.config import load_goap_config
from kernel_agents.schemas import (
    ActionPlan,
    ActionPrimitive,
    ActionStep,
    Goal,
    GoalStatus,
    GoalType,
    MemoryEntry,
)

if TYPE_CHECKING:
    from kernel_genesis.inference import LLMEngine


class ReplanTrigger(str, Enum):
    """Replanning trigger types per TDD-3-Agents.md RP-001 to RP-012."""

    ACTION_FAILED = "RP-001"
    PRECONDITIONS_NOT_MET = "RP-002"
    WORLD_STATE_CHANGED = "RP-003"
    NEW_PRIORITY_GOAL = "RP-004"
    RESOURCE_UNAVAILABLE = "RP-005"
    TARGET_MOVED = "RP-006"
    TIME_CONSTRAINT_VIOLATED = "RP-007"
    ALLY_REQUEST = "RP-008"
    THREAT_DETECTED = "RP-009"
    GOAL_COMPLETED = "RP-010"
    GOAL_FAILED = "RP-011"
    EXTERNAL_INTERVENTION = "RP-012"


@dataclass
class ActionDefinition:
    """Definition of an action primitive with preconditions and effects."""

    action_type: ActionPrimitive
    base_cost: float
    preconditions: dict[str, Any]
    effects: dict[str, Any]
    parameters: dict[str, Any] = field(default_factory=dict)


@dataclass
class WorldState:
    """World state representation for GOAP planning."""

    npc_position: tuple[float, float, float] = (0.0, 0.0, 0.0)
    npc_health: float = 100.0
    npc_energy: float = 100.0
    inventory: list[str] = field(default_factory=list)
    relationships: dict[str, float] = field(default_factory=dict)
    knowledge: dict[str, bool] = field(default_factory=dict)
    location_entities: dict[str, tuple[float, float, float]] = field(
        default_factory=dict
    )
    threats: list[str] = field(default_factory=list)
    allies: list[str] = field(default_factory=list)
    custom_state: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert world state to dictionary."""
        return {
            "npc_position": self.npc_position,
            "npc_health": self.npc_health,
            "npc_energy": self.npc_energy,
            "inventory": self.inventory.copy(),
            "relationships": self.relationships.copy(),
            "knowledge": self.knowledge.copy(),
            "location_entities": self.location_entities.copy(),
            "threats": self.threats.copy(),
            "allies": self.allies.copy(),
            "custom_state": self.custom_state.copy(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> WorldState:
        """Create world state from dictionary."""
        pos_data = data.get("npc_position", (0.0, 0.0, 0.0))
        npc_pos: tuple[float, float, float] = (
            float(pos_data[0])
            if isinstance(pos_data, (list, tuple)) and len(pos_data) > 0
            else 0.0,
            float(pos_data[1])
            if isinstance(pos_data, (list, tuple)) and len(pos_data) > 1
            else 0.0,
            float(pos_data[2])
            if isinstance(pos_data, (list, tuple)) and len(pos_data) > 2
            else 0.0,
        )
        return cls(
            npc_position=npc_pos,
            npc_health=float(data.get("npc_health", 100.0)),
            npc_energy=float(data.get("npc_energy", 100.0)),
            inventory=list(data.get("inventory", [])),
            relationships=dict(data.get("relationships", {})),
            knowledge=dict(data.get("knowledge", {})),
            location_entities=dict(data.get("location_entities", {})),
            threats=list(data.get("threats", [])),
            allies=list(data.get("allies", [])),
            custom_state=dict(data.get("custom_state", {})),
        )

    def copy(self) -> WorldState:
        """Create a deep copy of the world state."""
        return WorldState.from_dict(self.to_dict())


@dataclass
class PlanNode:
    """Node in the A* search graph for GOAP planning."""

    state: WorldState
    actions: list[ActionStep]
    g_cost: float
    h_cost: float = 0.0

    @property
    def f_cost(self) -> float:
        """Total cost for A* evaluation."""
        return self.g_cost + self.h_cost

    def __lt__(self, other: PlanNode) -> bool:
        """Comparison for heap operations."""
        return self.f_cost < other.f_cost


_goap_config = load_goap_config()


class GOAPConfig:
    """GOAP planning configuration per TDD-3-Agents.md Section 5.5 (backward compatibility)."""

    MAX_PLAN_DEPTH: int = _goap_config.max_plan_depth
    MAX_SEARCH_NODES: int = _goap_config.max_search_nodes
    HEURISTIC_WEIGHT: float = _goap_config.heuristic_weight
    ACTION_COST_MULTIPLIER: float = _goap_config.action_cost_multiplier
    REPLAN_THRESHOLD: float = _goap_config.replan_threshold
    PARALLEL_GOAL_LIMIT: int = _goap_config.parallel_goal_limit
    TEMPORAL_RESOLUTION: float = _goap_config.temporal_resolution
    WORLD_STATE_CACHE_TTL: float = _goap_config.world_state_cache_ttl
    FAILED_ACTION_PENALTY: float = _goap_config.failed_action_penalty
    SUCCESS_BONUS: float = _goap_config.success_bonus


ACTION_DEFINITIONS: dict[ActionPrimitive, ActionDefinition] = {
    ActionPrimitive.MOVE_TO: ActionDefinition(
        action_type=ActionPrimitive.MOVE_TO,
        base_cost=1.0,
        preconditions={"can_move": True},
        effects={"position_changed": True},
    ),
    ActionPrimitive.TALK: ActionDefinition(
        action_type=ActionPrimitive.TALK,
        base_cost=1.0,
        preconditions={"target_in_range": True, "target_available": True},
        effects={"dialogue_initiated": True},
    ),
    ActionPrimitive.ATTACK: ActionDefinition(
        action_type=ActionPrimitive.ATTACK,
        base_cost=3.0,
        preconditions={"target_in_range": True, "can_attack": True},
        effects={"target_damaged": True},
    ),
    ActionPrimitive.USE_ITEM: ActionDefinition(
        action_type=ActionPrimitive.USE_ITEM,
        base_cost=2.0,
        preconditions={"has_item": True, "valid_target": True},
        effects={"item_used": True},
    ),
    ActionPrimitive.INTERACT: ActionDefinition(
        action_type=ActionPrimitive.INTERACT,
        base_cost=2.0,
        preconditions={"in_range": True, "can_interact": True},
        effects={"interaction_complete": True},
    ),
    ActionPrimitive.WAIT: ActionDefinition(
        action_type=ActionPrimitive.WAIT,
        base_cost=0.1,
        preconditions={},
        effects={"time_passed": True},
    ),
    ActionPrimitive.FLEE: ActionDefinition(
        action_type=ActionPrimitive.FLEE,
        base_cost=2.0,
        preconditions={"can_move": True, "threat_present": True},
        effects={"position_safe": True},
    ),
    ActionPrimitive.FOLLOW: ActionDefinition(
        action_type=ActionPrimitive.FOLLOW,
        base_cost=1.0,
        preconditions={"can_move": True, "target_exists": True},
        effects={"following_target": True},
    ),
}


class GoalPlanner:
    """Hybrid LLM + GOAP planner for NPC goal-directed behavior."""

    def __init__(self, llm_engine: LLMEngine | None = None) -> None:
        self._llm_engine = llm_engine
        self._active_plans: dict[UUID, ActionPlan] = {}
        self._failed_actions: dict[str, int] = {}
        self._successful_actions: dict[str, int] = {}
        self._config = load_goap_config()

    def generate_goals(
        self,
        npc_id: UUID,
        context: dict[str, Any],
        memory: list[MemoryEntry],
    ) -> list[Goal]:
        """Generate high-level goals using LLM based on world context and memory."""
        goals: list[Goal] = []

        memory_context = self._assemble_memory_context(memory)
        prompt = self._build_goal_prompt(npc_id, context, memory_context)

        if self._llm_engine is not None:
            llm_goals = self._generate_goals_via_llm(prompt, npc_id)
            goals.extend(llm_goals)

        if not goals:
            goals.extend(self._generate_default_goals(npc_id, context))

        return goals[: self._config.parallel_goal_limit]

    def create_plan(self, goal: Goal, world_state: dict[str, Any]) -> ActionPlan:
        """Create action plan using GOAP A* pathfinding."""
        state = WorldState.from_dict(world_state)
        goal_conditions = self._parse_success_conditions(goal.success_conditions)

        plan_node = self._astar_search(state, goal_conditions, goal)

        plan_id = uuid4()
        now = datetime.now(timezone.utc)

        plan = ActionPlan(
            plan_id=plan_id,
            npc_id=goal.npc_id,
            goal_id=goal.goal_id,
            actions=plan_node.actions if plan_node else [],
            created_at=now,
            status="active" if plan_node else "failed",
        )

        if plan.status == "active":
            self._active_plans[plan_id] = plan

        return plan

    def execute_step(self, plan: ActionPlan, step_index: int) -> dict[str, Any]:
        """Execute a single action step from the plan."""
        if step_index < 0 or step_index >= len(plan.actions):
            return {"success": False, "error": "Invalid step index"}

        action = plan.actions[step_index]
        action_key = f"{action.action_type.value}:{action.target}"

        if self._failed_actions.get(action_key, 0) > 0:
            cost_multiplier = self._config.failed_action_penalty
        elif self._successful_actions.get(action_key, 0) > 0:
            cost_multiplier = self._config.success_bonus
        else:
            cost_multiplier = self._config.action_cost_multiplier

        execution_result = self._execute_action(action, cost_multiplier)

        if execution_result["success"]:
            self._successful_actions[action_key] = (
                self._successful_actions.get(action_key, 0) + 1
            )
        else:
            self._failed_actions[action_key] = (
                self._failed_actions.get(action_key, 0) + 1
            )

        return execution_result

    def replan(self, plan: ActionPlan, reason: str) -> ActionPlan:
        """Replan based on trigger reason."""
        trigger = self._parse_replan_trigger(reason)

        if trigger in (ReplanTrigger.GOAL_COMPLETED, ReplanTrigger.GOAL_FAILED):
            plan.status = (
                "completed" if trigger == ReplanTrigger.GOAL_COMPLETED else "failed"
            )
            if plan.plan_id in self._active_plans:
                del self._active_plans[plan.plan_id]
            return plan

        goal = self._reconstruct_goal_from_plan(plan)
        world_state = self._extract_world_state_from_plan(plan)

        new_plan = self.create_plan(goal, world_state)
        new_plan.plan_id = plan.plan_id

        return new_plan

    def evaluate_progress(self, goal: Goal) -> float:
        """Evaluate current progress toward goal completion."""
        if not goal.success_conditions:
            return goal.progress

        conditions_met = 0
        total_conditions = len(goal.success_conditions)

        for condition in goal.success_conditions:
            if self._check_condition_met(condition):
                conditions_met += 1

        return (
            conditions_met / total_conditions if total_conditions > 0 else goal.progress
        )

    def _assemble_memory_context(self, memory: list[MemoryEntry]) -> str:
        """Assemble memory entries into context string for LLM."""
        if not memory:
            return "No relevant memories."

        sorted_memory = sorted(memory, key=lambda m: m.current_strength, reverse=True)
        context_parts = [m.content for m in sorted_memory[:10]]
        return "\n".join(context_parts)

    def _build_goal_prompt(
        self,
        npc_id: UUID,
        context: dict[str, Any],
        memory_context: str,
    ) -> str:
        """Build prompt for LLM goal generation."""
        prompt_data = {
            "npc_id": str(npc_id),
            "current_location": context.get("location", "unknown"),
            "current_time": context.get("time", "unknown"),
            "nearby_entities": context.get("nearby_entities", []),
            "recent_events": context.get("recent_events", []),
            "memory_context": memory_context,
            "available_actions": [a.value for a in ActionPrimitive],
        }
        return json.dumps(prompt_data, indent=2)

    def _generate_goals_via_llm(self, prompt: str, npc_id: UUID) -> list[Goal]:
        """Generate goals using LLM inference."""
        from kernel_genesis.schemas import InferenceRequest

        goals: list[Goal] = []

        if self._llm_engine is None:
            return goals

        try:
            request = InferenceRequest(
                request_id=str(uuid4()),
                prompt=f"Generate NPC goals as JSON array:\n{prompt}\n\nGoals:",
                max_tokens=512000,
                temperature=0.7,
            )
            response = self._llm_engine.generate(request)
            parsed_goals = self._parse_llm_goals(response.generated_text, npc_id)
            goals.extend(parsed_goals)
        except Exception:
            pass

        return goals

    def _parse_llm_goals(self, llm_output: str, npc_id: UUID) -> list[Goal]:
        """Parse LLM output into Goal objects."""
        goals: list[Goal] = []

        try:
            start_idx = llm_output.find("[")
            end_idx = llm_output.rfind("]") + 1
            if start_idx != -1 and end_idx > start_idx:
                json_str = llm_output[start_idx:end_idx]
                goal_data_list = json.loads(json_str)

                for goal_data in goal_data_list:
                    goal = Goal(
                        goal_id=uuid4(),
                        npc_id=npc_id,
                        description=goal_data.get("description", ""),
                        goal_type=GoalType(goal_data.get("goal_type", "achieve")),
                        priority=goal_data.get("priority", 5),
                        status=GoalStatus.ACTIVE,
                        success_conditions=goal_data.get("success_conditions", []),
                        source="generated",
                        llm_confidence=goal_data.get("confidence", 0.5),
                    )
                    goals.append(goal)
        except (json.JSONDecodeError, ValueError):
            pass

        return goals

    def _generate_default_goals(
        self, npc_id: UUID, context: dict[str, Any]
    ) -> list[Goal]:
        """Generate default goals when LLM is unavailable."""
        goals: list[Goal] = []

        if context.get("threats"):
            goals.append(
                Goal(
                    goal_id=uuid4(),
                    npc_id=npc_id,
                    description="Respond to immediate threat",
                    goal_type=GoalType.ACHIEVE,
                    priority=1,
                    status=GoalStatus.ACTIVE,
                    success_conditions=[
                        {"type": "state", "target": "threats", "value": "empty"}
                    ],
                    source="derived",
                )
            )

        goals.append(
            Goal(
                goal_id=uuid4(),
                npc_id=npc_id,
                description="Maintain current state",
                goal_type=GoalType.MAINTAIN,
                priority=5,
                status=GoalStatus.ACTIVE,
                success_conditions=[
                    {"type": "state", "target": "health", "value": "stable"}
                ],
                source="derived",
            )
        )

        return goals

    def _parse_success_conditions(
        self, conditions: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """Parse success conditions into goal state representation."""
        goal_state: dict[str, Any] = {}

        for condition in conditions:
            cond_type = condition.get("type", "state")
            target = condition.get("target", "")
            value = condition.get("value")

            if cond_type == "state":
                goal_state[target] = value
            elif cond_type == "location":
                goal_state["npc_position"] = value
            elif cond_type == "inventory":
                goal_state["has_item"] = value

        return goal_state

    def _astar_search(
        self,
        initial_state: WorldState,
        goal_conditions: dict[str, Any],
        goal: Goal,
    ) -> PlanNode | None:
        """Execute A* search to find action sequence."""
        start_node = PlanNode(
            state=initial_state.copy(),
            actions=[],
            g_cost=0.0,
            h_cost=self._heuristic(initial_state, goal_conditions),
        )

        open_set: list[PlanNode] = [start_node]
        closed_states: set[str] = set()
        nodes_explored = 0

        while open_set and nodes_explored < self._config.max_search_nodes:
            current = heapq.heappop(open_set)

            state_key = self._state_key(current.state)
            if state_key in closed_states:
                continue
            closed_states.add(state_key)

            if self._goal_satisfied(current.state, goal_conditions):
                return current

            if len(current.actions) >= self._config.max_plan_depth:
                continue

            for action_def in ACTION_DEFINITIONS.values():
                if self._preconditions_met(current.state, action_def.preconditions):
                    new_state = self._apply_effects(current.state, action_def.effects)
                    new_actions = current.actions + [
                        self._create_action_step(action_def, goal)
                    ]
                    new_g_cost = current.g_cost + action_def.base_cost
                    new_h_cost = self._heuristic(new_state, goal_conditions)

                    new_node = PlanNode(
                        state=new_state,
                        actions=new_actions,
                        g_cost=new_g_cost,
                        h_cost=new_h_cost * self._config.heuristic_weight,
                    )

                    new_state_key = self._state_key(new_state)
                    if new_state_key not in closed_states:
                        heapq.heappush(open_set, new_node)

            nodes_explored += 1

        return None

    def _heuristic(self, state: WorldState, goal_conditions: dict[str, Any]) -> float:
        """Calculate heuristic cost to goal state."""
        h_cost = 0.0

        for key, value in goal_conditions.items():
            current_value = self._get_state_value(state, key)
            if current_value != value:
                h_cost += 1.0

        return h_cost

    def _state_key(self, state: WorldState) -> str:
        """Generate unique key for state for deduplication."""
        return json.dumps(state.to_dict(), sort_keys=True)

    def _goal_satisfied(
        self, state: WorldState, goal_conditions: dict[str, Any]
    ) -> bool:
        """Check if goal conditions are satisfied in current state."""
        for key, value in goal_conditions.items():
            if self._get_state_value(state, key) != value:
                return False
        return True

    def _preconditions_met(
        self, state: WorldState, preconditions: dict[str, Any]
    ) -> bool:
        """Check if action preconditions are met."""
        for key, value in preconditions.items():
            state_value = self._get_state_value(state, key)
            if state_value != value:
                return False
        return True

    def _apply_effects(self, state: WorldState, effects: dict[str, Any]) -> WorldState:
        """Apply action effects to create new world state."""
        new_state = state.copy()

        for key, value in effects.items():
            self._set_state_value(new_state, key, value)

        return new_state

    def _get_state_value(self, state: WorldState, key: str) -> Any:
        """Get value from world state by key."""
        if key == "npc_position":
            return state.npc_position
        elif key == "npc_health":
            return state.npc_health
        elif key == "npc_energy":
            return state.npc_energy
        elif key == "can_move":
            return state.npc_health > 0 and state.npc_energy > 0
        elif key == "can_attack":
            return state.npc_health > 0
        elif key == "threat_present":
            return len(state.threats) > 0
        elif key in state.custom_state:
            return state.custom_state[key]
        return None

    def _set_state_value(self, state: WorldState, key: str, value: Any) -> None:
        """Set value in world state by key."""
        if key == "npc_position":
            state.npc_position = value if isinstance(value, tuple) else (0.0, 0.0, 0.0)
        elif key == "npc_health":
            state.npc_health = float(value)
        elif key == "npc_energy":
            state.npc_energy = float(value)
        else:
            state.custom_state[key] = value

    def _create_action_step(
        self, action_def: ActionDefinition, goal: Goal
    ) -> ActionStep:
        """Create an ActionStep from an ActionDefinition."""
        return ActionStep(
            step_id=uuid4(),
            action_type=action_def.action_type,
            target=goal.description[:128],
            parameters=action_def.parameters.copy(),
            preconditions=list(action_def.preconditions.keys()),
            expected_outcome=str(action_def.effects),
        )

    def _execute_action(
        self, action: ActionStep, cost_multiplier: float
    ) -> dict[str, Any]:
        """Execute an action and return result."""
        return {
            "success": True,
            "action_type": action.action_type.value,
            "target": action.target,
            "cost_multiplier": cost_multiplier,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def _parse_replan_trigger(self, reason: str) -> ReplanTrigger:
        """Parse reason string into ReplanTrigger enum."""
        reason_upper = reason.upper().replace(" ", "_").replace("-", "_")

        for trigger in ReplanTrigger:
            if trigger.value in reason or trigger.name in reason_upper:
                return trigger

        return ReplanTrigger.ACTION_FAILED

    def _reconstruct_goal_from_plan(self, plan: ActionPlan) -> Goal:
        """Reconstruct a Goal object from an ActionPlan."""
        return Goal(
            goal_id=plan.goal_id,
            npc_id=plan.npc_id,
            description="Replanned goal",
            goal_type=GoalType.ACHIEVE,
            priority=5,
            status=GoalStatus.ACTIVE,
            success_conditions=[],
            source="derived",
        )

    def _extract_world_state_from_plan(self, plan: ActionPlan) -> dict[str, Any]:
        """Extract world state dictionary from plan context."""
        return {
            "npc_position": (0.0, 0.0, 0.0),
            "npc_health": 100.0,
            "npc_energy": 100.0,
            "inventory": [],
            "relationships": {},
            "knowledge": {},
            "location_entities": {},
            "threats": [],
            "allies": [],
            "custom_state": {},
        }

    def _check_condition_met(self, condition: dict[str, Any]) -> bool:
        """Check if a single condition is met."""
        return condition.get("met", False)
