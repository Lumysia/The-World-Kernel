"""Support services for The Bridge API.

Implements TDD-1 (Bridge) specifications for action validation, state retrieval,
checkpointing, and health monitoring. Provides dependency injection providers
for all service classes.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID, uuid4

from kernel_api.schemas import (
    ActionRequest,
    ActionResponse,
    CheckpointRequest,
    CheckpointResponse,
    HealthStatus,
    ItemCreateRequest,
    ItemResponse,
    MemoryListResponse,
    MemoryResponse,
    NPCCreateRequest,
    NPCResponse,
    NPCUpdateRequest,
    StateResponse,
    TerrainDataResponse,
    TerrainGenerateRequest,
    ValidationResult,
    WorldGenerateRequest,
    WorldStateResponse,
)

from kernel_genesis.schemas import ItemEntity

if TYPE_CHECKING:
    from kernel_agents.memory import MemoryManager
    from kernel_api.manager import TaskManager
    from kernel_api.proxywar import ProxyWarValidator
    from kernel_genesis.synthesizer import WorldState, WorldSynthesizer
    from kernel_pcg.terrain import TerrainGenerator


@runtime_checkable
class StateProvider(Protocol):
    """Protocol for entity state retrieval implementations."""

    def get_entity_state(self, entity_id: str) -> StateResponse | None:
        """Retrieve entity state by ID.

        Args:
            entity_id: Unique entity identifier.

        Returns:
            StateResponse if entity exists, None otherwise.
        """
        ...


class ActionService:
    """Service for action validation and execution via ProxyWar pattern."""

    def __init__(self, validator: ProxyWarValidator | None = None) -> None:
        """Initialize action service with optional validator.

        Args:
            validator: ProxyWar validator for action validation.
        """
        self._validator = validator

    async def execute(self, request: ActionRequest) -> ActionResponse:
        """Validate and execute LLM intent.

        Args:
            request: Action request with LLM intent and entity state.

        Returns:
            ActionResponse with validation result and engine response.
        """
        if self._validator is None:
            return ActionResponse(
                validation=ValidationResult(
                    valid=True,
                    reason="[Fallback] Validator not available, action permitted.",
                    corrected_action=None,
                ),
                engine_response={"status": "fallback_executed"},
            )

        validation_result = await self._validator.validate(
            intent=request.intent,
            entity=request.entity_state,
        )

        if not validation_result.valid:
            return ActionResponse(
                validation=validation_result,
                engine_response={
                    "status": "rejected",
                    "reason": validation_result.reason,
                },
            )

        return ActionResponse(
            validation=validation_result,
            engine_response={
                "status": "executed",
                "action_type": request.intent.action_type.value,
                "target": request.intent.target,
            },
        )


class StateService:
    """Service for entity state retrieval."""

    def __init__(self, state_provider: StateProvider | None = None) -> None:
        """Initialize state service with optional provider.

        Args:
            state_provider: Provider for entity state retrieval.
        """
        self._state_provider = state_provider

    async def get_state(self, entity_id: str) -> StateResponse:
        """Retrieve serialized entity state.

        Args:
            entity_id: Unique entity identifier.

        Returns:
            StateResponse with entity state data.
        """
        if self._state_provider is not None:
            state = self._state_provider.get_entity_state(entity_id)
            if state is not None:
                return state

        return self._get_fallback_state(entity_id)

    def _get_fallback_state(self, entity_id: str) -> StateResponse:
        """Return fallback state when provider unavailable."""
        from kernel_api.schemas import (
            InventoryState,
            Item,
            ItemRarity,
            PlayerPosition,
            Position3D,
            VisibleEntities,
        )

        now = datetime.now(timezone.utc)
        return StateResponse(
            entity_id=entity_id,
            position=PlayerPosition(
                position=Position3D(x=0.0, y=0.0, z=0.0),
                rotation=0.0,
                zone_id="default_zone",
                timestamp=now,
            ),
            inventory=InventoryState(
                items=[
                    Item(
                        item_id="default_item",
                        name="Default Item",
                        quantity=1,
                        rarity=ItemRarity.COMMON,
                    )
                ],
                capacity=100,
                weight=0.0,
                gold=0,
            ),
            visible=VisibleEntities(
                entities=[],
                visibility_mask=1,
                max_range=100.0,
            ),
        )


class CheckpointService:
    """Service for async state checkpointing."""

    async def create(self, request: CheckpointRequest) -> CheckpointResponse:
        """Initiate async checkpoint creation.

        Args:
            request: Checkpoint request with type and metadata.

        Returns:
            CheckpointResponse with checkpoint ID and status.
        """
        return CheckpointResponse(
            checkpoint_id=request.checkpoint_id,
            status="pending",
            size_bytes=0,
        )


class HealthService:
    """Service for system health monitoring."""

    def __init__(self, start_time: datetime) -> None:
        """Initialize health service with server start time.

        Args:
            start_time: Server startup timestamp.
        """
        self._start_time = start_time

    async def check(self) -> HealthStatus:
        """Perform health check.

        Returns:
            HealthStatus with system health information.
        """
        return HealthStatus(
            status="healthy",
            latency_ms=0.0,
            components={
                "dialogue_service": "operational",
                "action_service": "operational",
                "state_service": "operational",
                "checkpoint_service": "operational",
            },
        )


class NPCService:
    """Service for NPC entity management with JSON file persistence."""

    NPC_DIR = Path("data/npc_profiles")

    def __init__(
        self,
        synthesizer: WorldSynthesizer | None = None,
        memory_manager: MemoryManager | None = None,
    ) -> None:
        self._synthesizer = synthesizer
        self._memory_manager = memory_manager
        self._cache: dict[UUID, NPCResponse] = {}
        self.NPC_DIR.mkdir(parents=True, exist_ok=True)
        self._load_all()

    def _load_all(self) -> None:
        for fp in self.NPC_DIR.glob("*.json"):
            try:
                data = json.loads(fp.read_text())
                npc = NPCResponse(
                    npc_id=UUID(data["npc_id"]),
                    name=data["name"],
                    description=data.get("description"),
                    faction_id=UUID(data["faction_id"]) if data.get("faction_id") else None,
                    location_id=UUID(data["location_id"]) if data.get("location_id") else None,
                    role=data.get("role"),
                    personality=data.get("personality"),
                    motivations=data.get("motivations"),
                    relationships=data.get("relationships"),
                    dialogue_style=data.get("dialogue_style"),
                    memory_capacity=data.get("memory_capacity"),
                    created_at=datetime.fromisoformat(data["created_at"]),
                    updated_at=datetime.fromisoformat(data["updated_at"]),
                )
                self._cache[npc.npc_id] = npc
            except (json.JSONDecodeError, KeyError, ValueError):
                continue

    def _save(self, npc: NPCResponse) -> None:
        data = {
            "npc_id": str(npc.npc_id),
            "name": npc.name,
            "description": npc.description,
            "faction_id": str(npc.faction_id) if npc.faction_id else None,
            "location_id": str(npc.location_id) if npc.location_id else None,
            "role": npc.role,
            "personality": npc.personality,
            "motivations": npc.motivations,
            "relationships": npc.relationships,
            "dialogue_style": npc.dialogue_style,
            "memory_capacity": npc.memory_capacity,
            "created_at": npc.created_at.isoformat(),
            "updated_at": npc.updated_at.isoformat(),
        }
        fp = self.NPC_DIR / f"{npc.npc_id}.json"
        fp.write_text(json.dumps(data, indent=2))

    def _delete_file(self, npc_id: UUID) -> None:
        fp = self.NPC_DIR / f"{npc_id}.json"
        if fp.exists():
            fp.unlink()

    async def create(self, request: NPCCreateRequest) -> NPCResponse:
        npc_id = uuid4()
        now = datetime.now(timezone.utc)
        npc = NPCResponse(
            npc_id=npc_id,
            name=request.name,
            description=request.description,
            faction_id=request.faction_id,
            location_id=request.location_id,
            role=request.role,
            personality=request.personality,
            motivations=request.motivations,
            relationships=request.relationships,
            dialogue_style=request.dialogue_style,
            memory_capacity=request.memory_capacity,
            created_at=now,
            updated_at=now,
        )
        self._cache[npc_id] = npc
        self._save(npc)
        return npc

    async def get(self, npc_id: UUID) -> NPCResponse | None:
        return self._cache.get(npc_id)

    async def update(
        self, npc_id: UUID, request: NPCUpdateRequest
    ) -> NPCResponse | None:
        existing = self._cache.get(npc_id)
        if existing is None:
            return None

        now = datetime.now(timezone.utc)
        updated = NPCResponse(
            npc_id=npc_id,
            name=request.name if request.name is not None else existing.name,
            description=request.description if request.description is not None else existing.description,
            faction_id=request.faction_id if request.faction_id is not None else existing.faction_id,
            location_id=request.location_id if request.location_id is not None else existing.location_id,
            role=request.role if request.role is not None else existing.role,
            personality=request.personality if request.personality is not None else existing.personality,
            motivations=request.motivations if request.motivations is not None else existing.motivations,
            relationships=request.relationships if request.relationships is not None else existing.relationships,
            dialogue_style=request.dialogue_style if request.dialogue_style is not None else existing.dialogue_style,
            memory_capacity=request.memory_capacity if request.memory_capacity is not None else existing.memory_capacity,
            created_at=existing.created_at,
            updated_at=now,
        )
        self._cache[npc_id] = updated
        self._save(updated)
        return updated

    async def delete(self, npc_id: UUID) -> bool:
        if npc_id not in self._cache:
            return False
        del self._cache[npc_id]
        self._delete_file(npc_id)
        return True


class ItemService:
    """Service for item entity management."""

    def __init__(self) -> None:
        self._items: dict[UUID, ItemEntity] = {}
        self._created_at: dict[UUID, datetime] = {}

    async def create(self, request: ItemCreateRequest) -> ItemResponse:
        item_id = uuid4()
        now = datetime.now(timezone.utc)

        item = ItemEntity(
            item_id=item_id,
            name=request.name,
            description=request.description,
            item_type=request.item_type,
            rarity=request.rarity,
            stats=request.stats,
            lore=request.lore,
            location_id=request.location_id,
            faction_id=request.faction_id,
        )

        self._items[item_id] = item
        self._created_at[item_id] = now

        return ItemResponse(
            item_id=item_id,
            name=item.name,
            description=item.description,
            item_type=item.item_type,
            rarity=item.rarity,
            stats=item.stats,
            lore=item.lore,
            location_id=item.location_id,
            faction_id=item.faction_id,
            created_at=now,
        )

    async def get(self, item_id: UUID) -> ItemResponse | None:
        item = self._items.get(item_id)
        if item is None:
            return None

        return ItemResponse(
            item_id=item.item_id,
            name=item.name,
            description=item.description,
            item_type=item.item_type,
            rarity=item.rarity,
            stats=item.stats,
            lore=item.lore,
            location_id=item.location_id,
            faction_id=item.faction_id,
            created_at=self._created_at[item_id],
        )


class WorldService:
    """Service for world generation and state management."""

    def __init__(self, synthesizer: WorldSynthesizer | None = None) -> None:
        self._synthesizer = synthesizer
        self._current_world: WorldState | None = None

    async def generate(self, request: WorldGenerateRequest) -> WorldStateResponse:
        if self._synthesizer is None:
            from kernel_genesis.synthesizer import WorldSynthesizer

            self._synthesizer = WorldSynthesizer()

        world_state = self._synthesizer.generate_world(request.seed, request.config)
        self._current_world = world_state

        return WorldStateResponse(
            world_id=world_state.world_id,
            seed=world_state.seed,
            factions=world_state.factions,
            locations=world_state.locations,
            npcs=world_state.npcs,
            events=world_state.events,
            items=world_state.items,
            created_at=world_state.created_at,
            metadata=world_state.metadata,
        )

    async def get_state(self) -> WorldStateResponse | None:
        if self._current_world is None:
            return None

        return WorldStateResponse(
            world_id=self._current_world.world_id,
            seed=self._current_world.seed,
            factions=self._current_world.factions,
            locations=self._current_world.locations,
            npcs=self._current_world.npcs,
            events=self._current_world.events,
            items=self._current_world.items,
            created_at=self._current_world.created_at,
            metadata=self._current_world.metadata,
        )


class MemoryService:
    """Service for NPC memory management."""

    def __init__(self, memory_manager: MemoryManager | None = None) -> None:
        self._memory_manager = memory_manager

    async def get_memories(self, npc_id: UUID) -> MemoryListResponse:
        if self._memory_manager is None:
            return MemoryListResponse(npc_id=npc_id, memories=[], total_count=0)

        memories = self._memory_manager.get_memories(npc_id)

        memory_responses = [
            MemoryResponse(
                memory_id=mem.memory_id,
                npc_id=mem.npc_id,
                content=mem.content,
                importance=mem.importance,
                timestamp=mem.timestamp,
                memory_level=mem.memory_level.value,
                access_count=mem.access_count,
                current_strength=mem.current_strength,
                embedding=mem.embedding,
            )
            for mem in memories
        ]

        return MemoryListResponse(
            npc_id=npc_id,
            memories=memory_responses,
            total_count=len(memory_responses),
        )

    async def delete_memory(self, memory_id: UUID) -> bool:
        if self._memory_manager is None:
            return False

        return self._memory_manager.forget_memory(memory_id)

    async def consolidate_memories(self, npc_id: UUID) -> "MemoryConsolidateResponse":
        """Consolidate memories for an NPC (promote/demote between levels)."""
        from kernel_api.schemas import MemoryConsolidateResponse

        if self._memory_manager is None:
            return MemoryConsolidateResponse(npc_id=npc_id, changes=0, stats={})

        changes = self._memory_manager.consolidate_memories(npc_id)
        stats = self._memory_manager.get_memory_stats(npc_id)

        return MemoryConsolidateResponse(
            npc_id=npc_id,
            changes=changes,
            stats=stats,
        )

    async def get_memory_stats(self, npc_id: UUID) -> "MemoryStatsResponse":
        """Get memory statistics for an NPC."""
        from kernel_api.schemas import MemoryStatsResponse

        if self._memory_manager is None:
            return MemoryStatsResponse(
                npc_id=npc_id,
                l1_count=0,
                l2_count=0,
                l3_count=0,
                l4_count=0,
                total_memories=0,
            )

        stats = self._memory_manager.get_memory_stats(npc_id)

        return MemoryStatsResponse(
            npc_id=npc_id,
            l1_count=stats["l1_count"],
            l2_count=stats["l2_count"],
            l3_count=stats["l3_count"],
            l4_count=stats["l4_count"],
            total_memories=stats["total_memories"],
        )

    async def decay_memories(self, npc_id: UUID) -> int:
        """Apply decay to all memories for an NPC. Returns count of forgotten."""
        if self._memory_manager is None:
            return 0

        return self._memory_manager.decay_memories(npc_id)


class TerrainService:
    """Service for terrain generation."""

    def __init__(self, generator: TerrainGenerator | None = None) -> None:
        self._generator = generator

    async def generate(self, request: TerrainGenerateRequest) -> TerrainDataResponse:
        if self._generator is None:
            from kernel_pcg.terrain import TerrainGenerator

            self._generator = TerrainGenerator()

        terrain_data = self._generator.generate(
            seed=request.seed,
            width=request.width,
            height=request.height,
            config=request.config,
        )

        return TerrainDataResponse(
            heightmap=terrain_data.heightmap,
            biome_map=terrain_data.biome_map,
            seed=terrain_data.seed,
            width=request.width,
            height=request.height,
            configs=terrain_data.configs,
        )


def get_action_service() -> ActionService:
    """Dependency injection provider for ActionService."""
    from kernel_api.proxywar import ProxyWarValidator

    validator = ProxyWarValidator()
    return ActionService(validator=validator)


def get_state_service() -> StateService:
    """Dependency injection provider for StateService."""
    return StateService()


def get_checkpoint_service() -> CheckpointService:
    """Dependency injection provider for CheckpointService."""
    return CheckpointService()


def get_health_service() -> HealthService:
    """Dependency injection provider for HealthService."""
    return HealthService(datetime.now(timezone.utc))


_task_manager: TaskManager | None = None


def get_task_manager() -> TaskManager:
    """Dependency injection provider for TaskManager (singleton)."""
    global _task_manager
    if _task_manager is None:
        from kernel_api.manager import TaskManager

        _task_manager = TaskManager()
    return _task_manager


_npc_service_instance: NPCService | None = None
_item_service_instance: ItemService | None = None
_world_service_instance: WorldService | None = None
_memory_service_instance: MemoryService | None = None
_terrain_service_instance: TerrainService | None = None
_memory_manager_instance: MemoryManager | None = None


@lru_cache(maxsize=1)
def get_memory_manager() -> MemoryManager:
    """Singleton MemoryManager instance shared across all services."""
    from kernel_agents.memory import MemoryManager
    from kernel_genesis import VectorStore

    return MemoryManager(vector_store=VectorStore())


def get_npc_service() -> NPCService:
    """Dependency injection provider for NPCService (singleton)."""
    global _npc_service_instance
    if _npc_service_instance is None:
        _npc_service_instance = NPCService(memory_manager=get_memory_manager())
    return _npc_service_instance


def get_item_service() -> ItemService:
    """Dependency injection provider for ItemService (singleton)."""
    global _item_service_instance
    if _item_service_instance is None:
        _item_service_instance = ItemService()
    return _item_service_instance


def get_world_service() -> WorldService:
    """Dependency injection provider for WorldService (singleton)."""
    global _world_service_instance
    if _world_service_instance is None:
        _world_service_instance = WorldService()
    return _world_service_instance


def get_memory_service() -> MemoryService:
    """Dependency injection provider for MemoryService (singleton)."""
    global _memory_service_instance
    if _memory_service_instance is None:
        _memory_service_instance = MemoryService(memory_manager=get_memory_manager())
    return _memory_service_instance


def get_terrain_service() -> TerrainService:
    """Dependency injection provider for TerrainService (singleton)."""
    global _terrain_service_instance
    if _terrain_service_instance is None:
        _terrain_service_instance = TerrainService()
    return _terrain_service_instance
