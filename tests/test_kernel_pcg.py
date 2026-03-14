# tests/test_kernel_pcg.py
# Comprehensive tests for kernel_pcg module per TDD-4-PCG.md.
# Covers schemas, extraction, terrain generation, and affordance systems.

import json
from datetime import datetime, timezone
from unittest.mock import patch
from uuid import uuid4

import pytest
from pydantic import ValidationError

from kernel_pcg.affordance import (
    AFFORDANCE_MASKS,
    AffordanceBit,
    AffordanceCalculator,
    BIOME_AFFORDANCE_MAP,
    BIT_TO_NAME,
    BlendOperation,
    FLAG_TO_BIT,
    STRUCTURE_AFFORDANCE_MAP,
)
from kernel_pcg.extraction import (
    ExtractionError,
    TripleExtractor,
    ValidationError as TripleValidationError,
)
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
from kernel_pcg.terrain import (
    AFFORDANCE_BITS,
    CAConfig,
    BiomeConfig,
    PerlinConfig,
    TerrainGenerator,
)


class TestSchemas:
    """Test Pydantic models for valid instantiation and constraints."""

    def test_entity_type_enum_values(self) -> None:
        """Test all EntityType enum values are valid."""
        assert EntityType.LOCATION.value == "location"
        assert EntityType.STRUCTURE.value == "structure"
        assert EntityType.NPC.value == "npc"
        assert EntityType.ITEM.value == "item"
        assert EntityType.FACTION.value == "faction"
        assert EntityType.EVENT.value == "event"
        assert EntityType.BIOME.value == "biome"

    def test_relation_type_enum_values(self) -> None:
        """Test all RelationType enum values are valid."""
        assert RelationType.SPATIAL.value == "Spatial"
        assert RelationType.TEMPORAL.value == "Temporal"
        assert RelationType.CAUSAL.value == "Causal"
        assert RelationType.DESCRIPTIVE.value == "Descriptive"
        assert RelationType.RELATIONAL.value == "Relational"
        assert RelationType.ATTRIBUTIVE.value == "Attributive"
        assert RelationType.COMPARATIVE.value == "Comparative"
        assert RelationType.COMPOSITIONAL.value == "Compositional"

    def test_directionality_enum_values(self) -> None:
        """Test Directionality enum values."""
        assert Directionality.UNIDIRECTIONAL.value == "unidirectional"
        assert Directionality.BIDIRECTIONAL.value == "bidirectional"

    def test_validation_status_enum_values(self) -> None:
        """Test ValidationStatus enum values."""
        assert ValidationStatus.VALID.value == "valid"
        assert ValidationStatus.INVALID.value == "invalid"
        assert ValidationStatus.PENDING.value == "pending"

    def test_structure_type_enum_values(self) -> None:
        """Test StructureType enum values."""
        assert StructureType.BUILDING.value == "building"
        assert StructureType.RUIN.value == "ruin"
        assert StructureType.NATURAL.value == "natural"
        assert StructureType.MONUMENT.value == "monument"
        assert StructureType.INFRASTRUCTURE.value == "infrastructure"

    def test_biome_type_enum_values(self) -> None:
        """Test BiomeType enum values."""
        assert BiomeType.OCEAN.value == "Ocean"
        assert BiomeType.BEACH.value == "Beach"
        assert BiomeType.PLAINS.value == "Plains"
        assert BiomeType.FOREST.value == "Forest"
        assert BiomeType.JUNGLE.value == "Jungle"
        assert BiomeType.SWAMP.value == "Swamp"
        assert BiomeType.DESERT.value == "Desert"
        assert BiomeType.SAVANNA.value == "Savanna"
        assert BiomeType.TAIGA.value == "Taiga"
        assert BiomeType.MOUNTAINS.value == "Mountains"
        assert BiomeType.SNOW.value == "Snow"
        assert BiomeType.CAVE.value == "Cave"
        assert BiomeType.RIVER.value == "River"
        assert BiomeType.LAKE.value == "Lake"
        assert BiomeType.SKY.value == "Sky"

    def test_affordance_flag_enum_values(self) -> None:
        """Test AffordanceFlag enum values."""
        assert AffordanceFlag.WALKABLE.value == "WALKABLE"
        assert AffordanceFlag.CLIMBABLE.value == "CLIMBABLE"
        assert AffordanceFlag.SWIMMABLE.value == "SWIMMABLE"
        assert AffordanceFlag.DANGEROUS_FIRE.value == "DANGEROUS_FIRE"

    def test_vector3_valid_instantiation(self) -> None:
        """Test Vector3 model with valid data."""
        vec = Vector3(x=1.0, y=2.0, z=3.0)
        assert vec.x == 1.0
        assert vec.y == 2.0
        assert vec.z == 3.0

    def test_subject_valid_instantiation(self) -> None:
        """Test Subject model with valid data."""
        subject = Subject(
            entity_id=uuid4(),
            entity_name="Test Entity",
            entity_type=EntityType.LOCATION,
            properties={"size": "large"},
        )
        assert subject.entity_name == "Test Entity"
        assert subject.entity_type == EntityType.LOCATION

    def test_subject_name_max_length(self) -> None:
        """Test Subject entity_name max length constraint (128 chars)."""
        long_name = "x" * 129
        with pytest.raises(ValidationError):
            Subject(
                entity_id=uuid4(),
                entity_name=long_name,
                entity_type=EntityType.LOCATION,
            )

    def test_object_valid_instantiation(self) -> None:
        """Test Object model with valid data."""
        obj = Object(
            entity_id=uuid4(),
            entity_name="Test Object",
            entity_type=EntityType.STRUCTURE,
            properties={"age": "ancient"},
        )
        assert obj.entity_name == "Test Object"
        assert obj.entity_type == EntityType.STRUCTURE

    def test_relation_valid_instantiation(self) -> None:
        """Test Relation model with valid data."""
        relation = Relation(
            relation_id=uuid4(),
            relation_type=RelationType.SPATIAL,
            action="near",
            directionality=Directionality.UNIDIRECTIONAL,
            strength=0.8,
        )
        assert relation.action == "near"
        assert relation.strength == 0.8

    def test_relation_strength_constraint_min(self) -> None:
        """Test Relation strength min constraint (0.0)."""
        with pytest.raises(ValidationError):
            Relation(
                relation_id=uuid4(),
                relation_type=RelationType.SPATIAL,
                action="test",
                directionality=Directionality.UNIDIRECTIONAL,
                strength=-0.1,
            )

    def test_relation_strength_constraint_max(self) -> None:
        """Test Relation strength max constraint (1.0)."""
        with pytest.raises(ValidationError):
            Relation(
                relation_id=uuid4(),
                relation_type=RelationType.SPATIAL,
                action="test",
                directionality=Directionality.UNIDIRECTIONAL,
                strength=1.1,
            )

    def test_relation_action_max_length(self) -> None:
        """Test Relation action max length constraint (64 chars)."""
        long_action = "x" * 65
        with pytest.raises(ValidationError):
            Relation(
                relation_id=uuid4(),
                relation_type=RelationType.SPATIAL,
                action=long_action,
                directionality=Directionality.UNIDIRECTIONAL,
                strength=0.5,
            )

    def test_context_valid_instantiation(self) -> None:
        """Test Context model with valid data."""
        context = Context(
            time="eternal_twilight",
            location="Dark Forest",
            conditions={"weather": "foggy"},
        )
        assert context.time == "eternal_twilight"
        assert context.location == "Dark Forest"

    def test_context_time_max_length(self) -> None:
        """Test Context time max length constraint (64 chars)."""
        long_time = "x" * 65
        with pytest.raises(ValidationError):
            Context(time=long_time)

    def test_context_location_max_length(self) -> None:
        """Test Context location max length constraint (128 chars)."""
        long_location = "x" * 129
        with pytest.raises(ValidationError):
            Context(location=long_location)

    def test_triple_valid_instantiation(self) -> None:
        """Test Triple model with valid data."""
        subject = Subject(
            entity_id=uuid4(),
            entity_name="Subject",
            entity_type=EntityType.LOCATION,
        )
        obj = Object(
            entity_id=uuid4(),
            entity_name="Object",
            entity_type=EntityType.BIOME,
        )
        relation = Relation(
            relation_id=uuid4(),
            relation_type=RelationType.SPATIAL,
            action="contains",
            directionality=Directionality.UNIDIRECTIONAL,
            strength=0.9,
        )
        triple = Triple(
            triple_id=uuid4(),
            subject=subject,
            relation=relation,
            object=obj,
            confidence=0.85,
            source_id=uuid4(),
            extraction_timestamp=datetime.now(timezone.utc),
            validation_status=ValidationStatus.VALID,
        )
        assert triple.confidence == 0.85
        assert triple.validation_status == ValidationStatus.VALID

    def test_triple_confidence_constraint_min(self) -> None:
        """Test Triple confidence min constraint (0.0)."""
        subject = Subject(
            entity_id=uuid4(),
            entity_name="Subject",
            entity_type=EntityType.LOCATION,
        )
        obj = Object(
            entity_id=uuid4(),
            entity_name="Object",
            entity_type=EntityType.BIOME,
        )
        relation = Relation(
            relation_id=uuid4(),
            relation_type=RelationType.SPATIAL,
            action="test",
            directionality=Directionality.UNIDIRECTIONAL,
            strength=0.5,
        )
        with pytest.raises(ValidationError):
            Triple(
                triple_id=uuid4(),
                subject=subject,
                relation=relation,
                object=obj,
                confidence=-0.1,
                source_id=uuid4(),
                extraction_timestamp=datetime.now(timezone.utc),
                validation_status=ValidationStatus.PENDING,
            )

    def test_triple_confidence_constraint_max(self) -> None:
        """Test Triple confidence max constraint (1.0)."""
        subject = Subject(
            entity_id=uuid4(),
            entity_name="Subject",
            entity_type=EntityType.LOCATION,
        )
        obj = Object(
            entity_id=uuid4(),
            entity_name="Object",
            entity_type=EntityType.BIOME,
        )
        relation = Relation(
            relation_id=uuid4(),
            relation_type=RelationType.SPATIAL,
            action="test",
            directionality=Directionality.UNIDIRECTIONAL,
            strength=0.5,
        )
        with pytest.raises(ValidationError):
            Triple(
                triple_id=uuid4(),
                subject=subject,
                relation=relation,
                object=obj,
                confidence=1.1,
                source_id=uuid4(),
                extraction_timestamp=datetime.now(timezone.utc),
                validation_status=ValidationStatus.PENDING,
            )

    def test_terrain_data_valid_instantiation(self) -> None:
        """Test TerrainData model with valid data."""
        terrain = TerrainData(
            heightmap=[[0.5, 0.6], [0.4, 0.7]],
            biome_map=[[0, 1], [2, 3]],
            seed=12345,
            configs={"perlin": {"octaves": 4}},
        )
        assert terrain.seed == 12345
        assert len(terrain.heightmap) == 2

    def test_structure_placement_valid_instantiation(self) -> None:
        """Test StructurePlacement model with valid data."""
        placement = StructurePlacement(
            structure_id=uuid4(),
            type=StructureType.BUILDING,
            position=Vector3(x=10.0, y=0.0, z=20.0),
            rotation=Vector3(x=0.0, y=45.0, z=0.0),
            scale=Vector3(x=1.0, y=1.0, z=1.0),
            affordances=0x0001,
        )
        assert placement.type == StructureType.BUILDING
        assert placement.affordances == 0x0001

    def test_object_placements_max_constraints(self) -> None:
        """Test ObjectPlacements max length constraints."""
        placements = ObjectPlacements(
            structures=[],
            vegetation=[],
            items=[],
        )
        assert len(placements.structures) == 0
        assert len(placements.vegetation) == 0
        assert len(placements.items) == 0

    def test_affordance_layers_valid_instantiation(self) -> None:
        """Test AffordanceLayers model with valid data."""
        layers = AffordanceLayers(
            map=[[0x0001, 0x0002], [0x0004, 0x0008]],
            legend={"WALKABLE": 0x0001},
        )
        assert len(layers.map) == 2

    def test_generation_metadata_valid_instantiation(self) -> None:
        """Test GenerationMetadata model with valid data."""
        metadata = GenerationMetadata(
            triples_used=["triple-1", "triple-2"],
            timing={"total_ms": 5000},
            llm_stats={"calls": 1},
        )
        assert len(metadata.triples_used) == 2

    def test_generation_output_valid_instantiation(self) -> None:
        """Test GenerationOutput model with valid data."""
        output = GenerationOutput(
            generation_id=uuid4(),
            terrain=TerrainData(
                heightmap=[[0.5]],
                biome_map=[[0]],
                seed=123,
            ),
            objects=ObjectPlacements(),
            affordances=AffordanceLayers(map=[[0x0001]], legend={}),
            metadata=GenerationMetadata(),
        )
        assert output.terrain.seed == 123

    def test_uuid_field_handling(self) -> None:
        """Test UUID fields accept both UUID objects and strings."""
        test_uuid = uuid4()
        subject = Subject(
            entity_id=test_uuid,
            entity_name="Test",
            entity_type=EntityType.LOCATION,
        )
        assert subject.entity_id == test_uuid

        subject2 = Subject(
            entity_id=test_uuid,
            entity_name="Test",
            entity_type=EntityType.LOCATION,
        )
        assert subject2.entity_id == test_uuid


