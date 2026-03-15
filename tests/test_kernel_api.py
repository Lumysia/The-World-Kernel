# tests/test_kernel_api.py
# Comprehensive tests for kernel_api module per TDD-1-Bridge.md.
# Covers schemas, REST API, WebSocket, and ProxyWar validation.
"""Tests for The Bridge kernel_api module."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from kernel_api.schemas import (
    ActionType,
    CheckpointRequest,
    CheckpointResponse,
    DialogueRequest,
    DialogueResponse,
    EntitySnapshot,
    EntityType,
    HealthStatus,
    InventoryState,
    Item,
    ItemRarity,
    LLMIntent,
    PlayerPosition,
    Position3D,
    QuestRef,
    StateResponse,
    ValidationResult,
    VisibleEntities,
    WeatherCondition,
    WorldContext,
)
from kernel_api.routes import router
from kernel_api.websocket import (
    ActionValidatedPayload,
    CheckpointCompletePayload,
    ConnectionManager,
    DialogueStreamPayload,
    ErrorPayload,
    PingPayload,
    PongPayload,
    StateUpdatePayload,
    handle_action_validated,
    handle_checkpoint_complete,
    handle_dialogue_stream,
    handle_error,
    handle_ping,
    handle_state_update,
)
from kernel_api.proxywar import (
    ProxyWarValidator,
    ValidationConfig,
)


class TestPosition3D:
    """Tests for Position3D model."""

    def test_valid_position(self):
        pos = Position3D(x=100.0, y=200.0, z=300.0)
        assert pos.x == 100.0
        assert pos.y == 200.0
        assert pos.z == 300.0

    def test_position_at_bounds(self):
        pos = Position3D(x=-1000000, y=0, z=1000000)
        assert pos.x == -1000000
        assert pos.z == 1000000

    def test_position_exceeds_max_bound(self):
        with pytest.raises(ValidationError):
            Position3D(x=1000001, y=0, z=0)

    def test_position_below_min_bound(self):
        with pytest.raises(ValidationError):
            Position3D(x=0, y=-1000001, z=0)


class TestEntityType:
    """Tests for EntityType enum."""

    def test_entity_type_values(self):
        assert EntityType.NPC == "npc"
        assert EntityType.ITEM == "item"
        assert EntityType.OBSTACLE == "obstacle"
        assert EntityType.TRIGGER == "trigger"

    def test_entity_type_from_string(self):
        assert EntityType("npc") == EntityType.NPC
        assert EntityType("item") == EntityType.ITEM


class TestItemRarity:
    """Tests for ItemRarity enum."""

    def test_rarity_values(self):
        assert ItemRarity.COMMON == "common"
        assert ItemRarity.UNCOMMON == "uncommon"
        assert ItemRarity.RARE == "rare"
        assert ItemRarity.LEGENDARY == "legendary"


class TestWeatherCondition:
    """Tests for WeatherCondition enum."""

    def test_weather_values(self):
        assert WeatherCondition.CLEAR == "clear"
        assert WeatherCondition.CLOUDY == "cloudy"
        assert WeatherCondition.RAIN == "rain"
        assert WeatherCondition.STORM == "storm"
        assert WeatherCondition.FOG == "fog"


class TestActionType:
    """Tests for ActionType enum."""

    def test_action_type_values(self):
        assert ActionType.MOVE == "move"
        assert ActionType.SPEAK == "speak"
        assert ActionType.INTERACT == "interact"
        assert ActionType.ATTACK == "attack"
        assert ActionType.USE_ITEM == "use_item"


class TestPlayerPosition:
    """Tests for PlayerPosition model."""

    def test_valid_player_position(self):
        now = datetime.now(UTC)
        pos = PlayerPosition(
            position=Position3D(x=10.0, y=20.0, z=30.0),
            rotation=45.0,
            zone_id="zone_001",
            timestamp=now,
        )
        assert pos.rotation == 45.0
        assert pos.zone_id == "zone_001"

    def test_rotation_bounds(self):
        now = datetime.now(UTC)
        pos = PlayerPosition(
            position=Position3D(x=0, y=0, z=0),
            rotation=360,
            zone_id="zone",
            timestamp=now,
        )
        assert pos.rotation == 360

    def test_rotation_exceeds_max(self):
        now = datetime.now(UTC)
        with pytest.raises(ValidationError):
            PlayerPosition(
                position=Position3D(x=0, y=0, z=0),
                rotation=361,
                zone_id="zone",
                timestamp=now,
            )

    def test_rotation_below_min(self):
        now = datetime.now(UTC)
        with pytest.raises(ValidationError):
            PlayerPosition(
                position=Position3D(x=0, y=0, z=0),
                rotation=-1,
                zone_id="zone",
                timestamp=now,
            )

    def test_zone_id_max_length(self):
        now = datetime.now(UTC)
        long_zone = "z" * 64
        pos = PlayerPosition(
            position=Position3D(x=0, y=0, z=0),
            rotation=0,
            zone_id=long_zone,
            timestamp=now,
        )
        assert len(pos.zone_id) == 64


class TestEntitySnapshot:
    """Tests for EntitySnapshot model."""

    def test_valid_entity_snapshot(self):
        snapshot = EntitySnapshot(
            entity_id="entity_001",
            entity_type=EntityType.NPC,
            position=Position3D(x=10.0, y=0.0, z=5.0),
            distance=11.18,
        )
        assert snapshot.entity_id == "entity_001"
        assert snapshot.entity_type == EntityType.NPC
        assert snapshot.distance == 11.18

    def test_distance_must_be_non_negative(self):
        with pytest.raises(ValidationError):
            EntitySnapshot(
                entity_id="entity_001",
                entity_type=EntityType.NPC,
                position=Position3D(x=0, y=0, z=0),
                distance=-1.0,
            )


class TestVisibleEntities:
    """Tests for VisibleEntities model."""

    def test_valid_visible_entities(self):
        entities = [
            EntitySnapshot(
                entity_id="npc_001",
                entity_type=EntityType.NPC,
                position=Position3D(x=10.0, y=0.0, z=0.0),
                distance=10.0,
            )
        ]
        visible = VisibleEntities(
            entities=entities,
            visibility_mask=1,
            max_range=100.0,
        )
        assert len(visible.entities) == 1
        assert visible.max_range == 100.0

    def test_empty_entities_list(self):
        visible = VisibleEntities(
            entities=[],
            visibility_mask=0,
            max_range=50.0,
        )
        assert len(visible.entities) == 0

    def test_max_range_bounds(self):
        with pytest.raises(ValidationError):
            VisibleEntities(
                entities=[],
                visibility_mask=0,
                max_range=1001.0,
            )


class TestItem:
    """Tests for Item model."""

    def test_valid_item(self):
        item = Item(
            item_id="sword_001",
            name="Iron Sword",
            quantity=1,
            rarity=ItemRarity.COMMON,
        )
        assert item.item_id == "sword_001"
        assert item.quantity == 1

    def test_quantity_min_value(self):
        with pytest.raises(ValidationError):
            Item(
                item_id="sword_001",
                name="Iron Sword",
                quantity=0,
                rarity=ItemRarity.COMMON,
            )


class TestInventoryState:
    """Tests for InventoryState model."""

    def test_valid_inventory(self):
        item = Item(
            item_id="potion_001",
            name="Health Potion",
            quantity=5,
            rarity=ItemRarity.UNCOMMON,
        )
        inventory = InventoryState(
            items=[item],
            capacity=100,
            weight=0.5,
            gold=50,
        )
        assert inventory.capacity == 100
        assert inventory.gold == 50

    def test_capacity_bounds(self):
        item = Item(
            item_id="potion_001",
            name="Health Potion",
            quantity=1,
            rarity=ItemRarity.COMMON,
        )
        with pytest.raises(ValidationError):
            InventoryState(
                items=[item],
                capacity=1001,
                weight=0,
                gold=0,
            )


class TestQuestRef:
    """Tests for QuestRef model."""

    def test_valid_quest_ref(self):
        quest = QuestRef(
            quest_id="quest_001",
            name="The Beginning",
            status="active",
        )
        assert quest.quest_id == "quest_001"
        assert quest.status == "active"


class TestWorldContext:
    """Tests for WorldContext model."""

    def test_valid_world_context(self):
        quest = QuestRef(quest_id="q1", name="Quest", status="active")
        context = WorldContext(
            time_of_day=12.5,
            weather=WeatherCondition.CLEAR,
            active_quests=[quest],
        )
        assert context.time_of_day == 12.5
        assert context.weather == WeatherCondition.CLEAR

    def test_time_of_day_bounds(self):
        quest = QuestRef(quest_id="q1", name="Quest", status="active")
        context = WorldContext(
            time_of_day=24.0,
            weather=WeatherCondition.CLOUDY,
            active_quests=[quest],
        )
        assert context.time_of_day == 24.0

    def test_time_of_day_exceeds_max(self):
        quest = QuestRef(quest_id="q1", name="Quest", status="active")
        with pytest.raises(ValidationError):
            WorldContext(
                time_of_day=25.0,
                weather=WeatherCondition.CLEAR,
                active_quests=[quest],
            )

    def test_time_of_day_below_min(self):
        quest = QuestRef(quest_id="q1", name="Quest", status="active")
        with pytest.raises(ValidationError):
            WorldContext(
                time_of_day=-1.0,
                weather=WeatherCondition.CLEAR,
                active_quests=[quest],
            )


class TestLLMIntent:
    """Tests for LLMIntent model."""

    def test_valid_llm_intent(self):
        intent = LLMIntent(
            action_type=ActionType.MOVE,
            target="location_001",
            parameters={"destination": {"x": 100, "y": 0, "z": 50}},
            confidence=0.85,
            reasoning="Moving to objective",
        )
        assert intent.action_type == ActionType.MOVE
        assert intent.confidence == 0.85

    def test_confidence_bounds(self):
        intent = LLMIntent(
            action_type=ActionType.SPEAK,
            confidence=1.0,
        )
        assert intent.confidence == 1.0

    def test_confidence_exceeds_max(self):
        with pytest.raises(ValidationError):
            LLMIntent(
                action_type=ActionType.MOVE,
                confidence=1.1,
            )

    def test_confidence_below_min(self):
        with pytest.raises(ValidationError):
            LLMIntent(
                action_type=ActionType.MOVE,
                confidence=-0.1,
            )

    def test_default_values(self):
        intent = LLMIntent(
            action_type=ActionType.INTERACT,
            confidence=0.5,
        )
        assert intent.target == ""
        assert intent.parameters == {}
        assert intent.reasoning == ""


class TestValidationResult:
    """Tests for ValidationResult model."""

    def test_valid_result(self):
        result = ValidationResult(
            valid=True,
            reason="All checks passed",
        )
        assert result.valid is True
        assert result.corrected_action is None

    def test_result_with_corrected_action(self):
        result = ValidationResult(
            valid=False,
            reason="Position out of bounds",
            corrected_action={"action_type": "idle"},
        )
        assert result.valid is False
        assert result.corrected_action is not None


class TestDialogueRequest:
    """Tests for DialogueRequest model."""

    def test_valid_dialogue_request(self):
        quest = QuestRef(quest_id="q1", name="Quest", status="active")
        context = WorldContext(
            time_of_day=10.0,
            weather=WeatherCondition.CLEAR,
            active_quests=[quest],
        )
        request = DialogueRequest(
            npc_id="npc_001",
            player_input="Hello, traveler!",
            context=context,
        )
        assert request.npc_id == "npc_001"
        assert request.player_input == "Hello, traveler!"


class TestDialogueResponse:
    """Tests for DialogueResponse model."""

    def test_valid_dialogue_response(self):
        response = DialogueResponse(
            npc_id="npc_001",
            response_text="Greetings, adventurer!",
            emotion="friendly",
            latency_ms=150.5,
        )
        assert response.npc_id == "npc_001"
        assert response.latency_ms == 150.5


class TestCheckpointRequest:
    """Tests for CheckpointRequest model."""

    def test_valid_checkpoint_request(self):
        request = CheckpointRequest(
            checkpoint_id="cp_001",
            timestamp=datetime.now(UTC),
        )
        assert request.checkpoint_id == "cp_001"


class TestCheckpointResponse:
    """Tests for CheckpointResponse model."""

    def test_valid_checkpoint_response(self):
        response = CheckpointResponse(
            checkpoint_id="cp_001",
            status="completed",
            size_bytes=1024,
        )
        assert response.status == "completed"
        assert response.size_bytes == 1024


class TestHealthStatus:
    """Tests for HealthStatus model."""

    def test_valid_health_status(self):
        status = HealthStatus(
            status="healthy",
            latency_ms=5.0,
            components={"api": "operational"},
        )
        assert status.status == "healthy"
        assert status.components["api"] == "operational"


class TestStateResponse:
    """Tests for StateResponse model."""

    def test_valid_state_response(self):
        now = datetime.now(UTC)
        state = StateResponse(
            entity_id="player_001",
            position=PlayerPosition(
                position=Position3D(x=0, y=0, z=0),
                rotation=0,
                zone_id="zone_001",
                timestamp=now,
            ),
            inventory=InventoryState(
                items=[],
                capacity=100,
                weight=0,
                gold=0,
            ),
            visible=VisibleEntities(
                entities=[],
                visibility_mask=0,
                max_range=100.0,
            ),
        )
        assert state.entity_id == "player_001"


@pytest.fixture
def app():
    """Create FastAPI app with router."""
    from fastapi import FastAPI

    app = FastAPI()
    app.include_router(router)
    return app


@pytest.fixture
def client(app):
    """Create test client."""
    return TestClient(app)


@pytest.fixture
def mock_dialogue_service():
    """Create mock dialogue service for testing."""
    from kernel_api.services import DialogueService

    service = MagicMock(spec=DialogueService)
    service.generate = AsyncMock(
        return_value=DialogueResponse(
            npc_id="npc_001",
            response_text="Greetings, traveler!",
            emotion="friendly",
            latency_ms=50.0,
        )
    )
    return service


@pytest.fixture
def app_with_mock_dialogue(mock_dialogue_service):
    """Create FastAPI app with mocked dialogue service."""
    from fastapi import FastAPI

    from kernel_api.routes import router
    from kernel_api.services import get_dialogue_service

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_dialogue_service] = lambda: mock_dialogue_service
    return app


@pytest.fixture
def client_with_mock_dialogue(app_with_mock_dialogue):
    """Create test client with mocked dialogue service."""
    return TestClient(app_with_mock_dialogue)


class TestDialogueEndpoint:
    """Tests for POST /api/v1/dialogue/async endpoint."""

    def test_dialogue_endpoint_returns_202(self, client_with_mock_dialogue):
        request_data = {
            "npc_id": "npc_001",
            "player_input": "Hello!",
            "context": {
                "time_of_day": 10.0,
                "weather": "clear",
                "active_quests": [],
            },
        }
        response = client_with_mock_dialogue.post(
            "/api/v1/dialogue/async", json=request_data
        )
        assert response.status_code == 202

    def test_dialogue_response_structure(self, client_with_mock_dialogue):
        request_data = {
            "npc_id": "npc_001",
            "player_input": "Hello!",
            "context": {
                "time_of_day": 10.0,
                "weather": "clear",
                "active_quests": [],
            },
        }
        response = client_with_mock_dialogue.post(
            "/api/v1/dialogue/async", json=request_data
        )
        data = response.json()
        assert "task_id" in data
        assert "status" in data
        assert "message" in data
        assert "created_at" in data

    def test_dialogue_status_field(self, client_with_mock_dialogue):
        request_data = {
            "npc_id": "npc_001",
            "player_input": "Hello!",
            "context": {
                "time_of_day": 10.0,
                "weather": "clear",
                "active_quests": [],
            },
        }
        response = client_with_mock_dialogue.post(
            "/api/v1/dialogue/async", json=request_data
        )
        data = response.json()
        assert data["status"] == "pending"


class TestActionEndpoint:
    """Tests for POST /api/v1/action endpoint."""

    def test_action_endpoint_returns_200(self, client):
        request_data = {
            "intent": {
                "action_type": "move",
                "target": "",
                "parameters": {"destination": {"x": 100, "y": 0, "z": 0}},
                "confidence": 0.9,
                "reasoning": "Test move",
            },
            "entity_state": {
                "entity_id": "player_001",
                "entity_type": "npc",
                "position": {"x": 0, "y": 0, "z": 0},
                "distance": 0,
            },
        }
        response = client.post("/api/v1/action", json=request_data)
        assert response.status_code == 200

    def test_action_response_structure(self, client):
        request_data = {
            "intent": {
                "action_type": "speak",
                "target": "npc_001",
                "parameters": {},
                "confidence": 0.8,
                "reasoning": "Test speak",
            },
            "entity_state": {
                "entity_id": "player_001",
                "entity_type": "npc",
                "position": {"x": 0, "y": 0, "z": 0},
                "distance": 0,
            },
        }
        response = client.post("/api/v1/action", json=request_data)
        data = response.json()
        assert "validation" in data
        assert "engine_response" in data


class TestStateEndpoint:
    """Tests for GET /api/v1/state/{entity_id} endpoint."""

    def test_state_endpoint_returns_200(self, client):
        response = client.get("/api/v1/state/player_001")
        assert response.status_code == 200

    def test_state_response_structure(self, client):
        response = client.get("/api/v1/state/player_001")
        data = response.json()
        assert "entity_id" in data
        assert "position" in data
        assert "inventory" in data
        assert "visible" in data


class TestCheckpointEndpoint:
    """Tests for POST /api/v1/checkpoint endpoint."""

    def test_checkpoint_endpoint_returns_202(self, client):
        request_data = {
            "checkpoint_id": "cp_001",
            "timestamp": datetime.now(UTC).isoformat(),
        }
        response = client.post("/api/v1/checkpoint", json=request_data)
        assert response.status_code == 202

    def test_checkpoint_response_structure(self, client):
        request_data = {
            "checkpoint_id": "cp_001",
            "timestamp": datetime.now(UTC).isoformat(),
        }
        response = client.post("/api/v1/checkpoint", json=request_data)
        data = response.json()
        assert "checkpoint_id" in data
        assert "status" in data
        assert "size_bytes" in data


class TestHealthEndpoint:
    """Tests for GET /api/v1/health endpoint."""

    def test_health_endpoint_returns_200(self, client):
        response = client.get("/api/v1/health")
        assert response.status_code == 200

    def test_health_response_structure(self, client):
        response = client.get("/api/v1/health")
        data = response.json()
        assert "status" in data
        assert "latency_ms" in data
        assert "components" in data


class TestConnectionManager:
    """Tests for ConnectionManager class."""

    def test_initial_state(self):
        manager = ConnectionManager()
        assert manager.connection_count == 0

    @pytest.mark.asyncio
    async def test_connect_increments_count(self):
        manager = ConnectionManager()
        websocket = MagicMock(spec=["accept"])
        websocket.accept = AsyncMock()
        await manager.connect(websocket)
        assert manager.connection_count == 1

    @pytest.mark.asyncio
    async def test_disconnect_decrements_count(self):
        manager = ConnectionManager()
        websocket = MagicMock(spec=["accept"])
        websocket.accept = AsyncMock()
        await manager.connect(websocket)
        await manager.disconnect(websocket)
        assert manager.connection_count == 0

    @pytest.mark.asyncio
    async def test_broadcast_to_multiple_connections(self):
        manager = ConnectionManager()
        ws1 = MagicMock(spec=["accept", "send_json"])
        ws1.accept = AsyncMock()
        ws1.send_json = AsyncMock()
        ws2 = MagicMock(spec=["accept", "send_json"])
        ws2.accept = AsyncMock()
        ws2.send_json = AsyncMock()

        await manager.connect(ws1)
        await manager.connect(ws2)

        payload = StateUpdatePayload(
            entity_id="entity_001",
            state_type="position",
            delta={"x": 10},
            timestamp=datetime.now(UTC),
            sequence=1,
        )
        await manager.broadcast(payload)

        ws1.send_json.assert_called_once()
        ws2.send_json.assert_called_once()

    @pytest.mark.asyncio
    async def test_send_personal_message(self):
        manager = ConnectionManager()
        websocket = MagicMock(spec=["accept", "send_json"])
        websocket.accept = AsyncMock()
        websocket.send_json = AsyncMock()

        await manager.connect(websocket)
        payload = PongPayload()
        await manager.send_personal(websocket, payload)

        websocket.send_json.assert_called_once()


class TestWebSocketPayloads:
    """Tests for WebSocket payload models."""

    def test_state_update_payload(self):
        payload = StateUpdatePayload(
            entity_id="entity_001",
            state_type="position",
            delta={"x": 100, "y": 0, "z": 50},
            timestamp=datetime.now(UTC),
            sequence=1,
        )
        assert payload.event == "state_update"
        assert payload.sequence == 1

    def test_dialogue_stream_payload(self):
        payload = DialogueStreamPayload(
            npc_id="npc_001",
            token="Hello",
            is_final=False,
            token_index=0,
            dialogue_id="dialogue_001",
        )
        assert payload.event == "dialogue_stream"
        assert payload.is_final is False

    def test_action_validated_payload(self):
        payload = ActionValidatedPayload(
            execution_id="exec_001",
            status="approved",
            validation_result={"valid": True},
            fallback_applied=False,
            timestamp=datetime.now(UTC),
        )
        assert payload.event == "action_validated"
        assert payload.fallback_applied is False

    def test_checkpoint_complete_payload(self):
        payload = CheckpointCompletePayload(
            checkpoint_id="cp_001",
            status="completed",
            size_bytes=2048,
            timestamp=datetime.now(UTC),
        )
        assert payload.event == "checkpoint_complete"
        assert payload.size_bytes == 2048

    def test_error_payload(self):
        payload = ErrorPayload(
            error_code="E001",
            message="Test error",
        )
        assert payload.event == "error"
        assert payload.error_code == "E001"

    def test_ping_payload(self):
        payload = PingPayload()
        assert payload.event == "ping"

    def test_pong_payload(self):
        payload = PongPayload()
        assert payload.event == "pong"


class TestWebSocketHandlers:
    """Tests for WebSocket event handlers."""

    @pytest.mark.asyncio
    async def test_handle_state_update(self):
        with patch("kernel_api.websocket.manager") as mock_manager:
            mock_manager.broadcast = AsyncMock()
            await handle_state_update(
                entity_id="entity_001",
                state_type="position",
                delta={"x": 10},
                sequence=1,
            )
            mock_manager.broadcast.assert_called_once()

    @pytest.mark.asyncio
    async def test_handle_dialogue_stream(self):
        with patch("kernel_api.websocket.manager") as mock_manager:
            mock_manager.broadcast = AsyncMock()
            await handle_dialogue_stream(
                npc_id="npc_001",
                token="Hello",
                is_final=True,
                token_index=5,
                dialogue_id="dialogue_001",
            )
            mock_manager.broadcast.assert_called_once()

    @pytest.mark.asyncio
    async def test_handle_action_validated(self):
        with patch("kernel_api.websocket.manager") as mock_manager:
            mock_manager.broadcast = AsyncMock()
            await handle_action_validated(
                execution_id="exec_001",
                status="approved",
                validation_result={"valid": True},
                fallback_applied=False,
            )
            mock_manager.broadcast.assert_called_once()

    @pytest.mark.asyncio
    async def test_handle_checkpoint_complete(self):
        with patch("kernel_api.websocket.manager") as mock_manager:
            mock_manager.broadcast = AsyncMock()
            await handle_checkpoint_complete(
                checkpoint_id="cp_001",
                status="completed",
                size_bytes=1024,
            )
            mock_manager.broadcast.assert_called_once()

    @pytest.mark.asyncio
    async def test_handle_error_with_websocket(self):
        websocket = MagicMock()
        with patch("kernel_api.websocket.manager") as mock_manager:
            mock_manager.send_personal = AsyncMock()
            await handle_error(
                error_code="E001",
                message="Test error",
                websocket=websocket,
            )
            mock_manager.send_personal.assert_called_once()

    @pytest.mark.asyncio
    async def test_handle_error_broadcast(self):
        with patch("kernel_api.websocket.manager") as mock_manager:
            mock_manager.broadcast = AsyncMock()
            await handle_error(
                error_code="E001",
                message="Test error",
                websocket=None,
            )
            mock_manager.broadcast.assert_called_once()

    @pytest.mark.asyncio
    async def test_handle_ping(self):
        websocket = MagicMock()
        with patch("kernel_api.websocket.manager") as mock_manager:
            mock_manager.send_personal = AsyncMock()
            await handle_ping(websocket)
            mock_manager.send_personal.assert_called_once()


class TestProxyWarValidator:
    """Tests for ProxyWarValidator class."""

    @pytest.fixture
    def validator(self):
        return ProxyWarValidator()

    @pytest.fixture
    def entity(self):
        return EntitySnapshot(
            entity_id="player_001",
            entity_type=EntityType.NPC,
            position=Position3D(x=0, y=0, z=0),
            distance=0,
        )

    @pytest.mark.asyncio
    async def test_validate_passes_valid_move(self, validator, entity):
        intent = LLMIntent(
            action_type=ActionType.MOVE,
            parameters={"destination": {"x": 100, "y": 0, "z": 0}},
            confidence=0.9,
        )
        result = await validator.validate(intent, entity)
        assert result.valid is True

    @pytest.mark.asyncio
    async def test_validate_spatial_rule_out_of_bounds(self, validator, entity):
        config = ValidationConfig(world_bounds_min=-100.0, world_bounds_max=100.0)
        validator = ProxyWarValidator(config)
        intent = LLMIntent(
            action_type=ActionType.MOVE,
            parameters={"destination": {"x": 200.0, "y": 0, "z": 0}},
            confidence=0.9,
        )
        result = await validator.validate(intent, entity)
        assert result.valid is False
        assert "out of bounds" in result.reason

    @pytest.mark.asyncio
    async def test_validate_collision_rule_blocked(self, validator, entity):
        intent = LLMIntent(
            action_type=ActionType.MOVE,
            parameters={
                "destination": {"x": 100, "y": 0, "z": 0},
                "obstacles": [{"x": 50}],
            },
            confidence=0.9,
        )
        result = await validator.validate(intent, entity)
        assert result.valid is False
        assert "obstacle" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_validate_resource_rule_missing_item(self, validator, entity):
        intent = LLMIntent(
            action_type=ActionType.USE_ITEM,
            target="missing_item",
            parameters={},
            confidence=0.9,
        )
        inventory = InventoryState(
            items=[],
            capacity=100,
            weight=0,
            gold=0,
        )
        result = await validator.validate(intent, entity, inventory=inventory)
        assert result.valid is False
        assert "not found" in result.reason

    @pytest.mark.asyncio
    async def test_validate_resource_rule_has_item(self, validator, entity):
        intent = LLMIntent(
            action_type=ActionType.USE_ITEM,
            target="potion_001",
            parameters={},
            confidence=0.9,
        )
        inventory = InventoryState(
            items=[
                Item(
                    item_id="potion_001",
                    name="Health Potion",
                    quantity=1,
                    rarity=ItemRarity.COMMON,
                )
            ],
            capacity=100,
            weight=0,
            gold=0,
        )
        result = await validator.validate(intent, entity, inventory=inventory)
        assert result.valid is True

    @pytest.mark.asyncio
    async def test_validate_cooldown_rule(self, validator, entity):
        intent = LLMIntent(
            action_type=ActionType.ATTACK,
            confidence=0.9,
        )
        validator.set_cooldown(
            "player_001",
            "attack",
            datetime.now() + timedelta(seconds=10),
        )
        result = await validator.validate(intent, entity)
        assert result.valid is False
        assert "cooldown" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_validate_permission_rule(self, validator, entity):
        intent = LLMIntent(
            action_type=ActionType.ATTACK,
            confidence=0.9,
        )
        validator.set_zone_permissions("zone_001", ["action_attack"])
        validator.set_entity_state(
            "player_001", {"zone_id": "zone_001", "permissions": []}
        )
        result = await validator.validate(intent, entity)
        assert result.valid is False
        assert "Permission" in result.reason

    @pytest.mark.asyncio
    async def test_validate_state_rule_dead(self, validator, entity):
        intent = LLMIntent(
            action_type=ActionType.MOVE,
            confidence=0.9,
        )
        validator.set_entity_state("player_001", {"is_dead": True})
        result = await validator.validate(intent, entity)
        assert result.valid is False
        assert "dead" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_validate_state_rule_stunned(self, validator, entity):
        intent = LLMIntent(
            action_type=ActionType.MOVE,
            confidence=0.9,
        )
        validator.set_entity_state("player_001", {"is_stunned": True})
        result = await validator.validate(intent, entity)
        assert result.valid is False
        assert "stunned" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_validate_distance_rule_too_far(self, validator, entity):
        intent = LLMIntent(
            action_type=ActionType.INTERACT,
            target="npc_001",
            confidence=0.9,
        )
        visible = [
            EntitySnapshot(
                entity_id="npc_001",
                entity_type=EntityType.NPC,
                position=Position3D(x=100, y=0, z=0),
                distance=100.0,
            )
        ]
        result = await validator.validate(intent, entity, visible_entities=visible)
        assert result.valid is False
        assert "away" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_validate_visibility_rule_not_visible(self, validator, entity):
        intent = LLMIntent(
            action_type=ActionType.ATTACK,
            target="enemy_001",
            confidence=0.9,
        )
        visible = [
            EntitySnapshot(
                entity_id="other_entity",
                entity_type=EntityType.NPC,
                position=Position3D(x=10, y=0, z=0),
                distance=10.0,
            )
        ]
        result = await validator.validate(intent, entity, visible_entities=visible)
        assert result.valid is False
        assert "not visible" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_validate_temporal_rule_night_combat(self, validator, entity):
        intent = LLMIntent(
            action_type=ActionType.ATTACK,
            target="enemy_001",
            confidence=0.9,
        )
        visible = [
            EntitySnapshot(
                entity_id="enemy_001",
                entity_type=EntityType.NPC,
                position=Position3D(x=3, y=0, z=0),
                distance=3.0,
            )
        ]
        context = WorldContext(
            time_of_day=2.0,
            weather=WeatherCondition.CLEAR,
            active_quests=[],
        )
        result = await validator.validate(
            intent, entity, world_context=context, visible_entities=visible
        )
        assert result.valid is False
        assert "night" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_validate_temporal_rule_night_speak(self, validator, entity):
        intent = LLMIntent(
            action_type=ActionType.SPEAK,
            target="npc_001",
            confidence=0.9,
        )
        visible = [
            EntitySnapshot(
                entity_id="npc_001",
                entity_type=EntityType.NPC,
                position=Position3D(x=3, y=0, z=0),
                distance=3.0,
            )
        ]
        context = WorldContext(
            time_of_day=3.0,
            weather=WeatherCondition.CLEAR,
            active_quests=[],
        )
        result = await validator.validate(
            intent, entity, world_context=context, visible_entities=visible
        )
        assert result.valid is False
        assert "sleeping" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_validate_semantic_rule_missing_capability(self, validator, entity):
        intent = LLMIntent(
            action_type=ActionType.ATTACK,
            confidence=0.9,
        )
        validator.set_entity_state(
            "player_001", {"entity_type": "npc", "capabilities": ["can_move"]}
        )
        result = await validator.validate(intent, entity)
        assert result.valid is False
        assert "cannot perform" in result.reason.lower()


class TestValidationConfig:
    """Tests for ValidationConfig."""

    def test_default_config_all_enabled(self):
        config = ValidationConfig()
        assert config.spatial_enabled is True
        assert config.collision_enabled is True
        assert config.resource_enabled is True
        assert config.cooldown_enabled is True
        assert config.permission_enabled is True
        assert config.state_enabled is True
        assert config.distance_enabled is True
        assert config.visibility_enabled is True
        assert config.temporal_enabled is True
        assert config.semantic_enabled is True

    def test_config_can_disable_rules(self):
        config = ValidationConfig(
            spatial_enabled=False,
            collision_enabled=False,
        )
        assert config.spatial_enabled is False
        assert config.collision_enabled is False

    def test_config_custom_bounds(self):
        config = ValidationConfig(
            world_bounds_min=-500.0,
            world_bounds_max=500.0,
        )
        assert config.world_bounds_min == -500.0
        assert config.world_bounds_max == 500.0


class TestProxyWarRuleToggle:
    """Tests for enabling/disabling individual validation rules."""

    @pytest.fixture
    def entity(self):
        return EntitySnapshot(
            entity_id="player_001",
            entity_type=EntityType.NPC,
            position=Position3D(x=0, y=0, z=0),
            distance=0,
        )

    @pytest.mark.asyncio
    async def test_spatial_rule_disabled(self, entity):
        config = ValidationConfig(spatial_enabled=False)
        validator = ProxyWarValidator(config)
        intent = LLMIntent(
            action_type=ActionType.MOVE,
            parameters={"destination": {"x": 2000000, "y": 0, "z": 0}},
            confidence=0.9,
        )
        result = await validator.validate(intent, entity)
        assert result.valid is True

    @pytest.mark.asyncio
    async def test_cooldown_rule_disabled(self, entity):
        config = ValidationConfig(cooldown_enabled=False)
        validator = ProxyWarValidator(config)
        intent = LLMIntent(
            action_type=ActionType.ATTACK,
            confidence=0.9,
        )
        validator.set_cooldown(
            "player_001",
            "attack",
            datetime.now(UTC) + timedelta(seconds=10),
        )
        result = await validator.validate(intent, entity)
        assert result.valid is True

    @pytest.mark.asyncio
    async def test_temporal_rule_disabled(self, entity):
        config = ValidationConfig(temporal_enabled=False)
        validator = ProxyWarValidator(config)
        intent = LLMIntent(
            action_type=ActionType.ATTACK,
            target="enemy_001",
            confidence=0.9,
        )
        visible = [
            EntitySnapshot(
                entity_id="enemy_001",
                entity_type=EntityType.NPC,
                position=Position3D(x=3, y=0, z=0),
                distance=3.0,
            )
        ]
        context = WorldContext(
            time_of_day=2.0,
            weather=WeatherCondition.CLEAR,
            active_quests=[],
        )
        result = await validator.validate(
            intent, entity, world_context=context, visible_entities=visible
        )
        assert result.valid is True


class TestFallbackGeneration:
    """Tests for fallback action generation."""

    @pytest.fixture
    def validator(self):
        return ProxyWarValidator()

    @pytest.fixture
    def entity(self):
        return EntitySnapshot(
            entity_id="player_001",
            entity_type=EntityType.NPC,
            position=Position3D(x=0, y=0, z=0),
            distance=0,
        )

    @pytest.mark.asyncio
    async def test_move_fallback_generated(self, validator, entity):
        config = ValidationConfig(world_bounds_min=-100.0, world_bounds_max=100.0)
        validator = ProxyWarValidator(config)
        intent = LLMIntent(
            action_type=ActionType.MOVE,
            parameters={"destination": {"x": 200.0, "y": 0, "z": 0}},
            confidence=0.9,
        )
        result = await validator.validate(intent, entity)
        assert result.corrected_action is not None
        assert result.corrected_action["action_type"] == "idle"

    @pytest.mark.asyncio
    async def test_interact_fallback_generated(self, validator, entity):
        intent = LLMIntent(
            action_type=ActionType.INTERACT,
            target="far_object",
            confidence=0.9,
        )
        visible = [
            EntitySnapshot(
                entity_id="far_object",
                entity_type=EntityType.ITEM,
                position=Position3D(x=100, y=0, z=0),
                distance=100.0,
            )
        ]
        result = await validator.validate(intent, entity, visible_entities=visible)
        assert result.corrected_action is not None
        assert "reason" in result.corrected_action

    @pytest.mark.asyncio
    async def test_speak_fallback_generated(self, validator, entity):
        intent = LLMIntent(
            action_type=ActionType.SPEAK,
            target="npc_001",
            confidence=0.9,
        )
        visible = [
            EntitySnapshot(
                entity_id="npc_001",
                entity_type=EntityType.NPC,
                position=Position3D(x=3, y=0, z=0),
                distance=3.0,
            )
        ]
        context = WorldContext(
            time_of_day=3.0,
            weather=WeatherCondition.CLEAR,
            active_quests=[],
        )
        result = await validator.validate(
            intent, entity, world_context=context, visible_entities=visible
        )
        assert result.corrected_action is not None

    @pytest.mark.asyncio
    async def test_attack_fallback_generated(self, validator, entity):
        intent = LLMIntent(
            action_type=ActionType.ATTACK,
            target="enemy_001",
            confidence=0.9,
        )
        visible = [
            EntitySnapshot(
                entity_id="enemy_001",
                entity_type=EntityType.NPC,
                position=Position3D(x=3, y=0, z=0),
                distance=3.0,
            )
        ]
        context = WorldContext(
            time_of_day=2.0,
            weather=WeatherCondition.CLEAR,
            active_quests=[],
        )
        result = await validator.validate(
            intent, entity, world_context=context, visible_entities=visible
        )
        assert result.corrected_action is not None

    @pytest.mark.asyncio
    async def test_use_item_fallback_generated(self, validator, entity):
        intent = LLMIntent(
            action_type=ActionType.USE_ITEM,
            target="missing_item",
            confidence=0.9,
        )
        inventory = InventoryState(
            items=[],
            capacity=100,
            weight=0,
            gold=0,
        )
        result = await validator.validate(intent, entity, inventory=inventory)
        assert result.corrected_action is not None


class TestServerConfig:
    """Tests for ServerConfig dataclass."""

    def test_default_values(self) -> None:
        from kernel_api.config import ServerConfig

        config = ServerConfig()
        assert config.host == "127.0.0.1"
        assert config.port == 8000
        assert config.reload is False
        assert config.log_level == "info"

    def test_custom_values(self) -> None:
        from kernel_api.config import ServerConfig

        config = ServerConfig(host="0.0.0.0", port=8080, reload=True, log_level="debug")
        assert config.host == "0.0.0.0"
        assert config.port == 8080
        assert config.reload is True
        assert config.log_level == "debug"


class TestLLMConfig:
    """Tests for LLMConfig dataclass."""

    def test_default_values(self) -> None:
        from kernel_api.config import LLMConfig

        config = LLMConfig()
        assert config.model == "openai/gpt-4o"
        assert config.api_key is None
        assert config.api_base is None
        assert config.fallback_model is None

    def test_custom_values(self) -> None:
        from kernel_api.config import LLMConfig

        config = LLMConfig(
            model="anthropic/claude-3-opus",
            api_key="test-api-key",
            api_base="https://api.example.com",
            fallback_model="openai/gpt-4o-mini",
        )
        assert config.model == "anthropic/claude-3-opus"
        assert config.api_key == "test-api-key"
        assert config.api_base == "https://api.example.com"
        assert config.fallback_model == "openai/gpt-4o-mini"


class TestChromaConfig:
    """Tests for ChromaConfig dataclass."""

    def test_default_values(self) -> None:
        from kernel_api.config import ChromaConfig
        from pathlib import Path

        config = ChromaConfig()
        assert config.persist_dir == Path("./data/chroma")

    def test_custom_values(self) -> None:
        from kernel_api.config import ChromaConfig
        from pathlib import Path

        config = ChromaConfig(persist_dir=Path("./custom/chroma"))
        assert config.persist_dir == Path("./custom/chroma")


class TestConfig:
    """Tests for Config aggregate dataclass."""

    def test_default_values(self) -> None:
        from kernel_api.config import Config, ServerConfig, LLMConfig, ChromaConfig

        config = Config()
        assert isinstance(config.server, ServerConfig)
        assert isinstance(config.llm, LLMConfig)
        assert isinstance(config.chroma, ChromaConfig)

    def test_custom_values(self) -> None:
        from kernel_api.config import Config, ServerConfig, LLMConfig, ChromaConfig

        config = Config(
            server=ServerConfig(port=9000),
            llm=LLMConfig(model="anthropic/claude-3-opus"),
            chroma=ChromaConfig(),
        )
        assert config.server.port == 9000
        assert config.llm.model == "anthropic/claude-3-opus"


class TestLoadServerConfig:
    """Tests for load_server_config function."""

    def test_default_values(self) -> None:
        from kernel_api.config import load_server_config

        with patch.dict("os.environ", {}, clear=True):
            config = load_server_config()
            assert config.host == "127.0.0.1"
            assert config.port == 8000
            assert config.reload is False
            assert config.log_level == "info"

    def test_env_overrides(self) -> None:
        from kernel_api.config import load_server_config

        env = {
            "WORLD_KERNEL_HOST": "0.0.0.0",
            "WORLD_KERNEL_PORT": "8080",
            "WORLD_KERNEL_RELOAD": "true",
            "LOG_LEVEL": "DEBUG",
        }
        with patch.dict("os.environ", env, clear=True):
            config = load_server_config()
            assert config.host == "0.0.0.0"
            assert config.port == 8080
            assert config.reload is True
            assert config.log_level == "debug"

    def test_reload_bool_variants(self) -> None:
        from kernel_api.config import load_server_config

        for val in ("true", "1", "yes", "TRUE", "True"):
            with patch.dict("os.environ", {"WORLD_KERNEL_RELOAD": val}, clear=True):
                config = load_server_config()
                assert config.reload is True, f"Failed for {val}"

        for val in ("false", "0", "no", "FALSE"):
            with patch.dict("os.environ", {"WORLD_KERNEL_RELOAD": val}, clear=True):
                config = load_server_config()
                assert config.reload is False, f"Failed for {val}"


class TestLoadLLMConfig:
    """Tests for load_llm_config function."""

    def test_default_values(self) -> None:
        from kernel_api.config import load_llm_config

        with patch.dict("os.environ", {}, clear=True):
            config = load_llm_config()
            assert config.model == "openai/gpt-4o"
            assert config.api_key is None
            assert config.api_base is None
            assert config.fallback_model is None

    def test_env_overrides(self) -> None:
        from kernel_api.config import load_llm_config

        env = {
            "LITELLM_MODEL": "anthropic/claude-3-opus",
            "LITELLM_API_KEY": "test-api-key",
            "LITELLM_API_BASE": "https://api.example.com",
            "LITELLM_FALLBACK_MODEL": "openai/gpt-4o-mini",
        }
        with patch.dict("os.environ", env, clear=True):
            config = load_llm_config()
            assert config.model == "anthropic/claude-3-opus"
            assert config.api_key == "test-api-key"
            assert config.api_base == "https://api.example.com"
            assert config.fallback_model == "openai/gpt-4o-mini"


class TestLoadChromaConfig:
    """Tests for load_chroma_config function."""

    def test_default_values(self) -> None:
        from kernel_api.config import load_chroma_config
        from pathlib import Path

        with patch.dict("os.environ", {}, clear=True):
            config = load_chroma_config()
            assert config.persist_dir == Path("./data/chroma")

    def test_env_overrides(self) -> None:
        from kernel_api.config import load_chroma_config
        from pathlib import Path

        with patch.dict(
            "os.environ", {"CHROMA_PERSIST_DIR": "./custom/chroma"}, clear=True
        ):
            config = load_chroma_config()
            assert config.persist_dir == Path("./custom/chroma")


class TestLoadConfig:
    """Tests for load_config aggregate function."""

    def test_aggregates_all_configs(self) -> None:
        from kernel_api.config import load_config, ServerConfig, LLMConfig, ChromaConfig

        with patch.dict("os.environ", {}, clear=True):
            config = load_config()
            assert isinstance(config.server, ServerConfig)
            assert isinstance(config.llm, LLMConfig)
            assert isinstance(config.chroma, ChromaConfig)

    def test_env_propagates_to_sub_configs(self) -> None:
        from kernel_api.config import load_config

        env = {
            "WORLD_KERNEL_PORT": "9000",
            "LITELLM_MODEL": "anthropic/claude-3-opus",
            "CHROMA_PERSIST_DIR": "./test/chroma",
        }
        with patch.dict("os.environ", env, clear=True):
            config = load_config()
            assert config.server.port == 9000
            assert config.llm.model == "anthropic/claude-3-opus"
            assert "test" in str(config.chroma.persist_dir) and "chroma" in str(
                config.chroma.persist_dir
            )


class TestDialogueServiceDI:
    """Tests for DialogueService dependency injection."""

    @pytest.mark.asyncio
    async def test_with_mocked_llm_engine(self) -> None:
        from kernel_api.services import DialogueService
        from kernel_api.schemas import DialogueRequest, WorldContext, WeatherCondition
        from kernel_genesis.schemas import InferenceResponse

        mock_engine = MagicMock()
        # Return JSON-formatted response as expected by structured output
        mock_engine.generate.return_value = InferenceResponse(
            generated_text='{"response_text": "Hello, traveler!", "emotion": "friendly"}',
            tokens_generated=10,
            prompt_tokens=15,
            total_tokens=25,
            latency_ms=50,
            tokens_per_second=200.0,
            finish_reason="stop",
            model_id="test-model",
            quantization="Q4_K_M",
            fallback_used=False,
            request_id="test-id",
        )

        service = DialogueService(llm_engine=mock_engine)
        request = DialogueRequest(
            npc_id="npc_001",
            player_input="Hello!",
            context=WorldContext(
                time_of_day=12.0,
                weather=WeatherCondition.CLEAR,
                active_quests=[],
            ),
        )

        response = await service.generate(request)
        assert response.npc_id == "npc_001"
        assert "Hello" in response.response_text
        assert response.emotion == "friendly"
        mock_engine.generate.assert_called_once()

    @pytest.mark.asyncio
    async def test_with_mocked_vector_store(self) -> None:
        from kernel_api.services import DialogueService
        from kernel_api.schemas import DialogueRequest, WorldContext, WeatherCondition
        from kernel_genesis.schemas import InferenceResponse

        mock_engine = MagicMock()
        # Return JSON-formatted response as expected by structured output
        mock_engine.generate.return_value = InferenceResponse(
            generated_text='{"response_text": "I remember you!", "emotion": "happy"}',
            tokens_generated=10,
            prompt_tokens=15,
            total_tokens=25,
            latency_ms=50,
            tokens_per_second=200.0,
            finish_reason="stop",
            model_id="test-model",
            quantization="Q4_K_M",
            fallback_used=False,
            request_id="test-id",
        )

        mock_store = MagicMock()
        mock_store.query.return_value = [{"document": "Previous conversation with NPC"}]

        service = DialogueService(llm_engine=mock_engine, vector_store=mock_store)
        request = DialogueRequest(
            npc_id="npc_001",
            player_input="Remember me?",
            context=WorldContext(
                time_of_day=12.0,
                weather=WeatherCondition.CLEAR,
                active_quests=[],
            ),
        )

        response = await service.generate(request)
        assert response.response_text == "I remember you!"
        assert response.emotion == "happy"
        mock_store.query.assert_called_once()

    @pytest.mark.asyncio
    async def test_fallback_without_llm_engine(self) -> None:
        from kernel_api.services import DialogueService
        from kernel_api.schemas import DialogueRequest, WorldContext, WeatherCondition

        service = DialogueService()
        request = DialogueRequest(
            npc_id="npc_001",
            player_input="Hello!",
            context=WorldContext(
                time_of_day=12.0,
                weather=WeatherCondition.CLEAR,
                active_quests=[],
            ),
        )

        response = await service.generate(request)
        assert "[Fallback]" in response.response_text
        assert response.emotion == "neutral"

    @pytest.mark.asyncio
    async def test_json_fallback_on_invalid_json(self) -> None:
        """Test that service falls back gracefully when model returns non-JSON."""
        from kernel_api.services import DialogueService
        from kernel_api.schemas import DialogueRequest, WorldContext, WeatherCondition
        from kernel_genesis.schemas import InferenceResponse

        mock_engine = MagicMock()
        mock_engine.generate.return_value = InferenceResponse(
            generated_text="Hello there, brave adventurer!",
            tokens_generated=5,
            prompt_tokens=10,
            total_tokens=15,
            latency_ms=50,
            tokens_per_second=100.0,
            finish_reason="stop",
            model_id="test-model",
            quantization="Q4_K_M",
            fallback_used=False,
            request_id="test-id",
        )

        service = DialogueService(llm_engine=mock_engine)
        request = DialogueRequest(
            npc_id="npc_001",
            player_input="Hello!",
            context=WorldContext(
                time_of_day=12.0,
                weather=WeatherCondition.CLEAR,
                active_quests=[],
            ),
        )

        response = await service.generate(request)
        assert response.response_text == "Hello there, brave adventurer!"
        assert response.emotion in [
            "neutral",
            "friendly",
            "angry",
            "sad",
            "fearful",
            "happy",
        ]


class TestActionServiceDI:
    """Tests for ActionService dependency injection."""

    @pytest.mark.asyncio
    async def test_with_mocked_validator(self) -> None:
        from kernel_api.services import ActionService
        from kernel_api.schemas import (
            ActionRequest,
            LLMIntent,
            EntitySnapshot,
            EntityType,
            Position3D,
            ValidationResult,
            ActionType,
        )

        mock_validator = AsyncMock()
        mock_validator.validate.return_value = ValidationResult(
            valid=True,
            reason="Action validated",
            corrected_action=None,
        )

        service = ActionService(validator=mock_validator)
        request = ActionRequest(
            intent=LLMIntent(
                action_type=ActionType.MOVE,
                parameters={"destination": {"x": 10.0, "y": 0.0, "z": 0.0}},
                confidence=0.9,
            ),
            entity_state=EntitySnapshot(
                entity_id="player_001",
                entity_type=EntityType.NPC,
                position=Position3D(x=0.0, y=0.0, z=0.0),
                distance=0.0,
            ),
        )

        response = await service.execute(request)
        assert response.validation.valid is True
        mock_validator.validate.assert_called_once()

    @pytest.mark.asyncio
    async def test_fallback_without_validator(self) -> None:
        from kernel_api.services import ActionService
        from kernel_api.schemas import (
            ActionRequest,
            LLMIntent,
            EntitySnapshot,
            EntityType,
            Position3D,
            ActionType,
        )

        service = ActionService()
        request = ActionRequest(
            intent=LLMIntent(
                action_type=ActionType.MOVE,
                parameters={},
                confidence=0.9,
            ),
            entity_state=EntitySnapshot(
                entity_id="player_001",
                entity_type=EntityType.NPC,
                position=Position3D(x=0.0, y=0.0, z=0.0),
                distance=0.0,
            ),
        )

        response = await service.execute(request)
        assert response.validation.valid is True
        assert "[Fallback]" in response.validation.reason

    @pytest.mark.asyncio
    async def test_validator_rejects_invalid_action(self) -> None:
        from kernel_api.services import ActionService
        from kernel_api.schemas import (
            ActionRequest,
            LLMIntent,
            EntitySnapshot,
            EntityType,
            Position3D,
            ValidationResult,
            ActionType,
        )

        mock_validator = AsyncMock()
        mock_validator.validate.return_value = ValidationResult(
            valid=False,
            reason="Invalid target",
            corrected_action={"action_type": "idle"},
        )

        service = ActionService(validator=mock_validator)
        request = ActionRequest(
            intent=LLMIntent(
                action_type=ActionType.ATTACK,
                target="invalid_target",
                confidence=0.9,
            ),
            entity_state=EntitySnapshot(
                entity_id="player_001",
                entity_type=EntityType.NPC,
                position=Position3D(x=0.0, y=0.0, z=0.0),
                distance=0.0,
            ),
        )

        response = await service.execute(request)
        assert response.validation.valid is False
        assert response.engine_response["status"] == "rejected"


class TestStateServiceDI:
    """Tests for StateService dependency injection."""

    @pytest.mark.asyncio
    async def test_with_mocked_state_provider(self) -> None:
        from kernel_api.services import StateService, StateProvider
        from kernel_api.schemas import (
            StateResponse,
            PlayerPosition,
            Position3D,
            InventoryState,
            VisibleEntities,
        )
        from datetime import datetime, timezone

        mock_provider = MagicMock(spec=StateProvider)
        mock_provider.get_entity_state.return_value = StateResponse(
            entity_id="entity_001",
            position=PlayerPosition(
                position=Position3D(x=10.0, y=0.0, z=5.0),
                rotation=0.0,
                zone_id="test_zone",
                timestamp=datetime.now(timezone.utc),
            ),
            inventory=InventoryState(items=[], capacity=100, weight=0.0, gold=0),
            visible=VisibleEntities(entities=[], visibility_mask=1, max_range=100.0),
        )

        service = StateService(state_provider=mock_provider)
        response = await service.get_state("entity_001")

        assert response.entity_id == "entity_001"
        mock_provider.get_entity_state.assert_called_once_with("entity_001")

    @pytest.mark.asyncio
    async def test_fallback_when_provider_returns_none(self) -> None:
        from kernel_api.services import StateService, StateProvider

        mock_provider = MagicMock(spec=StateProvider)
        mock_provider.get_entity_state.return_value = None

        service = StateService(state_provider=mock_provider)
        response = await service.get_state("unknown_entity")

        assert response.entity_id == "unknown_entity"
        assert response.position.zone_id == "default_zone"

    @pytest.mark.asyncio
    async def test_fallback_without_provider(self) -> None:
        from kernel_api.services import StateService

        service = StateService()
        response = await service.get_state("entity_001")

        assert response.entity_id == "entity_001"
        assert response.position.zone_id == "default_zone"


class TestInterLayerDependencyInjection:
    """Tests for inter-layer dependency injection verification."""

    def test_dialogue_service_has_dependencies(self) -> None:
        """Test that DialogueService gets wired dependencies."""
        from kernel_genesis.inference import LLMEngine
        from kernel_genesis.vectordb import VectorStore
        from kernel_api.services import DialogueService

        llm_engine = MagicMock(spec=LLMEngine)
        vector_store = MagicMock(spec=VectorStore)

        service = DialogueService(llm_engine=llm_engine, vector_store=vector_store)

        assert service._llm_engine is not None
        assert service._vector_store is not None
        assert service._llm_engine is llm_engine
        assert service._vector_store is vector_store

    def test_action_service_has_validator(self) -> None:
        """Test that ActionService gets wired validator."""
        from kernel_api.services import ActionService
        from kernel_api.proxywar import ProxyWarValidator

        validator = MagicMock(spec=ProxyWarValidator)

        service = ActionService(validator=validator)

        assert service._validator is not None
        assert service._validator is validator

    def test_dialogue_service_works_without_dependencies(self) -> None:
        """Test that DialogueService can be instantiated without dependencies."""
        from kernel_api.services import DialogueService

        service = DialogueService()

        assert service._llm_engine is None
        assert service._vector_store is None

    def test_action_service_works_without_validator(self) -> None:
        """Test that ActionService can be instantiated without validator."""
        from kernel_api.services import ActionService

        service = ActionService()

        assert service._validator is None
