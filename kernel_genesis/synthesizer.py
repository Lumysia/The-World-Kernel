# kernel_genesis/synthesizer.py
# World Lore Synthesizer for procedural world generation.
# Implements 6-phase pipeline per TDD-2-Genesis.md Section 6.

from __future__ import annotations

import random
import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, Field

from kernel_genesis.schemas import (
    BiomeType,
    EventEntity,
    EventType,
    FactionEntity,
    ItemEntity,
    LocationEntity,
    NPCEntity,
)

if TYPE_CHECKING:
    from kernel_genesis.inference import LLMEngine
    from kernel_genesis.vectordb import VectorStore


class SynthesisConfig(BaseModel):
    """Configuration parameters for world synthesis."""

    model_config = ConfigDict(from_attributes=True)

    faction_count: int = Field(default=4, ge=2, le=10)
    location_count: int = Field(default=10, ge=1, le=50)
    npc_density: float = Field(default=0.1, ge=0.1, le=1.0)
    history_depth: int = Field(default=100, ge=10, le=500)
    include_magic: bool = Field(default=True)
    tech_level: str = Field(default="medieval", max_length=32)


class WorldState(BaseModel):
    """Complete generated world state container."""

    model_config = ConfigDict(from_attributes=True)

    world_id: uuid.UUID
    seed: int
    factions: list[FactionEntity] = Field(default_factory=list)
    locations: list[LocationEntity] = Field(default_factory=list)
    npcs: list[NPCEntity] = Field(default_factory=list)
    events: list[EventEntity] = Field(default_factory=list)
    items: list[ItemEntity] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: dict[str, Any] = Field(default_factory=dict)


