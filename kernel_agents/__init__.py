# kernel_agents/__init__.py
# NPC Cognitive Architecture module for autonomous agent behavior.
# Implements Generative Agents pattern with hierarchical memory and goal-directed planning.
"""NPC Cognitive Architecture module for The World Kernel."""

from kernel_agents.memory import MemoryManager
from kernel_agents.persona import PersonaLoader
from kernel_agents.planner import GoalPlanner
from kernel_agents.schemas import (
    ActionPlan,
    ActionPrimitive,
    ActionStep,
    Goal,
    GoalStatus,
    GoalType,
    MemoryEntry,
    MemoryLevel,
    MemoryType,
    NPCProfile,
)

__all__ = [
    "ActionPlan",
    "ActionPrimitive",
    "ActionStep",
    "Goal",
    "GoalPlanner",
    "GoalStatus",
    "GoalType",
    "MemoryEntry",
    "MemoryLevel",
    "MemoryManager",
    "MemoryType",
    "NPCProfile",
    "PersonaLoader",
]