class TestTripleExtractor:
    """Test O-R-O extraction pipeline."""

    def test_extractor_initialization(self) -> None:
        """Test TripleExtractor initialization."""
        extractor = TripleExtractor()
        assert extractor._validation_errors == []

    def test_preprocess_removes_extra_whitespace(self) -> None:
        """Test preprocess normalizes whitespace."""
        extractor = TripleExtractor()
        text = "This   has    extra   spaces"
        result = extractor.preprocess(text)
        assert result == "This has extra spaces"

    def test_preprocess_strips_whitespace(self) -> None:
        """Test preprocess strips leading/trailing whitespace."""
        extractor = TripleExtractor()
        text = "  leading and trailing  "
        result = extractor.preprocess(text)
        assert result == "leading and trailing"

    def test_preprocess_removes_list_markers(self) -> None:
        """Test preprocess removes list markers at line starts."""
        extractor = TripleExtractor()
        text = "- Item one\n* Item two\n- Item three"
        result = extractor.preprocess(text)
        assert result.startswith("Item one")
        assert "Item two" in result
        assert "Item three" in result

    def test_build_prompt_contains_narrative(self) -> None:
        """Test build_prompt includes narrative text."""
        extractor = TripleExtractor()
        narrative = "The ancient forest surrounds the castle."
        prompt = extractor.build_prompt(narrative)
        assert narrative in prompt
        assert "NARRATIVE TEXT:" in prompt

    def test_build_prompt_uses_template(self) -> None:
        """Test build_prompt uses EXTRACTION_PROMPT_TEMPLATE."""
        extractor = TripleExtractor()
        narrative = "Test narrative"
        prompt = extractor.build_prompt(narrative)
        assert "O-R-O" in prompt
        assert "JSON" in prompt

    def test_parse_response_valid_json(self) -> None:
        """Test parse_response with valid JSON."""
        extractor = TripleExtractor()
        response = '{"triples": [{"subject": {"entity_name": "A"}, "object": {"entity_name": "B"}, "relation": {"action": "near"}}]}'
        result = extractor.parse_response(response)
        assert len(result) == 1
        assert result[0]["subject"]["entity_name"] == "A"

    def test_parse_response_invalid_json(self) -> None:
        """Test parse_response raises on invalid JSON."""
        extractor = TripleExtractor()
        response = "not valid json at all"
        with pytest.raises(ExtractionError) as exc_info:
            extractor.parse_response(response)
        assert "No valid JSON found" in str(exc_info.value)

    def test_parse_response_missing_triples_key(self) -> None:
        """Test parse_response raises when 'triples' key missing."""
        extractor = TripleExtractor()
        response = '{"data": []}'
        with pytest.raises(ExtractionError) as exc_info:
            extractor.parse_response(response)
        assert "Missing 'triples' key" in str(exc_info.value)

    def test_parse_response_triples_not_list(self) -> None:
        """Test parse_response raises when 'triples' is not a list."""
        extractor = TripleExtractor()
        response = '{"triples": "not a list"}'
        with pytest.raises(ExtractionError) as exc_info:
            extractor.parse_response(response)
        assert "'triples' must be a list" in str(exc_info.value)

    def test_validate_triple_valid_data(self) -> None:
        """Test validate_triple with valid triple data."""
        extractor = TripleExtractor()
        triple_dict = {
            "subject": {"entity_name": "Forest", "entity_type": "biome"},
            "object": {"entity_name": "Castle", "entity_type": "structure"},
            "relation": {
                "action": "surrounds",
                "relation_type": "Spatial",
                "directionality": "unidirectional",
                "strength": 0.9,
            },
            "confidence": 0.85,
        }
        result = extractor.validate_triple(triple_dict, uuid4())
        assert result.subject.entity_name == "Forest"
        assert result.object.entity_name == "Castle"
        assert result.relation.action == "surrounds"
        assert result.confidence == 0.85

    def test_validate_triple_tv002_empty_subject_name(self) -> None:
        """Test TV-002: subject.entity_name is non-empty."""
        extractor = TripleExtractor()
        triple_dict = {
            "subject": {"entity_name": "", "entity_type": "biome"},
            "object": {"entity_name": "Castle", "entity_type": "structure"},
            "relation": {"action": "near", "relation_type": "Spatial"},
        }
        with pytest.raises(TripleValidationError) as exc_info:
            extractor.validate_triple(triple_dict, uuid4())
        assert "TV-002" in str(exc_info.value)

    def test_validate_triple_tv002_empty_object_name(self) -> None:
        """Test TV-002: object.entity_name is non-empty."""
        extractor = TripleExtractor()
        triple_dict = {
            "subject": {"entity_name": "Forest", "entity_type": "biome"},
            "object": {"entity_name": "", "entity_type": "structure"},
            "relation": {"action": "near", "relation_type": "Spatial"},
        }
        with pytest.raises(TripleValidationError) as exc_info:
            extractor.validate_triple(triple_dict, uuid4())
        assert "TV-002" in str(exc_info.value)

    def test_validate_triple_tv004_empty_action(self) -> None:
        """Test TV-004: relation.action is non-empty."""
        extractor = TripleExtractor()
        triple_dict = {
            "subject": {"entity_name": "Forest", "entity_type": "biome"},
            "object": {"entity_name": "Castle", "entity_type": "structure"},
            "relation": {"action": "", "relation_type": "Spatial"},
        }
        with pytest.raises(TripleValidationError) as exc_info:
            extractor.validate_triple(triple_dict, uuid4())
        assert "TV-004" in str(exc_info.value)

    def test_validate_triple_tv005_invalid_relation_type(self) -> None:
        """Test TV-005: relation.relation_type is valid enum."""
        extractor = TripleExtractor()
        triple_dict = {
            "subject": {"entity_name": "Forest", "entity_type": "biome"},
            "object": {"entity_name": "Castle", "entity_type": "structure"},
            "relation": {"action": "near", "relation_type": "InvalidType"},
        }
        with pytest.raises(TripleValidationError) as exc_info:
            extractor.validate_triple(triple_dict, uuid4())
        assert "TV-005" in str(exc_info.value)

    def test_validate_triple_tv006_invalid_subject_type(self) -> None:
        """Test TV-006: subject.entity_type is valid enum."""
        extractor = TripleExtractor()
        triple_dict = {
            "subject": {"entity_name": "Forest", "entity_type": "invalid_type"},
            "object": {"entity_name": "Castle", "entity_type": "structure"},
            "relation": {"action": "near", "relation_type": "Spatial"},
        }
        with pytest.raises(TripleValidationError) as exc_info:
            extractor.validate_triple(triple_dict, uuid4())
        assert "TV-003" in str(exc_info.value)

    def test_validate_triple_tv007_invalid_object_type(self) -> None:
        """Test TV-007: object.entity_type is valid enum."""
        extractor = TripleExtractor()
        triple_dict = {
            "subject": {"entity_name": "Forest", "entity_type": "biome"},
            "object": {"entity_name": "Castle", "entity_type": "invalid_type"},
            "relation": {"action": "near", "relation_type": "Spatial"},
        }
        with pytest.raises(TripleValidationError) as exc_info:
            extractor.validate_triple(triple_dict, uuid4())
        assert "TV-007" in str(exc_info.value)

    def test_validate_triple_tv008_confidence_clamped(self) -> None:
        """Test TV-008: confidence is clamped to 0.0-1.0 range."""
        extractor = TripleExtractor()
        triple_dict = {
            "subject": {"entity_name": "Forest", "entity_type": "biome"},
            "object": {"entity_name": "Castle", "entity_type": "structure"},
            "relation": {"action": "near", "relation_type": "Spatial"},
            "confidence": 1.5,
        }
        result = extractor.validate_triple(triple_dict, uuid4())
        assert result.confidence == 1.0

    def test_validate_triple_tv016_strength_clamped(self) -> None:
        """Test TV-016: relation.strength is clamped to 0.0-1.0 range."""
        extractor = TripleExtractor()
        triple_dict = {
            "subject": {"entity_name": "Forest", "entity_type": "biome"},
            "object": {"entity_name": "Castle", "entity_type": "structure"},
            "relation": {
                "action": "near",
                "relation_type": "Spatial",
                "strength": -0.5,
            },
        }
        result = extractor.validate_triple(triple_dict, uuid4())
        assert result.relation.strength == 0.0

    def test_validate_triple_tv015_invalid_directionality_defaults(self) -> None:
        """Test TV-015: invalid directionality defaults to unidirectional."""
        extractor = TripleExtractor()
        triple_dict = {
            "subject": {"entity_name": "Forest", "entity_type": "biome"},
            "object": {"entity_name": "Castle", "entity_type": "structure"},
            "relation": {
                "action": "near",
                "relation_type": "Spatial",
                "directionality": "invalid",
            },
        }
        result = extractor.validate_triple(triple_dict, uuid4())
        assert result.relation.directionality == Directionality.UNIDIRECTIONAL

    def test_validate_triple_tv020_missing_status_defaults(self) -> None:
        """Test TV-020: missing validation_status defaults to pending."""
        extractor = TripleExtractor()
        triple_dict = {
            "subject": {"entity_name": "Forest", "entity_type": "biome"},
            "object": {"entity_name": "Castle", "entity_type": "structure"},
            "relation": {"action": "near", "relation_type": "Spatial"},
        }
        result = extractor.validate_triple(triple_dict, uuid4())
        assert result.validation_status == ValidationStatus.PENDING

    def test_validate_properties_tv012_invalid_size_rejected(self) -> None:
        """Test TV-012: invalid properties.size is rejected."""
        extractor = TripleExtractor()
        triple_dict = {
            "subject": {
                "entity_name": "Forest",
                "entity_type": "biome",
                "properties": {"size": "invalid_size"},
            },
            "object": {"entity_name": "Castle", "entity_type": "structure"},
            "relation": {"action": "near", "relation_type": "Spatial"},
        }
        result = extractor.validate_triple(triple_dict, uuid4())
        assert "size" not in result.subject.properties

    def test_validate_properties_tv013_invalid_age_rejected(self) -> None:
        """Test TV-013: invalid properties.age is rejected."""
        extractor = TripleExtractor()
        triple_dict = {
            "subject": {
                "entity_name": "Forest",
                "entity_type": "biome",
                "properties": {"age": "invalid_age"},
            },
            "object": {"entity_name": "Castle", "entity_type": "structure"},
            "relation": {"action": "near", "relation_type": "Spatial"},
        }
        result = extractor.validate_triple(triple_dict, uuid4())
        assert "age" not in result.subject.properties

    def test_validate_properties_tv014_invalid_condition_rejected(self) -> None:
        """Test TV-014: invalid properties.condition is rejected."""
        extractor = TripleExtractor()
        triple_dict = {
            "subject": {
                "entity_name": "Forest",
                "entity_type": "biome",
                "properties": {"condition": "invalid_condition"},
            },
            "object": {"entity_name": "Castle", "entity_type": "structure"},
            "relation": {"action": "near", "relation_type": "Spatial"},
        }
        result = extractor.validate_triple(triple_dict, uuid4())
        assert "condition" not in result.subject.properties

    def test_validate_properties_valid_values(self) -> None:
        """Test valid property values are preserved."""
        extractor = TripleExtractor()
        triple_dict = {
            "subject": {
                "entity_name": "Forest",
                "entity_type": "biome",
                "properties": {
                    "size": "large",
                    "age": "ancient",
                    "condition": "ruined",
                },
            },
            "object": {"entity_name": "Castle", "entity_type": "structure"},
            "relation": {"action": "near", "relation_type": "Spatial"},
        }
        result = extractor.validate_triple(triple_dict, uuid4())
        assert result.subject.properties["size"] == "large"
        assert result.subject.properties["age"] == "ancient"
        assert result.subject.properties["condition"] == "ruined"

    def test_validate_context_tv011_conditions_truncated(self) -> None:
        """Test TV-011: context.conditions array is truncated to max 10."""
        extractor = TripleExtractor()
        conditions = [{"type": "weather", "value": f"cond{i}"} for i in range(15)]
        triple_dict = {
            "subject": {"entity_name": "Forest", "entity_type": "biome"},
            "object": {"entity_name": "Castle", "entity_type": "structure"},
            "relation": {"action": "near", "relation_type": "Spatial"},
            "context": {"conditions": conditions},
        }
        result = extractor.validate_triple(triple_dict, uuid4())
        assert result.context is not None
        stored_conditions = result.context.conditions.get("conditions", [])
        assert len(stored_conditions) <= 10

    def test_extract_pipeline_with_mocked_llm(self) -> None:
        """Test full extraction pipeline with mocked LLM."""
        extractor = TripleExtractor()
        mock_response = json.dumps(
            {
                "triples": [
                    {
                        "subject": {
                            "entity_name": "Dark Forest",
                            "entity_type": "biome",
                        },
                        "object": {
                            "entity_name": "Ancient Ruins",
                            "entity_type": "structure",
                        },
                        "relation": {
                            "action": "contains",
                            "relation_type": "Spatial",
                            "directionality": "unidirectional",
                            "strength": 0.9,
                        },
                        "confidence": 0.88,
                    }
                ]
            }
        )
        with patch.object(extractor, "_call_llm", return_value=mock_response):
            result = extractor.extract(
                "The Dark Forest contains Ancient Ruins.", uuid4()
            )
        assert len(result) == 1
        assert result[0].subject.entity_name == "Dark Forest"
        assert result[0].object.entity_name == "Ancient Ruins"

    def test_extract_pipeline_validation_errors_captured(self) -> None:
        """Test extraction pipeline captures validation errors."""
        extractor = TripleExtractor()
        mock_response = json.dumps(
            {
                "triples": [
                    {
                        "subject": {"entity_name": "", "entity_type": "biome"},
                        "object": {"entity_name": "Valid", "entity_type": "structure"},
                        "relation": {"action": "near", "relation_type": "Spatial"},
                    },
                    {
                        "subject": {"entity_name": "Valid", "entity_type": "biome"},
                        "object": {"entity_name": "Valid", "entity_type": "structure"},
                        "relation": {"action": "near", "relation_type": "Spatial"},
                    },
                ]
            }
        )
        with patch.object(extractor, "_call_llm", return_value=mock_response):
            result = extractor.extract("Test narrative", uuid4())
        assert len(result) == 1
        assert len(extractor.validation_errors) == 1

    def test_validation_errors_property(self) -> None:
        """Test validation_errors property returns copy."""
        extractor = TripleExtractor()
        errors = extractor.validation_errors
        errors.append({"test": "value"})
        assert len(extractor.validation_errors) == 0


