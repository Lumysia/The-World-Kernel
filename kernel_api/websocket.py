# kernel_api/websocket.py
# WebSocket handlers and ConnectionManager for real-time communication.
# Implements WebSocket events from TDD-1-Bridge.md Section 3.2.
"""WebSocket event handlers and connection management for The Bridge."""

import asyncio
import json
import logging
from datetime import UTC, datetime
from typing import Any, Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from kernel_api.manager import TaskManager
from kernel_api.subscription import TaskSubscriptionHandler

logger = logging.getLogger(__name__)

router = APIRouter()

subscription_handler: TaskSubscriptionHandler | None = None


def get_subscription_handler() -> TaskSubscriptionHandler:
    """Get or create the singleton TaskSubscriptionHandler."""
    global subscription_handler
    if subscription_handler is None:
        subscription_handler = TaskSubscriptionHandler(TaskManager())
    return subscription_handler


class StateUpdatePayload(BaseModel):
    """Payload for state_update WebSocket event (TDD 3.2.1)."""

    event: str = "state_update"
    entity_id: str
    state_type: str
    delta: dict[str, Any]
    timestamp: datetime
    sequence: int


class DialogueStreamPayload(BaseModel):
    """Payload for dialogue_stream WebSocket event (TDD 3.2.2)."""

    event: str = "dialogue_stream"
    npc_id: str
    token: str
    is_final: bool
    token_index: int
    dialogue_id: str


class ActionValidatedPayload(BaseModel):
    """Payload for action_validated WebSocket event (TDD 3.2.3)."""

    event: str = "action_validated"
    execution_id: str
    status: str
    validation_result: dict[str, Any]
    fallback_applied: bool
    timestamp: datetime


class CheckpointCompletePayload(BaseModel):
    """Payload for checkpoint_complete WebSocket event."""

    event: str = "checkpoint_complete"
    checkpoint_id: str
    status: str
    size_bytes: int
    timestamp: datetime


def _utc_now() -> datetime:
    """Return current UTC datetime."""
    return datetime.now(UTC)


class ErrorPayload(BaseModel):
    """Payload for error WebSocket event."""

    event: str = "error"
    error_code: str
    message: str
    timestamp: datetime = Field(default_factory=_utc_now)


class PingPayload(BaseModel):
    """Payload for ping WebSocket event."""

    event: str = "ping"
    timestamp: datetime = Field(default_factory=_utc_now)


class PongPayload(BaseModel):
    """Payload for pong WebSocket event."""

    event: str = "pong"
    timestamp: datetime = Field(default_factory=_utc_now)


WebSocketMessage = (
    StateUpdatePayload
    | DialogueStreamPayload
    | ActionValidatedPayload
    | CheckpointCompletePayload
    | ErrorPayload
    | PingPayload
    | PongPayload
)


class ConnectionManager:
    """Manages active WebSocket connections and event broadcasting."""

    def __init__(self) -> None:
        self._active_connections: list[WebSocket] = []
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        """Accept and register a new WebSocket connection."""
        await websocket.accept()
        async with self._lock:
            self._active_connections.append(websocket)
        logger.info(
            "WebSocket connected. Total connections: %d",
            len(self._active_connections),
        )

    async def disconnect(self, websocket: WebSocket) -> None:
        """Remove a WebSocket connection."""
        async with self._lock:
            if websocket in self._active_connections:
                self._active_connections.remove(websocket)
        logger.info(
            "WebSocket disconnected. Total connections: %d",
            len(self._active_connections),
        )

    async def broadcast(self, message: WebSocketMessage) -> None:
        """Broadcast a message to all connected clients."""
        async with self._lock:
            connections = list(self._active_connections)

        for connection in connections:
            try:
                await connection.send_json(message.model_dump(mode="json"))
            except Exception as e:
                logger.warning("Failed to send message to connection: %s", e)
                await self.disconnect(connection)

    async def send_personal(
        self, websocket: WebSocket, message: WebSocketMessage
    ) -> None:
        """Send a message to a specific client."""
        try:
            await websocket.send_json(message.model_dump(mode="json"))
        except Exception as e:
            logger.warning("Failed to send personal message: %s", e)
            await self.disconnect(websocket)

    @property
    def connection_count(self) -> int:
        """Return the number of active connections."""
        return len(self._active_connections)


