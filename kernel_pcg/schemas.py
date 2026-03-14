# kernel_pcg/schemas.py
# Pydantic v2 models for Semantic PCG Parser.
# Models match TDD-4-PCG.md specifications exactly.
"""Pydantic models for Semantic PCG Parser O-R-O triple and generation schemas."""

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class EntityType(str, Enum):
    """Entity classification types for O-R-O subjects and objects."""

    LOCATION = "location"
    STRUCTURE = "structure"
    NPC = "npc"
    ITEM = "item"
    FACTION = "faction"
    EVENT = "event"
    BIOME = "biome"


class RelationType(str, Enum):
    """Predicate categories for O-R-O relations."""

    SPATIAL = "Spatial"
    TEMPORAL = "Temporal"
    CAUSAL = "Causal"
    DESCRIPTIVE = "Descriptive"
    RELATIONAL = "Relational"
    ATTRIBUTIVE = "Attributive"
    COMPARATIVE = "Comparative"
    COMPOSITIONAL = "Compositional"


class Directionality(str, Enum):
    """Direction of relationship in O-R-O triples."""

    UNIDIRECTIONAL = "unidirectional"
    BIDIRECTIONAL = "bidirectional"


class ValidationStatus(str, Enum):
    """Validation result status for O-R-O triples."""

    VALID = "valid"
    INVALID = "invalid"
    PENDING = "pending"


class StructureType(str, Enum):
    """Structure classification types for placement."""

    BUILDING = "building"
    RUIN = "ruin"
    NATURAL = "natural"
    MONUMENT = "monument"
    INFRASTRUCTURE = "infrastructure"


class BiomeType(str, Enum):
    """Biome classification types for terrain generation."""

    OCEAN = "Ocean"
    BEACH = "Beach"
    PLAINS = "Plains"
    FOREST = "Forest"
    JUNGLE = "Jungle"
    SWAMP = "Swamp"
    DESERT = "Desert"
    SAVANNA = "Savanna"
    TAIGA = "Taiga"
    MOUNTAINS = "Mountains"
    SNOW = "Snow"
    CAVE = "Cave"
    RIVER = "River"
    LAKE = "Lake"
    SKY = "Sky"


class AffordanceFlag(str, Enum):
    """Affordance flags for terrain and structure interactions (32-bit)."""

    WALKABLE = "WALKABLE"
    CLIMBABLE = "CLIMBABLE"
    SWIMMABLE = "SWIMMABLE"
    FLYABLE = "FLYABLE"
    DANGEROUS_FIRE = "DANGEROUS_FIRE"
    DANGEROUS_ICE = "DANGEROUS_ICE"
    DANGEROUS_POISON = "DANGEROUS_POISON"
    INTERACTIVE = "INTERACTIVE"
    CONTAINER = "CONTAINER"
    HIDING_SPOT = "HIDING_SPOT"
    VANTAGE_POINT = "VANTAGE_POINT"
    SHELTER = "SHELTER"
    WATER_SOURCE = "WATER_SOURCE"
    FOOD_SOURCE = "FOOD_SOURCE"
    SLEEPABLE = "SLEEPABLE"
    CRAFTABLE = "CRAFTABLE"
    WALKABLE_SLOW = "WALKABLE_SLOW"
    CLIMBABLE_HARD = "CLIMBABLE_HARD"
    SWIMMABLE_PARTIAL = "SWIMMABLE_PARTIAL"
    SWIMMABLE_EDGE = "SWIMMABLE_EDGE"
    DEEP_WATER = "DEEP_WATER"
    DANGEROUS_COLD = "DANGEROUS_COLD"
    DANGEROUS_HEAT = "DANGEROUS_HEAT"
    DANGEROUS_FALL = "DANGEROUS_FALL"
    FARMABLE = "FARMABLE"
    HUNTABLE = "HUNTABLE"
    READABLE = "READABLE"
    USABLE = "USABLE"
    CONSUMABLE = "CONSUMABLE"
    FORAGEABLE = "FORAGEABLE"
    MINEABLE = "MINEABLE"
    DARK = "DARK"