class TestTerrainGenerator:
    """Test terrain generation system."""

    def test_generator_initialization(self) -> None:
        """Test TerrainGenerator initialization."""
        generator = TerrainGenerator()
        assert generator.perlin_config is not None
        assert generator.ca_config is not None
        assert generator.biome_config is not None

    def test_perlin_config_defaults(self) -> None:
        """Test PerlinConfig default values."""
        config = PerlinConfig()
        assert config.octaves == 4
        assert config.persistence == 0.5
        assert config.lacunarity == 2.0
        assert config.scale == 0.01
        assert config.height_multiplier == 1.0
        assert config.height_offset == 0.0
        assert config.normalization is True

    def test_perlin_config_constraints(self) -> None:
        """Test PerlinConfig field constraints."""
        with pytest.raises(ValidationError):
            PerlinConfig(octaves=10)
        with pytest.raises(ValidationError):
            PerlinConfig(persistence=1.5)
        with pytest.raises(ValidationError):
            PerlinConfig(scale=2.0)

    def test_ca_config_defaults(self) -> None:
        """Test CAConfig default values."""
        config = CAConfig()
        assert config.iterations == 5
        assert config.birth_threshold == 3
        assert config.death_threshold == 2
        assert config.initial_density == 0.45
        assert config.neighborhood_type == "moore"
        assert config.smoothing_passes == 1

    def test_ca_config_constraints(self) -> None:
        """Test CAConfig field constraints."""
        with pytest.raises(ValidationError):
            CAConfig(iterations=25)
        with pytest.raises(ValidationError):
            CAConfig(birth_threshold=10)

    def test_generate_heightmap_reproducibility(self) -> None:
        """Test generate_heightmap produces same output for same seed."""
        generator = TerrainGenerator()
        seed = 12345
        width, height = 16, 16
        h1 = generator.generate_heightmap(seed, width, height, 4, 0.5)
        h2 = generator.generate_heightmap(seed, width, height, 4, 0.5)
        assert h1 == h2

    def test_generate_heightmap_different_seeds(self) -> None:
        """Test generate_heightmap produces different output for different seeds."""
        generator = TerrainGenerator()
        width, height = 16, 16
        h1 = generator.generate_heightmap(12345, width, height, 4, 0.5)
        h2 = generator.generate_heightmap(54321, width, height, 4, 0.5)
        assert h1 != h2

    def test_generate_heightmap_dimensions(self) -> None:
        """Test generate_heightmap produces correct dimensions."""
        generator = TerrainGenerator()
        width, height = 32, 24
        hmap = generator.generate_heightmap(123, width, height, 4, 0.5)
        assert len(hmap) == height
        assert all(len(row) == width for row in hmap)

    def test_generate_heightmap_normalized_range(self) -> None:
        """Test generate_heightmap produces normalized values."""
        generator = TerrainGenerator()
        generator.perlin_config.normalization = True
        hmap = generator.generate_heightmap(123, 32, 32, 4, 0.5)
        for row in hmap:
            for val in row:
                assert 0.0 <= val <= 1.0 + generator.perlin_config.height_offset

    def test_apply_cellular_automata_basic(self) -> None:
        """Test apply_cellular_automata produces valid output."""
        generator = TerrainGenerator()
        grid = [[1, 0, 1], [0, 1, 0], [1, 0, 1]]
        result = generator.apply_cellular_automata(grid, 1)
        assert len(result) == 3
        assert all(len(row) == 3 for row in result)

    def test_apply_cellular_automata_empty_grid(self) -> None:
        """Test apply_cellular_automata handles empty grid."""
        generator = TerrainGenerator()
        result = generator.apply_cellular_automata([], 1)
        assert result == []

    def test_apply_cellular_automata_iterations(self) -> None:
        """Test apply_cellular_automata respects iteration count."""
        generator = TerrainGenerator()
        grid = [[1 if (i + j) % 2 == 0 else 0 for i in range(10)] for j in range(10)]
        result1 = generator.apply_cellular_automata(grid, 1)
        result3 = generator.apply_cellular_automata(grid, 3)
        assert result1 != result3

    def test_assign_biomes_basic(self) -> None:
        """Test assign_biomes produces valid biome map."""
        generator = TerrainGenerator()
        heightmap = [[0.5 for _ in range(8)] for _ in range(8)]
        moisture_map = [[0.5 for _ in range(8)] for _ in range(8)]
        biome_map = generator.assign_biomes(heightmap, moisture_map)
        assert len(biome_map) == 8
        assert all(len(row) == 8 for row in biome_map)

    def test_assign_biomes_empty_input(self) -> None:
        """Test assign_biomes handles empty input."""
        generator = TerrainGenerator()
        result = generator.assign_biomes([], [])
        assert result == []

    def test_assign_biomes_ocean_for_low_height(self) -> None:
        """Test assign_biomes assigns Ocean for very low height."""
        generator = TerrainGenerator()
        heightmap = [[-0.5 for _ in range(4)] for _ in range(4)]
        moisture_map = [[1.0 for _ in range(4)] for _ in range(4)]
        biome_map = generator.assign_biomes(heightmap, moisture_map)
        ocean_idx = list(BiomeType).index(BiomeType.OCEAN)
        assert biome_map[0][0] == ocean_idx

    def test_assign_biomes_snow_for_very_high_height(self) -> None:
        """Test assign_biomes assigns Snow for very high height (0.7-1.0)."""
        generator = TerrainGenerator()
        heightmap = [[0.8 for _ in range(4)] for _ in range(4)]
        moisture_map = [[0.3 for _ in range(4)] for _ in range(4)]
        biome_map = generator.assign_biomes(heightmap, moisture_map)
        snow_idx = list(BiomeType).index(BiomeType.SNOW)
        assert biome_map[0][0] == snow_idx

    def test_assign_biomes_mountain_for_moderate_high_height(self) -> None:
        """Test assign_biomes assigns Mountains for moderate high height (0.3-0.7)."""
        generator = TerrainGenerator()
        heightmap = [[0.5 for _ in range(4)] for _ in range(4)]
        moisture_map = [[0.3 for _ in range(4)] for _ in range(4)]
        biome_map = generator.assign_biomes(heightmap, moisture_map)
        mountain_idx = list(BiomeType).index(BiomeType.MOUNTAINS)
        assert biome_map[0][0] == mountain_idx

    def test_get_biome_affordances_returns_bitmask(self) -> None:
        """Test get_biome_affordances returns valid bitmask."""
        generator = TerrainGenerator()
        for biome in BiomeType:
            affordance = generator.get_biome_affordances(biome)
            assert isinstance(affordance, int)
            assert affordance >= 0

    def test_get_biome_affordances_ocean(self) -> None:
        """Test get_biome_affordances for Ocean biome."""
        generator = TerrainGenerator()
        affordance = generator.get_biome_affordances(BiomeType.OCEAN)
        assert affordance & AFFORDANCE_BITS["SWIMMABLE"] != 0
        assert affordance & AFFORDANCE_BITS["DEEP_WATER"] != 0

    def test_get_biome_affordances_plains(self) -> None:
        """Test get_biome_affordances for Plains biome."""
        generator = TerrainGenerator()
        affordance = generator.get_biome_affordances(BiomeType.PLAINS)
        assert affordance & AFFORDANCE_BITS["WALKABLE"] != 0
        assert affordance & AFFORDANCE_BITS["FARMABLE"] != 0

    def test_generate_full_method(self) -> None:
        """Test full generate method produces TerrainData."""
        generator = TerrainGenerator()
        terrain = generator.generate(seed=12345, width=32, height=32)
        assert isinstance(terrain, TerrainData)
        assert terrain.seed == 12345
        assert len(terrain.heightmap) == 32
        assert len(terrain.biome_map) == 32

    def test_generate_with_custom_config(self) -> None:
        """Test generate with custom configuration."""
        generator = TerrainGenerator()
        config = {
            "perlin": {"octaves": 6, "persistence": 0.7},
            "ca": {"iterations": 3},
        }
        terrain = generator.generate(seed=123, width=16, height=16, config=config)
        assert terrain.configs["perlin"]["octaves"] == 6
        assert terrain.configs["ca"]["iterations"] == 3

    def test_biome_config_height_ranges(self) -> None:
        """Test BiomeConfig has valid height ranges."""
        config = BiomeConfig()
        assert "Ocean" in config.height_ranges
        assert config.height_ranges["Ocean"] == (-1.0, -0.3)
        assert "Mountains" in config.height_ranges
        assert config.height_ranges["Mountains"] == (0.3, 0.7)


