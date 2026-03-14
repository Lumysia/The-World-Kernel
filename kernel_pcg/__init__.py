# kernel_pcg/__init__.py
# Semantic PCG Parser for Narrative-to-Scene generation.
# Translates narrative descriptions into engine-ready procedural generation parameters.
"""Semantic PCG Parser module for Narrative-to-Scene generation."""

from kernel_pcg.affordance import AffordanceCalculator
from kernel_pcg.extraction import TripleExtractor
from kernel_pcg.schemas import (
    AffordanceFlag,
    AffordanceLayers,
    BiomeType,
    Context,
    Directionality,
    EntityType,
    GenerationMetadata,
    GenerationOutput,
    Object,
    ObjectPlacements,
    Relation,
    RelationType,
    StructurePlacement,
    StructureType,
    Subject,
    TerrainData,
    Triple,
    ValidationStatus,
    Vector3,
)
from kernel_pcg.terrain import TerrainGenerator

__all__ = [
    "AffordanceCalculator",
    "AffordanceFlag",
    "AffordanceLayers",
    "BiomeType",
    "Context",
    "Directionality",
    "EntityType",
    "GenerationMetadata",
    "GenerationOutput",
    "Object",
    "ObjectPlacements",
    "Relation",
    "RelationType",
    "StructurePlacement",
    "StructureType",
    "Subject",
    "TerrainData",
    "TerrainGenerator",
    "Triple",
    "TripleExtractor",
    "ValidationStatus",
    "Vector3",
]
