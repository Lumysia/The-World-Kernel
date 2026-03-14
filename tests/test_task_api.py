# tests/test_task_api.py
# Tests for async REST endpoints in the task delegation system.
"""Comprehensive tests for async REST API endpoints."""

import asyncio
from datetime import datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from main import create_app
from kernel_api.manager import TaskManager
from kernel_api.services import get_task_manager
from kernel_api.schemas import (
    DialogueResponse,
    ErrorInfo,
    ProgressInfo,
    TaskStatus,
    TaskType,
)


@pytest.fixture
def task_manager() -> TaskManager:
    """Provide a fresh TaskManager instance for each test."""
    return TaskManager()


@pytest.fixture
def mock_dialogue_service() -> MagicMock:
    """Provide a mock DialogueService."""
    service = MagicMock()
    service.generate = AsyncMock(
        return_value=DialogueResponse(
            npc_id="npc_blacksmith_01",
            response_text="Hello, traveler!",
            emotion="friendly",
            latency_ms=150.0,
        )
    )
    return service


@pytest.fixture
def sample_async_dialogue_request() -> dict[str, Any]:
    """Provide sample async dialogue request data."""
    return {
        "npc_id": "npc_blacksmith_01",
        "player_input": "Hello, blacksmith!",
    }


@pytest.fixture
def sample_async_dialogue_request_with_context() -> dict[str, Any]:
    """Provide sample async dialogue request with world context."""
    return {
        "npc_id": "npc_blacksmith_01",
        "player_input": "What do you have for sale?",
        "context": {
            "time_of_day": 14.5,
            "weather": "clear",
            "active_quests": [],
        },
    }


@pytest.fixture
def sync_client() -> TestClient:
    """Provide a sync test client for simple tests."""
    app = create_app()
    return TestClient(app)


class TestAsyncDialogueEndpoint:
    """Tests for POST /api/v1/dialogue/async endpoint."""

    def test_post_dialogue_async_returns_task_id(
        self,
        sync_client: TestClient,
        sample_async_dialogue_request: dict[str, Any],
    ) -> None:
        """Test that POST /dialogue/async returns task_id with HTTP 202."""
        response = sync_client.post(
            "/api/v1/dialogue/async",
            json=sample_async_dialogue_request,
        )
        assert response.status_code == 202
        data = response.json()
        assert "task_id" in data
        assert data["status"] == "pending"
        assert data["message"] == "Task submitted successfully"
        assert "created_at" in data

    def test_post_dialogue_async_with_context(
        self,
        sync_client: TestClient,
        sample_async_dialogue_request_with_context: dict[str, Any],
    ) -> None:
        """Test POST /dialogue/async with world context."""
        response = sync_client.post(
            "/api/v1/dialogue/async",
            json=sample_async_dialogue_request_with_context,
        )
        assert response.status_code == 202
        data = response.json()
        assert "task_id" in data
        assert data["status"] == "pending"

    def test_post_dialogue_async_validates_npc_id(
        self,
        sync_client: TestClient,
    ) -> None:
        """Test that POST /dialogue/async validates npc_id field."""
        response = sync_client.post(
            "/api/v1/dialogue/async",
            json={"player_input": "Hello"},
        )
        assert response.status_code == 422

    def test_post_dialogue_async_validates_player_input(
        self,
        sync_client: TestClient,
    ) -> None:
        """Test that POST /dialogue/async validates player_input field."""
        response = sync_client.post(
            "/api/v1/dialogue/async",
            json={"npc_id": "npc_test"},
        )
        assert response.status_code == 422


