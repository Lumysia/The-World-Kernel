"""Narrative-to-Scene PCG pipeline.

Implements the Text-to-Parameter approach described in the project
methodology: extract Object-Relation-Object (O-R-O) triples from
narrative text and map them to deterministic tilemap parameters.

The pipeline has three stages:
  1. Extract O-R-O spatial predicates from a narrative description.
  2. Map predicates to biome parameters and placement constraints.
  3. Generate a 2D tilemap using Cellular Automata and Perlin-like noise.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from random import Random
from typing import Sequence


# ---------------------------------------------------------------------------
# Stage 1: O-R-O triple extraction (deterministic keyword-based parser)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class OROTriple:
    """Object-Relation-Object spatial predicate."""

    subject: str
    relation: str
    object_: str

    def to_dict(self) -> dict[str, str]:
        return {
            "subject": self.subject,
            "relation": self.relation,
            "object": self.object_,
        }


# Recognized spatial relations
SPATIAL_RELATIONS = {
    "in",
    "near",
    "beside",
    "around",
    "within",
    "north_of",
    "south_of",
    "east_of",
    "west_of",
    "above",
    "below",
    "between",
    "along",
    "at",
    "surrounded_by",
    "adjacent_to",
    "center_of",
    "edge_of",
    "overlooking",
}

# Object keywords → canonical object names
OBJECT_VOCABULARY: dict[str, str] = {
    # terrain
    "ruins": "ruins",
    "ruin": "ruins",
    "marsh": "marsh",
    "swamp": "marsh",
    "bog": "marsh",
    "wetland": "marsh",
    "forest": "forest",
    "woods": "forest",
    "grove": "forest",
    "trees": "forest",
    "river": "river",
    "stream": "river",
    "creek": "river",
    "lake": "lake",
    "pond": "lake",
    "mountain": "mountain",
    "hill": "mountain",
    "peak": "mountain",
    "ridge": "mountain",
    "desert": "desert",
    "dunes": "desert",
    "wasteland": "desert",
    "plains": "plains",
    "meadow": "plains",
    "grassland": "plains",
    "field": "plains",
    "village": "village",
    "town": "village",
    "settlement": "village",
    "hamlet": "village",
    "castle": "castle",
    "fortress": "castle",
    "citadel": "castle",
    "keep": "castle",
    "temple": "temple",
    "shrine": "temple",
    "chapel": "temple",
    "sanctuary": "temple",
    "cave": "cave",
    "cavern": "cave",
    "grotto": "cave",
    "road": "road",
    "path": "road",
    "trail": "road",
    "bridge": "bridge",
    "crossing": "bridge",
    "tower": "tower",
    "watchtower": "tower",
    "spire": "tower",
    "mine": "mine",
    "quarry": "mine",
    "garden": "garden",
    "orchard": "garden",
    "plaza": "plaza",
    "square": "plaza",
    "courtyard": "plaza",
    "gate": "gate",
    "wall": "gate",
    "rampart": "gate",
    "port": "port",
    "dock": "port",
    "harbor": "port",
    "wharf": "port",
    "cliff": "cliff",
    "bluff": "cliff",
    "escarpment": "cliff",
    "volcano": "volcano",
    "crater": "volcano",
    "oasis": "oasis",
    "graveyard": "graveyard",
    "cemetery": "graveyard",
    "tomb": "graveyard",
    "camp": "camp",
    "encampment": "camp",
    "forge": "forge",
    "smithy": "forge",
    "tavern": "tavern",
    "inn": "tavern",
    "market": "market",
    "bazaar": "market",
    "farm": "farm",
    "farmland": "farm",
}

# Relation keywords → canonical relation
RELATION_VOCABULARY: dict[str, str] = {
    "in": "in",
    "within": "in",
    "inside": "in",
    "amidst": "in",
    "near": "near",
    "beside": "near",
    "next to": "near",
    "close to": "near",
    "by": "near",
    "alongside": "near",
    "around": "around",
    "surrounding": "around",
    "encircling": "around",
    "surrounded by": "surrounded_by",
    "surrounded": "surrounded_by",
    "north of": "north_of",
    "north": "north_of",
    "south of": "south_of",
    "south": "south_of",
    "east of": "east_of",
    "east": "east_of",
    "west of": "west_of",
    "west": "west_of",
    "between": "between",
    "along": "along",
    "at": "at",
    "on": "at",
    "overlooking": "overlooking",
    "above": "overlooking",
    "below": "below",
    "beneath": "below",
    "under": "below",
    "center of": "center_of",
    "middle of": "center_of",
    "heart of": "center_of",
    "edge of": "edge_of",
    "border of": "edge_of",
    "outskirts of": "edge_of",
    "adjacent to": "adjacent_to",
    "adjacent": "adjacent_to",
}


def extract_triples(text: str) -> list[OROTriple]:
    """Extract O-R-O triples from narrative text using keyword matching.

    This is a deterministic parser that identifies spatial relationships
    between recognized objects. For a production system, this would be
    replaced with an LLM-based extraction step.
    """
    text_lower = text.lower()
    words = text_lower.split()
    triples: list[OROTriple] = []

    # Find all recognized objects and their positions
    found_objects: list[tuple[int, str]] = []
    for i, word in enumerate(words):
        cleaned = word.strip(".,;:!?\"'()[]")
        if cleaned in OBJECT_VOCABULARY:
            found_objects.append((i, OBJECT_VOCABULARY[cleaned]))

    # Find relations between adjacent object mentions
    for idx in range(len(found_objects) - 1):
        pos_a, obj_a = found_objects[idx]
        pos_b, obj_b = found_objects[idx + 1]
        between_words = " ".join(words[pos_a + 1 : pos_b])

        relation = _match_relation(between_words)
        if relation is not None:
            triples.append(OROTriple(subject=obj_a, relation=relation, object_=obj_b))

    # Deduplicate
    seen: set[tuple[str, str, str]] = set()
    unique: list[OROTriple] = []
    for triple in triples:
        key = (triple.subject, triple.relation, triple.object_)
        if key not in seen:
            seen.add(key)
            unique.append(triple)

    return unique


def _match_relation(text: str) -> str | None:
    """Match a text fragment to a canonical relation."""
    text = text.strip()
    # Try multi-word matches first (longest match)
    for phrase in sorted(RELATION_VOCABULARY.keys(), key=len, reverse=True):
        if phrase in text:
            return RELATION_VOCABULARY[phrase]
    return None


# ---------------------------------------------------------------------------
# Stage 2: Triple-to-parameter mapping
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BiomeParameters:
    """Tilemap generation parameters derived from narrative triples."""

    primary_biome: str
    secondary_biomes: tuple[str, ...]
    feature_placements: tuple[FeaturePlacement, ...]
    density: float  # 0.0 – 1.0, how packed with features
    water_level: float  # 0.0 – 1.0
    elevation_bias: float  # -1.0 (low) to 1.0 (high)

    def to_dict(self) -> dict[str, object]:
        return {
            "primary_biome": self.primary_biome,
            "secondary_biomes": list(self.secondary_biomes),
            "feature_placements": [f.to_dict() for f in self.feature_placements],
            "density": self.density,
            "water_level": self.water_level,
            "elevation_bias": self.elevation_bias,
        }


@dataclass(frozen=True)
class FeaturePlacement:
    """A positioned feature constraint from an O-R-O triple."""

    feature: str
    zone: str  # center, north, south, east, west, edge, scattered
    anchor_feature: str  # what it's relative to
    source_triple: OROTriple

    def to_dict(self) -> dict[str, object]:
        return {
            "feature": self.feature,
            "zone": self.zone,
            "anchor_feature": self.anchor_feature,
            "source_triple": self.source_triple.to_dict(),
        }


# Object → tile type mapping
OBJECT_TO_TILE: dict[str, str] = {
    "ruins": "ruins",
    "marsh": "marsh",
    "forest": "forest",
    "river": "water",
    "lake": "water",
    "mountain": "mountain",
    "desert": "sand",
    "plains": "grass",
    "village": "village",
    "castle": "stone",
    "temple": "temple",
    "cave": "cave",
    "road": "path",
    "bridge": "bridge",
    "tower": "tower",
    "mine": "cave",
    "garden": "garden",
    "plaza": "plaza",
    "gate": "gate",
    "port": "port",
    "cliff": "cliff",
    "volcano": "lava",
    "oasis": "oasis",
    "graveyard": "graveyard",
    "camp": "camp",
    "forge": "forge",
    "tavern": "tavern",
    "market": "market",
    "farm": "farm",
}

# Relation → zone mapping
RELATION_TO_ZONE: dict[str, str] = {
    "in": "center",
    "near": "adjacent",
    "around": "surrounding",
    "surrounded_by": "center",  # subject is center, surrounded by object
    "north_of": "south",  # subject is south of object → placed south
    "south_of": "north",
    "east_of": "west",
    "west_of": "east",
    "between": "center",
    "along": "scattered",
    "at": "center",
    "overlooking": "north",
    "below": "south",
    "center_of": "center",
    "edge_of": "edge",
    "adjacent_to": "adjacent",
}

# Objects that imply water presence
WATER_OBJECTS = {"marsh", "river", "lake", "port", "oasis"}
# Objects that imply high elevation
HIGH_ELEVATION_OBJECTS = {"mountain", "tower", "castle", "cliff", "volcano"}
# Objects that imply dense coverage
DENSE_OBJECTS = {"forest", "marsh", "village", "ruins"}


def triples_to_parameters(
    triples: list[OROTriple],
    *,
    default_biome: str = "grass",
) -> BiomeParameters:
    """Convert O-R-O triples into tilemap generation parameters."""
    if not triples:
        return BiomeParameters(
            primary_biome=default_biome,
            secondary_biomes=(),
            feature_placements=(),
            density=0.3,
            water_level=0.1,
            elevation_bias=0.0,
        )

    # Count object frequencies to determine primary biome
    object_counts: dict[str, int] = {}
    all_objects: set[str] = set()
    for triple in triples:
        all_objects.add(triple.subject)
        all_objects.add(triple.object_)
        object_counts[triple.subject] = object_counts.get(triple.subject, 0) + 1
        object_counts[triple.object_] = object_counts.get(triple.object_, 0) + 1

    # Primary biome = most frequent object's tile type
    sorted_objects = sorted(
        object_counts.items(), key=lambda item: item[1], reverse=True
    )
    primary_obj = sorted_objects[0][0]
    primary_biome = OBJECT_TO_TILE.get(primary_obj, default_biome)

    # Secondary biomes from remaining objects
    secondary = []
    for obj, _ in sorted_objects[1:]:
        tile = OBJECT_TO_TILE.get(obj)
        if tile and tile != primary_biome and tile not in secondary:
            secondary.append(tile)

    # Build feature placements
    placements: list[FeaturePlacement] = []
    for triple in triples:
        zone = RELATION_TO_ZONE.get(triple.relation, "scattered")
        feature_tile = OBJECT_TO_TILE.get(triple.subject, triple.subject)
        anchor_tile = OBJECT_TO_TILE.get(triple.object_, triple.object_)
        placements.append(
            FeaturePlacement(
                feature=feature_tile,
                zone=zone,
                anchor_feature=anchor_tile,
                source_triple=triple,
            )
        )

    # Compute aggregate parameters
    water_level = 0.1
    if all_objects & WATER_OBJECTS:
        water_level = 0.2 + 0.15 * len(all_objects & WATER_OBJECTS)
    water_level = min(water_level, 0.6)

    elevation_bias = 0.0
    if all_objects & HIGH_ELEVATION_OBJECTS:
        elevation_bias = 0.2 * len(all_objects & HIGH_ELEVATION_OBJECTS)
    elevation_bias = min(elevation_bias, 0.8)

    density = 0.3 + 0.1 * len(all_objects & DENSE_OBJECTS)
    density = min(density, 0.7)

    return BiomeParameters(
        primary_biome=primary_biome,
        secondary_biomes=tuple(secondary),
        feature_placements=tuple(placements),
        density=density,
        water_level=water_level,
        elevation_bias=elevation_bias,
    )


# ---------------------------------------------------------------------------
# Stage 3: Tilemap generation (Cellular Automata + value noise)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GeneratedTilemap:
    """A generated 2D tilemap with provenance metadata."""

    width: int
    height: int
    tiles: tuple[tuple[str, ...], ...]  # rows of tile types
    parameters: BiomeParameters
    triples: tuple[OROTriple, ...]
    seed: int

    def to_dict(self) -> dict[str, object]:
        return {
            "width": self.width,
            "height": self.height,
            "tiles": [list(row) for row in self.tiles],
            "parameters": self.parameters.to_dict(),
            "triples": [t.to_dict() for t in self.triples],
            "seed": self.seed,
        }


def _value_noise_2d(x: int, y: int, seed: int) -> float:
    """Simple value noise using hash-based pseudo-random values."""
    h = hashlib.md5(f"{seed}:{x}:{y}".encode()).hexdigest()
    return int(h[:8], 16) / 0xFFFFFFFF


def _smooth_noise(x: int, y: int, seed: int, scale: int = 4) -> float:
    """Smoothed value noise for more natural terrain."""
    sx = x / max(scale, 1)
    sy = y / max(scale, 1)
    ix, iy = int(sx), int(sy)
    fx, fy = sx - ix, sy - iy

    v00 = _value_noise_2d(ix, iy, seed)
    v10 = _value_noise_2d(ix + 1, iy, seed)
    v01 = _value_noise_2d(ix, iy + 1, seed)
    v11 = _value_noise_2d(ix + 1, iy + 1, seed)

    top = v00 * (1 - fx) + v10 * fx
    bottom = v01 * (1 - fx) + v11 * fx
    return top * (1 - fy) + bottom * fy


def _zone_position(
    zone: str,
    width: int,
    height: int,
    rng: Random,
) -> tuple[int, int]:
    """Map a zone name to a tile position."""
    cx, cy = width // 2, height // 2
    margin = 2
    match zone:
        case "center":
            return (cx + rng.randint(-1, 1), cy + rng.randint(-1, 1))
        case "north":
            return (cx + rng.randint(-2, 2), rng.randint(margin, height // 4))
        case "south":
            return (
                cx + rng.randint(-2, 2),
                rng.randint(3 * height // 4, height - margin - 1),
            )
        case "east":
            return (
                rng.randint(3 * width // 4, width - margin - 1),
                cy + rng.randint(-2, 2),
            )
        case "west":
            return (rng.randint(margin, width // 4), cy + rng.randint(-2, 2))
        case "edge":
            side = rng.choice(["n", "s", "e", "w"])
            if side == "n":
                return (rng.randint(margin, width - margin - 1), margin)
            if side == "s":
                return (rng.randint(margin, width - margin - 1), height - margin - 1)
            if side == "e":
                return (width - margin - 1, rng.randint(margin, height - margin - 1))
            return (margin, rng.randint(margin, height - margin - 1))
        case "adjacent":
            offset = rng.choice([(2, 0), (-2, 0), (0, 2), (0, -2)])
            return (
                max(margin, min(cx + offset[0], width - margin - 1)),
                max(margin, min(cy + offset[1], height - margin - 1)),
            )
        case "surrounding":
            angle = rng.uniform(0, 2 * math.pi)
            r = min(width, height) // 3
            return (
                max(margin, min(int(cx + r * math.cos(angle)), width - margin - 1)),
                max(margin, min(int(cy + r * math.sin(angle)), height - margin - 1)),
            )
        case _:  # scattered
            return (
                rng.randint(margin, width - margin - 1),
                rng.randint(margin, height - margin - 1),
            )


def _cellular_automata_step(
    grid: list[list[str]],
    width: int,
    height: int,
    target_tile: str,
    threshold: int = 4,
) -> list[list[str]]:
    """One step of cellular automata smoothing for a specific tile type."""
    new_grid = [row[:] for row in grid]
    for y in range(1, height - 1):
        for x in range(1, width - 1):
            count = 0
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if grid[y + dy][x + dx] == target_tile:
                        count += 1
            if count >= threshold:
                new_grid[y][x] = target_tile
            elif count <= 1 and grid[y][x] == target_tile:
                new_grid[y][x] = grid[y][x - 1] if x > 0 else "grass"
    return new_grid


def generate_tilemap(
    parameters: BiomeParameters,
    triples: Sequence[OROTriple],
    *,
    width: int = 20,
    height: int = 16,
    seed: int = 42,
) -> GeneratedTilemap:
    """Generate a 2D tilemap from biome parameters and O-R-O triples.

    Uses value noise for base terrain, feature placement from triples,
    and cellular automata for smoothing.
    """
    rng = Random(seed)

    # Step 1: Base layer — fill with primary biome
    grid: list[list[str]] = [[parameters.primary_biome] * width for _ in range(height)]

    # Step 2: Noise-based secondary biome patches
    for biome in parameters.secondary_biomes[:3]:
        biome_seed = seed + hash(biome) % 10000
        threshold = 0.55 - parameters.density * 0.15
        for y in range(height):
            for x in range(width):
                noise = _smooth_noise(x, y, biome_seed, scale=5)
                if noise > threshold:
                    grid[y][x] = biome

    # Step 3: Water generation based on water_level
    if parameters.water_level > 0.15:
        water_seed = seed + 9999
        water_threshold = 1.0 - parameters.water_level
        for y in range(height):
            for x in range(width):
                noise = _smooth_noise(x, y, water_seed, scale=6)
                if noise > water_threshold:
                    grid[y][x] = "water"

    # Step 4: Place features from O-R-O triples
    placed_features: dict[str, tuple[int, int]] = {}
    for placement in parameters.feature_placements:
        # If the anchor feature was already placed, position relative to it
        if placement.anchor_feature in placed_features:
            ax, ay = placed_features[placement.anchor_feature]
            offset = rng.choice([(2, 0), (-2, 0), (0, 2), (0, -2), (1, 1), (-1, -1)])
            fx = max(1, min(ax + offset[0], width - 2))
            fy = max(1, min(ay + offset[1], height - 2))
        else:
            fx, fy = _zone_position(placement.zone, width, height, rng)

        # Place a small cluster (1×1 to 3×3 depending on feature)
        cluster_size = (
            1 if placement.feature in {"bridge", "gate", "tower"} else rng.randint(1, 2)
        )
        for dy in range(-cluster_size, cluster_size + 1):
            for dx in range(-cluster_size, cluster_size + 1):
                px, py = fx + dx, fy + dy
                if 0 <= px < width and 0 <= py < height:
                    if rng.random() < 0.7 or (dx == 0 and dy == 0):
                        grid[py][px] = placement.feature

        placed_features[placement.feature] = (fx, fy)

    # Step 5: Cellular automata smoothing (2 passes)
    all_tile_types = {tile for row in grid for tile in row}
    for tile_type in all_tile_types:
        if tile_type != parameters.primary_biome:
            grid = _cellular_automata_step(grid, width, height, tile_type, threshold=5)

    # Step 6: Ensure edges are natural (border with primary biome or forest)
    edge_tile = "forest" if parameters.primary_biome != "forest" else "mountain"
    for x in range(width):
        if rng.random() < 0.6:
            grid[0][x] = edge_tile
        if rng.random() < 0.6:
            grid[height - 1][x] = edge_tile
    for y in range(height):
        if rng.random() < 0.6:
            grid[y][0] = edge_tile
        if rng.random() < 0.6:
            grid[y][width - 1] = edge_tile

    return GeneratedTilemap(
        width=width,
        height=height,
        tiles=tuple(tuple(row) for row in grid),
        parameters=parameters,
        triples=tuple(triples),
        seed=seed,
    )


# ---------------------------------------------------------------------------
# High-level pipeline
# ---------------------------------------------------------------------------


def narrative_to_tilemap(
    narrative: str,
    *,
    width: int = 20,
    height: int = 16,
    seed: int | None = None,
) -> GeneratedTilemap:
    """Full pipeline: narrative text → O-R-O triples → parameters → tilemap."""
    if seed is None:
        seed = int(hashlib.md5(narrative.encode()).hexdigest()[:8], 16)
    triples = extract_triples(narrative)
    parameters = triples_to_parameters(triples)
    return generate_tilemap(parameters, triples, width=width, height=height, seed=seed)
