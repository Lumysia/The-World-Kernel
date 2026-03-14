# kernel_pcg/affordance.py
# Affordance calculation system with 32-bit bitmask support.
# Implements blending operations and structure affordance mappings per TDD-4-PCG.md.

from enum import IntEnum
from typing import Any

from kernel_pcg.schemas import (
    AffordanceFlag,
    AffordanceLayers,
    BiomeType,
    StructureType,
    StructurePlacement,
    TerrainData,
)


class AffordanceBit(IntEnum):
    """32-bit affordance bit positions per TDD-4-PCG.md Section 5.2."""

    WALKABLE = 0
    CLIMBABLE = 1
    SWIMMABLE = 2
    FLYABLE = 3
    DANGEROUS_FIRE = 4
    DANGEROUS_ICE = 5
    DANGEROUS_POISON = 6
    INTERACTIVE = 7
    CONTAINER = 8
    HIDING_SPOT = 9
    VANTAGE_POINT = 10
    SHELTER = 11
    WATER_SOURCE = 12
    FOOD_SOURCE = 13
    SLEEPABLE = 14
    CRAFTABLE = 15
    FORAGEABLE = 16
    HUNTABLE = 17
    FISHABLE = 18
    MINEABLE = 19
    CHOPPABLE = 20
    WALKABLE_SLOW = 21
    CLIMBABLE_HARD = 22
    SWIMMABLE_PARTIAL = 23
    SWIMMABLE_EDGE = 24
    DEEP_WATER = 25
    DANGEROUS_COLD = 26
    DANGEROUS_HEAT = 27
    DANGEROUS_FALL = 28
    FARMABLE = 29
    DARK = 30
    RESERVED = 31


AFFORDANCE_MASKS: dict[AffordanceBit, int] = {
    bit: 1 << bit.value for bit in AffordanceBit
}

FLAG_TO_BIT: dict[AffordanceFlag, AffordanceBit] = {
    AffordanceFlag.WALKABLE: AffordanceBit.WALKABLE,
    AffordanceFlag.CLIMBABLE: AffordanceBit.CLIMBABLE,
    AffordanceFlag.SWIMMABLE: AffordanceBit.SWIMMABLE,
    AffordanceFlag.FLYABLE: AffordanceBit.FLYABLE,
    AffordanceFlag.DANGEROUS_FIRE: AffordanceBit.DANGEROUS_FIRE,
    AffordanceFlag.DANGEROUS_ICE: AffordanceBit.DANGEROUS_ICE,
    AffordanceFlag.DANGEROUS_POISON: AffordanceBit.DANGEROUS_POISON,
    AffordanceFlag.INTERACTIVE: AffordanceBit.INTERACTIVE,
    AffordanceFlag.CONTAINER: AffordanceBit.CONTAINER,
    AffordanceFlag.HIDING_SPOT: AffordanceBit.HIDING_SPOT,
    AffordanceFlag.VANTAGE_POINT: AffordanceBit.VANTAGE_POINT,
    AffordanceFlag.SHELTER: AffordanceBit.SHELTER,
    AffordanceFlag.WATER_SOURCE: AffordanceBit.WATER_SOURCE,
    AffordanceFlag.FOOD_SOURCE: AffordanceBit.FOOD_SOURCE,
    AffordanceFlag.SLEEPABLE: AffordanceBit.SLEEPABLE,
    AffordanceFlag.CRAFTABLE: AffordanceBit.CRAFTABLE,
    AffordanceFlag.FORAGEABLE: AffordanceBit.FORAGEABLE,
    AffordanceFlag.HUNTABLE: AffordanceBit.HUNTABLE,
    AffordanceFlag.MINEABLE: AffordanceBit.MINEABLE,
    AffordanceFlag.WALKABLE_SLOW: AffordanceBit.WALKABLE_SLOW,
    AffordanceFlag.CLIMBABLE_HARD: AffordanceBit.CLIMBABLE_HARD,
    AffordanceFlag.SWIMMABLE_PARTIAL: AffordanceBit.SWIMMABLE_PARTIAL,
    AffordanceFlag.SWIMMABLE_EDGE: AffordanceBit.SWIMMABLE_EDGE,
    AffordanceFlag.DEEP_WATER: AffordanceBit.DEEP_WATER,
    AffordanceFlag.DANGEROUS_COLD: AffordanceBit.DANGEROUS_COLD,
    AffordanceFlag.DANGEROUS_HEAT: AffordanceBit.DANGEROUS_HEAT,
    AffordanceFlag.DANGEROUS_FALL: AffordanceBit.DANGEROUS_FALL,
    AffordanceFlag.FARMABLE: AffordanceBit.FARMABLE,
    AffordanceFlag.DARK: AffordanceBit.DARK,
}

