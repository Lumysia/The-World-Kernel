# kernel_api/schemas.py
# Pydantic v2 models for state serialization and API contracts.
# Models match TDD-1-Bridge.md specifications exactly.
"""Pydantic models for The Bridge API and state management."""

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class Position3D(BaseModel):
    """3D world position coordinates."""

    model_config = ConfigDict(from_attributes=True)

    x: float = Field(..., ge=-1000000, le=1000000)
    y: float = Field(..., ge=-1000000, le=1000000)
    z: float = Field(..., ge=-1000000, le=1000000)


class EntityType(str, Enum):
    """Entity classification types."""

    NPC = "npc"
    ITEM = "item"
    OBSTACLE = "obstacle"
    TRIGGER = "trigger"


class ItemRarity(str, Enum):
    """Item rarity classifications."""

    COMMON = "common"
    UNCOMMON = "uncommon"
    RARE = "rare"
    LEGENDARY = "legendary"


class WeatherCondition(str, Enum):
    """Weather state types."""

    CLEAR = "clear"
    CLOUDY = "cloudy"
    RAIN = "rain"
    STORM = "storm"
    FOG = "fog"


class ActionType(str, Enum):
    """Action classification types."""

    MOVE = "move"
    SPEAK = "speak"
    INTERACT = "interact"
    ATTACK = "attack"
    USE_ITEM = "use_item"


class PlayerPosition(BaseModel):
    """Player position with rotation and zone information."""

    model_config = ConfigDict(from_attributes=True)

    position: Position3D
    rotation: float = Field(..., ge=0, le=360)
    zone_id: str = Field(..., max_length=64)
    timestamp: datetime


class EntitySnapshot(BaseModel):
    """Snapshot of an entity's state."""

    model_config = ConfigDict(from_attributes=True)

    entity_id: str = Field(..., max_length=64)
    entity_type: EntityType
    position: Position3D
    distance: float = Field(..., ge=0)


class VisibleEntities(BaseModel):
    """Collection of visible entities with visibility metadata."""

    model_config = ConfigDict(from_attributes=True)

    entities: list[EntitySnapshot] = Field(..., min_length=0)
    visibility_mask: int
    max_range: float = Field(..., ge=0, le=1000)


class Item(BaseModel):
    """Inventory item definition."""

    model_config = ConfigDict(from_attributes=True)

    item_id: str = Field(..., max_length=64)
    name: str = Field(..., max_length=128)
    quantity: int = Field(..., ge=1)
    rarity: ItemRarity


class InventoryState(BaseModel):
    """Player inventory state."""

    model_config = ConfigDict(from_attributes=True)

    items: list[Item]
    capacity: int = Field(..., ge=0, le=1000)
    weight: float = Field(..., ge=0)
    gold: int = Field(..., ge=0)


class QuestRef(BaseModel):
    """Reference to an active quest."""

    model_config = ConfigDict(from_attributes=True)

    quest_id: str
    name: str
    status: str


class WorldContext(BaseModel):
    """World state context for LLM processing."""

    model_config = ConfigDict(from_attributes=True)

    time_of_day: float = Field(..., ge=0, le=24)
    weather: WeatherCondition
    active_quests: list[QuestRef]


class LLMIntent(BaseModel):
    """LLM-generated action intent."""

    model_config = ConfigDict(from_attributes=True)

    action_type: ActionType
    target: str = ""
    parameters: dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(..., ge=0, le=1)
    reasoning: str = ""


class ValidationResult(BaseModel):
    """Result of action validation."""

    model_config = ConfigDict(from_attributes=True)

    valid: bool
    reason: str
    corrected_action: Optional[dict[str, Any]] = None


class DialogueRequest(BaseModel):
    """Request for NPC dialogue generation."""

    model_config = ConfigDict(from_attributes=True)

    npc_id: str
    player_input: str
    context: WorldContext


