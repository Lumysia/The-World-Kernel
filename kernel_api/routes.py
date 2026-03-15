"""REST API endpoints for The Bridge communication layer.

Implements TDD-1 (Bridge) Section 3.1 specifications for dialogue,
action, state, checkpoint, and health endpoints. Provides async task
management for long-running operations.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import TYPE_CHECKING
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from kernel_api.schemas import (
    ActionRequest,
    ActionResponse,
    AsyncDialogueRequest,
    AsyncDialogueResponse,
    CheckpointRequest,
    CheckpointResponse,
    DialogueRequest,
    DialogueResponse,
    HealthStatus,
    ItemCreateRequest,
    ItemResponse,
    MemoryConsolidateResponse,
    MemoryListResponse,
    MemoryStatsResponse,
    NPCCreateRequest,
    NPCResponse,
    NPCUpdateRequest,
    StateResponse,
    TaskStatusResponse,
    TerrainDataResponse,
    TerrainGenerateRequest,
    WeatherCondition,
    WorldContext,
    WorldGenerateRequest,
    WorldStateResponse,
)
from kernel_api.services import DialogueService, get_dialogue_service
from kernel_api.services_support import (
    ActionService,
    CheckpointService,
    HealthService,
    ItemService,
    MemoryService,
    NPCService,
    StateService,
    TerrainService,
    WorldService,
    get_action_service,
    get_checkpoint_service,
    get_health_service,
    get_item_service,
    get_memory_service,
    get_npc_service,
    get_state_service,
    get_task_manager,
    get_terrain_service,
    get_world_service,
)
from kernel_api.schemas import (
    ErrorInfo,
    TaskStatus,
    TaskType,
)

if TYPE_CHECKING:
    from kernel_api.manager import TaskManager

router = APIRouter(prefix="/api/v1")


@router.post(
    "/action",
    response_model=ActionResponse,
    status_code=status.HTTP_200_OK,
    summary="Submit action intent for validation",
)
async def submit_action(
    request: ActionRequest,
    service: ActionService = Depends(get_action_service),
) -> ActionResponse:
    """Submit LLM intent for ProxyWar validation."""
    return await service.execute(request)


@router.get(
    "/state/{entity_id}",
    response_model=StateResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve entity state",
)
async def get_state(
    entity_id: str,
    service: StateService = Depends(get_state_service),
) -> StateResponse:
    """Retrieve serialized engine state for an entity.

    Latency target: < 10ms
    """
    return await service.get_state(entity_id)


@router.post(
    "/checkpoint",
    response_model=CheckpointResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Trigger async checkpoint",
)
async def create_checkpoint(
    request: CheckpointRequest,
    service: CheckpointService = Depends(get_checkpoint_service),
) -> CheckpointResponse:
    """Trigger async state persistence.

    Latency target: < 50ms for initiation.
    Returns HTTP 202 Accepted as checkpoint is processed asynchronously.
    """
    return await service.create(request)


@router.get(
    "/health",
    response_model=HealthStatus,
    status_code=status.HTTP_200_OK,
    summary="System health check",
)
async def health_check(
    service: HealthService = Depends(get_health_service),
) -> HealthStatus:
    """System health and latency status."""
    return await service.check()


@router.post(
    "/dialogue",
    response_model=DialogueResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate NPC dialogue",
)
async def generate_dialogue(
    request: DialogueRequest,
    service: DialogueService = Depends(get_dialogue_service),
) -> DialogueResponse:
    """Generate NPC dialogue response."""
    return await service.generate(request)


@router.post(
    "/dialogue/async",
    response_model=AsyncDialogueResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Submit async dialogue task",
)
async def create_async_dialogue(
    request: AsyncDialogueRequest,
    service: DialogueService = Depends(get_dialogue_service),
    task_manager: TaskManager = Depends(get_task_manager),
) -> AsyncDialogueResponse:
    """Submit async NPC dialogue task.

    Returns task_id immediately for status polling.
    """
    task_id = await task_manager.create_task(
        task_type=TaskType.DIALOGUE,
        request=request.model_dump(),
    )
    asyncio.create_task(_process_dialogue_task(task_id, request, service, task_manager))
    return AsyncDialogueResponse(
        task_id=task_id,
        status=TaskStatus.PENDING.value,
        message="Task submitted successfully",
        created_at=datetime.now(timezone.utc),
    )


@router.get(
    "/tasks/{task_id}",
    response_model=TaskStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Query task status",
)
async def get_task_status(
    task_id: str,
    task_manager: TaskManager = Depends(get_task_manager),
) -> TaskStatusResponse:
    """Query task status and result."""
    record = await task_manager.get_status(task_id)
    if not record:
        raise HTTPException(status_code=404, detail="Task not found")
    return TaskStatusResponse(
        task_id=record.task_id,
        task_type=record.task_type.value,
        status=record.status.value,
        result=record.result,
        error=record.error.model_dump() if record.error else None,
        progress=record.progress.model_dump() if record.progress else None,
        created_at=record.created_at,
        updated_at=record.updated_at,
        completed_at=record.completed_at,
    )


async def _process_dialogue_task(
    task_id: str,
    request: AsyncDialogueRequest,
    service: DialogueService,
    task_manager: TaskManager,
) -> None:
    """Process dialogue task in background."""
    await task_manager.update_status(task_id, TaskStatus.RUNNING)
    try:
        dialogue_request = DialogueRequest(
            npc_id=request.npc_id,
            player_input=request.player_input,
            context=request.context or _default_world_context(),
        )
        result = await service.generate(dialogue_request)
        await task_manager.set_result(task_id, result.model_dump())
    except Exception as e:
        await task_manager.set_error(
            task_id,
            ErrorInfo(
                code="E_TASK_FAILED",
                message=str(e),
            ),
        )


def _default_world_context() -> WorldContext:
    """Create default world context for dialogue."""
    return WorldContext(
        time_of_day=12.0,
        weather=WeatherCondition.CLEAR,
        active_quests=[],
    )


@router.post(
    "/npcs",
    response_model=NPCResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new NPC",
)
async def create_npc(
    request: NPCCreateRequest,
    service: NPCService = Depends(get_npc_service),
) -> NPCResponse:
    """Create a new NPC entity in the world."""
    return await service.create(request)


@router.get(
    "/npcs/{npc_id}",
    response_model=NPCResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve NPC by ID",
)
async def get_npc(
    npc_id: UUID,
    service: NPCService = Depends(get_npc_service),
) -> NPCResponse:
    """Retrieve an NPC entity by its unique identifier."""
    response = await service.get(npc_id)
    if response is None:
        raise HTTPException(status_code=404, detail="NPC not found")
    return response


@router.put(
    "/npcs/{npc_id}",
    response_model=NPCResponse,
    status_code=status.HTTP_200_OK,
    summary="Update NPC",
)
async def update_npc(
    npc_id: UUID,
    request: NPCUpdateRequest,
    service: NPCService = Depends(get_npc_service),
) -> NPCResponse:
    """Update an existing NPC entity."""
    response = await service.update(npc_id, request)
    if response is None:
        raise HTTPException(status_code=404, detail="NPC not found")
    return response


@router.delete(
    "/npcs/{npc_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete NPC",
)
async def delete_npc(
    npc_id: UUID,
    service: NPCService = Depends(get_npc_service),
) -> None:
    """Delete an NPC entity from the world."""
    deleted = await service.delete(npc_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="NPC not found")


@router.post(
    "/items",
    response_model=ItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new item",
)
async def create_item(
    request: ItemCreateRequest,
    service: ItemService = Depends(get_item_service),
) -> ItemResponse:
    """Create a new item entity in the world."""
    return await service.create(request)


@router.get(
    "/items/{item_id}",
    response_model=ItemResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve item by ID",
)
async def get_item(
    item_id: UUID,
    service: ItemService = Depends(get_item_service),
) -> ItemResponse:
    """Retrieve an item entity by its unique identifier."""
    response = await service.get(item_id)
    if response is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return response


@router.post(
    "/world/generate",
    response_model=WorldStateResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Generate world",
)
async def generate_world(
    request: WorldGenerateRequest,
    service: WorldService = Depends(get_world_service),
) -> WorldStateResponse:
    """Initiate asynchronous world generation."""
    return await service.generate(request)


@router.get(
    "/world",
    response_model=WorldStateResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve world state",
)
async def get_world_state(
    service: WorldService = Depends(get_world_service),
) -> WorldStateResponse:
    """Retrieve the current world state."""
    response = await service.get_state()
    if response is None:
        raise HTTPException(status_code=404, detail="World state not found")
    return response


@router.get(
    "/npcs/{npc_id}/memories",
    response_model=MemoryListResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve NPC memories",
)
async def get_npc_memories(
    npc_id: UUID,
    service: MemoryService = Depends(get_memory_service),
) -> MemoryListResponse:
    """Retrieve all memories for a specific NPC."""
    return await service.get_memories(npc_id)


@router.delete(
    "/memories/{memory_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete memory",
)
async def delete_memory(
    memory_id: UUID,
    service: MemoryService = Depends(get_memory_service),
) -> None:
    """Delete a specific memory by its identifier."""
    deleted = await service.delete_memory(memory_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Memory not found")


@router.post(
    "/npcs/{npc_id}/memories/consolidate",
    response_model=MemoryConsolidateResponse,
    status_code=status.HTTP_200_OK,
    summary="Consolidate NPC memories",
)
async def consolidate_npc_memories(
    npc_id: UUID,
    service: MemoryService = Depends(get_memory_service),
) -> MemoryConsolidateResponse:
    return await service.consolidate_memories(npc_id)


@router.get(
    "/npcs/{npc_id}/memories/stats",
    response_model=MemoryStatsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get NPC memory statistics",
)
async def get_npc_memory_stats(
    npc_id: UUID,
    service: MemoryService = Depends(get_memory_service),
) -> MemoryStatsResponse:
    return await service.get_memory_stats(npc_id)


@router.post(
    "/npcs/{npc_id}/memories/decay",
    status_code=status.HTTP_200_OK,
    summary="Apply memory decay for NPC",
)
async def decay_npc_memories(
    npc_id: UUID,
    service: MemoryService = Depends(get_memory_service),
) -> dict[str, int]:
    forgotten_count = await service.decay_memories(npc_id)
    return {"forgotten_count": forgotten_count}


@router.post(
    "/terrain/generate",
    response_model=TerrainDataResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Generate terrain",
)
async def generate_terrain(
    request: TerrainGenerateRequest,
    service: TerrainService = Depends(get_terrain_service),
) -> TerrainDataResponse:
    """Initiate asynchronous terrain generation."""
    return await service.generate(request)
