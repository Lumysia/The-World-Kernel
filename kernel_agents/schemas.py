# kernel_agents/schemas.py
# Pydantic v2 models for NPC Cognitive Architecture.
# Models match TDD-3-Agents.md specifications exactly.
"""Pydantic models for NPC Cognitive Architecture."""

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class MemoryType(str, Enum):
    """Memory classification types for NPC memories."""

    EVENT = "event"
    FACT = "fact"
    DIALOGUE = "dialogue"
    OBSERVATION = "observation"
    EMOTION = "emotion"
    GOAL = "goal"


class MemoryLevel(str, Enum):
    """Memory hierarchy levels for NPC cognitive system."""

    WORKING = "working"
    SHORT_TERM = "short_term"
    LONG_TERM = "long_term"
    SEMANTIC = "semantic"


class GoalType(str, Enum):
    """Goal classification types for NPC objectives."""

    ACHIEVE = "achieve"
    MAINTAIN = "maintain"
    AVOID = "avoid"
    EXPLORE = "explore"


class GoalStatus(str, Enum):
    """Goal status types for NPC objective tracking."""

    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    ABANDONED = "abandoned"


class ActionPrimitive(str, Enum):
    """Action primitive types for NPC behavior execution."""

    MOVE_TO = "MOVE_TO"
    TALK = "TALK"
    ATTACK = "ATTACK"
    USE_ITEM = "USE_ITEM"
    INTERACT = "INTERACT"
    WAIT = "WAIT"
    FLEE = "FLEE"
    FOLLOW = "FOLLOW"


class NPCProfile(BaseModel):
    """NPC profile schema for persona injection."""

    model_config = ConfigDict(from_attributes=True)

    profile_id: UUID
    profile_version: str = Field(..., pattern=r"^\d+\.\d+\.\d+$")
    created_at: datetime
    updated_at: datetime
    name: str = Field(..., min_length=1, max_length=64)
    full_name: str | None = Field(default=None, max_length=128)
    age: int = Field(..., ge=0, le=1000)
    gender: str | None = Field(default=None, max_length=32)
    species: str = Field(..., max_length=32)
    appearance: dict[str, Any] = Field(default_factory=dict)
    voice: dict[str, Any] = Field(default_factory=dict)
    traits: list[dict[str, Any]] = Field(default_factory=list)
    values: list[dict[str, Any]] = Field(default_factory=list)
    quirks: list[str] = Field(default_factory=list, max_length=5)
    fears: list[str] = Field(default_factory=list, max_length=5)
    desires: list[str] = Field(default_factory=list, max_length=5)
    origin: dict[str, Any] = Field(default_factory=dict)
    occupation: str = Field(..., max_length=64)
    occupation_history: list[dict[str, Any]] = Field(
        default_factory=list, max_length=10
    )
    history: list[dict[str, Any]] = Field(default_factory=list, max_length=20)
    education: str | None = Field(default=None, max_length=128)
    social_class: str | None = Field(default=None, max_length=32)
    faction_id: UUID | None = Field(default=None)
    faction_standing: float = Field(default=0.0, ge=-1.0, le=1.0)
    allies: list[dict[str, Any]] = Field(default_factory=list, max_length=20)
    enemies: list[dict[str, Any]] = Field(default_factory=list, max_length=20)
    family: list[dict[str, Any]] = Field(default_factory=list, max_length=20)
    skills: list[dict[str, Any]] = Field(default_factory=list, max_length=20)
    knowledge: list[dict[str, Any]] = Field(default_factory=list, max_length=50)
    limitations: list[str] = Field(default_factory=list, max_length=10)
    combat_proficiency: dict[str, Any] = Field(default_factory=dict)
    magic_affinity: dict[str, Any] = Field(default_factory=dict)
    short_term_goals: list[str] = Field(default_factory=list, max_length=5)
    long_term_goals: list[str] = Field(default_factory=list, max_length=3)
    hidden_goals: list[dict[str, Any]] = Field(default_factory=list, max_length=3)


class MemoryEntry(BaseModel):
    """Memory entry schema for NPC memory system."""

    model_config = ConfigDict(from_attributes=True)

    memory_id: UUID
    npc_id: UUID
    content: str = Field(..., max_length=2000)
    timestamp: datetime
    last_accessed: datetime
    importance: float = Field(..., ge=0.0, le=1.0)
    emotion: float | None = Field(default=None, ge=-1.0, le=1.0)
    memory_type: MemoryType
    memory_level: MemoryLevel
    decay_rate: float = Field(..., ge=0.0, le=1.0)
    current_strength: float = Field(..., ge=0.0, le=1.0)
    access_count: int = Field(..., ge=0)
    entities: list[str] = Field(default_factory=list, max_length=20)
    location: str | None = Field(default=None, max_length=128)
    source_event: str | None = Field(default=None, max_length=64)
    consolidation_count: int = Field(default=0, ge=0)
    embedding: list[float] | None = Field(default=None, max_length=1024)


class Goal(BaseModel):
    """Goal schema for NPC objective tracking."""

    model_config = ConfigDict(from_attributes=True)

    goal_id: UUID
    npc_id: UUID
    description: str = Field(..., max_length=512)
    goal_type: GoalType
    priority: int = Field(..., ge=1, le=10)
    status: GoalStatus
    success_conditions: list[dict[str, Any]] = Field(default_factory=list)
    failure_conditions: list[dict[str, Any]] = Field(default_factory=list)
    progress: float = Field(default=0.0, ge=0.0, le=1.0)
    attempts: int = Field(default=0, ge=0)
    source: str = Field(..., max_length=64)
    llm_confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class ActionStep(BaseModel):
    """Action step schema for NPC action planning."""

    model_config = ConfigDict(from_attributes=True)

    step_id: UUID
    action_type: ActionPrimitive
    target: str = Field(..., max_length=128)
    parameters: dict[str, Any] = Field(default_factory=dict)
    preconditions: list[str] = Field(default_factory=list)
    expected_outcome: str = Field(..., max_length=256)


class ActionPlan(BaseModel):
    """Action plan schema for NPC behavior execution."""

    model_config = ConfigDict(from_attributes=True)

    plan_id: UUID
    npc_id: UUID
    goal_id: UUID
    actions: list[ActionStep] = Field(default_factory=list)
    created_at: datetime
    status: str = Field(..., max_length=32)