BIT_TO_NAME: dict[AffordanceBit, str] = {bit: bit.name for bit in AffordanceBit}

BIOME_AFFORDANCE_MAP: dict[BiomeType, int] = {
    BiomeType.OCEAN: AFFORDANCE_MASKS[AffordanceBit.SWIMMABLE]
    | AFFORDANCE_MASKS[AffordanceBit.DEEP_WATER],
    BiomeType.BEACH: AFFORDANCE_MASKS[AffordanceBit.WALKABLE]
    | AFFORDANCE_MASKS[AffordanceBit.SWIMMABLE_EDGE],
    BiomeType.PLAINS: AFFORDANCE_MASKS[AffordanceBit.WALKABLE]
    | AFFORDANCE_MASKS[AffordanceBit.FARMABLE],
    BiomeType.FOREST: AFFORDANCE_MASKS[AffordanceBit.WALKABLE]
    | AFFORDANCE_MASKS[AffordanceBit.FORAGEABLE]
    | AFFORDANCE_MASKS[AffordanceBit.HUNTABLE],
    BiomeType.JUNGLE: AFFORDANCE_MASKS[AffordanceBit.WALKABLE_SLOW]
    | AFFORDANCE_MASKS[AffordanceBit.FORAGEABLE]
    | AFFORDANCE_MASKS[AffordanceBit.DANGEROUS_POISON],
    BiomeType.SWAMP: AFFORDANCE_MASKS[AffordanceBit.WALKABLE_SLOW]
    | AFFORDANCE_MASKS[AffordanceBit.SWIMMABLE_PARTIAL]
    | AFFORDANCE_MASKS[AffordanceBit.DANGEROUS_POISON],
    BiomeType.DESERT: AFFORDANCE_MASKS[AffordanceBit.WALKABLE]
    | AFFORDANCE_MASKS[AffordanceBit.DANGEROUS_HEAT],
    BiomeType.SAVANNA: AFFORDANCE_MASKS[AffordanceBit.WALKABLE]
    | AFFORDANCE_MASKS[AffordanceBit.HUNTABLE],
    BiomeType.TAIGA: AFFORDANCE_MASKS[AffordanceBit.WALKABLE]
    | AFFORDANCE_MASKS[AffordanceBit.DANGEROUS_COLD],
    BiomeType.MOUNTAINS: AFFORDANCE_MASKS[AffordanceBit.CLIMBABLE]
    | AFFORDANCE_MASKS[AffordanceBit.DANGEROUS_FALL],
    BiomeType.SNOW: AFFORDANCE_MASKS[AffordanceBit.CLIMBABLE_HARD]
    | AFFORDANCE_MASKS[AffordanceBit.DANGEROUS_COLD],
    BiomeType.CAVE: AFFORDANCE_MASKS[AffordanceBit.WALKABLE]
    | AFFORDANCE_MASKS[AffordanceBit.MINEABLE]
    | AFFORDANCE_MASKS[AffordanceBit.DARK],
    BiomeType.RIVER: AFFORDANCE_MASKS[AffordanceBit.SWIMMABLE]
    | AFFORDANCE_MASKS[AffordanceBit.WATER_SOURCE],
    BiomeType.LAKE: AFFORDANCE_MASKS[AffordanceBit.SWIMMABLE]
    | AFFORDANCE_MASKS[AffordanceBit.WATER_SOURCE],
    BiomeType.SKY: AFFORDANCE_MASKS[AffordanceBit.FLYABLE]
    | AFFORDANCE_MASKS[AffordanceBit.DANGEROUS_FALL],
}

STRUCTURE_AFFORDANCE_MAP: dict[StructureType, int] = {
    StructureType.BUILDING: AFFORDANCE_MASKS[AffordanceBit.SHELTER]
    | AFFORDANCE_MASKS[AffordanceBit.SLEEPABLE]
    | AFFORDANCE_MASKS[AffordanceBit.INTERACTIVE],
    StructureType.RUIN: AFFORDANCE_MASKS[AffordanceBit.HIDING_SPOT]
    | AFFORDANCE_MASKS[AffordanceBit.VANTAGE_POINT],
    StructureType.NATURAL: AFFORDANCE_MASKS[AffordanceBit.CLIMBABLE]
    | AFFORDANCE_MASKS[AffordanceBit.FORAGEABLE],
    StructureType.MONUMENT: AFFORDANCE_MASKS[AffordanceBit.INTERACTIVE]
    | AFFORDANCE_MASKS[AffordanceBit.VANTAGE_POINT],
    StructureType.INFRASTRUCTURE: AFFORDANCE_MASKS[AffordanceBit.WALKABLE]
    | AFFORDANCE_MASKS[AffordanceBit.INTERACTIVE],
}


