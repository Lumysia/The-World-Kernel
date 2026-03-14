"""TaskManager and TaskStore for async task tracking."""

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Any

from kernel_api.schemas import (
    ErrorInfo,
    ProgressInfo,
    TaskRecord,
    TaskStatus,
    TaskType,
)

E_TASK_NOT_FOUND = "E101"
E_TASK_CANCELLED = "E102"
E_TASK_FAILED = "E103"
E_INVALID_TASK_ID = "E104"
E_SUBSCRIPTION_FAILED = "E105"
E_WEBSOCKET_ERROR = "E106"


class TaskStore:
    """In-memory storage for tasks with thread-safe access."""

    def __init__(self) -> None:
        self._tasks: dict[str, TaskRecord] = {}
        self._lock = asyncio.Lock()
        self._subscribers: dict[str, list[asyncio.Queue[TaskRecord]]] = {}

    async def add_task(self, task: TaskRecord) -> None:
        async with self._lock:
            self._tasks[task.task_id] = task
            self._subscribers[task.task_id] = []

    async def get_task(self, task_id: str) -> TaskRecord | None:
        async with self._lock:
            return self._tasks.get(task_id)

    async def update_task(self, task: TaskRecord) -> None:
        async with self._lock:
            self._tasks[task.task_id] = task
            queues = self._subscribers.get(task.task_id, [])
            for queue in queues:
                await queue.put(task)

    def subscribe(self, task_id: str) -> asyncio.Queue[TaskRecord]:
        queue: asyncio.Queue[TaskRecord] = asyncio.Queue()
        if task_id in self._subscribers:
            self._subscribers[task_id].append(queue)
        else:
            self._subscribers[task_id] = [queue]
        return queue

    def unsubscribe(self, task_id: str, queue: asyncio.Queue[TaskRecord]) -> None:
        if task_id in self._subscribers:
            try:
                self._subscribers[task_id].remove(queue)
            except ValueError:
                pass

    async def remove_task(self, task_id: str) -> bool:
        async with self._lock:
            if task_id in self._tasks:
                del self._tasks[task_id]
                queues = self._subscribers.pop(task_id, [])
                for q in queues:
                    while not q.empty():
                        try:
                            q.get_nowait()
                        except asyncio.QueueEmpty:
                            break
                return True
            return False


class TaskManager:
    """Manager for async task lifecycle."""

    def __init__(self, store: TaskStore | None = None) -> None:
        self._store = store or TaskStore()

    async def create_task(self, task_type: TaskType, request: dict[str, Any]) -> str:
        task_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        task = TaskRecord(
            task_id=task_id,
            task_type=task_type,
            status=TaskStatus.PENDING,
            request=request,
            created_at=now,
            updated_at=now,
        )
        await self._store.add_task(task)
        return task_id

    async def get_status(self, task_id: str) -> TaskRecord | None:
        return await self._store.get_task(task_id)

    async def update_status(
        self,
        task_id: str,
        status: TaskStatus,
        progress: ProgressInfo | None = None,
    ) -> None:
        task = await self._store.get_task(task_id)
        if task is None:
            raise ValueError(f"{E_TASK_NOT_FOUND}: Task {task_id} not found")
        now = datetime.now(timezone.utc)
        updated_task = TaskRecord(
            task_id=task.task_id,
            task_type=task.task_type,
            status=status,
            request=task.request,
            result=task.result,
            error=task.error,
            progress=progress or task.progress,
            created_at=task.created_at,
            updated_at=now,
            completed_at=task.completed_at,
        )
        await self._store.update_task(updated_task)

    async def set_result(self, task_id: str, result: Any) -> None:
        task = await self._store.get_task(task_id)
        if task is None:
            raise ValueError(f"{E_TASK_NOT_FOUND}: Task {task_id} not found")
        now = datetime.now(timezone.utc)
        updated_task = TaskRecord(
            task_id=task.task_id,
            task_type=task.task_type,
            status=TaskStatus.COMPLETED,
            request=task.request,
            result=result,
            error=task.error,
            progress=task.progress,
            created_at=task.created_at,
            updated_at=now,
            completed_at=now,
        )
        await self._store.update_task(updated_task)

    async def set_error(self, task_id: str, error: ErrorInfo) -> None:
        task = await self._store.get_task(task_id)
        if task is None:
            raise ValueError(f"{E_TASK_NOT_FOUND}: Task {task_id} not found")
        now = datetime.now(timezone.utc)
        updated_task = TaskRecord(
            task_id=task.task_id,
            task_type=task.task_type,
            status=TaskStatus.FAILED,
            request=task.request,
            result=task.result,
            error=error,
            progress=task.progress,
            created_at=task.created_at,
            updated_at=now,
            completed_at=now,
        )
        await self._store.update_task(updated_task)

    async def cancel_task(self, task_id: str) -> bool:
        task = await self._store.get_task(task_id)
        if task is None:
            return False
        if task.status in (
            TaskStatus.COMPLETED,
            TaskStatus.FAILED,
            TaskStatus.CANCELLED,
        ):
            return False
        now = datetime.now(timezone.utc)
        updated_task = TaskRecord(
            task_id=task.task_id,
            task_type=task.task_type,
            status=TaskStatus.CANCELLED,
            request=task.request,
            result=task.result,
            error=ErrorInfo(
                code=E_TASK_CANCELLED,
                message="Task was cancelled",
            ),
            progress=task.progress,
            created_at=task.created_at,
            updated_at=now,
            completed_at=now,
        )
        await self._store.update_task(updated_task)
        return True

    def subscribe(self, task_id: str) -> asyncio.Queue[TaskRecord]:
        return self._store.subscribe(task_id)

    def unsubscribe(self, task_id: str, queue: asyncio.Queue[TaskRecord]) -> None:
        self._store.unsubscribe(task_id, queue)