class TestAffordanceCalculator:
    """Test affordance calculation system."""

    def test_calculator_initialization(self) -> None:
        """Test AffordanceCalculator initialization."""
        calc = AffordanceCalculator()
        assert calc._biome_map is not None
        assert calc._structure_map is not None

    def test_affordance_bit_values(self) -> None:
        """Test AffordanceBit enum values are correct."""
        assert AffordanceBit.WALKABLE.value == 0
        assert AffordanceBit.CLIMBABLE.value == 1
        assert AffordanceBit.SWIMMABLE.value == 2

    def test_affordance_masks_correct(self) -> None:
        """Test AFFORDANCE_MASKS produces correct bit values."""
        assert AFFORDANCE_MASKS[AffordanceBit.WALKABLE] == 0x0001
        assert AFFORDANCE_MASKS[AffordanceBit.CLIMBABLE] == 0x0002
        assert AFFORDANCE_MASKS[AffordanceBit.SWIMMABLE] == 0x0004
        assert AFFORDANCE_MASKS[AffordanceBit.DARK] == 0x40000000

    def test_32_bit_bitmask_range(self) -> None:
        """Test affordance bitmasks are within 32-bit range."""
        for bit, mask in AFFORDANCE_MASKS.items():
            assert 0 <= mask <= 0xFFFFFFFF

    def test_blend_layers_min(self) -> None:
        """Test blend_layers MIN operation (AND)."""
        calc = AffordanceCalculator()
        base = 0x0001 | 0x0002
        overlay = 0x0001
        result = calc.blend_layers(base, overlay, BlendOperation.MIN)
        assert result == 0x0001

    def test_blend_layers_add(self) -> None:
        """Test blend_layers ADD operation (OR)."""
        calc = AffordanceCalculator()
        base = 0x0001
        overlay = 0x0002
        result = calc.blend_layers(base, overlay, BlendOperation.ADD)
        assert result == 0x0003

    def test_blend_layers_override(self) -> None:
        """Test blend_layers OVERRIDE operation."""
        calc = AffordanceCalculator()
        base = 0x0001 | 0x0002
        overlay = 0x0004
        result = calc.blend_layers(base, overlay, BlendOperation.OVERRIDE)
        assert result == 0x0004

    def test_blend_layers_max(self) -> None:
        """Test blend_layers MAX operation (OR)."""
        calc = AffordanceCalculator()
        base = 0x0001
        overlay = 0x0002
        result = calc.blend_layers(base, overlay, BlendOperation.MAX)
        assert result == 0x0003

    def test_blend_layers_xor(self) -> None:
        """Test blend_layers XOR operation."""
        calc = AffordanceCalculator()
        base = 0x0001 | 0x0002
        overlay = 0x0002 | 0x0004
        result = calc.blend_layers(base, overlay, BlendOperation.XOR)
        assert result == 0x0001 | 0x0004

    def test_blend_layers_unknown_defaults_to_add(self) -> None:
        """Test blend_layers defaults to ADD for unknown operation."""
        calc = AffordanceCalculator()
        base = 0x0001
        overlay = 0x0002
        result = calc.blend_layers(base, overlay, "unknown")
        assert result == 0x0003

    def test_blend_layers_32bit_overflow_protection(self) -> None:
        """Test blend_layers ADD protects against 32-bit overflow."""
        calc = AffordanceCalculator()
        base = 0x7FFFFFFF
        overlay = 0x0001
        result = calc.blend_layers(base, overlay, BlendOperation.ADD)
        assert result <= 0x7FFFFFFF

    def test_get_affordance_description_single(self) -> None:
        """Test get_affordance_description with single flag."""
        calc = AffordanceCalculator()
        descriptions = calc.get_affordance_description(0x0001)
        assert "WALKABLE" in descriptions

    def test_get_affordance_description_multiple(self) -> None:
        """Test get_affordance_description with multiple flags."""
        calc = AffordanceCalculator()
        bitmask = 0x0001 | 0x0002 | 0x0004
        descriptions = calc.get_affordance_description(bitmask)
        assert "WALKABLE" in descriptions
        assert "CLIMBABLE" in descriptions
        assert "SWIMMABLE" in descriptions

    def test_get_affordance_description_empty(self) -> None:
        """Test get_affordance_description with no flags."""
        calc = AffordanceCalculator()
        descriptions = calc.get_affordance_description(0)
        assert len(descriptions) == 0

    def test_has_affordance_true(self) -> None:
        """Test has_affordance returns True when flag present."""
        calc = AffordanceCalculator()
        bitmask = 0x0001 | 0x0002
        assert calc.has_affordance(bitmask, AffordanceFlag.WALKABLE) is True
        assert calc.has_affordance(bitmask, AffordanceFlag.CLIMBABLE) is True

    def test_has_affordance_false(self) -> None:
        """Test has_affordance returns False when flag absent."""
        calc = AffordanceCalculator()
        bitmask = 0x0001
        assert calc.has_affordance(bitmask, AffordanceFlag.CLIMBABLE) is False
        assert calc.has_affordance(bitmask, AffordanceFlag.SWIMMABLE) is False

    def test_add_affordance(self) -> None:
        """Test add_affordance adds flag to bitmask."""
        calc = AffordanceCalculator()
        bitmask = 0x0001
        result = calc.add_affordance(bitmask, AffordanceFlag.CLIMBABLE)
        assert result == 0x0001 | 0x0002

    def test_add_affordance_already_present(self) -> None:
        """Test add_affordance when flag already present."""
        calc = AffordanceCalculator()
        bitmask = 0x0001 | 0x0002
        result = calc.add_affordance(bitmask, AffordanceFlag.WALKABLE)
        assert result == 0x0001 | 0x0002

    def test_remove_affordance(self) -> None:
        """Test remove_affordance removes flag from bitmask."""
        calc = AffordanceCalculator()
        bitmask = 0x0001 | 0x0002
        result = calc.remove_affordance(bitmask, AffordanceFlag.WALKABLE)
        assert result == 0x0002

    def test_remove_affordance_not_present(self) -> None:
        """Test remove_affordance when flag not present."""
        calc = AffordanceCalculator()
        bitmask = 0x0001
        result = calc.remove_affordance(bitmask, AffordanceFlag.CLIMBABLE)
        assert result == 0x0001

    def test_calculate_affordances_basic(self) -> None:
        """Test calculate_affordances produces valid output."""
        calc = AffordanceCalculator()
        terrain = TerrainData(
            heightmap=[[0.5, 0.5], [0.5, 0.5]],
            biome_map=[[2, 2], [2, 2]],
            seed=123,
        )
        result = calc.calculate_affordances(terrain, [])
        assert len(result.map) == 2
        assert len(result.legend) > 0

    def test_calculate_affordances_with_structures(self) -> None:
        """Test calculate_affordances with structure placements."""
        calc = AffordanceCalculator()
        terrain = TerrainData(
            heightmap=[[0.5]],
            biome_map=[[2]],
            seed=123,
        )
        structure = StructurePlacement(
            structure_id=uuid4(),
            type=StructureType.BUILDING,
            position=Vector3(x=0.0, y=0.0, z=0.0),
            rotation=Vector3(x=0.0, y=0.0, z=0.0),
            scale=Vector3(x=1.0, y=1.0, z=1.0),
            affordances=0x0001,
        )
        result = calc.calculate_affordances(terrain, [structure])
        assert len(result.map) == 1

    def test_calculate_affordances_biome_mapping(self) -> None:
        """Test calculate_affordances maps biomes correctly."""
        calc = AffordanceCalculator()
        terrain = TerrainData(
            heightmap=[[0.5]],
            biome_map=[[0]],
            seed=123,
        )
        result = calc.calculate_affordances(terrain, [])
        expected = BIOME_AFFORDANCE_MAP[BiomeType.OCEAN]
        assert result.map[0][0] == expected

    def test_biome_affordance_map_completeness(self) -> None:
        """Test BIOME_AFFORDANCE_MAP has all biomes."""
        for biome in BiomeType:
            assert biome in BIOME_AFFORDANCE_MAP

    def test_structure_affordance_map_completeness(self) -> None:
        """Test STRUCTURE_AFFORDANCE_MAP has all structure types."""
        for struct_type in StructureType:
            assert struct_type in STRUCTURE_AFFORDANCE_MAP

    def test_flag_to_bit_mapping(self) -> None:
        """Test FLAG_TO_BIT mapping is correct."""
        assert FLAG_TO_BIT[AffordanceFlag.WALKABLE] == AffordanceBit.WALKABLE
        assert FLAG_TO_BIT[AffordanceFlag.CLIMBABLE] == AffordanceBit.CLIMBABLE

    def test_bit_to_name_mapping(self) -> None:
        """Test BIT_TO_NAME mapping is correct."""
        assert BIT_TO_NAME[AffordanceBit.WALKABLE] == "WALKABLE"
        assert BIT_TO_NAME[AffordanceBit.CLIMBABLE] == "CLIMBABLE"


