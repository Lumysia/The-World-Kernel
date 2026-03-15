# kernel_api/schemas.py
# Pydantic v2 models for state serialization and API contracts.
# Models match TDD-1-Bridge.md specifications exactly.
"""Pydantic models for The Bridge API and state management."""

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from kernel_genesis.schemas import (
    EventEntity,
    FactionEntity,
    ItemEntity,
    LocationEntity,
    NPCEntity,
)
from kernel_genesis.schemas import ItemType, Rarity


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


class NPCCreateRequest(BaseModel):
    """Request to create a new NPC."""

    model_config = ConfigDict(from_attributes=True)

    name: str = Field(max_length=64)
    description: str = Field(max_length=1000)
    faction_id: UUID | None = None
    location_id: UUID
    role: str = Field(max_length=64)
    personality: dict[str, Any]
    motivations: list[str] = Field(max_length=5)
    relationships: dict[str, Any]
    dialogue_style: str = Field(max_length=256)
    memory_capacity: int = 100
    generate: bool = False


class NPCUpdateRequest(BaseModel):
    """Request to update an existing NPC."""

    model_config = ConfigDict(from_attributes=True)

    name: str | None = Field(default=None, max_length=64)
    description: str | None = Field(default=None, max_length=1000)
    faction_id: UUID | None = None
    location_id: UUID | None = None
    role: str | None = Field(default=None, max_length=64)
    personality: dict[str, Any] | None = None
    motivations: list[str] | None = Field(default=None, max_length=5)
    relationships: dict[str, Any] | None = None
    dialogue_style: str | None = Field(default=None, max_length=256)
    memory_capacity: int | None = None


class NPCResponse(BaseModel):
    """Response containing NPC details."""

    model_config = ConfigDict(from_attributes=True)

    npc_id: UUID
    name: str
    description: str | None = None
    faction_id: UUID | None = None
    location_id: UUID | None = None
    role: str | None = None
    personality: dict[str, Any] | None = None
    motivations: list[str] | None = None
    relationships: dict[str, Any] | None = None
    dialogue_style: str | None = None
    memory_capacity: int | None = None
    created_at: datetime
    updated_at: datetime


class ItemCreateRequest(BaseModel):
    """Request to create a new item."""

    model_config = ConfigDict(from_attributes=True)

    name: str = Field(max_length=64)
    description: str = Field(max_length=500)
    item_type: ItemType
    rarity: Rarity
    stats: dict[str, Any]
    lore: str | None = Field(default=None, max_length=1000)
    location_id: UUID | None = None
    faction_id: UUID | None = None


class ItemResponse(BaseModel):
    """Response containing item details."""

    model_config = ConfigDict(from_attributes=True)

    item_id: UUID
    name: str
    description: str
    item_type: ItemType
    rarity: Rarity
    stats: dict[str, Any]
    lore: str | None
    location_id: UUID | None
    faction_id: UUID | None
    created_at: datetime


class WorldGenerateRequest(BaseModel):
    """Request to generate a new world."""

    model_config = ConfigDict(from_attributes=True)

    seed: int = Field(ge=0, le=4294967295)
    config: dict[str, Any] | None = None


class WorldStateResponse(BaseModel):
    """Response containing complete world state."""

    model_config = ConfigDict(from_attributes=True)

    world_id: UUID
    seed: int
    factions: list[FactionEntity]
    locations: list[LocationEntity]
    npcs: list[NPCEntity]
    events: list[EventEntity]
    items: list[ItemEntity]
    created_at: datetime
    metadata: dict[str, Any]


class MemoryResponse(BaseModel):
    """Response containing a single memory."""

    model_config = ConfigDict(from_attributes=True)

    memory_id: UUID
    npc_id: UUID
    content: str
    importance: float
    timestamp: datetime
    memory_level: str = "working"
    access_count: int = 0
    current_strength: float = 0.5
    embedding: list[float] | None = None


class MemoryListResponse(BaseModel):
    """Response containing list of memories for an NPC."""

    model_config = ConfigDict(from_attributes=True)

    npc_id: UUID
    memories: list[MemoryResponse]
    total_count: int


class MemoryConsolidateResponse(BaseModel):
    """Response after memory consolidation operation."""

    model_config = ConfigDict(from_attributes=True)

    npc_id: UUID
    changes: int
    stats: dict[str, int]


class MemoryStatsResponse(BaseModel):
    """Response containing memory statistics for an NPC."""

    model_config = ConfigDict(from_attributes=True)

    npc_id: UUID
    l1_count: int
    l2_count: int
    l3_count: int
    l4_count: int
    total_memories: int


class TerrainGenerateRequest(BaseModel):
    """Request to generate terrain data."""

    model_config = ConfigDict(from_attributes=True)

    seed: int = Field(ge=0, le=4294967295)
    width: int = Field(ge=16, le=1024)
    height: int = Field(ge=16, le=1024)
    config: dict[str, Any] | None = None


class TerrainDataResponse(BaseModel):
    """Response containing generated terrain data."""

    model_config = ConfigDict(from_attributes=True)

    heightmap: list[list[float]]
    biome_map: list[list[int]]
    seed: int
    width: int
    height: int
    configs: dict[str, Any]


class ErrorCode(str, Enum):
    """Error classification codes."""

    ENTITY_NOT_FOUND = "ENTITY_NOT_FOUND"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    GENERATION_FAILED = "GENERATION_FAILED"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class ErrorResponse(BaseModel):
    """Standard error response."""

    model_config = ConfigDict(from_attributes=True)

    error_code: ErrorCode
    message: str
    details: dict[str, Any] | None = None


class ValidationErrorDetail(BaseModel):
    """Detail for a single validation error."""

    model_config = ConfigDict(from_attributes=True)

    field: str
    message: str
    invalid_value: Any


class ValidationErrorResponse(BaseModel):
    """Response for validation errors with details."""

    model_config = ConfigDict(from_attributes=True)

    error_code: ErrorCode = ErrorCode.VALIDATION_ERROR
    message: str
    errors: list[ValidationErrorDetail]