class WorldSynthesizer:
    """Multi-phase world generation engine with coherence validation."""

    def __init__(
        self,
        llm_engine: LLMEngine | None = None,
        vector_store: VectorStore | None = None,
    ) -> None:
        self._llm_engine = llm_engine
        self._vector_store = vector_store
        self._rng: random.Random = random.Random()

    def generate_world(
        self, seed: int, config: dict[str, Any] | None = None
    ) -> WorldState:
        """Execute full 6-phase world generation pipeline."""
        self._rng = random.Random(seed)
        synthesis_config = SynthesisConfig(**config) if config else SynthesisConfig()

        world_id = uuid.UUID(int=self._rng.getrandbits(128))

        factions = self._phase_foundation(synthesis_config)
        locations = self._phase_expansion(synthesis_config)
        npcs = self._phase_conflict(synthesis_config, locations, factions)
        events = self._phase_resolution(synthesis_config, factions, locations)
        items = self._phase_integration(synthesis_config, factions, locations)
        world_state = WorldState(
            world_id=world_id,
            seed=seed,
            factions=factions,
            locations=locations,
            npcs=npcs,
            events=events,
            items=items,
        )
        is_valid, errors = self._phase_validation(world_state)
        world_state.metadata["validation_passed"] = is_valid
        world_state.metadata["validation_errors"] = errors
        return world_state

    def _phase_foundation(self, config: SynthesisConfig) -> list[FactionEntity]:
        """Phase 1: Generate core world concepts - founding factions."""
        return self.generate_factions(config.faction_count)

    def _phase_expansion(self, config: SynthesisConfig) -> list[LocationEntity]:
        """Phase 2: Expand into detailed lore - generate locations."""
        biomes = list(BiomeType)
        return self.generate_locations(
            biomes[: min(len(biomes), config.location_count)]
        )

    def _phase_conflict(
        self,
        config: SynthesisConfig,
        locations: list[LocationEntity],
        factions: list[FactionEntity],
    ) -> list[NPCEntity]:
        """Phase 3: Create tensions and conflicts - generate NPCs with faction ties."""
        return self.generate_npcs(locations, factions, config.npc_density)

    def _phase_resolution(
        self,
        config: SynthesisConfig,
        factions: list[FactionEntity],
        locations: list[LocationEntity],
    ) -> list[EventEntity]:
        """Phase 4: Define resolution paths - generate historical events."""
        return self.generate_history(config.history_depth, factions, locations)

    def _phase_integration(
        self,
        config: SynthesisConfig,
        factions: list[FactionEntity],
        locations: list[LocationEntity],
    ) -> list[ItemEntity]:
        """Phase 5: Connect all elements - generate items linking entities."""
        return self._generate_items(factions, locations)

    def _phase_validation(self, world: WorldState) -> tuple[bool, list[str]]:
        """Phase 6: Verify coherence - validate world state."""
        return self.validate_coherence(world)

    def generate_factions(self, count: int) -> list[FactionEntity]:
        """Generate specified number of faction entities."""
        factions: list[FactionEntity] = []
        ideology_templates = [
            "Order through strength and discipline",
            "Knowledge is the path to power",
            "Nature provides all we need",
            "Trade builds bridges between peoples",
            "Faith guides our every action",
        ]

        for i in range(count):
            faction_id = uuid.UUID(int=self._rng.getrandbits(128))
            ideology_idx = i % len(ideology_templates)
            faction = FactionEntity(
                faction_id=faction_id,
                name=f"Faction {i + 1}",
                description="A powerful faction with deep roots in the world.",
                ideology=ideology_templates[ideology_idx],
                member_count=self._rng.randint(50, 500),
                color_hex=f"#{self._rng.randint(0, 0xFFFFFF):06x}",
            )
            factions.append(faction)

        self._generate_faction_relationships(factions)
        return factions

    def _generate_faction_relationships(self, factions: list[FactionEntity]) -> None:
        """Generate relationship map between factions."""
        relationship_types = ["allied", "neutral", "hostile", "trade_partner"]

        for faction in factions:
            for other in factions:
                if faction.faction_id != other.faction_id:
                    rel_type = self._rng.choice(relationship_types)
                    faction.relationships[str(other.faction_id)] = rel_type

    def generate_locations(self, biomes: list[BiomeType]) -> list[LocationEntity]:
        """Generate location entities for specified biomes."""
        locations: list[LocationEntity] = []
        location_names = [
            "Ancient Forest",
            "Crystal Lake",
            "Mountain Peak",
            "Desert Oasis",
            "Swamp Hollow",
            "Tundra Plains",
            "Coastal Harbor",
            "Volcanic Ridge",
        ]

        for i, biome in enumerate(biomes):
            location_id = uuid.UUID(int=self._rng.getrandbits(128))
            name_idx = i % len(location_names)
            location = LocationEntity(
                location_id=location_id,
                name=f"{location_names[name_idx]} {i + 1}",
                description=f"A {biome.value} region with unique characteristics.",
                biome_type=biome,
                coordinates={
                    "x": self._rng.randint(0, 100),
                    "y": self._rng.randint(0, 100),
                    "z": self._rng.randint(0, 100),
                },
            )
            locations.append(location)

        self._generate_location_connections(locations)
        return locations

    def _generate_location_connections(self, locations: list[LocationEntity]) -> None:
        """Generate connections between adjacent locations."""
        for i, location in enumerate(locations):
            if i > 0:
                location.connections.append(locations[i - 1].location_id)
            if i < len(locations) - 1:
                location.connections.append(locations[i + 1].location_id)

    def generate_npcs(
        self,
        locations: list[LocationEntity],
        factions: list[FactionEntity],
        density: float = 0.1,
    ) -> list[NPCEntity]:
        """Generate NPC entities distributed across locations."""
        npcs: list[NPCEntity] = []
        roles = [
            "merchant",
            "guard",
            "artisan",
            "scholar",
            "healer",
            "farmer",
            "hunter",
        ]
        personality_traits = [
            "brave",
            "cautious",
            "curious",
            "stoic",
            "cheerful",
            "mysterious",
        ]

        for location in locations:
            npc_count = max(1, int(density * 10))
            for j in range(npc_count):
                npc_id = uuid.UUID(int=self._rng.getrandbits(128))
                faction = self._rng.choice(factions) if factions else None
                npc = NPCEntity(
                    npc_id=npc_id,
                    name=f"NPC_{location.name[:3]}_{j + 1}",
                    description=f"A resident of {location.name}.",
                    faction_id=faction.faction_id if faction else None,
                    location_id=location.location_id,
                    role=self._rng.choice(roles),
                    personality={"trait": self._rng.choice(personality_traits)},
                    motivations=[
                        self._rng.choice(["wealth", "power", "knowledge", "peace"])
                    ],
                    dialogue_style="formal" if self._rng.random() > 0.5 else "casual",
                )
                npcs.append(npc)

        return npcs

    def generate_history(
        self,
        depth: int,
        factions: list[FactionEntity] | None = None,
        locations: list[LocationEntity] | None = None,
    ) -> list[EventEntity]:
        """Generate historical events for specified depth in years."""
        events: list[EventEntity] = []
        event_types = list(EventType)
        event_names = [
            "The Great Treaty",
            "Border Conflict",
            "Trade Agreement",
            "Natural Disaster",
            "Magical Phenomenon",
            "Religious Awakening",
        ]

        for year in range(depth):
            if self._rng.random() > 0.7:
                event_id = uuid.UUID(int=self._rng.getrandbits(128))
                participants = []
                event_locations = []

                if factions:
                    participant_count = min(2, len(factions))
                    participants = [
                        f.faction_id
                        for f in self._rng.sample(factions, participant_count)
                    ]
                if locations:
                    event_locations = [self._rng.choice(locations).location_id]

                event = EventEntity(
                    event_id=event_id,
                    name=f"{self._rng.choice(event_names)} of Year {year}",
                    description="A significant event in the world's history.",
                    event_type=self._rng.choice(event_types),
                    timestamp={"year": depth - year},
                    participants=participants,
                    locations=event_locations,
                    importance=self._rng.uniform(0.3, 1.0),
                )
                events.append(event)

        return events

    def _generate_items(
        self,
        factions: list[FactionEntity],
        locations: list[LocationEntity],
    ) -> list[ItemEntity]:
        """Generate item entities associated with factions and locations."""
        from kernel_genesis.schemas import ItemType, Rarity

        items: list[ItemEntity] = []
        item_names = [
            "Ancient Sword",
            "Mystic Amulet",
            "Enchanted Tome",
            "Rare Herb",
            "Legendary Armor",
            "Artisan Tool",
            "Sacred Relic",
        ]

        item_count = min(len(factions), len(locations), 5)
        for i in range(item_count):
            item_id = uuid.UUID(int=self._rng.getrandbits(128))
            item = ItemEntity(
                item_id=item_id,
                name=f"{item_names[i % len(item_names)]} {i + 1}",
                description="A valuable item with historical significance.",
                item_type=self._rng.choice(list(ItemType)),
                rarity=self._rng.choice(list(Rarity)),
                faction_id=factions[i].faction_id if i < len(factions) else None,
                location_id=locations[i].location_id if i < len(locations) else None,
            )
            items.append(item)

        return items

    def validate_coherence(self, world: WorldState) -> tuple[bool, list[str]]:
        """Validate world state for schema, references, and narrative consistency."""
        errors: list[str] = []

        self._validate_schema(world, errors)
        self._validate_references(world, errors)
        self._validate_narrative_consistency(world, errors)

        return len(errors) == 0, errors

    def _validate_schema(self, world: WorldState, errors: list[str]) -> None:
        """Validate all entities conform to their schemas."""
        for faction in world.factions:
            try:
                FactionEntity.model_validate(faction)
            except Exception as e:
                errors.append(
                    f"Schema validation failed for faction {faction.faction_id}: {e}"
                )

        for location in world.locations:
            try:
                LocationEntity.model_validate(location)
            except Exception as e:
                errors.append(
                    f"Schema validation failed for location {location.location_id}: {e}"
                )

        for npc in world.npcs:
            try:
                NPCEntity.model_validate(npc)
            except Exception as e:
                errors.append(f"Schema validation failed for NPC {npc.npc_id}: {e}")

    def _validate_references(self, world: WorldState, errors: list[str]) -> None:
        """Validate all entity references are valid."""
        faction_ids = {f.faction_id for f in world.factions}
        location_ids = {loc.location_id for loc in world.locations}

        for npc in world.npcs:
            if npc.faction_id and npc.faction_id not in faction_ids:
                errors.append(
                    f"NPC {npc.npc_id} references unknown faction {npc.faction_id}"
                )
            if npc.location_id not in location_ids:
                errors.append(
                    f"NPC {npc.npc_id} references unknown location {npc.location_id}"
                )

        for location in world.locations:
            for conn_id in location.connections:
                if conn_id not in location_ids:
                    errors.append(
                        f"Location {location.location_id} has invalid connection {conn_id}"
                    )

        for event in world.events:
            for loc_id in event.locations:
                if loc_id not in location_ids:
                    errors.append(
                        f"Event {event.event_id} references unknown location {loc_id}"
                    )

    def _validate_narrative_consistency(
        self, world: WorldState, errors: list[str]
    ) -> None:
        """Validate narrative consistency between entities."""
        if len(world.factions) < 2:
            errors.append("World must have at least 2 factions for meaningful conflict")

        if len(world.locations) < 1:
            errors.append("World must have at least 1 location")

        for faction in world.factions:
            hostile_count = sum(
                1 for r in faction.relationships.values() if r == "hostile"
            )
            if hostile_count == len(faction.relationships):
                errors.append(
                    f"Faction {faction.faction_id} is hostile to all factions"
                )
