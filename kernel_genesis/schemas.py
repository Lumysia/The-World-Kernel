# kernel_genesis/schemas.py
# Pydantic v2 models for Genesis Engine inference and world entities.
# Models match TDD-2-Genesis.md specifications exactly.
"""Pydantic models for Genesis Engine inference and world generation."""

from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class BiomeType(str, Enum):
    """Biome classification types for locations."""

    FOREST = "forest"
    DESERT = "desert"
    MOUNTAIN = "mountain"
    OCEAN = "ocean"
    PLAINS = "plains"
    SWAMP = "swamp"
    TUNDRA = "tundra"
    URBAN = "urban"
    UNDERGROUND = "underground"
    SKY = "sky"


class EventType(str, Enum):
    """Event classification types for world history."""

    POLITICAL = "political"
    MILITARY = "military"
    ECONOMIC = "economic"
    SOCIAL = "social"
    NATURAL = "natural"
    MAGICAL = "magical"
    RELIGIOUS = "religious"


class ItemType(str, Enum):
    """Item classification types."""

    WEAPON = "weapon"
    ARMOR = "armor"
    CONSUMABLE = "consumable"
    QUEST = "quest"
    ARTIFACT = "artifact"
    CRAFTING = "crafting"
    BOOK = "book"


class Rarity(str, Enum):
    """Item rarity classifications."""

    COMMON = "common"
    UNCOMMON = "uncommon"
    RARE = "rare"
    LEGENDARY = "legendary"


class InferenceRequest(BaseModel):
    """LLM inference request parameters."""

    model_config = ConfigDict(from_attributes=True)

    prompt: str = Field(..., max_length=32000)
    max_tokens: int = Field(..., ge=1, le=2048)
    temperature: float = Field(default=0.7, ge=0, le=2)
    top_p: float = Field(default=0.9, ge=0, le=1)
    top_k: int = Field(default=40, ge=1, le=100)
    stop_sequences: list[str] | None = Field(default=None, max_length=10)
    context_documents: list[dict[str, Any]] = Field(default_factory=list, max_length=50)
    npc_id: str | None = Field(default=None, max_length=64)
    stream: bool = Field(default=True)
    request_id: str = Field(
        ..., pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
    )
    response_format: dict[str, Any] | None = Field(
        default=None,
        description="Optional response format specification for JSON mode or structured output",
    )
    system_prompt: str | None = Field(
        default=None,
        max_length=8000,
        description="Optional system prompt to guide model behavior",
    )


class InferenceResponse(BaseModel):
    """LLM inference response with metrics."""

    model_config = ConfigDict(from_attributes=True)

    request_id: str
    generated_text: str
    tokens_generated: int
    prompt_tokens: int
    total_tokens: int
    latency_ms: int
    tokens_per_second: float
    finish_reason: str
    model_id: str
    quantization: str
    fallback_used: bool


class StreamingToken(BaseModel):
    """Single token in streaming response."""

    model_config = ConfigDict(from_attributes=True)

    request_id: str
    token: str
    token_index: int
    is_final: bool
    logprob: float | None = None


class FactionEntity(BaseModel):
    """Faction entity for world generation."""

    model_config = ConfigDict(from_attributes=True)

    faction_id: UUID
    name: str = Field(..., max_length=128)
    description: str = Field(..., max_length=2000)
    ideology: str = Field(..., max_length=500)
    leader_id: UUID | None = None
    member_count: int = Field(..., ge=1)
    territory_ids: list[UUID] = Field(default_factory=list)
    relationships: dict[str, Any] = Field(default_factory=dict)
    history: list[dict[str, Any]] = Field(default_factory=list, max_length=50)
    color_hex: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    emblem_url: str | None = None


class LocationEntity(BaseModel):
    """Location entity for world generation."""

    model_config = ConfigDict(from_attributes=True)

    location_id: UUID
    name: str = Field(..., max_length=128)
    description: str = Field(..., max_length=2000)
    biome_type: BiomeType
    parent_location: UUID | None = None
    child_locations: list[UUID] = Field(default_factory=list)
    faction_control: UUID | None = None
    points_of_interest: list[str] = Field(default_factory=list)
    connections: list[UUID] = Field(default_factory=list)
    coordinates: dict[str, Any] = Field(default_factory=dict)


class NPCEntity(BaseModel):
    """NPC entity for world generation."""

    model_config = ConfigDict(from_attributes=True)

    npc_id: UUID
    name: str = Field(..., max_length=64)
    description: str = Field(..., max_length=1000)
    faction_id: UUID | None = None
    location_id: UUID
    role: str = Field(..., max_length=64)
    personality: dict[str, Any]
    motivations: list[str] = Field(..., max_length=5)
    relationships: dict[str, Any] = Field(default_factory=dict)
    dialogue_style: str = Field(..., max_length=256)
    memory_capacity: int = Field(default=100)


class EventEntity(BaseModel):
    """Event entity for world history."""

    model_config = ConfigDict(from_attributes=True)

    event_id: UUID
    name: str = Field(..., max_length=128)
    description: str = Field(..., max_length=2000)
    event_type: EventType
    timestamp: dict[str, Any]
    participants: list[UUID]
    locations: list[UUID]
    consequences: list[str] = Field(default_factory=list)
    importance: float = Field(..., ge=0, le=1)


class ItemEntity(BaseModel):
    """Item entity for world generation."""

    model_config = ConfigDict(from_attributes=True)

    item_id: UUID
    name: str = Field(..., max_length=64)
    description: str = Field(..., max_length=500)
    item_type: ItemType
    rarity: Rarity
    stats: dict[str, Any] = Field(default_factory=dict)
    lore: str | None = Field(default=None, max_length=1000)
    location_id: UUID | None = None
    faction_id: UUID | None = None
