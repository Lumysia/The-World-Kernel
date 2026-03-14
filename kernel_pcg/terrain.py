# kernel_pcg/terrain.py
# Terrain generation using Perlin noise and cellular automata.
# Implements heightmap generation, biome assignment, and affordance calculation.

from typing import Any

from perlin_noise import PerlinNoise  # type: ignore[import-untyped]
from pydantic import BaseModel, ConfigDict, Field

from kernel_pcg.schemas import BiomeType, TerrainData


class PerlinConfig(BaseModel):
    """Configuration for Perlin noise generation."""

    model_config = ConfigDict(from_attributes=True)

    octaves: int = Field(default=4, ge=1, le=8)
    persistence: float = Field(default=0.5, ge=0.0, le=1.0)
    lacunarity: float = Field(default=2.0, ge=1.0, le=4.0)
    scale: float = Field(default=0.01, ge=0.001, le=1.0)
    height_multiplier: float = Field(default=1.0, ge=0.0, le=100.0)
    height_offset: float = Field(default=0.0, ge=-50.0, le=50.0)
    normalization: bool = Field(default=True)


class CAConfig(BaseModel):
    """Configuration for cellular automata generation."""

    model_config = ConfigDict(from_attributes=True)

    iterations: int = Field(default=5, ge=1, le=20)
    birth_threshold: int = Field(default=3, ge=1, le=8)
    death_threshold: int = Field(default=2, ge=1, le=8)
    initial_density: float = Field(default=0.45, ge=0.0, le=1.0)
    neighborhood_type: str = Field(default="moore")
    smoothing_passes: int = Field(default=1, ge=0, le=5)


class BiomeConfig(BaseModel):
    """Configuration for biome assignment."""

    model_config = ConfigDict(from_attributes=True)

    height_ranges: dict[str, tuple[float, float]] = Field(
        default_factory=lambda: {
            "Ocean": (-1.0, -0.3),
            "Beach": (-0.3, -0.1),
            "Plains": (-0.1, 0.2),
            "Forest": (0.0, 0.3),
            "Jungle": (0.0, 0.4),
            "Swamp": (-0.1, 0.1),
            "Desert": (0.0, 0.3),
            "Savanna": (0.0, 0.25),
            "Taiga": (0.1, 0.4),
            "Mountains": (0.3, 0.7),
            "Snow": (0.7, 1.0),
            "Cave": (-0.5, 0.0),
            "River": (-0.2, 0.0),
            "Lake": (-0.3, -0.1),
            "Sky": (0.8, 1.0),
        }
    )
    moisture_ranges: dict[str, tuple[float, float]] = Field(
        default_factory=lambda: {
            "Ocean": (1.0, 1.0),
            "Beach": (0.5, 0.7),
            "Plains": (0.3, 0.5),
            "Forest": (0.5, 0.7),
            "Jungle": (0.8, 1.0),
            "Swamp": (0.8, 1.0),
            "Desert": (0.0, 0.2),
            "Savanna": (0.2, 0.4),
            "Taiga": (0.3, 0.5),
            "Mountains": (0.2, 0.4),
            "Snow": (0.1, 0.3),
            "Cave": (0.4, 0.6),
            "River": (0.8, 1.0),
            "Lake": (0.7, 1.0),
            "Sky": (0.0, 0.2),
        }
    )


AFFORDANCE_BITS: dict[str, int] = {
    "WALKABLE": 0x0001,
    "CLIMBABLE": 0x0002,
    "SWIMMABLE": 0x0004,
    "INTERACTIVE": 0x0008,
    "CONTAINER": 0x0010,
    "DANGEROUS": 0x0020,
    "BLOCKED": 0x0040,
    "HIDING_SPOT": 0x0080,
    "FORAGEABLE": 0x0100,
    "MINEABLE": 0x0200,
    "DARK": 0x0400,
    "WATER_SOURCE": 0x0800,
    "SHELTER": 0x1000,
    "VANTAGE_POINT": 0x2000,
    "FOOD_SOURCE": 0x4000,
    "FLYABLE": 0x8000,
    "WALKABLE_SLOW": 0x10000,
    "CLIMBABLE_HARD": 0x20000,
    "SWIMMABLE_PARTIAL": 0x40000,
    "SWIMMABLE_EDGE": 0x80000,
    "DEEP_WATER": 0x100000,
    "DANGEROUS_FIRE": 0x200000,
    "DANGEROUS_COLD": 0x400000,
    "DANGEROUS_HEAT": 0x800000,
    "DANGEROUS_FALL": 0x1000000,
    "DANGEROUS_POISON": 0x2000000,
    "FARMABLE": 0x4000000,
    "HUNTABLE": 0x8000000,
}

