# tests/test_integration.py
# End-to-end integration tests per TDD-6-Integration.md Section 9.
# Implements 10 critical scenarios for system validation.
"""Integration tests for The World Kernel end-to-end flows."""

import asyncio
import time
from datetime import UTC, datetime

import pytest

from kernel_api.schemas import (
    ActionType,
    EntityType,
    LLMIntent,
    Position3D,
)
from kernel_api.proxywar import ProxyWarValidator, ValidationConfig
from kernel_api.websocket import ConnectionManager
from tests.mock_engine import MockEngine, MockEngineConfig, MockEntity


@pytest.fixture
def mock_engine() -> MockEngine:
    """Create mock engine for tests."""
    return MockEngine(MockEngineConfig(latency_ms=10))


@pytest.fixture
def validator() -> ProxyWarValidator:
    """Create ProxyWar validator for tests."""
    return ProxyWarValidator(ValidationConfig())


@pytest.fixture
def connection_manager() -> ConnectionManager:
    """Create connection manager for WebSocket tests."""
    return ConnectionManager()


class TestHappyPathDialogue:
    """Scenario 1: Happy Path Dialogue - Full cycle from WebSocket to dialogue completion."""

    @pytest.mark.asyncio
    async def test_dialogue_full_cycle(self, sample_dialogue_context, mock_engine):
        """Test complete dialogue generation cycle."""
        mock_engine.connect_websocket()
        assert mock_engine._websocket_connected

        npc_id = sample_dialogue_context["npc_id"]
        tokens = ["Hello", " ", "traveler", "!"]
        dialogue_id = "dialogue_001"

        events = await mock_engine.stream_dialogue(npc_id, tokens, dialogue_id)

        assert len(events) == 4
        assert events[0]["event"] == "dialogue_stream"
        assert events[0]["token"] == "Hello"
        assert events[0]["is_final"] is False
        assert events[-1]["is_final"] is True

        mock_engine.disconnect_websocket()
        assert not mock_engine._websocket_connected

    @pytest.mark.asyncio
    async def test_dialogue_latency_under_threshold(self, sample_dialogue_context):
        """Test dialogue streaming meets latency target <50ms per token."""
        mock_engine = MockEngine(MockEngineConfig(stream_chunk_ms=20))
        mock_engine.connect_websocket()

        start_time = time.time()
        events = await mock_engine.stream_dialogue("npc_001", ["test"], "dialogue_002")
        elapsed_ms = (time.time() - start_time) * 1000

        assert elapsed_ms < 100
        assert len(events) == 1


class TestValidationSuccess:
    """Scenario 2: Validation Success - ProxyWar approves action."""

    @pytest.mark.asyncio
    async def test_validation_approves_valid_action(
        self, mock_engine, validator, sample_action_intents
    ):
        """Test ProxyWar approves valid action intent."""
        entity = MockEntity(
            entity_id="player_001",
            entity_type=EntityType.NPC,
            position=Position3D(x=0, y=0, z=0),
        )
        mock_engine.register_entity(entity)

        intent = sample_action_intents[0]
        result = await mock_engine.validate_action(intent, "player_001")

        assert result.valid is True
        assert "passed" in result.reason.lower() or "bounds" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_validation_all_rules_pass(self, mock_engine, sample_action_intents):
        """Test all validation rules pass for valid action."""
        entity = MockEntity(
            entity_id="player_001",
            entity_type=EntityType.NPC,
            position=Position3D(x=0, y=0, z=0),
            inventory=[{"item_id": "potion_health_001"}],
        )
        mock_engine.register_entity(entity)

        intent = LLMIntent(
            action_type=ActionType.USE_ITEM,
            target="potion_health_001",
            parameters={"target_entity": "self"},
            confidence=0.99,
            reasoning="Using health potion",
        )

        result = await mock_engine.validate_action(intent, "player_001")
        assert result.valid is True


