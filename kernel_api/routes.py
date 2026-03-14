# kernel_api/routes.py
# REST API endpoints for The Bridge communication layer.
# Implements TDD-1-Bridge.md Section 3.1 specifications.

from fastapi import APIRouter, Depends, status

from kernel_api.schemas import (
    ActionRequest,
    ActionResponse,
    CheckpointRequest,
    CheckpointResponse,
    DialogueRequest,
    DialogueResponse,
    HealthStatus,
    StateResponse,
)
from kernel_api.services import (
    ActionService,
    CheckpointService,
    DialogueService,
    HealthService,
    StateService,
    get_action_service,
    get_checkpoint_service,
    get_dialogue_service,
    get_health_service,
    get_state_service,
)

router = APIRouter(prefix="/api/v1")


@router.post(
    "/dialogue",
    response_model=DialogueResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate NPC dialogue response",
)
async def create_dialogue(
    request: DialogueRequest,
    service: DialogueService = Depends(get_dialogue_service),
) -> DialogueResponse:
    """Generate NPC dialogue response.

    Latency target: < 1.5s
    """
    return await service.generate(request)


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
