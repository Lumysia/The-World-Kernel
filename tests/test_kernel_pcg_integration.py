# tests/test_kernel_pcg_integration.py
# Integration tests for kernel_pcg module

import pytest
from unittest.mock import MagicMock
from uuid import uuid4

from kernel_pcg.terrain import TerrainGenerator
from kernel_pcg.extraction import TripleExtractor
from kernel_pcg.schemas import TerrainData, Triple, Subject, Object, Relation, Context
from kernel_genesis.inference import LLMEngine


class TestKernelPCGIntegration:
    """Integration tests for kernel_pcg module."""

    @pytest.fixture
    def mock_llm_engine(self) -> LLMEngine:
        """Mock LLMEngine instance."""
        mock_engine = MagicMock()
        mock_engine.extract_triples.return_value = [
            Triple(
                subject=Subject(entity_name="castle", entity_type="structure"),
                relation=Relation(
                    action="is located near",
                    relation_type="Spatial",
                    directionality="unidirectional",
                ),
                object=Object(entity_name="river", entity_type="location"),
                context=Context(location_name="forest"),
            )
        ]
        return mock_engine

    @pytest.fixture
    def terrain_generator(self) -> TerrainGenerator:
        """Fixture for TerrainGenerator instance."""
        return TerrainGenerator()

    @pytest.fixture
    def triple_extractor(self, mock_llm_engine) -> TripleExtractor:
        """Fixture for TripleExtractor instance."""
        return TripleExtractor(llm_engine=mock_llm_engine)

    def test_narrative_to_terrain(self, triple_extractor, terrain_generator):
        """Test full pipeline from narrative input to terrain generation."""
        # Mock narrative input
        narrative = "The ancient castle is located near the river."
        source_id = uuid4()

        # Extract O-R-O triples
        triples = triple_extractor.extract(narrative, source_id)
        assert len(triples) == 1
        assert triples[0].subject.entity_name == "castle"
        assert triples[0].object.entity_name == "river"

        # Generate terrain based on triples
        seed = 42
        width = 10
        height = 10
        terrain_data = terrain_generator.generate(seed, width, height)

        assert isinstance(terrain_data, TerrainData)
        assert len(terrain_data.heightmap) == height
        assert len(terrain_data.heightmap[0]) == width
        assert len(terrain_data.biome_map) == height
        assert len(terrain_data.biome_map[0]) == width

    def test_affordance_alignment(self, terrain_generator):
        """Test affordance alignment with generated terrain."""
        # Generate mock terrain
        seed = 42
        width = 10
        height = 10
        terrain_data = terrain_generator.generate(seed, width, height)

        # Verify affordances for a specific biome
        biome = terrain_generator._select_biome(0.5, 0.5)
        affordances = terrain_generator.get_biome_affordances(biome)

        assert isinstance(affordances, int)
        assert affordances > 0

    def test_output_serialization(self, terrain_generator):
        """Test serialization of generated terrain data."""
        # Generate mock terrain
        seed = 42
        width = 10
        height = 10
        terrain_data = terrain_generator.generate(seed, width, height)

        # Serialize terrain data
        serialized_data = terrain_data.model_dump()
        assert "heightmap" in serialized_data
        assert "biome_map" in serialized_data
        assert "seed" in serialized_data