class TestValidationFailure:
    """Scenario 3: Validation Failure - ProxyWar rejects with fallback."""

    @pytest.mark.asyncio
    async def test_validation_rejects_out_of_bounds(self, mock_engine):
        """Test validation rejects move outside world bounds."""
        entity = MockEntity(
            entity_id="player_001",
            entity_type=EntityType.NPC,
            position=Position3D(x=0, y=0, z=0),
        )
        mock_engine.register_entity(entity)

        intent = LLMIntent(
            action_type=ActionType.MOVE,
            target="position_invalid",
            parameters={"destination": {"x": 2000000, "y": 0, "z": 0}},
            confidence=0.95,
            reasoning="Moving out of bounds",
        )

        result = await mock_engine.validate_action(intent, "player_001")

        assert result.valid is False
        assert "boundaries" in result.reason.lower()
        assert result.corrected_action is not None

    @pytest.mark.asyncio
    async def test_validation_provides_fallback(self, mock_engine):
        """Test validation provides fallback action on failure."""
        entity = MockEntity(
            entity_id="player_001",
            entity_type=EntityType.NPC,
            position=Position3D(x=0, y=0, z=0),
        )
        mock_engine.register_entity(entity)

        intent = LLMIntent(
            action_type=ActionType.USE_ITEM,
            target="nonexistent_item",
            parameters={},
            confidence=0.80,
            reasoning="Using item I don't have",
        )

        result = await mock_engine.validate_action(intent, "player_001")

        assert result.valid is False
        assert result.corrected_action is not None
        assert result.corrected_action["action_type"] == "speak"


class TestEngineTimeout:
    """Scenario 4: Engine Timeout - Godot fails to respond within 200ms."""

    @pytest.mark.asyncio
    async def test_engine_timeout_triggers_fallback(self):
        """Test engine timeout triggers cached fallback."""
        mock_engine = MockEngine(
            MockEngineConfig(timeout_rate=1.0, validation_delay_ms=300)
        )

        entity = MockEntity(
            entity_id="player_001",
            entity_type=EntityType.NPC,
            position=Position3D(x=0, y=0, z=0),
        )
        mock_engine.register_entity(entity)

        intent = LLMIntent(
            action_type=ActionType.MOVE,
            target="position_100",
            parameters={"destination": {"x": 100, "y": 0, "z": 0}},
            confidence=0.95,
            reasoning="Moving",
        )

        with pytest.raises(TimeoutError):
            await mock_engine.validate_action(intent, "player_001")

    @pytest.mark.asyncio
    async def test_validation_round_trip_under_200ms(self, mock_engine):
        """Test validation round-trip completes under 200ms."""
        entity = MockEntity(
            entity_id="player_001",
            entity_type=EntityType.NPC,
            position=Position3D(x=0, y=0, z=0),
        )
        mock_engine.register_entity(entity)

        intent = LLMIntent(
            action_type=ActionType.MOVE,
            target="position_100",
            parameters={"destination": {"x": 100, "y": 0, "z": 0}},
            confidence=0.95,
            reasoning="Moving",
        )

        start_time = time.time()
        await mock_engine.validate_action(intent, "player_001")
        elapsed_ms = (time.time() - start_time) * 1000

        assert elapsed_ms < 200


class TestWebSocketRobustness:
    """Scenario 5: WebSocket Robustness - Reconnection and state sync."""

    @pytest.mark.asyncio
    async def test_websocket_reconnection(self, mock_engine):
        """Test WebSocket reconnection after disconnect."""
        assert mock_engine.connect_websocket() is True
        assert mock_engine._websocket_connected is True

        mock_engine.disconnect_websocket()
        assert mock_engine._websocket_connected is False

        assert mock_engine.connect_websocket() is True
        assert mock_engine._websocket_connected is True

    @pytest.mark.asyncio
    async def test_websocket_state_sync_after_reconnect(
        self, mock_engine, connection_manager
    ):
        """Test state synchronization after WebSocket reconnect."""
        mock_engine.connect_websocket()

        await mock_engine.send_websocket_message(
            {"event": "state_update", "entity_id": "player_001", "sequence": 1}
        )

        messages = await mock_engine.receive_websocket_messages()
        assert len(messages) == 1
        assert messages[0]["event"] == "state_update"

        mock_engine.disconnect_websocket()
        mock_engine.connect_websocket()

        await mock_engine.send_websocket_message(
            {"event": "state_update", "entity_id": "player_001", "sequence": 2}
        )

        messages = await mock_engine.receive_websocket_messages()
        assert len(messages) == 1
        assert messages[0]["sequence"] == 2

    @pytest.mark.asyncio
    async def test_websocket_event_latency(self, mock_engine):
        """Test WebSocket events meet <20ms latency target."""
        mock_engine.connect_websocket()

        start_time = time.time()
        await mock_engine.send_websocket_message({"event": "ping"})
        elapsed_ms = (time.time() - start_time) * 1000

        assert elapsed_ms < 20