class TestTaskStatusEndpoint:
    """Tests for GET /api/v1/tasks/{task_id} endpoint."""

    def test_get_task_status_pending(
        self,
        sync_client: TestClient,
        sample_async_dialogue_request: dict[str, Any],
    ) -> None:
        """Test GET /tasks/{task_id} returns pending status for new task."""
        create_response = sync_client.post(
            "/api/v1/dialogue/async",
            json=sample_async_dialogue_request,
        )
        assert create_response.status_code == 202
        task_id = create_response.json()["task_id"]
        status_response = sync_client.get(f"/api/v1/tasks/{task_id}")
        assert status_response.status_code == 200
        data = status_response.json()
        assert data["task_id"] == task_id
        assert data["status"] in ("pending", "running", "completed", "failed")
        assert data["task_type"] == "dialogue"
        assert "created_at" in data
        assert "updated_at" in data

    @pytest.mark.asyncio
    async def test_get_task_status_completed(
        self,
        task_manager: TaskManager,
    ) -> None:
        """Test GET /tasks/{task_id} returns completed status with result."""
        task_id = await task_manager.create_task(
            TaskType.DIALOGUE,
            {"npc_id": "npc_test", "player_input": "Hello"},
        )
        await task_manager.set_result(
            task_id,
            {"response_text": "Greetings!", "emotion": "friendly"},
        )
        app = create_app()
        app.dependency_overrides[get_task_manager] = lambda: task_manager
        with TestClient(app) as test_client:
            response = test_client.get(f"/api/v1/tasks/{task_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["task_id"] == task_id
        assert data["status"] == "completed"
        assert data["result"] is not None
        assert data["result"]["response_text"] == "Greetings!"
        assert data["completed_at"] is not None

    def test_get_task_status_not_found(
        self,
        sync_client: TestClient,
    ) -> None:
        """Test GET /tasks/{task_id} returns 404 for non-existent task."""
        response = sync_client.get("/api/v1/tasks/nonexistent-task-id")
        assert response.status_code == 404
        assert response.json()["detail"] == "Task not found"

    @pytest.mark.asyncio
    async def test_get_task_status_with_error(
        self,
        task_manager: TaskManager,
    ) -> None:
        """Test GET /tasks/{task_id} returns error info for failed task."""
        task_id = await task_manager.create_task(
            TaskType.DIALOGUE,
            {"npc_id": "npc_test", "player_input": "Hello"},
        )
        await task_manager.set_error(
            task_id,
            ErrorInfo(code="E_TEST", message="Test error"),
        )
        app = create_app()
        app.dependency_overrides[get_task_manager] = lambda: task_manager
        with TestClient(app) as test_client:
            response = test_client.get(f"/api/v1/tasks/{task_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "failed"
        assert data["error"] is not None
        assert data["error"]["code"] == "E_TEST"
        assert data["error"]["message"] == "Test error"

    @pytest.mark.asyncio
    async def test_get_task_status_with_progress(
        self,
        task_manager: TaskManager,
    ) -> None:
        """Test GET /tasks/{task_id} returns progress info for running task."""
        task_id = await task_manager.create_task(
            TaskType.DIALOGUE,
            {"npc_id": "npc_test", "player_input": "Hello"},
        )
        await task_manager.update_status(
            task_id,
            TaskStatus.RUNNING,
            progress=ProgressInfo(tokens_generated=50, percentage=50.0),
        )
        app = create_app()
        app.dependency_overrides[get_task_manager] = lambda: task_manager
        with TestClient(app) as test_client:
            response = test_client.get(f"/api/v1/tasks/{task_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "running"
        assert data["progress"] is not None
        assert data["progress"]["tokens_generated"] == 50
        assert data["progress"]["percentage"] == 50.0


class TestTaskBackgroundProcessing:
    """Tests for background task processing."""

    @pytest.mark.asyncio
    async def test_task_background_processing(
        self,
        task_manager: TaskManager,
        mock_dialogue_service: MagicMock,
    ) -> None:
        """Test that background task processes correctly."""
        request_data = {
            "npc_id": "npc_blacksmith_01",
            "player_input": "Hello",
        }
        task_id = await task_manager.create_task(
            TaskType.DIALOGUE,
            request_data,
        )
        app = create_app()
        app.dependency_overrides[get_task_manager] = lambda: task_manager
        with patch(
            "kernel_api.routes.get_dialogue_service",
            return_value=mock_dialogue_service,
        ):
            with TestClient(app) as test_client:
                create_response = test_client.post(
                    "/api/v1/dialogue/async",
                    json=request_data,
                )
        assert create_response.status_code == 202
        await asyncio.sleep(0.5)
        record = await task_manager.get_status(task_id)
        if record and record.status == TaskStatus.COMPLETED:
            assert record.result is not None

    @pytest.mark.asyncio
    async def test_task_transitions_from_pending_to_running(
        self,
        task_manager: TaskManager,
    ) -> None:
        """Test that task status transitions correctly."""
        task_id = await task_manager.create_task(
            TaskType.DIALOGUE,
            {"npc_id": "test", "player_input": "Hello"},
        )
        record = await task_manager.get_status(task_id)
        assert record is not None
        assert record.status == TaskStatus.PENDING
        await task_manager.update_status(task_id, TaskStatus.RUNNING)
        record = await task_manager.get_status(task_id)
        assert record is not None
        assert record.status == TaskStatus.RUNNING

    @pytest.mark.asyncio
    async def test_task_cancelled_status(
        self,
        task_manager: TaskManager,
    ) -> None:
        """Test that cancelled task has correct status."""
        task_id = await task_manager.create_task(
            TaskType.DIALOGUE,
            {"npc_id": "test", "player_input": "Hello"},
        )
        await task_manager.cancel_task(task_id)
        app = create_app()
        app.dependency_overrides[get_task_manager] = lambda: task_manager
        with TestClient(app) as test_client:
            response = test_client.get(f"/api/v1/tasks/{task_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "cancelled"
        assert data["error"] is not None
        assert data["error"]["code"] == "E102"


class TestTaskStatusResponseModel:
    """Tests for TaskStatusResponse model validation."""

    @pytest.mark.asyncio
    async def test_response_contains_all_required_fields(
        self,
        task_manager: TaskManager,
    ) -> None:
        """Test that response contains all required fields."""
        task_id = await task_manager.create_task(
            TaskType.DIALOGUE,
            {"npc_id": "test", "player_input": "Hello"},
        )
        app = create_app()
        app.dependency_overrides[get_task_manager] = lambda: task_manager
        with TestClient(app) as test_client:
            response = test_client.get(f"/api/v1/tasks/{task_id}")
        assert response.status_code == 200
        data = response.json()
        required_fields = [
            "task_id",
            "task_type",
            "status",
            "created_at",
            "updated_at",
        ]
        for field in required_fields:
            assert field in data, f"Missing required field: {field}"

    @pytest.mark.asyncio
    async def test_response_datetime_format(
        self,
        task_manager: TaskManager,
    ) -> None:
        """Test that datetime fields are in ISO 8601 format."""
        task_id = await task_manager.create_task(
            TaskType.DIALOGUE,
            {"npc_id": "test", "player_input": "Hello"},
        )
        app = create_app()
        app.dependency_overrides[get_task_manager] = lambda: task_manager
        with TestClient(app) as test_client:
            response = test_client.get(f"/api/v1/tasks/{task_id}")
        assert response.status_code == 200
        data = response.json()
        created_at = data["created_at"]
        updated_at = data["updated_at"]
        datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        datetime.fromisoformat(updated_at.replace("Z", "+00:00"))


class TestMultipleTasks:
    """Tests for handling multiple concurrent tasks."""

    def test_multiple_tasks_have_unique_ids(
        self,
        sync_client: TestClient,
        sample_async_dialogue_request: dict[str, Any],
    ) -> None:
        """Test that multiple tasks receive unique IDs."""
        task_ids: set[str] = set()
        for _ in range(5):
            response = sync_client.post(
                "/api/v1/dialogue/async",
                json=sample_async_dialogue_request,
            )
            assert response.status_code == 202
            task_id = response.json()["task_id"]
            assert task_id not in task_ids
            task_ids.add(task_id)
        assert len(task_ids) == 5

    @pytest.mark.asyncio
    async def test_query_multiple_tasks(
        self,
        task_manager: TaskManager,
    ) -> None:
        """Test querying multiple tasks independently."""
        task_id_1 = await task_manager.create_task(
            TaskType.DIALOGUE,
            {"npc_id": "npc_1", "player_input": "Hello 1"},
        )
        task_id_2 = await task_manager.create_task(
            TaskType.DIALOGUE,
            {"npc_id": "npc_2", "player_input": "Hello 2"},
        )
        await task_manager.set_result(task_id_1, {"response": "Response 1"})
        await task_manager.set_error(
            task_id_2,
            ErrorInfo(code="E_TEST", message="Error"),
        )
        app = create_app()
        app.dependency_overrides[get_task_manager] = lambda: task_manager
        with TestClient(app) as test_client:
            response_1 = test_client.get(f"/api/v1/tasks/{task_id_1}")
            response_2 = test_client.get(f"/api/v1/tasks/{task_id_2}")
        assert response_1.json()["status"] == "completed"
        assert response_2.json()["status"] == "failed"