class Vector3(BaseModel):
    """3D vector for position, rotation, and scale."""

    model_config = ConfigDict(from_attributes=True)

    x: float
    y: float
    z: float


class Subject(BaseModel):
    """Subject entity in O-R-O triple schema."""

    model_config = ConfigDict(from_attributes=True)

    entity_id: UUID
    entity_name: str = Field(..., max_length=128)
    entity_type: EntityType
    properties: dict[str, Any] = Field(default_factory=dict)


class Object(BaseModel):
    """Object entity in O-R-O triple schema."""

    model_config = ConfigDict(from_attributes=True)

    entity_id: UUID
    entity_name: str = Field(..., max_length=128)
    entity_type: EntityType
    properties: dict[str, Any] = Field(default_factory=dict)


class Relation(BaseModel):
    """Relation between subject and object in O-R-O triple schema."""

    model_config = ConfigDict(from_attributes=True)

    relation_id: UUID
    relation_type: RelationType
    action: str = Field(..., max_length=64)
    directionality: Directionality
    strength: float = Field(..., ge=0.0, le=1.0)


class Context(BaseModel):
    """Environmental and situational context for O-R-O triples."""

    model_config = ConfigDict(from_attributes=True)

    time: str | None = Field(default=None, max_length=64)
    location: str | None = Field(default=None, max_length=128)
    conditions: dict[str, Any] = Field(default_factory=dict)


class Triple(BaseModel):
    """Complete O-R-O triple with subject, relation, object, and metadata."""

    model_config = ConfigDict(from_attributes=True)

    triple_id: UUID
    subject: Subject
    relation: Relation
    object: Object
    context: Context | None = None
    confidence: float = Field(..., ge=0.0, le=1.0)
    source_id: UUID
    extraction_timestamp: datetime
    validation_status: ValidationStatus


class TerrainData(BaseModel):
    """Terrain generation data including heightmap and biome map."""

    model_config = ConfigDict(from_attributes=True)

    heightmap: list[list[float]]
    biome_map: list[list[int]]
    seed: int
    configs: dict[str, Any] = Field(default_factory=dict)


class StructurePlacement(BaseModel):
    """Structure placement with transform and affordances."""

    model_config = ConfigDict(from_attributes=True)

    structure_id: UUID
    type: StructureType
    position: Vector3
    rotation: Vector3
    scale: Vector3 = Field(..., description="Scale multipliers 0.1-10.0")
    affordances: int = Field(..., description="32-bit affordance bitmask")


class ObjectPlacements(BaseModel):
    """Collection of object placements for terrain generation."""

    model_config = ConfigDict(from_attributes=True)

    structures: list[StructurePlacement] = Field(default_factory=list, max_length=1000)
    vegetation: list[dict[str, Any]] = Field(default_factory=list, max_length=10000)
    items: list[dict[str, Any]] = Field(default_factory=list, max_length=500)


class AffordanceLayers(BaseModel):
    """Affordance layer data with bitmask map and legend."""

    model_config = ConfigDict(from_attributes=True)

    map: list[list[int]]
    legend: dict[str, Any]


class GenerationMetadata(BaseModel):
    """Metadata for terrain generation output."""

    model_config = ConfigDict(from_attributes=True)

    triples_used: list[str] = Field(default_factory=list, max_length=100)
    timing: dict[str, Any] = Field(default_factory=dict)
    llm_stats: dict[str, Any] = Field(default_factory=dict)


class GenerationOutput(BaseModel):
    """Complete generation output package for engine transmission."""

    model_config = ConfigDict(from_attributes=True)

    generation_id: UUID
    terrain: TerrainData
    objects: ObjectPlacements
    affordances: AffordanceLayers
    metadata: GenerationMetadata
