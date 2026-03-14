# tests/test_task_manager.py
# Tests for TaskManager and TaskStore async task delegation system.
"""Comprehensive tests for TaskManager and TaskStore components."""

import asyncio
from datetime import datetime, timezone

import pytest

from kernel_api.manager import (
    E_TASK_CANCELLED,
    E_TASK_NOT_FOUND,
    TaskManager,
    TaskStore,
)
from kernel_api.schemas import (
    ErrorInfo,
    ProgressInfo,
    TaskRecord,
    TaskStatus,
    TaskType,
)


@pytest.fixture
def task_store() -> TaskStore:
    """Provide a fresh TaskStore instance for each test."""
    return TaskStore()


@pytest.fixture
def task_manager(task_store: TaskStore) -> TaskManager:
    """Provide a TaskManager with injected TaskStore."""
    return TaskManager(store=task_store)


@pytest.fixture
def sample_task_request() -> dict[str, str]:
    """Provide sample task request data."""
    return {
        "npc_id": "npc_blacksmith_01",
        "player_input": "Hello, blacksmith!",
    }


@pytest.fixture
def sample_progress() -> ProgressInfo:
    """Provide sample progress information."""
    return ProgressInfo(
        tokens_generated=50,
        estimated_total=100,
        percentage=50.0,
    )


@pytest.fixture
def sample_error() -> ErrorInfo:
    """Provide sample error information."""
    return ErrorInfo(
        code="E_TEST_ERROR",
        message="Test error occurred",
        details={"reason": "testing"},
    )


class TestTaskStore:
    """Tests for TaskStore class."""

    @pytest.mark.asyncio
    async def test_add_task_stores_record(self, task_store: TaskStore) -> None:
        """Test that add_task stores the task record."""
        now = datetime.now(timezone.utc)
        task = TaskRecord(
            task_id="test-task-001",
            task_type=TaskType.DIALOGUE,
            status=TaskStatus.PENDING,
            request={"npc_id": "test"},
            created_at=now,
            updated_at=now,
        )
        await task_store.add_task(task)
        result = await task_store.get_task("test-task-001")
        assert result is not None
        assert result.task_id == "test-task-001"
        assert result.status == TaskStatus.PENDING

    @pytest.mark.asyncio
    async def test_get_task_returns_none_for_nonexistent(
        self, task_store: TaskStore
    ) -> None:
        """Test that get_task returns None for nonexistent task."""
        result = await task_store.get_task("nonexistent-task-id")
        assert result is None

    @pytest.mark.asyncio
    async def test_update_task_modifies_record(self, task_store: TaskStore) -> None:
        """Test that update_task modifies the stored record."""
        now = datetime.now(timezone.utc)
        task = TaskRecord(
            task_id="test-task-002",
            task_type=TaskType.DIALOGUE,
            status=TaskStatus.PENDING,
            request={"npc_id": "test"},
            created_at=now,
            updated_at=now,
        )
        await task_store.add_task(task)
        updated_task = TaskRecord(
            task_id="test-task-002",
            task_type=TaskType.DIALOGUE,
            status=TaskStatus.RUNNING,
            request={"npc_id": "test"},
            created_at=now,
            updated_at=datetime.now(timezone.utc),
        )
        await task_store.update_task(updated_task)
        result = await task_store.get_task("test-task-002")
        assert result is not None
        assert result.status == TaskStatus.RUNNING

    @pytest.mark.asyncio
    async def test_remove_task_deletes_record(self, task_store: TaskStore) -> None:
        """Test that remove_task deletes the task record."""
        now = datetime.now(timezone.utc)
        task = TaskRecord(
            task_id="test-task-003",
            task_type=TaskType.DIALOGUE,
            status=TaskStatus.PENDING,
            request={"npc_id": "test"},
            created_at=now,
            updated_at=now,
        )
        await task_store.add_task(task)
        removed = await task_store.remove_task("test-task-003")
        assert removed is True
        result = await task_store.get_task("test-task-003")
        assert result is None

    @pytest.mark.asyncio
    async def test_remove_task_returns_false_for_nonexistent(
        self, task_store: TaskStore
    ) -> None:
        """Test that remove_task returns False for nonexistent task."""
        removed = await task_store.remove_task("nonexistent-task-id")
        assert removed is False

    def test_subscribe_creates_queue(self, task_store: TaskStore) -> None:
        """Test that subscribe creates and returns a queue."""
        queue = task_store.subscribe("test-task-004")
        assert isinstance(queue, asyncio.Queue)

    def test_unsubscribe_removes_queue(self, task_store: TaskStore) -> None:
        """Test that unsubscribe removes the queue from subscribers."""
        queue = task_store.subscribe("test-task-005")
        task_store.unsubscribe("test-task-005", queue)
        assert (
            "test-task-005" not in task_store._subscribers
            or queue not in task_store._subscribers.get("test-task-005", [])
        )