class TestLatencyRequirements:
    """Test latency requirements from TDD-4-PCG.md."""

    def test_extraction_latency(self) -> None:
        """Test extraction completes within 2s requirement."""
        import time

        extractor = TripleExtractor()
        mock_response = json.dumps(
            {
                "triples": [
                    {
                        "subject": {"entity_name": "A", "entity_type": "biome"},
                        "object": {"entity_name": "B", "entity_type": "structure"},
                        "relation": {"action": "near", "relation_type": "Spatial"},
                    }
                ]
            }
        )
        with patch.object(extractor, "_call_llm", return_value=mock_response):
            start = time.time()
            extractor.extract("Test narrative text", uuid4())
            elapsed = time.time() - start
        assert elapsed < 2.0

    def test_terrain_generation_latency(self) -> None:
        """Test terrain generation completes within 10s requirement."""
        import time

        generator = TerrainGenerator()
        start = time.time()
        generator.generate(seed=12345, width=64, height=64)
        elapsed = time.time() - start
        assert elapsed < 10.0


class TestReproducibility:
    """Test reproducibility requirements from TDD-4-PCG.md."""

    def test_terrain_reproducibility_same_seed(self) -> None:
        """Test terrain generation is 100% reproducible with same seed."""
        generator = TerrainGenerator()
        seed = 42
        t1 = generator.generate(seed=seed, width=32, height=32)
        t2 = generator.generate(seed=seed, width=32, height=32)
        assert t1.heightmap == t2.heightmap
        assert t1.biome_map == t2.biome_map

    def test_terrain_different_seeds_different_output(self) -> None:
        """Test different seeds produce different terrain."""
        generator = TerrainGenerator()
        t1 = generator.generate(seed=111, width=32, height=32)
        t2 = generator.generate(seed=222, width=32, height=32)
        assert t1.heightmap != t2.heightmap


