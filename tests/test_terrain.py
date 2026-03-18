# tests/test_terrain.py
# Unit tests for kernel_pcg.terrain.py

import pytest
from kernel_pcg.terrain import TerrainGenerator, PerlinConfig, CAConfig, BiomeConfig
from kernel_pcg.schemas import TerrainData, BiomeType


class TestTerrainGenerator:
    """Unit tests for TerrainGenerator."""

    @pytest.fixture
    def generator(self) -> TerrainGenerator:
        """Fixture for TerrainGenerator instance."""
        return TerrainGenerator()

    def test_generate(self, generator):
        """Test generate method."""
        seed = 42
        width = 10
        height = 10
        terrain_data = generator.generate(seed, width, height)

        assert isinstance(terrain_data, TerrainData)
        assert len(terrain_data.heightmap) == height
        assert len(terrain_data.heightmap[0]) == width
        assert len(terrain_data.biome_map) == height
        assert len(terrain_data.biome_map[0]) == width

    def test_generate_heightmap(self, generator):
        """Test generate_heightmap method."""
        seed = 42
        width = 5
        height = 5
        heightmap = generator.generate_heightmap(seed, width, height, 4, 0.5)

        assert len(heightmap) == height
        assert len(heightmap[0]) == width
        assert all(-1.0 <= val <= 1.0 for row in heightmap for val in row)

    def test_apply_cellular_automata(self, generator):
        """Test apply_cellular_automata method."""
        grid = [
            [0, 1, 0],
            [1, 1, 0],
            [0, 0, 1],
        ]
        iterations = 2
        result = generator.apply_cellular_automata(grid, iterations)

        assert len(result) == len(grid)
        assert len(result[0]) == len(grid[0])

    def test_assign_biomes(self, generator):
        """Test assign_biomes method."""
        heightmap = [
            [-0.5, 0.0, 0.5],
            [0.2, 0.4, 0.6],
            [0.8, 1.0, -0.2],
        ]
        moisture_map = [
            [0.1, 0.5, 0.9],
            [0.3, 0.7, 0.2],
            [0.8, 0.4, 0.6],
        ]
        biome_map = generator.assign_biomes(heightmap, moisture_map)

        assert len(biome_map) == len(heightmap)
        assert len(biome_map[0]) == len(heightmap[0])

    def test_select_biome(self, generator):
        """Test _select_biome method."""
        biome = generator._select_biome(0.5, 0.5)
        assert isinstance(biome, BiomeType)

    def test_get_biome_affordances(self, generator):
        """Test get_biome_affordances method."""
        for biome in BiomeType:
            affordances = generator.get_biome_affordances(biome)
            assert isinstance(affordances, int)