class DialogueResponse(BaseModel):
    """Response from NPC dialogue generation."""

    model_config = ConfigDict(from_attributes=True)

    npc_id: str
    response_text: str
    emotion: str
    latency_ms: float


class ActionRequest(BaseModel):
    """Request to execute an action."""

    model_config = ConfigDict(from_attributes=True)

    intent: LLMIntent
    entity_state: EntitySnapshot


class ActionResponse(BaseModel):
    """Response from action execution."""

    model_config = ConfigDict(from_attributes=True)

    validation: ValidationResult
    engine_response: dict[str, Any]


class StateResponse(BaseModel):
    """Complete entity state response."""

    model_config = ConfigDict(from_attributes=True)

    entity_id: str
    position: PlayerPosition
    inventory: InventoryState
    visible: VisibleEntities


class CheckpointRequest(BaseModel):
    """Request to create a state checkpoint."""

    model_config = ConfigDict(from_attributes=True)

    checkpoint_id: str
    timestamp: datetime


class CheckpointResponse(BaseModel):
    """Response from checkpoint creation."""

    model_config = ConfigDict(from_attributes=True)

    checkpoint_id: str
    status: str
    size_bytes: int


class HealthStatus(BaseModel):
    """Health check response."""

    model_config = ConfigDict(from_attributes=True)

    status: str
    latency_ms: float
    components: dict[str, Any]


class AsyncDialogueRequest(BaseModel):
    """Request for async NPC dialogue generation."""

    model_config = ConfigDict(from_attributes=True)

    npc_id: str
    player_input: str
    context: WorldContext | None = None


class AsyncDialogueResponse(BaseModel):
    """Response from async dialogue task submission."""

    model_config = ConfigDict(from_attributes=True)

    task_id: str
    status: str
    message: str
    created_at: datetime


class TaskStatusResponse(BaseModel):
    """Response for task status query."""

    model_config = ConfigDict(from_attributes=True)

    task_id: str
    task_type: str
    status: str
    result: Any | None = None
    error: dict[str, Any] | None = None
    progress: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None


class TaskStatus(str, Enum):
    """Status of an async task."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskType(str, Enum):
    """Type of async task."""

    DIALOGUE = "dialogue"
    ACTION = "action"
    GENERATION = "generation"


class ProgressInfo(BaseModel):
    """Progress information for a running task."""

    tokens_generated: int = 0
    estimated_total: int | None = None
    percentage: float = 0.0


class ErrorInfo(BaseModel):
    """Error information for a failed task."""

    code: str
    message: str
    details: dict[str, Any] | None = None


class TaskRecord(BaseModel):
    """Record of an async task."""

    task_id: str
    task_type: TaskType
    status: TaskStatus
    request: dict[str, Any]
    result: Any | None = None
    error: ErrorInfo | None = None
    progress: ProgressInfo | None = None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None


class TaskCreateRequest(BaseModel):
    """Request to create a new task."""

    task_type: TaskType
    request: dict[str, Any] = Field(default_factory=dict)


class TaskTokenMessage(BaseModel):
    """Message for streaming task tokens."""

    type: str = "task_token"
    task_id: str
    token: str
    progress: ProgressInfo | None = None


class TaskCompleteMessage(BaseModel):
    """Message for task completion notification."""

    type: str = "task_complete"
    task_id: str
    result: Any


class TaskErrorMessage(BaseModel):
    """Message for task error notification."""

    type: str = "task_error"
    task_id: str
    error: ErrorInfo


class SubscribeMessage(BaseModel):
    """WebSocket subscribe message."""

    type: str = "subscribe"
    task_id: str


class SubscribedMessage(BaseModel):
    """WebSocket subscribed confirmation."""

    type: str = "subscribed"
    task_id: str


class UnsubscribeMessage(BaseModel):
    """WebSocket unsubscribe message."""

    type: str = "unsubscribe"
    task_id: str