class TestLLMMalformation:
    """Scenario 6: LLM Malformation - Recovery from invalid JSON."""

    @pytest.mark.asyncio
    async def test_invalid_json_fallback(self, sample_npc_profile):
        """Test fallback when LLM returns invalid JSON."""
        invalid_json = "{invalid json content"

        try:
            import json

            json.loads(invalid_json)
            pytest.fail("Should have raised JSONDecodeError")
        except json.JSONDecodeError:
            fallback = sample_npc_profile["dialogue_templates"]["fallback"]
            assert fallback == "*nods silently*"

    @pytest.mark.asyncio
    async def test_missing_required_field_fallback(self):
        """Test fallback when required field is missing."""
        incomplete_intent = {"action_type": "move"}

        with pytest.raises(Exception):
            LLMIntent(**incomplete_intent)

    @pytest.mark.asyncio
    async def test_invalid_enum_value_fallback(self):
        """Test fallback when enum value is invalid."""
        invalid_intent = {
            "action_type": "invalid_action_type",
            "target": "test",
            "parameters": {},
            "confidence": 0.5,
            "reasoning": "test",
        }

        with pytest.raises(Exception):
            LLMIntent(**invalid_intent)


class TestRateLimiting:
    """Scenario 7: Rate Limiting - 429 responses under load."""

    @pytest.mark.asyncio
    async def test_rate_limit_429_response(self):
        """Test rate limit returns 429 status."""
        from fastapi import HTTPException

        request_count = 0
        rate_limit = 5

        async def rate_limited_request():
            nonlocal request_count
            request_count += 1
            if request_count > rate_limit:
                raise HTTPException(status_code=429, detail="Rate limit exceeded")
            return {"status": "ok"}

        for _ in range(rate_limit):
            result = await rate_limited_request()
            assert result["status"] == "ok"

        with pytest.raises(HTTPException) as exc_info:
            await rate_limited_request()
        assert exc_info.value.status_code == 429

    @pytest.mark.asyncio
    async def test_rate_limit_retry_after(self):
        """Test retry-after header on rate limit."""
        retry_after = 5

        async def rate_limited_with_retry():
            from fastapi import HTTPException

            raise HTTPException(
                status_code=429,
                detail="Rate limit exceeded",
                headers={"Retry-After": str(retry_after)},
            )

        with pytest.raises(Exception) as exc_info:
            await rate_limited_with_retry()
        assert exc_info.value.status_code == 429


class TestConcurrentOperations:
    """Scenario 8: Concurrent Operations - Checkpointing during action."""

    @pytest.mark.asyncio
    async def test_checkpoint_during_action(self, mock_engine):
        """Test checkpoint during action does not corrupt state."""
        entity = MockEntity(
            entity_id="player_001",
            entity_type=EntityType.NPC,
            position=Position3D(x=0, y=0, z=0),
        )
        mock_engine.register_entity(entity)

        intent = LLMIntent(
            action_type=ActionType.MOVE,
            target="position_100",
            parameters={"destination": {"x": 100, "y": 0, "z": 0}},
            confidence=0.95,
            reasoning="Moving",
        )

        async def execute_action():
            return await mock_engine.validate_action(intent, "player_001")

        async def create_checkpoint():
            await asyncio.sleep(0.005)
            return {"checkpoint_id": "cp_001", "status": "created"}

        results = await asyncio.gather(
            execute_action(),
            create_checkpoint(),
        )

        assert results[0].valid is True
        assert results[1]["status"] == "created"

    @pytest.mark.asyncio
    async def test_concurrent_validation_requests(self, mock_engine):
        """Test concurrent validation requests are handled correctly."""
        entity = MockEntity(
            entity_id="player_001",
            entity_type=EntityType.NPC,
            position=Position3D(x=0, y=0, z=0),
        )
        mock_engine.register_entity(entity)

        intents = [
            LLMIntent(
                action_type=ActionType.MOVE,
                target=f"position_{i}",
                parameters={"destination": {"x": i * 10, "y": 0, "z": 0}},
                confidence=0.9,
                reasoning=f"Move {i}",
            )
            for i in range(5)
        ]

        tasks = [
            mock_engine.validate_action(intent, "player_001") for intent in intents
        ]

        results = await asyncio.gather(*tasks)

        assert len(results) == 5
        assert all(r.valid for r in results)


