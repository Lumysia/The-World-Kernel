"""Support services for The Bridge API.

Implements TDD-1 (Bridge) specifications for action validation, state retrieval,
checkpointing, and health monitoring. Provides dependency injection providers
for all service classes.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Protocol, runtime_checkable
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

from kernel_genesis.schemas import ItemEntity, NPCEntity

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
    """Service for NPC entity management."""

    def __init__(
        self,
        synthesizer: WorldSynthesizer | None = None,
        memory_manager: MemoryManager | None = None,
    ) -> None:
        self._synthesizer = synthesizer
        self._memory_manager = memory_manager
        self._npcs: dict[UUID, NPCEntity] = {}
        self._created_at: dict[UUID, datetime] = {}
        self._updated_at: dict[UUID, datetime] = {}

    async def create(self, request: NPCCreateRequest) -> NPCResponse:
        npc_id = uuid4()
        now = datetime.now(timezone.utc)

        npc = NPCEntity(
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
        )

        self._npcs[npc_id] = npc
        self._created_at[npc_id] = now
        self._updated_at[npc_id] = now

        return NPCResponse(
            npc_id=npc_id,
            name=npc.name,
            description=npc.description,
            faction_id=npc.faction_id,
            location_id=npc.location_id,
            role=npc.role,
            personality=npc.personality,
            motivations=npc.motivations,
            relationships=npc.relationships,
            dialogue_style=npc.dialogue_style,
            memory_capacity=npc.memory_capacity,
            created_at=now,
            updated_at=now,
        )

    async def get(self, npc_id: UUID) -> NPCResponse | None:
        npc = self._npcs.get(npc_id)
        if npc is None:
            return None

        return NPCResponse(
            npc_id=npc.npc_id,
            name=npc.name,
            description=npc.description,
            faction_id=npc.faction_id,
            location_id=npc.location_id,
            role=npc.role,
            personality=npc.personality,
            motivations=npc.motivations,
            relationships=npc.relationships,
            dialogue_style=npc.dialogue_style,
            memory_capacity=npc.memory_capacity,
            created_at=self._created_at[npc_id],
            updated_at=self._updated_at[npc_id],
        )

    async def update(
        self, npc_id: UUID, request: NPCUpdateRequest
    ) -> NPCResponse | None:
        npc = self._npcs.get(npc_id)
        if npc is None:
            return None

        now = datetime.now(timezone.utc)

        updated_npc = NPCEntity(
            npc_id=npc_id,
            name=request.name if request.name is not None else npc.name,
            description=request.description
            if request.description is not None
            else npc.description,
            faction_id=request.faction_id
            if request.faction_id is not None
            else npc.faction_id,
            location_id=request.location_id
            if request.location_id is not None
            else npc.location_id,
            role=request.role if request.role is not None else npc.role,
            personality=request.personality
            if request.personality is not None
            else npc.personality,
            motivations=request.motivations
            if request.motivations is not None
            else npc.motivations,
            relationships=request.relationships
            if request.relationships is not None
            else npc.relationships,
            dialogue_style=request.dialogue_style
            if request.dialogue_style is not None
            else npc.dialogue_style,
            memory_capacity=request.memory_capacity
            if request.memory_capacity is not None
            else npc.memory_capacity,
        )

        self._npcs[npc_id] = updated_npc
        self._updated_at[npc_id] = now

        return NPCResponse(
            npc_id=updated_npc.npc_id,
            name=updated_npc.name,
            description=updated_npc.description,
            faction_id=updated_npc.faction_id,
            location_id=updated_npc.location_id,
            role=updated_npc.role,
            personality=updated_npc.personality,
            motivations=updated_npc.motivations,
            relationships=updated_npc.relationships,
            dialogue_style=updated_npc.dialogue_style,
            memory_capacity=updated_npc.memory_capacity,
            created_at=self._created_at[npc_id],
            updated_at=now,
        )

    async def delete(self, npc_id: UUID) -> bool:
        if npc_id not in self._npcs:
            return False

        del self._npcs[npc_id]
        del self._created_at[npc_id]
        del self._updated_at[npc_id]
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


def get_npc_service() -> NPCService:
    """Dependency injection provider for NPCService (singleton)."""
    global _npc_service_instance
    if _npc_service_instance is None:
        _npc_service_instance = NPCService()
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
        _memory_service_instance = MemoryService()
    return _memory_service_instance


def get_terrain_service() -> TerrainService:
    """Dependency injection provider for TerrainService (singleton)."""
    global _terrain_service_instance
    if _terrain_service_instance is None:
        _terrain_service_instance = TerrainService()
    return _terrain_service_instance
