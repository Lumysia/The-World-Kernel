# tests/conftest.py
# Shared pytest fixtures for integration tests per TDD-6-Integration.md.
# Provides test data fixtures and mock engine configuration.
"""Shared fixtures for The World Kernel integration tests."""

from datetime import UTC, datetime
from typing import Any

import pytest

from kernel_api.schemas import (
    ActionType,
    EntitySnapshot,
    EntityType,
    InventoryState,
    Item,
    ItemRarity,
    LLMIntent,
    PlayerPosition,
    Position3D,
    QuestRef,
    ValidationResult,
    VisibleEntities,
    WeatherCondition,
    WorldContext,
)
from kernel_api.proxywar import ValidationConfig


@pytest.fixture
def sample_npc_profile() -> dict[str, Any]:
    """Standard NPC profile JSON for instantiation tests."""
    return {
        "npc_id": "npc_blacksmith_01",
        "name": "Thorin Ironforge",
        "role": "blacksmith",
        "personality": {
            "traits": ["gruff", "honest", "skilled"],
            "speech_patterns": ["uses forge metaphors", "speaks slowly"],
        },
        "knowledge": {
            "crafting": 0.95,
            "metallurgy": 0.90,
            "local_history": 0.60,
        },
        "dialogue_templates": {
            "greeting": "Welcome to my forge, traveler.",
            "farewell": "May your blade stay sharp.",
            "fallback": "*nods silently*",
        },
        "location": {"zone_id": "town_square", "default_position": [10.0, 0.0, 5.0]},
    }


@pytest.fixture
def sample_dialogue_context() -> dict[str, Any]:
    """Dialogue context dict for generation tests."""
    return {
        "npc_id": "npc_blacksmith_01",
        "player_id": "player_001",
        "history": [
            {"role": "npc", "content": "What brings you to my forge?"},
            {"role": "player", "content": "I need a sword repaired."},
        ],
        "topic_tags": ["crafting", "repair", "equipment"],
        "emotion_state": "neutral",
        "relationship_score": 0.5,
    }


@pytest.fixture
def sample_action_intents() -> list[LLMIntent]:
    """List of action intents for validation tests."""
    return [
        LLMIntent(
            action_type=ActionType.MOVE,
            target="position_100_0_50",
            parameters={"destination": {"x": 100.0, "y": 0.0, "z": 50.0}},
            confidence=0.95,
            reasoning="Moving to quest objective location",
        ),
        LLMIntent(
            action_type=ActionType.INTERACT,
            target="chest_001",
            parameters={"interaction_type": "open"},
            confidence=0.88,
            reasoning="Player wants to open the chest",
        ),
        LLMIntent(
            action_type=ActionType.SPEAK,
            target="npc_blacksmith_01",
            parameters={"dialogue_topic": "crafting"},
            confidence=0.92,
            reasoning="Initiating dialogue about crafting services",
        ),
        LLMIntent(
            action_type=ActionType.ATTACK,
            target="enemy_goblin_01",
            parameters={"attack_type": "melee", "weapon": "sword"},
            confidence=0.78,
            reasoning="Defending against hostile creature",
        ),
        LLMIntent(
            action_type=ActionType.USE_ITEM,
            target="potion_health_001",
            parameters={"target_entity": "self"},
            confidence=0.99,
            reasoning="Health is low, using healing potion",
        ),
    ]


@pytest.fixture
def sample_terrain_params() -> dict[str, Any]:
    """Terrain generation parameters for PCG tests."""
    return {
        "seed": 12345,
        "width": 256,
        "height": 256,
        "biome": "forest",
        "noise_scale": 0.02,
        "height_multiplier": 50.0,
        "structure_density": 0.1,
    }


@pytest.fixture
def sample_state_snapshots() -> dict[str, Any]:
    """Entity states for serialization tests."""
    now = datetime.now(UTC)
    return {
        "player_position": PlayerPosition(
            position=Position3D(x=100.0, y=0.0, z=50.0),
            rotation=45.0,
            zone_id="town_square",
            timestamp=now,
        ),
        "visible_entities": VisibleEntities(
            entities=[
                EntitySnapshot(
                    entity_id="npc_blacksmith_01",
                    entity_type=EntityType.NPC,
                    position=Position3D(x=110.0, y=0.0, z=55.0),
                    distance=11.18,
                ),
                EntitySnapshot(
                    entity_id="chest_001",
                    entity_type=EntityType.ITEM,
                    position=Position3D(x=95.0, y=0.0, z=48.0),
                    distance=5.39,
                ),
            ],
            visibility_mask=255,
            max_range=100.0,
        ),
        "inventory_state": InventoryState(
            items=[
                Item(
                    item_id="sword_iron_001",
                    name="Iron Sword",
                    quantity=1,
                    rarity=ItemRarity.COMMON,
                ),
                Item(
                    item_id="potion_health_001",
                    name="Health Potion",
                    quantity=5,
                    rarity=ItemRarity.UNCOMMON,
                ),
            ],
            capacity=100,
            weight=15.5,
            gold=250,
        ),
        "world_context": WorldContext(
            time_of_day=14.5,
            weather=WeatherCondition.CLEAR,
            active_quests=[
                QuestRef(
                    quest_id="quest_001", name="The Lost Artifact", status="active"
                )
            ],
        ),
    }


@pytest.fixture
def error_scenarios() -> list[dict[str, Any]]:
    """Error test cases for fallback tests."""
    return [
        {
            "name": "json_parse_error",
            "error_type": "JSONDecodeError",
            "input_data": "{invalid json",
            "expected_fallback": "Pre-scripted generic response",
        },
        {
            "name": "validation_error",
            "error_type": "ValidationError",
            "input_data": {"action_type": "invalid_action"},
            "expected_fallback": "Default values + generic response",
        },
        {
            "name": "missing_field",
            "error_type": "MissingField",
            "input_data": {"action_type": "move"},
            "expected_fallback": "Computed default",
        },
        {
            "name": "timeout_error",
            "error_type": "TimeoutError",
            "input_data": None,
            "expected_fallback": "Cached fallback",
        },
        {
            "name": "connection_error",
            "error_type": "ConnectionError",
            "input_data": None,
            "expected_fallback": "Queued request, retry",
        },
        {
            "name": "rate_limit",
            "error_type": "RateLimitError",
            "input_data": {"retry_after": 5},
            "expected_fallback": "Wait and retry",
        },
    ]


@pytest.fixture
def validation_config() -> ValidationConfig:
    """Default validation configuration for tests."""
    return ValidationConfig(
        spatial_enabled=True,
        collision_enabled=True,
        resource_enabled=True,
        cooldown_enabled=True,
        permission_enabled=True,
        state_enabled=True,
        distance_enabled=True,
        visibility_enabled=True,
        temporal_enabled=True,
        semantic_enabled=True,
    )


@pytest.fixture
def sample_validation_result() -> ValidationResult:
    """Sample validation result for tests."""
    return ValidationResult(
        valid=True,
        reason="All validation rules passed",
        corrected_action=None,
    )


@pytest.fixture
def mock_engine_config() -> dict[str, Any]:
    """Configuration for MockEngine."""
    return {
        "latency_ms": 50,
        "failure_rate": 0.0,
        "timeout_rate": 0.0,
        "validation_delay_ms": 10,
        "stream_chunk_ms": 20,
    }