class BlendOperation:
    """Affordance blending operations per TDD-4-PCG.md Section 5.3."""

    MIN = "MIN"
    ADD = "ADD"
    OVERRIDE = "OVERRIDE"
    MAX = "MAX"
    XOR = "XOR"


class AffordanceCalculator:
    """Calculator for terrain and structure affordances with 32-bit bitmask support."""

    def __init__(self) -> None:
        self._biome_map = BIOME_AFFORDANCE_MAP
        self._structure_map = STRUCTURE_AFFORDANCE_MAP

    def calculate_affordances(
        self,
        terrain: TerrainData,
        structures: list[StructurePlacement],
    ) -> AffordanceLayers:
        """Calculate affordance layers from terrain data and structure placements."""
        height = len(terrain.heightmap)
        width = len(terrain.heightmap[0]) if height > 0 else 0

        affordance_map: list[list[int]] = []
        for y in range(height):
            row: list[int] = []
            for x in range(width):
                biome_idx = terrain.biome_map[y][x]
                biome_type = (
                    list(BiomeType)[biome_idx]
                    if biome_idx < len(BiomeType)
                    else BiomeType.PLAINS
                )
                base_affordance = self._biome_map.get(biome_type, 0)
                row.append(base_affordance)
            affordance_map.append(row)

        for structure in structures:
            sx = int(structure.position.x)
            sy = int(structure.position.z)
            if 0 <= sx < width and 0 <= sy < height:
                struct_affordance = self._structure_map.get(structure.type, 0)
                current = affordance_map[sy][sx]
                affordance_map[sy][sx] = self.blend_layers(
                    current, struct_affordance, BlendOperation.ADD
                )

        legend = self._build_legend(affordance_map)

        return AffordanceLayers(map=affordance_map, legend=legend)

    def blend_layers(self, base: int, overlay: int, operation: str) -> int:
        """Blend two affordance bitmasks using specified operation."""
        if operation == BlendOperation.MIN:
            return base & overlay
        elif operation == BlendOperation.ADD:
            result = base | overlay
            return min(result, 0x7FFFFFFF)
        elif operation == BlendOperation.OVERRIDE:
            return overlay
        elif operation == BlendOperation.MAX:
            return base | overlay
        elif operation == BlendOperation.XOR:
            return base ^ overlay
        else:
            return base | overlay

    def get_affordance_description(self, bitmask: int) -> list[str]:
        """Return human-readable list of affordance flag names from bitmask."""
        descriptions: list[str] = []
        for bit in AffordanceBit:
            if bit == AffordanceBit.RESERVED:
                continue
            mask = AFFORDANCE_MASKS[bit]
            if bitmask & mask:
                descriptions.append(BIT_TO_NAME[bit])
        return descriptions

    def has_affordance(self, bitmask: int, flag: AffordanceFlag) -> bool:
        """Check if bitmask contains specified affordance flag."""
        bit = FLAG_TO_BIT.get(flag)
        if bit is None:
            return False
        mask = AFFORDANCE_MASKS[bit]
        return (bitmask & mask) != 0

    def add_affordance(self, bitmask: int, flag: AffordanceFlag) -> int:
        """Add affordance flag to bitmask and return new bitmask."""
        bit = FLAG_TO_BIT.get(flag)
        if bit is None:
            return bitmask
        mask = AFFORDANCE_MASKS[bit]
        return bitmask | mask

    def remove_affordance(self, bitmask: int, flag: AffordanceFlag) -> int:
        """Remove affordance flag from bitmask and return new bitmask."""
        bit = FLAG_TO_BIT.get(flag)
        if bit is None:
            return bitmask
        mask = AFFORDANCE_MASKS[bit]
        return bitmask & ~mask

    def _build_legend(self, affordance_map: list[list[int]]) -> dict[str, Any]:
        """Build legend dictionary from affordance map."""
        unique_values: set[int] = set()
        for row in affordance_map:
            unique_values.update(row)

        legend: dict[str, Any] = {
            "affordance_names": {
                bit.name: AFFORDANCE_MASKS[bit]
                for bit in AffordanceBit
                if bit != AffordanceBit.RESERVED
            },
            "unique_values": list(unique_values),
            "blend_operations": [
                BlendOperation.MIN,
                BlendOperation.ADD,
                BlendOperation.OVERRIDE,
                BlendOperation.MAX,
                BlendOperation.XOR,
            ],
        }
        return legend