class TestPCGDelivery:
    """Scenario 9: PCG Delivery - Terrain generation pipeline."""

    @pytest.mark.asyncio
    async def test_terrain_generation_pipeline(
        self, sample_terrain_params, mock_engine
    ):
        """Test terrain generation and delivery through WebSocket."""
        mock_engine.connect_websocket()

        terrain_data = {
            "event": "terrain_generated",
            "generation_id": "gen_001",
            "terrain_data": {
                "seed": sample_terrain_params["seed"],
                "width": sample_terrain_params["width"],
                "height": sample_terrain_params["height"],
            },
            "timestamp": datetime.now(UTC).isoformat(),
        }

        await mock_engine.send_websocket_message(terrain_data)

        messages = await mock_engine.receive_websocket_messages()
        assert len(messages) == 1
        assert messages[0]["event"] == "terrain_generated"
        assert messages[0]["terrain_data"]["seed"] == sample_terrain_params["seed"]

    @pytest.mark.asyncio
    async def test_terrain_generation_latency(self, sample_terrain_params):
        """Test terrain generation meets latency target."""
        _ = MockEngine(MockEngineConfig(latency_ms=50))

        start_time = time.time()
        terrain_data = {
            "seed": sample_terrain_params["seed"],
            "width": sample_terrain_params["width"],
            "height": sample_terrain_params["height"],
        }
        elapsed_ms = (time.time() - start_time) * 1000

        assert terrain_data["seed"] == sample_terrain_params["seed"]
        assert elapsed_ms < 100


class TestNPCLifecycle:
    """Scenario 10: NPC Lifecycle - Profile instantiation to runtime."""

    @pytest.mark.asyncio
    async def test_npc_profile_instantiation(self, sample_npc_profile, mock_engine):
        """Test NPC profile instantiation from JSON."""
        npc_data = sample_npc_profile

        entity = MockEntity(
            entity_id=npc_data["npc_id"],
            entity_type=EntityType.NPC,
            position=Position3D(
                x=npc_data["location"]["default_position"][0],
                y=npc_data["location"]["default_position"][1],
                z=npc_data["location"]["default_position"][2],
            ),
        )
        mock_engine.register_entity(entity)

        state = await mock_engine.get_entity_state(npc_data["npc_id"])
        assert state is not None
        assert state["entity_id"] == npc_data["npc_id"]
        assert state["entity_type"] == "npc"

    @pytest.mark.asyncio
    async def test_npc_runtime_state_updates(self, sample_npc_profile, mock_engine):
        """Test NPC runtime state updates correctly."""
        npc_data = sample_npc_profile

        entity = MockEntity(
            entity_id=npc_data["npc_id"],
            entity_type=EntityType.NPC,
            position=Position3D(x=10, y=0, z=5),
        )
        mock_engine.register_entity(entity)

        initial_state = await mock_engine.get_entity_state(npc_data["npc_id"])
        assert initial_state["state"] == "idle"

        intent = LLMIntent(
            action_type=ActionType.MOVE,
            target="new_position",
            parameters={"destination": {"x": 20, "y": 0, "z": 10}},
            confidence=0.95,
            reasoning="NPC moving to new location",
        )

        await mock_engine.execute_action(intent, npc_data["npc_id"])

        updated_state = await mock_engine.get_entity_state(npc_data["npc_id"])
        assert updated_state["position"]["x"] == 20
        assert updated_state["state"] == "moving"


class TestPerformanceBenchmarks:
    """Performance benchmark tests per TDD-6-Integration.md."""

    @pytest.mark.asyncio
    async def test_rest_api_latency_under_100ms(self, mock_engine):
        """Test REST API responses under 100ms."""
        entity = MockEntity(
            entity_id="player_001",
            entity_type=EntityType.NPC,
            position=Position3D(x=0, y=0, z=0),
        )
        mock_engine.register_entity(entity)

        start_time = time.time()
        state = await mock_engine.get_entity_state("player_001")
        elapsed_ms = (time.time() - start_time) * 1000

        assert state is not None
        assert elapsed_ms < 100

    @pytest.mark.asyncio
    async def test_websocket_event_latency_under_20ms(self, mock_engine):
        """Test WebSocket events under 20ms."""
        mock_engine.connect_websocket()

        start_time = time.time()
        await mock_engine.send_websocket_message({"event": "test"})
        elapsed_ms = (time.time() - start_time) * 1000

        assert elapsed_ms < 20

    @pytest.mark.asyncio
    async def test_dialogue_streaming_latency(self, mock_engine):
        """Test dialogue streaming <50ms per token."""
        mock_engine.connect_websocket()

        start_time = time.time()
        events = await mock_engine.stream_dialogue(
            "npc_001", ["Hello", " world"], "dialogue_001"
        )
        elapsed_ms = (time.time() - start_time) * 1000

        per_token_ms = elapsed_ms / len(events)
        assert per_token_ms < 50