BIOME_AFFORDANCES: dict[BiomeType, int] = {
    BiomeType.OCEAN: AFFORDANCE_BITS["SWIMMABLE"] | AFFORDANCE_BITS["DEEP_WATER"],
    BiomeType.BEACH: AFFORDANCE_BITS["WALKABLE"] | AFFORDANCE_BITS["SWIMMABLE_EDGE"],
    BiomeType.PLAINS: AFFORDANCE_BITS["WALKABLE"] | AFFORDANCE_BITS["FARMABLE"],
    BiomeType.FOREST: (
        AFFORDANCE_BITS["WALKABLE"]
        | AFFORDANCE_BITS["FORAGEABLE"]
        | AFFORDANCE_BITS["HUNTABLE"]
    ),
    BiomeType.JUNGLE: (
        AFFORDANCE_BITS["WALKABLE_SLOW"]
        | AFFORDANCE_BITS["FORAGEABLE"]
        | AFFORDANCE_BITS["DANGEROUS_POISON"]
    ),
    BiomeType.SWAMP: (
        AFFORDANCE_BITS["WALKABLE_SLOW"]
        | AFFORDANCE_BITS["SWIMMABLE_PARTIAL"]
        | AFFORDANCE_BITS["DANGEROUS_POISON"]
    ),
    BiomeType.DESERT: AFFORDANCE_BITS["WALKABLE"] | AFFORDANCE_BITS["DANGEROUS_HEAT"],
    BiomeType.SAVANNA: AFFORDANCE_BITS["WALKABLE"] | AFFORDANCE_BITS["HUNTABLE"],
    BiomeType.TAIGA: AFFORDANCE_BITS["WALKABLE"] | AFFORDANCE_BITS["DANGEROUS_COLD"],
    BiomeType.MOUNTAINS: AFFORDANCE_BITS["CLIMBABLE"]
    | AFFORDANCE_BITS["DANGEROUS_FALL"],
    BiomeType.SNOW: AFFORDANCE_BITS["CLIMBABLE_HARD"]
    | AFFORDANCE_BITS["DANGEROUS_COLD"],
    BiomeType.CAVE: AFFORDANCE_BITS["WALKABLE"]
    | AFFORDANCE_BITS["MINEABLE"]
    | AFFORDANCE_BITS["DARK"],
    BiomeType.RIVER: AFFORDANCE_BITS["SWIMMABLE"] | AFFORDANCE_BITS["WATER_SOURCE"],
    BiomeType.LAKE: AFFORDANCE_BITS["SWIMMABLE"] | AFFORDANCE_BITS["WATER_SOURCE"],
    BiomeType.SKY: AFFORDANCE_BITS["FLYABLE"] | AFFORDANCE_BITS["DANGEROUS_FALL"],
}