class TestTaskManager:
    """Tests for TaskManager class."""

    @pytest.mark.asyncio
    async def test_create_task(
        self, task_manager: TaskManager, sample_task_request: dict[str, str]
    ) -> None:
        """Test that create_task returns a valid task_id."""
        task_id = await task_manager.create_task(TaskType.DIALOGUE, sample_task_request)
        assert task_id is not None
        assert isinstance(task_id, str)
        assert len(task_id) == 36
        record = await task_manager.get_status(task_id)
        assert record is not None
        assert record.status == TaskStatus.PENDING
        assert record.task_type == TaskType.DIALOGUE

    @pytest.mark.asyncio
    async def test_get_status(
        self, task_manager: TaskManager, sample_task_request: dict[str, str]
    ) -> None:
        """Test that get_status returns the correct task record."""
        task_id = await task_manager.create_task(TaskType.DIALOGUE, sample_task_request)
        record = await task_manager.get_status(task_id)
        assert record is not None
        assert record.task_id == task_id
        assert record.task_type == TaskType.DIALOGUE
        assert record.status == TaskStatus.PENDING
        assert record.request == sample_task_request

    @pytest.mark.asyncio
    async def test_get_status_not_found(self, task_manager: TaskManager) -> None:
        """Test that get_status returns None for nonexistent task."""
        record = await task_manager.get_status("nonexistent-task-id")
        assert record is None

    @pytest.mark.asyncio
    async def test_update_status(
        self,
        task_manager: TaskManager,
        sample_task_request: dict[str, str],
        sample_progress: ProgressInfo,
    ) -> None:
        """Test that update_status changes the task status."""
        task_id = await task_manager.create_task(TaskType.DIALOGUE, sample_task_request)
        await task_manager.update_status(
            task_id, TaskStatus.RUNNING, progress=sample_progress
        )
        record = await task_manager.get_status(task_id)
        assert record is not None
        assert record.status == TaskStatus.RUNNING
        assert record.progress is not None
        assert record.progress.tokens_generated == 50

    @pytest.mark.asyncio
    async def test_update_status_raises_for_nonexistent(
        self, task_manager: TaskManager, sample_progress: ProgressInfo
    ) -> None:
        """Test that update_status raises ValueError for nonexistent task."""
        with pytest.raises(ValueError) as exc_info:
            await task_manager.update_status(
                "nonexistent-task-id", TaskStatus.RUNNING, progress=sample_progress
            )
        assert E_TASK_NOT_FOUND in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_set_result(
        self, task_manager: TaskManager, sample_task_request: dict[str, str]
    ) -> None:
        """Test that set_result updates task with result and completed status."""
        task_id = await task_manager.create_task(TaskType.DIALOGUE, sample_task_request)
        result = {"response_text": "Hello, traveler!", "emotion": "friendly"}
        await task_manager.set_result(task_id, result)
        record = await task_manager.get_status(task_id)
        assert record is not None
        assert record.status == TaskStatus.COMPLETED
        assert record.result == result
        assert record.completed_at is not None

    @pytest.mark.asyncio
    async def test_set_result_raises_for_nonexistent(
        self, task_manager: TaskManager
    ) -> None:
        """Test that set_result raises ValueError for nonexistent task."""
        with pytest.raises(ValueError) as exc_info:
            await task_manager.set_result("nonexistent-task-id", {"result": "test"})
        assert E_TASK_NOT_FOUND in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_set_error(
        self,
        task_manager: TaskManager,
        sample_task_request: dict[str, str],
        sample_error: ErrorInfo,
    ) -> None:
        """Test that set_error updates task with error and failed status."""
        task_id = await task_manager.create_task(TaskType.DIALOGUE, sample_task_request)
        await task_manager.set_error(task_id, sample_error)
        record = await task_manager.get_status(task_id)
        assert record is not None
        assert record.status == TaskStatus.FAILED
        assert record.error is not None
        assert record.error.code == "E_TEST_ERROR"
        assert record.error.message == "Test error occurred"
        assert record.completed_at is not None

    @pytest.mark.asyncio
    async def test_set_error_raises_for_nonexistent(
        self, task_manager: TaskManager, sample_error: ErrorInfo
    ) -> None:
        """Test that set_error raises ValueError for nonexistent task."""
        with pytest.raises(ValueError) as exc_info:
            await task_manager.set_error("nonexistent-task-id", sample_error)
        assert E_TASK_NOT_FOUND in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_cancel_task(
        self, task_manager: TaskManager, sample_task_request: dict[str, str]
    ) -> None:
        """Test that cancel_task sets task status to cancelled."""
        task_id = await task_manager.create_task(TaskType.DIALOGUE, sample_task_request)
        cancelled = await task_manager.cancel_task(task_id)
        assert cancelled is True
        record = await task_manager.get_status(task_id)
        assert record is not None
        assert record.status == TaskStatus.CANCELLED
        assert record.error is not None
        assert record.error.code == E_TASK_CANCELLED
        assert record.completed_at is not None

    @pytest.mark.asyncio
    async def test_cancel_task_returns_false_for_nonexistent(
        self, task_manager: TaskManager
    ) -> None:
        """Test that cancel_task returns False for nonexistent task."""
        cancelled = await task_manager.cancel_task("nonexistent-task-id")
        assert cancelled is False

    @pytest.mark.asyncio
    async def test_cancel_task_returns_false_for_completed(
        self, task_manager: TaskManager, sample_task_request: dict[str, str]
    ) -> None:
        """Test that cancel_task returns False for already completed task."""
        task_id = await task_manager.create_task(TaskType.DIALOGUE, sample_task_request)
        await task_manager.set_result(task_id, {"result": "done"})
        cancelled = await task_manager.cancel_task(task_id)
        assert cancelled is False
        record = await task_manager.get_status(task_id)
        assert record is not None
        assert record.status == TaskStatus.COMPLETED

    @pytest.mark.asyncio
    async def test_cancel_task_returns_false_for_failed(
        self,
        task_manager: TaskManager,
        sample_task_request: dict[str, str],
        sample_error: ErrorInfo,
    ) -> None:
        """Test that cancel_task returns False for already failed task."""
        task_id = await task_manager.create_task(TaskType.DIALOGUE, sample_task_request)
        await task_manager.set_error(task_id, sample_error)
        cancelled = await task_manager.cancel_task(task_id)
        assert cancelled is False
        record = await task_manager.get_status(task_id)
        assert record is not None
        assert record.status == TaskStatus.FAILED

    @pytest.mark.asyncio
    async def test_cancel_task_returns_false_for_already_cancelled(
        self, task_manager: TaskManager, sample_task_request: dict[str, str]
    ) -> None:
        """Test that cancel_task returns False for already cancelled task."""
        task_id = await task_manager.create_task(TaskType.DIALOGUE, sample_task_request)
        first_cancel = await task_manager.cancel_task(task_id)
        assert first_cancel is True
        second_cancel = await task_manager.cancel_task(task_id)
        assert second_cancel is False

    def test_subscribe(self, task_manager: TaskManager) -> None:
        """Test that subscribe returns a queue for task updates."""
        queue = task_manager.subscribe("test-task-subscribe")
        assert isinstance(queue, asyncio.Queue)

    def test_unsubscribe(self, task_manager: TaskManager) -> None:
        """Test that unsubscribe removes the queue from subscribers."""
        queue = task_manager.subscribe("test-task-unsubscribe")
        task_manager.unsubscribe("test-task-unsubscribe", queue)
        assert (
            "test-task-unsubscribe" not in task_manager._store._subscribers
            or queue
            not in task_manager._store._subscribers.get("test-task-unsubscribe", [])
        )

    @pytest.mark.asyncio
    async def test_task_not_found(self, task_manager: TaskManager) -> None:
        """Test that get_status returns None for non-existent task."""
        record = await task_manager.get_status("non-existent-task-id")
        assert record is None

    @pytest.mark.asyncio
    async def test_create_task_with_action_type(
        self, task_manager: TaskManager
    ) -> None:
        """Test creating a task with ACTION type."""
        request = {"action_type": "move", "target": "position_100_0_50"}
        task_id = await task_manager.create_task(TaskType.ACTION, request)
        record = await task_manager.get_status(task_id)
        assert record is not None
        assert record.task_type == TaskType.ACTION

    @pytest.mark.asyncio
    async def test_create_task_with_generation_type(
        self, task_manager: TaskManager
    ) -> None:
        """Test creating a task with GENERATION type."""
        request = {"seed": 12345, "biome": "forest"}
        task_id = await task_manager.create_task(TaskType.GENERATION, request)
        record = await task_manager.get_status(task_id)
        assert record is not None
        assert record.task_type == TaskType.GENERATION

    @pytest.mark.asyncio
    async def test_update_status_preserves_result(
        self, task_manager: TaskManager, sample_task_request: dict[str, str]
    ) -> None:
        """Test that update_status preserves existing result."""
        task_id = await task_manager.create_task(TaskType.DIALOGUE, sample_task_request)
        await task_manager.set_result(task_id, {"response": "test"})
        await task_manager.update_status(task_id, TaskStatus.COMPLETED)
        record = await task_manager.get_status(task_id)
        assert record is not None
        assert record.result == {"response": "test"}

    @pytest.mark.asyncio
    async def test_multiple_subscribers_receive_updates(
        self, task_manager: TaskManager, sample_task_request: dict[str, str]
    ) -> None:
        """Test that multiple subscribers receive task updates."""
        task_id = await task_manager.create_task(TaskType.DIALOGUE, sample_task_request)
        queue1 = task_manager.subscribe(task_id)
        queue2 = task_manager.subscribe(task_id)
        await task_manager.update_status(task_id, TaskStatus.RUNNING)
        update1 = await asyncio.wait_for(queue1.get(), timeout=1.0)
        update2 = await asyncio.wait_for(queue2.get(), timeout=1.0)
        assert update1.status == TaskStatus.RUNNING
        assert update2.status == TaskStatus.RUNNING
        task_manager.unsubscribe(task_id, queue1)
        task_manager.unsubscribe(task_id, queue2)
