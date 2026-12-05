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
from importlib import import_module
import json
import math
import os
import sys
from dataclasses import dataclass
from random import Random
from typing import Any
from typing import Callable
from typing import Mapping
from typing import Sequence
from typing import TypedDict
from typing import cast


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


@dataclass(frozen=True)
class TripleExtractionResult:
    """Structured triple extraction output with provenance."""

    triples: tuple[OROTriple, ...]
    extraction_mode: str
    fallback_used: bool = False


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

PCG_EXTRACTION_MODE_DETERMINISTIC = "deterministic"
PCG_EXTRACTION_MODE_LITELLM = "litellm"
PCG_PROVIDER_DETERMINISTIC = "deterministic"
PCG_PROVIDER_LITELLM = "litellm"
ENV_PCG_PROVIDER = "WORLD_KERNEL_PCG_PROVIDER"
ENV_PCG_MODEL = "WORLD_KERNEL_PCG_MODEL"
ENV_PCG_DEBUG = "WORLD_KERNEL_PCG_DEBUG"
ENV_INFERENCE_PROVIDER = "WORLD_KERNEL_INFERENCE_PROVIDER"
ENV_INFERENCE_MODEL = "WORLD_KERNEL_INFERENCE_MODEL"


@dataclass(frozen=True)
class PCGExtractionConfig:
    provider: str = PCG_PROVIDER_DETERMINISTIC
    model: str = ""
    debug: bool = False

    @classmethod
    def from_env(
        cls, environment: Mapping[str, str] | None = None
    ) -> PCGExtractionConfig:
        source = os.environ if environment is None else environment
        provider = source.get(
            ENV_PCG_PROVIDER,
            source.get(ENV_INFERENCE_PROVIDER, PCG_PROVIDER_DETERMINISTIC),
        )
        model = source.get(ENV_PCG_MODEL, source.get(ENV_INFERENCE_MODEL, ""))
        debug_raw = source.get(ENV_PCG_DEBUG, "")
        normalized_provider = provider.strip().lower()
        if normalized_provider in {"", "stub", "local"}:
            normalized_provider = PCG_PROVIDER_DETERMINISTIC
        return cls(
            provider=normalized_provider,
            model=model.strip(),
            debug=debug_raw.strip().lower() in {"1", "true", "yes", "on"},
        )

    @property
    def litellm_enabled(self) -> bool:
        return self.provider == PCG_PROVIDER_LITELLM and bool(self.model)


class PCGExtractionConfigurationError(RuntimeError):
    pass


class PCGExtractionError(RuntimeError):
    pass


class LiteLLMTriplePayload(TypedDict):
    subject: str
    relation: str
    object: str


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


class DeterministicTripleExtractor:
    def extract(self, text: str) -> TripleExtractionResult:
        return TripleExtractionResult(
            triples=tuple(extract_triples(text)),
            extraction_mode=PCG_EXTRACTION_MODE_DETERMINISTIC,
            fallback_used=False,
        )


class LiteLLMTripleExtractor:
    def __init__(
        self,
        model: str,
        *,
        debug: bool = False,
        completion_fn: Callable[..., Any] | None = None,
    ) -> None:
        normalized_model = model.strip()
        if not normalized_model:
            raise PCGExtractionConfigurationError(
                "PCG LiteLLM model must be configured"
            )
        if completion_fn is None:
            try:
                litellm_module = import_module("litellm")
            except ImportError as error:
                raise PCGExtractionConfigurationError(
                    "LiteLLM is not available"
                ) from error
            try:
                setattr(litellm_module, "suppress_debug_info", True)
            except Exception:
                pass
            try:
                setattr(litellm_module, "set_verbose", False)
            except Exception:
                pass
            try:
                setattr(litellm_module, "drop_params", True)
            except Exception:
                pass
            completion_fn = cast(
                Callable[..., Any], getattr(litellm_module, "completion")
            )
        self.model = normalized_model
        self.debug = debug
        self._completion_fn = completion_fn

    def extract(self, text: str) -> TripleExtractionResult:
        try:
            response = self._completion_fn(
                model=self.model,
                temperature=0,
                max_tokens=300,
                thinking={"type": "disabled"},
                messages=_build_litellm_messages(text),
            )
            content = _extract_litellm_content(response)
            _pcg_debug_log(
                self.debug,
                "litellm raw content",
                {
                    "model": self.model,
                    "content_preview": _truncate_debug_text(content),
                },
            )
            triples = _parse_litellm_triples(content)
            _pcg_debug_log(
                self.debug,
                "litellm parsed triples",
                {
                    "count": len(triples),
                    "triples": [triple.to_dict() for triple in triples],
                },
            )
        except PCGExtractionError as error:
            _pcg_debug_log(
                self.debug,
                "litellm extraction error",
                {
                    "model": self.model,
                    "error_type": type(error).__name__,
                    "error": str(error),
                    "narrative_preview": _truncate_debug_text(text),
                },
            )
            raise
        except Exception as error:
            _pcg_debug_log(
                self.debug,
                "litellm unexpected error",
                {
                    "model": self.model,
                    "error_type": type(error).__name__,
                    "error": str(error),
                },
            )
            raise PCGExtractionError(str(error)) from error
        return TripleExtractionResult(
            triples=tuple(triples),
            extraction_mode=PCG_EXTRACTION_MODE_LITELLM,
            fallback_used=False,
        )