manager = ConnectionManager()


async def handle_state_update(
    entity_id: str,
    state_type: str,
    delta: dict[str, Any],
    sequence: int,
) -> None:
    """Handle state_update event (TDD 3.2.1).

    Push game state updates to connected clients.
    Triggered by game engine state changes.
    """
    payload = StateUpdatePayload(
        entity_id=entity_id,
        state_type=state_type,
        delta=delta,
        timestamp=_utc_now(),
        sequence=sequence,
    )
    await manager.broadcast(payload)
    logger.debug("State update broadcast for entity: %s", entity_id)


async def handle_dialogue_stream(
    npc_id: str,
    token: str,
    is_final: bool,
    token_index: int,
    dialogue_id: str,
) -> None:
    """Handle dialogue_stream event (TDD 3.2.2).

    Stream NPC dialogue tokens in real-time.
    Triggered by LLM token generation.
    """
    payload = DialogueStreamPayload(
        npc_id=npc_id,
        token=token,
        is_final=is_final,
        token_index=token_index,
        dialogue_id=dialogue_id,
    )
    await manager.broadcast(payload)
    logger.debug("Dialogue token %d streamed for NPC: %s", token_index, npc_id)


async def handle_action_validated(
    execution_id: str,
    status: str,
    validation_result: dict[str, Any],
    fallback_applied: bool,
) -> None:
    """Handle action_validated event (TDD 3.2.3).

    Notify clients of ProxyWar validation results.
    Triggered after action validation completes.
    """
    payload = ActionValidatedPayload(
        execution_id=execution_id,
        status=status,
        validation_result=validation_result,
        fallback_applied=fallback_applied,
        timestamp=_utc_now(),
    )
    await manager.broadcast(payload)
    logger.debug("Action validation broadcast: %s - %s", execution_id, status)


async def handle_checkpoint_complete(
    checkpoint_id: str,
    status: str,
    size_bytes: int,
) -> None:
    """Handle checkpoint_complete event.

    Notify clients when async checkpoint finishes.
    Triggered after checkpoint persistence completes.
    """
    payload = CheckpointCompletePayload(
        checkpoint_id=checkpoint_id,
        status=status,
        size_bytes=size_bytes,
        timestamp=_utc_now(),
    )
    await manager.broadcast(payload)
    logger.debug("Checkpoint complete broadcast: %s - %s", checkpoint_id, status)


async def handle_error(
    error_code: str,
    message: str,
    websocket: Optional[WebSocket] = None,
) -> None:
    """Handle error event for error notification."""
    payload = ErrorPayload(
        error_code=error_code,
        message=message,
    )
    if websocket:
        await manager.send_personal(websocket, payload)
    else:
        await manager.broadcast(payload)
    logger.warning("Error broadcast: %s - %s", error_code, message)


async def handle_ping(websocket: WebSocket) -> None:
    """Handle ping event for connection keepalive."""
    payload = PongPayload()
    await manager.send_personal(websocket, payload)


async def websocket_endpoint(websocket: WebSocket) -> None:
    """Main WebSocket endpoint handler for connection lifecycle."""
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            try:
                message = json.loads(data)
                event = message.get("event")

                if event == "ping":
                    await handle_ping(websocket)
                else:
                    logger.debug("Received WebSocket event: %s", event)

            except json.JSONDecodeError:
                await handle_error(
                    "E001",
                    "Invalid JSON format",
                    websocket,
                )
    except WebSocketDisconnect:
        await manager.disconnect(websocket)
    except Exception as e:
        logger.error("WebSocket error: %s", e)
        await manager.disconnect(websocket)


@router.websocket("")
async def task_websocket_endpoint(websocket: WebSocket) -> None:
    """WebSocket endpoint for task subscription streaming."""
    handler = get_subscription_handler()
    await handler.handle_connection(websocket)