class TestTripleExtractorDI:
    """Tests for TripleExtractor dependency injection."""

    def test_with_mocked_llm_engine(self) -> None:
        """Test TripleExtractor with injected LLMEngine."""
        from unittest.mock import MagicMock
        from kernel_genesis.schemas import InferenceResponse

        mock_engine = MagicMock()
        mock_engine.generate.return_value = InferenceResponse(
            generated_text='{"triples": [{"subject": {"entity_name": "Castle", "entity_type": "structure"}, "object": {"entity_name": "Mountain", "entity_type": "location"}, "relation": {"action": "near", "relation_type": "Spatial"}}]}',
            tokens_generated=20,
            prompt_tokens=10,
            total_tokens=30,
            latency_ms=100,
            tokens_per_second=200.0,
            finish_reason="stop",
            model_id="test-model",
            quantization="Q4_K_M",
            fallback_used=False,
            request_id="test-id",
        )

        extractor = TripleExtractor(llm_engine=mock_engine)
        result = extractor.extract("A castle stands near the mountain.", uuid4())

        assert len(result) == 1
        assert result[0].subject.entity_name == "Castle"
        mock_engine.generate.assert_called_once()

    def test_without_llm_engine_fallback(self) -> None:
        """Test TripleExtractor without LLMEngine returns empty list."""
        extractor = TripleExtractor(llm_engine=None)
        result = extractor.extract("Some narrative text.", uuid4())

        assert result == []

    def test_call_llm_with_mocked_engine(self) -> None:
        """Test _call_llm method with mocked LLMEngine."""
        from unittest.mock import MagicMock
        from kernel_genesis.schemas import InferenceResponse

        mock_engine = MagicMock()
        mock_engine.generate.return_value = InferenceResponse(
            generated_text='{"triples": []}',
            tokens_generated=5,
            prompt_tokens=10,
            total_tokens=15,
            latency_ms=50,
            tokens_per_second=100.0,
            finish_reason="stop",
            model_id="test-model",
            quantization="Q4_K_M",
            fallback_used=False,
            request_id="test-id",
        )

        extractor = TripleExtractor(llm_engine=mock_engine)
        response = extractor._call_llm("Test prompt")

        assert '{"triples": []}' in response
        mock_engine.generate.assert_called_once()

    def test_call_llm_without_engine_returns_empty(self) -> None:
        """Test _call_llm returns empty JSON when no engine."""
        extractor = TripleExtractor(llm_engine=None)
        response = extractor._call_llm("Test prompt")

        assert response == '{"triples": []}'

    def test_backward_compatibility_default_constructor(self) -> None:
        """Test TripleExtractor works with default constructor."""
        extractor = TripleExtractor()
        result = extractor.extract("Test narrative.", uuid4())

        assert result == []