class PrimaryFallbackTripleExtractor:
    def __init__(
        self,
        primary: LiteLLMTripleExtractor,
        fallback: DeterministicTripleExtractor | None = None,
    ) -> None:
        self.primary = primary
        self.fallback = DeterministicTripleExtractor() if fallback is None else fallback

    def extract(self, text: str) -> TripleExtractionResult:
        try:
            return self.primary.extract(text)
        except Exception as error:
            print(
                f"[PCG LiteLLM fallback] {type(error).__name__}: {error}",
                file=sys.stderr,
            )
            fallback_result = self.fallback.extract(text)
            return TripleExtractionResult(
                triples=fallback_result.triples,
                extraction_mode=fallback_result.extraction_mode,
                fallback_used=True,
            )


def build_triple_extractor(
    config: PCGExtractionConfig | None = None,
    completion_fn: Callable[..., Any] | None = None,
) -> DeterministicTripleExtractor | PrimaryFallbackTripleExtractor:
    resolved_config = config or PCGExtractionConfig.from_env()
    fallback = DeterministicTripleExtractor()
    if not resolved_config.litellm_enabled:
        return fallback
    try:
        primary = LiteLLMTripleExtractor(
            model=resolved_config.model,
            debug=resolved_config.debug,
            completion_fn=completion_fn,
        )
    except PCGExtractionConfigurationError:
        return fallback
    return PrimaryFallbackTripleExtractor(primary=primary, fallback=fallback)


def extract_triples_with_inference(
    text: str,
    *,
    config: PCGExtractionConfig | None = None,
    environment: Mapping[str, str] | None = None,
    completion_fn: Callable[..., Any] | None = None,
) -> TripleExtractionResult:
    resolved_config = config or PCGExtractionConfig.from_env(environment)
    return build_triple_extractor(
        config=resolved_config,
        completion_fn=completion_fn,
    ).extract(text)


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
    secondary: list[str] = []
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
    extraction_mode: str = PCG_EXTRACTION_MODE_DETERMINISTIC
    extraction_fallback_used: bool = False

    def to_dict(self) -> dict[str, object]:
        return {
            "width": self.width,
            "height": self.height,
            "tiles": [list(row) for row in self.tiles],
            "parameters": self.parameters.to_dict(),
            "triples": [t.to_dict() for t in self.triples],
            "seed": self.seed,
            "extraction_mode": self.extraction_mode,
            "extraction_fallback_used": self.extraction_fallback_used,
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
    environment: Mapping[str, str] | None = None,
    extraction_config: PCGExtractionConfig | None = None,
    completion_fn: Callable[..., Any] | None = None,
) -> GeneratedTilemap:
    """Full pipeline: narrative text → O-R-O triples → parameters → tilemap."""
    if seed is None:
        seed = int(hashlib.md5(narrative.encode()).hexdigest()[:8], 16)
    extraction = extract_triples_with_inference(
        narrative,
        config=extraction_config,
        environment=environment,
        completion_fn=completion_fn,
    )
    parameters = triples_to_parameters(list(extraction.triples))
    tilemap = generate_tilemap(
        parameters,
        extraction.triples,
        width=width,
        height=height,
        seed=seed,
    )
    return GeneratedTilemap(
        width=tilemap.width,
        height=tilemap.height,
        tiles=tilemap.tiles,
        parameters=tilemap.parameters,
        triples=tilemap.triples,
        seed=tilemap.seed,
        extraction_mode=extraction.extraction_mode,
        extraction_fallback_used=extraction.fallback_used,
    )


def _build_litellm_messages(text: str) -> list[dict[str, str]]:
    system_prompt = (
        "Extract spatial Object-Relation-Object triples from the narrative. "
        "Return JSON only as an array of objects with keys subject, relation, object. "
        "Use canonical objects from the supplied vocabulary and canonical relations only. "
        "Omit uncertain triples instead of guessing."
    )
    payload: dict[str, Any] = {
        "narrative": text,
        "allowed_relations": sorted(SPATIAL_RELATIONS),
        "allowed_objects": sorted(set(OBJECT_VOCABULARY.values())),
    }
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": json.dumps(payload)},
    ]