class TerrainGenerator:
    """Terrain generator using Perlin noise and cellular automata."""

    def __init__(self) -> None:
        self.perlin_config = PerlinConfig()
        self.ca_config = CAConfig()
        self.biome_config = BiomeConfig()

    def generate(
        self,
        seed: int,
        width: int,
        height: int,
        config: dict[str, Any] | None = None,
    ) -> TerrainData:
        """Generate complete terrain data for given seed and dimensions."""
        if config:
            if "perlin" in config:
                self.perlin_config = PerlinConfig(**config["perlin"])
            if "ca" in config:
                self.ca_config = CAConfig(**config["ca"])
            if "biome" in config:
                self.biome_config = BiomeConfig(**config["biome"])

        heightmap = self.generate_heightmap(
            seed,
            width,
            height,
            self.perlin_config.octaves,
            self.perlin_config.persistence,
        )

        moisture_noise = PerlinNoise(octaves=2, seed=seed + 1000)
        moisture_map: list[list[float]] = []
        for y in range(height):
            row: list[float] = []
            for x in range(width):
                noise_val = moisture_noise([x * 0.02, y * 0.02])
                row.append((noise_val + 1) / 2)
            moisture_map.append(row)

        biome_map = self.assign_biomes(heightmap, moisture_map)

        return TerrainData(
            heightmap=heightmap,
            biome_map=biome_map,
            seed=seed,
            configs={
                "perlin": self.perlin_config.model_dump(),
                "ca": self.ca_config.model_dump(),
                "biome": self.biome_config.model_dump(),
            },
        )

    def generate_heightmap(
        self,
        seed: int,
        width: int,
        height: int,
        octaves: int,
        persistence: float,
    ) -> list[list[float]]:
        """Generate heightmap using Perlin noise."""
        noise = PerlinNoise(octaves=octaves, seed=seed)

        heightmap: list[list[float]] = []
        min_val = float("inf")
        max_val = float("-inf")

        for y in range(height):
            row: list[float] = []
            for x in range(width):
                nx = x * self.perlin_config.scale
                ny = y * self.perlin_config.scale
                noise_val = noise([nx, ny])

                amplitude = 1.0
                frequency = 1.0
                total = noise_val
                max_amplitude = 1.0

                for _ in range(octaves - 1):
                    amplitude *= persistence
                    frequency *= self.perlin_config.lacunarity
                    total += noise([nx * frequency, ny * frequency]) * amplitude
                    max_amplitude += amplitude

                normalized = total / max_amplitude
                row.append(normalized)
                min_val = min(min_val, normalized)
                max_val = max(max_val, normalized)
            heightmap.append(row)

        if self.perlin_config.normalization and max_val > min_val:
            for y in range(height):
                for x in range(width):
                    heightmap[y][x] = (heightmap[y][x] - min_val) / (max_val - min_val)
                    heightmap[y][x] = (
                        heightmap[y][x] * self.perlin_config.height_multiplier
                        + self.perlin_config.height_offset
                    )

        return heightmap

    def apply_cellular_automata(
        self,
        grid: list[list[int]],
        iterations: int,
    ) -> list[list[int]]:
        """Apply cellular automata to grid for feature generation."""
        if not grid or not grid[0]:
            return grid

        height = len(grid)
        width = len(grid[0])
        current = [row[:] for row in grid]

        for _ in range(iterations):
            next_grid: list[list[int]] = []
            for y in range(height):
                row: list[int] = []
                for x in range(width):
                    neighbors = self._count_neighbors(current, x, y, width, height)
                    if current[y][x] == 1:
                        if neighbors < self.ca_config.death_threshold:
                            row.append(0)
                        else:
                            row.append(1)
                    else:
                        if neighbors > self.ca_config.birth_threshold:
                            row.append(1)
                        else:
                            row.append(0)
                next_grid.append(row)
            current = next_grid

        for _ in range(self.ca_config.smoothing_passes):
            current = self._smooth_grid(current)

        return current

    def _count_neighbors(
        self,
        grid: list[list[int]],
        x: int,
        y: int,
        width: int,
        height: int,
    ) -> int:
        """Count alive neighbors for a cell."""
        count = 0
        for dy in range(-1, 2):
            for dx in range(-1, 2):
                if dx == 0 and dy == 0:
                    continue
                nx, ny = x + dx, y + dy
                if 0 <= nx < width and 0 <= ny < height:
                    count += grid[ny][nx]
                elif self.ca_config.neighborhood_type == "wrap":
                    nx = nx % width
                    ny = ny % height
                    count += grid[ny][nx]
        return count

    def _smooth_grid(self, grid: list[list[int]]) -> list[list[int]]:
        """Apply smoothing pass to grid."""
        if not grid or not grid[0]:
            return grid

        height = len(grid)
        width = len(grid[0])
        smoothed: list[list[int]] = []

        for y in range(height):
            row: list[int] = []
            for x in range(width):
                neighbors = self._count_neighbors(grid, x, y, width, height)
                if neighbors > 4:
                    row.append(1)
                elif neighbors < 4:
                    row.append(0)
                else:
                    row.append(grid[y][x])
            smoothed.append(row)

        return smoothed

    def assign_biomes(
        self,
        heightmap: list[list[float]],
        moisture_map: list[list[float]],
    ) -> list[list[int]]:
        """Assign biomes based on height and moisture values."""
        if not heightmap or not moisture_map:
            return []

        height = len(heightmap)
        width = len(heightmap[0])
        biome_map: list[list[int]] = []

        for y in range(height):
            row: list[int] = []
            for x in range(width):
                h = heightmap[y][x]
                m = moisture_map[y][x]
                biome = self._select_biome(h, m)
                row.append(list(BiomeType).index(biome))
            biome_map.append(row)

        return biome_map

    def _select_biome(self, height: float, moisture: float) -> BiomeType:
        """Select biome based on height and moisture."""
        candidates: list[tuple[BiomeType, float, float]] = []

        for biome_type in BiomeType:
            name = biome_type.value
            if name in self.biome_config.height_ranges:
                h_min, h_max = self.biome_config.height_ranges[name]
                m_min, m_max = self.biome_config.moisture_ranges.get(name, (0.0, 1.0))

                if h_min <= height <= h_max and m_min <= moisture <= m_max:
                    h_center = (h_min + h_max) / 2
                    m_center = (m_min + m_max) / 2
                    distance = (
                        (height - h_center) ** 2 + (moisture - m_center) ** 2
                    ) ** 0.5
                    candidates.append((biome_type, distance, h_max - h_min))

        if candidates:
            candidates.sort(key=lambda c: (c[1], -c[2]))
            return candidates[0][0]

        if height < -0.2:
            return BiomeType.OCEAN
        if height < 0.0:
            return BiomeType.BEACH
        if height > 0.6:
            return BiomeType.MOUNTAINS
        if height > 0.4:
            return BiomeType.SNOW
        if moisture < 0.2:
            return BiomeType.DESERT
        if moisture > 0.7:
            return BiomeType.FOREST
        return BiomeType.PLAINS

    def get_biome_affordances(self, biome: BiomeType) -> int:
        """Return affordance bitmask for given biome."""
        return BIOME_AFFORDANCES.get(biome, 0)
