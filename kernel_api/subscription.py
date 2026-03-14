"""WebSocket subscription management for task updates."""

import asyncio
import json
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

from kernel_api.manager import (
    E_SUBSCRIPTION_FAILED,
    E_TASK_NOT_FOUND,
    E_WEBSOCKET_ERROR,
    TaskManager,
)
from kernel_api.schemas import (
    ErrorInfo,
    SubscribedMessage,
    TaskCompleteMessage,
    TaskErrorMessage,
    TaskRecord,
    TaskStatus,
    TaskTokenMessage,
)

WS_SUBSCRIBE = "subscribe"
WS_SUBSCRIBED = "subscribed"
WS_UNSUBSCRIBE = "unsubscribe"
WS_TASK_TOKEN = "task_token"
WS_TASK_COMPLETE = "task_complete"
WS_TASK_ERROR = "task_error"


class TaskSubscriptionHandler:
    """Handles WebSocket subscriptions for task updates."""

    def __init__(self, task_manager: TaskManager) -> None:
        self._task_manager = task_manager
        self._active_subscriptions: dict[str, list[WebSocket]] = {}

    async def handle_connection(self, websocket: WebSocket) -> None:
        await websocket.accept()
        task_id: str | None = None
        queue: asyncio.Queue[TaskRecord] | None = None

        try:
            while True:
                data = await websocket.receive_text()
                message = self._parse_message(data)

                if message is None:
                    await self._send_error(
                        websocket,
                        E_WEBSOCKET_ERROR,
                        "Invalid message format",
                    )
                    continue

                msg_type = message.get("type")

                if msg_type == WS_SUBSCRIBE:
                    task_id = message.get("task_id")
                    if task_id is None:
                        await self._send_error(
                            websocket,
                            E_SUBSCRIPTION_FAILED,
                            "Missing task_id",
                        )
                        continue

                    task = await self._task_manager.get_status(task_id)
                    if task is None:
                        await self._send_error(
                            websocket,
                            E_TASK_NOT_FOUND,
                            f"Task {task_id} not found",
                        )
                        continue

                    queue = self._task_manager.subscribe(task_id)
                    self._add_websocket_subscription(task_id, websocket)

                    await self._send_message(
                        websocket,
                        SubscribedMessage(task_id=task_id),
                    )

                    asyncio.create_task(self._stream_updates(websocket, queue, task_id))

                elif msg_type == WS_UNSUBSCRIBE:
                    task_id = message.get("task_id")
                    if task_id and queue:
                        self._task_manager.unsubscribe(task_id, queue)
                        self._remove_websocket_subscription(task_id, websocket)
                        queue = None

        except WebSocketDisconnect:
            pass
        finally:
            if task_id and queue:
                self._task_manager.unsubscribe(task_id, queue)
                self._remove_websocket_subscription(task_id, websocket)

    async def _stream_updates(
        self,
        websocket: WebSocket,
        queue: asyncio.Queue[TaskRecord],
        task_id: str,
    ) -> None:
        try:
            while True:
                task = await queue.get()
                if task.status == TaskStatus.COMPLETED:
                    await self._send_message(
                        websocket,
                        TaskCompleteMessage(task_id=task_id, result=task.result),
                    )
                    break
                elif task.status == TaskStatus.FAILED:
                    await self._send_message(
                        websocket,
                        TaskErrorMessage(
                            task_id=task_id,
                            error=task.error
                            or ErrorInfo(
                                code="E_TASK_FAILED",
                                message="Task failed",
                            ),
                        ),
                    )
                    break
                elif task.status == TaskStatus.CANCELLED:
                    await self._send_message(
                        websocket,
                        TaskErrorMessage(
                            task_id=task_id,
                            error=task.error
                            or ErrorInfo(
                                code="E_TASK_CANCELLED",
                                message="Task cancelled",
                            ),
                        ),
                    )
                    break
                elif task.progress:
                    await self._send_message(
                        websocket,
                        TaskTokenMessage(
                            task_id=task_id,
                            token="",
                            progress=task.progress,
                        ),
                    )
        except WebSocketDisconnect:
            pass

    def _parse_message(self, data: str) -> dict[str, Any] | None:
        try:
            message = json.loads(data)
            if isinstance(message, dict):
                return message
            return None
        except json.JSONDecodeError:
            return None

    async def _send_message(
        self,
        websocket: WebSocket,
        message: (
            SubscribedMessage
            | TaskCompleteMessage
            | TaskErrorMessage
            | TaskTokenMessage
        ),
    ) -> None:
        await websocket.send_text(message.model_dump_json())

    async def _send_error(
        self,
        websocket: WebSocket,
        code: str,
        message: str,
    ) -> None:
        error = ErrorInfo(code=code, message=message)
        await websocket.send_text(
            TaskErrorMessage(task_id="", error=error).model_dump_json()
        )

    def _add_websocket_subscription(self, task_id: str, websocket: WebSocket) -> None:
        if task_id not in self._active_subscriptions:
            self._active_subscriptions[task_id] = []
        self._active_subscriptions[task_id].append(websocket)

    def _remove_websocket_subscription(
        self, task_id: str, websocket: WebSocket
    ) -> None:
        if task_id in self._active_subscriptions:
            try:
                self._active_subscriptions[task_id].remove(websocket)
            except ValueError:
                pass
            if not self._active_subscriptions[task_id]:
                del self._active_subscriptions[task_id]