def _extract_litellm_content(response: Any) -> str:
    if isinstance(response, dict):
        response_dict = cast(dict[str, Any], response)
        choices = cast(list[dict[str, Any]], response_dict.get("choices", []))
        if not choices:
            raise PCGExtractionError("LiteLLM returned no choices for PCG extraction")
        message = cast(dict[str, Any], choices[0].get("message", {}))
        content = message.get("content", "")
        if isinstance(content, list):
            content_parts = cast(list[Any], content)
            content = "".join(_stringify_content_part(part) for part in content_parts)
        normalized_content = str(content).strip()
        if not normalized_content:
            raise PCGExtractionError("LiteLLM returned empty PCG extraction content")
        return normalized_content
    response_choices = getattr(response, "choices", None)
    if not response_choices:
        raise PCGExtractionError("LiteLLM returned no choices for PCG extraction")
    message_obj = getattr(response_choices[0], "message", None)
    if message_obj is None:
        raise PCGExtractionError("LiteLLM returned no message for PCG extraction")
    content = getattr(message_obj, "content", "")
    if isinstance(content, list):
        content_parts = cast(list[Any], content)
        content = "".join(_stringify_content_part(part) for part in content_parts)
    normalized_content = str(content).strip()
    if not normalized_content:
        raise PCGExtractionError("LiteLLM returned empty PCG extraction content")
    return normalized_content


def _parse_litellm_triples(content: str) -> list[OROTriple]:
    normalized_content = _coerce_json_array_text(content)
    try:
        parsed = json.loads(normalized_content)
    except json.JSONDecodeError as error:
        raise PCGExtractionError("LiteLLM PCG response was not valid JSON") from error
    if not isinstance(parsed, list):
        raise PCGExtractionError("LiteLLM PCG response must be a JSON array")
    parsed_list = cast(list[Any], parsed)
    triples: list[OROTriple] = []
    seen: set[tuple[str, str, str]] = set()
    for item in parsed_list:
        if not isinstance(item, dict):
            raise PCGExtractionError("Each PCG triple must be a JSON object")
        payload = cast(LiteLLMTriplePayload, item)
        triple = _normalize_llm_triple(payload)
        key = (triple.subject, triple.relation, triple.object_)
        if key not in seen:
            seen.add(key)
            triples.append(triple)
    return triples


def _normalize_llm_triple(payload: LiteLLMTriplePayload) -> OROTriple:
    subject = _normalize_object_name(str(payload.get("subject", "")))
    relation = _normalize_relation_name(str(payload.get("relation", "")))
    object_name = _normalize_object_name(str(payload.get("object", "")))
    if not subject or not relation or not object_name:
        raise PCGExtractionError("LiteLLM PCG response omitted required triple fields")
    return OROTriple(subject=subject, relation=relation, object_=object_name)


def _normalize_object_name(value: str) -> str:
    normalized = value.strip().lower().replace("-", " ")
    canonical = OBJECT_VOCABULARY.get(normalized)
    if canonical is not None:
        return canonical
    if normalized in OBJECT_TO_TILE:
        return normalized
    if not normalized:
        raise PCGExtractionError("LiteLLM PCG response omitted object content")
    return normalized


def _normalize_relation_name(value: str) -> str:
    normalized = value.strip().lower().replace("-", "_")
    if normalized in SPATIAL_RELATIONS:
        return normalized
    relation_lookup_key = normalized.replace("_", " ")
    canonical = RELATION_VOCABULARY.get(relation_lookup_key)
    if canonical is not None:
        return canonical
    if not normalized:
        raise PCGExtractionError("LiteLLM PCG response omitted relation content")
    return normalized


def _coerce_json_array_text(content: str) -> str:
    stripped = content.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`")
        if stripped.lower().startswith("json"):
            stripped = stripped[4:]
        stripped = stripped.strip()
    start = stripped.find("[")
    end = stripped.rfind("]")
    if start == -1 or end == -1 or end < start:
        raise PCGExtractionError("LiteLLM PCG response did not contain a JSON array")
    return stripped[start : end + 1]


def _stringify_content_part(part: Any) -> str:
    if isinstance(part, dict):
        return str(cast(dict[str, Any], part).get("text", ""))
    text = getattr(part, "text", None)
    if text is not None:
        return str(text)
    return str(part)


def _pcg_debug_log(enabled: bool, event: str, payload: dict[str, Any]) -> None:
    if not enabled:
        return
    print(
        f"[PCG debug] {event}: {json.dumps(payload, ensure_ascii=False)}",
        file=sys.stderr,
    )


def _truncate_debug_text(text: str, limit: int = 600) -> str:
    normalized = text.strip()
    if len(normalized) <= limit:
        return normalized
    return f"{normalized[:limit]}…"