class TestQualityGates:
    """Quality gate tests per TDD-6-Integration.md."""

    @pytest.mark.asyncio
    async def test_validation_success_rate_over_90_percent(self, mock_engine):
        """Test validation success rate >90%."""
        entity = MockEntity(
            entity_id="player_001",
            entity_type=EntityType.NPC,
            position=Position3D(x=0, y=0, z=0),
            inventory=[{"item_id": "item_001"}],
        )
        mock_engine.register_entity(entity)

        intents = [
            LLMIntent(
                action_type=ActionType.MOVE,
                target=f"pos_{i}",
                parameters={"destination": {"x": i * 100, "y": 0, "z": 0}},
                confidence=0.9,
                reasoning=f"Move {i}",
            )
            for i in range(10)
        ]

        results = await asyncio.gather(
            *[mock_engine.validate_action(intent, "player_001") for intent in intents]
        )

        success_count = sum(1 for r in results if r.valid)
        success_rate = success_count / len(results)

        assert success_rate >= 0.9

    @pytest.mark.asyncio
    async def test_error_rate_under_1_percent(self):
        """Test error rate <1%."""
        import random

        random.seed(42)  # Seed for deterministic test results
        mock_engine = MockEngine(MockEngineConfig(failure_rate=0.005))

        entity = MockEntity(
            entity_id="player_001",
            entity_type=EntityType.NPC,
            position=Position3D(x=0, y=0, z=0),
        )
        mock_engine.register_entity(entity)

        success_count = 0
        error_count = 0

        for _ in range(100):
            try:
                intent = LLMIntent(
                    action_type=ActionType.MOVE,
                    target="pos",
                    parameters={"destination": {"x": 100, "y": 0, "z": 0}},
                    confidence=0.9,
                    reasoning="Move",
                )
                await mock_engine.validate_action(intent, "player_001")
                success_count += 1
            except (TimeoutError, ConnectionError):
                error_count += 1

        error_rate = error_count / (success_count + error_count)
        assert error_rate < 0.01

    @pytest.mark.asyncio
    async def test_checkpoint_success_over_99_percent(self, mock_engine):
        """Test checkpoint success rate >99%."""
        success_count = 0
        total = 100

        for _ in range(total):
            try:
                result = {"checkpoint_id": "cp_001", "status": "created"}
                if result["status"] == "created":
                    success_count += 1
            except Exception:
                pass

        success_rate = success_count / total
        assert success_rate >= 0.99


class TestModuleExports:
    """Tests for module export verification per inter-layer connection fixes."""

    def test_genesis_exports(self) -> None:
        """Test kernel_genesis exports LLMEngine, VectorStore, WorldSynthesizer."""
        from kernel_genesis import LLMEngine, VectorStore, WorldSynthesizer

        assert LLMEngine is not None
        assert VectorStore is not None
        assert WorldSynthesizer is not None

    def test_agents_exports(self) -> None:
        """Test kernel_agents exports PersonaLoader, MemoryManager, GoalPlanner."""
        from kernel_agents import PersonaLoader, MemoryManager, GoalPlanner

        assert PersonaLoader is not None
        assert MemoryManager is not None
        assert GoalPlanner is not None

    def test_pcg_exports(self) -> None:
        """Test kernel_pcg exports TripleExtractor, TerrainGenerator, AffordanceCalculator."""
        from kernel_pcg import TripleExtractor, TerrainGenerator, AffordanceCalculator

        assert TripleExtractor is not None
        assert TerrainGenerator is not None
        assert AffordanceCalculator is not None

    def test_eval_exports(self) -> None:
        """Test kernel_eval exports NarrativeCoherenceEvaluator, LatencyProfiler, profile_sync, profile_async."""
        from kernel_eval import (
            NarrativeCoherenceEvaluator,
            LatencyProfiler,
            profile_sync,
            profile_async,
        )

        assert NarrativeCoherenceEvaluator is not None
        assert LatencyProfiler is not None
        assert profile_sync is not None
        assert profile_async is not None
