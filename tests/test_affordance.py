# tests/test_affordance.py
# Unit tests for kernel_pcg.affordance.py

import pytest
from kernel_pcg.affordance import AffordanceCalculator, BlendOperation, AFFORDANCE_MASKS
from kernel_pcg.schemas import (
    AffordanceFlag,
    AffordanceLayers,
    BiomeType,
    StructurePlacement,
    TerrainData,
    Vector3,
)


class TestAffordanceCalculator:
    """Unit tests for AffordanceCalculator."""

    @pytest.fixture
    def calculator(self) -> AffordanceCalculator:
        """Fixture for AffordanceCalculator instance."""
        return AffordanceCalculator()

    @pytest.fixture
    def mock_terrain(self) -> TerrainData:
        """Mock terrain data."""
        return TerrainData(
            heightmap=[[0, 1], [2, 3]],
            biome_map=[[0, 1], [2, 3]],  # Corresponds to BiomeType indices
        )

    @pytest.fixture
    def mock_structures(self) -> list[StructurePlacement]:
        """Mock structure placements."""
        return [
            StructurePlacement(
                position=Vector3(x=0, y=0, z=0),
                type="BUILDING",
            ),
            StructurePlacement(
                position=Vector3(x=1, y=0, z=1),
                type="RUIN",
            ),
        ]

    def test_calculate_affordances(self, calculator, mock_terrain, mock_structures):
        """Test calculate_affordances method."""
        result = calculator.calculate_affordances(mock_terrain, mock_structures)

        assert isinstance(result, AffordanceLayers)
        assert len(result.map) == 2
        assert len(result.map[0]) == 2
        assert "affordance_names" in result.legend
        assert "unique_values" in result.legend

    def test_blend_layers(self, calculator):
        """Test blend_layers method."""
        base = 0b1010
        overlay = 0b0101

        assert calculator.blend_layers(base, overlay, BlendOperation.MIN) == 0b0000
        assert calculator.blend_layers(base, overlay, BlendOperation.ADD) == 0b1111
        assert calculator.blend_layers(base, overlay, BlendOperation.OVERRIDE) == 0b0101
        assert calculator.blend_layers(base, overlay, BlendOperation.MAX) == 0b1111
        assert calculator.blend_layers(base, overlay, BlendOperation.XOR) == 0b1111

    def test_get_affordance_description(self, calculator):
        """Test get_affordance_description method."""
        bitmask = AFFORDANCE_MASKS[AffordanceFlag.WALKABLE] | AFFORDANCE_MASKS[AffordanceFlag.CLIMBABLE]
        descriptions = calculator.get_affordance_description(bitmask)

        assert "WALKABLE" in descriptions
        assert "CLIMBABLE" in descriptions

    def test_has_affordance(self, calculator):
        """Test has_affordance method."""
        bitmask = AFFORDANCE_MASKS[AffordanceFlag.WALKABLE]

        assert calculator.has_affordance(bitmask, AffordanceFlag.WALKABLE) is True
        assert calculator.has_affordance(bitmask, AffordanceFlag.CLIMBABLE) is False

    def test_add_affordance(self, calculator):
        """Test add_affordance method."""
        bitmask = 0
        new_bitmask = calculator.add_affordance(bitmask, AffordanceFlag.WALKABLE)

        assert calculator.has_affordance(new_bitmask, AffordanceFlag.WALKABLE) is True

    def test_remove_affordance(self, calculator):
        """Test remove_affordance method."""
        bitmask = AFFORDANCE_MASKS[AffordanceFlag.WALKABLE]
        new_bitmask = calculator.remove_affordance(bitmask, AffordanceFlag.WALKABLE)

        assert calculator.has_affordance(new_bitmask, AffordanceFlag.WALKABLE) is False

    def test_build_legend(self, calculator, mock_terrain):
        """Test _build_legend method."""
        affordance_map = [[0, 1], [2, 3]]
        legend = calculator._build_legend(affordance_map)

        assert "affordance_names" in legend
        assert "unique_values" in legend
        assert len(legend["unique_values"]) > 0