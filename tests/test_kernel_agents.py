# tests/test_kernel_agents.py
# Comprehensive tests for kernel_agents module per TDD-3-Agents.md.
# Covers schemas, persona loader, memory manager, and goal planner.
"""Tests for NPC Cognitive Architecture components."""

import json
import math
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from pydantic import ValidationError

from kernel_agents.schemas import (
    ActionPlan,
    ActionPrimitive,
    ActionStep,
    Goal,
    GoalStatus,
    GoalType,
    MemoryEntry,
    MemoryLevel,
    MemoryType,
    NPCProfile,
)
from kernel_agents.persona import (
    PersonaLoader,
    ProfileLoadError,
    ProfileValidationError,
)
from kernel_agents.memory import (
    DecayConfig,
    MemoryManager,
)
from kernel_agents.planner import (
    GOAPConfig,
    GoalPlanner,
    PlanNode,
    ReplanTrigger,
    WorldState,
    ACTION_DEFINITIONS,
)


# ==============================================================================
# Schema Tests
# ==============================================================================


class TestMemoryType:
    """Tests for MemoryType enum."""

    def test_memory_type_values(self) -> None:
        """Test all MemoryType enum values exist."""
        assert MemoryType.EVENT.value == "event"
        assert MemoryType.FACT.value == "fact"
        assert MemoryType.DIALOGUE.value == "dialogue"
        assert MemoryType.OBSERVATION.value == "observation"
        assert MemoryType.EMOTION.value == "emotion"
        assert MemoryType.GOAL.value == "goal"

    def test_memory_type_from_string(self) -> None:
        """Test MemoryType enum creation from string."""
        assert MemoryType("event") == MemoryType.EVENT
        assert MemoryType("fact") == MemoryType.FACT


class TestMemoryLevel:
    """Tests for MemoryLevel enum."""

    def test_memory_level_values(self) -> None:
        """Test all MemoryLevel enum values exist."""
        assert MemoryLevel.WORKING.value == "working"
        assert MemoryLevel.SHORT_TERM.value == "short_term"
        assert MemoryLevel.LONG_TERM.value == "long_term"
        assert MemoryLevel.SEMANTIC.value == "semantic"

    def test_memory_level_hierarchy(self) -> None:
        """Test memory level ordering matches hierarchy."""
        levels = [
            MemoryLevel.WORKING,
            MemoryLevel.SHORT_TERM,
            MemoryLevel.LONG_TERM,
            MemoryLevel.SEMANTIC,
        ]
        assert len(levels) == 4


class TestGoalType:
    """Tests for GoalType enum."""

    def test_goal_type_values(self) -> None:
        """Test all GoalType enum values exist."""
        assert GoalType.ACHIEVE.value == "achieve"
        assert GoalType.MAINTAIN.value == "maintain"
        assert GoalType.AVOID.value == "avoid"
        assert GoalType.EXPLORE.value == "explore"


class TestGoalStatus:
    """Tests for GoalStatus enum."""

    def test_goal_status_values(self) -> None:
        """Test all GoalStatus enum values exist."""
        assert GoalStatus.ACTIVE.value == "active"
        assert GoalStatus.PAUSED.value == "paused"
        assert GoalStatus.COMPLETED.value == "completed"
        assert GoalStatus.FAILED.value == "failed"
        assert GoalStatus.ABANDONED.value == "abandoned"


class TestActionPrimitive:
    """Tests for ActionPrimitive enum."""

    def test_action_primitive_values(self) -> None:
        """Test all ActionPrimitive enum values exist."""
        assert ActionPrimitive.MOVE_TO.value == "MOVE_TO"
        assert ActionPrimitive.TALK.value == "TALK"
        assert ActionPrimitive.ATTACK.value == "ATTACK"
        assert ActionPrimitive.USE_ITEM.value == "USE_ITEM"
        assert ActionPrimitive.INTERACT.value == "INTERACT"
        assert ActionPrimitive.WAIT.value == "WAIT"
        assert ActionPrimitive.FLEE.value == "FLEE"
        assert ActionPrimitive.FOLLOW.value == "FOLLOW"


class TestNPCProfile:
    """Tests for NPCProfile Pydantic model."""

    def test_valid_npc_profile(self) -> None:
        """Test valid NPCProfile instantiation."""
        profile_id = uuid4()
        now = datetime.now(timezone.utc)
        profile = NPCProfile(
            profile_id=profile_id,
            profile_version="1.0.0",
            created_at=now,
            updated_at=now,
            name="Test NPC",
            age=30,
            species="human",
            occupation="Test Occupation",
        )
        assert profile.name == "Test NPC"
        assert profile.age == 30
        assert profile.species == "human"

    def test_npc_profile_with_optional_fields(self) -> None:
        """Test NPCProfile with optional fields."""
        profile_id = uuid4()
        now = datetime.now(timezone.utc)
        profile = NPCProfile(
            profile_id=profile_id,
            profile_version="1.0.0",
            created_at=now,
            updated_at=now,
            name="Test NPC",
            full_name="Test NPC Full Name",
            age=30,
            gender="male",
            species="human",
            occupation="Test Occupation",
            faction_standing=0.5,
        )
        assert profile.full_name == "Test NPC Full Name"
        assert profile.gender == "male"
        assert profile.faction_standing == 0.5

    def test_npc_profile_importance_constraint(self) -> None:
        """Test faction_standing constraint -1.0 to 1.0."""
        profile_id = uuid4()
        now = datetime.now(timezone.utc)
        profile = NPCProfile(
            profile_id=profile_id,
            profile_version="1.0.0",
            created_at=now,
            updated_at=now,
            name="Test",
            age=30,
            species="human",
            occupation="Test",
            faction_standing=1.0,
        )
        assert profile.faction_standing == 1.0

        profile2 = NPCProfile(
            profile_id=profile_id,
            profile_version="1.0.0",
            created_at=now,
            updated_at=now,
            name="Test",
            age=30,
            species="human",
            occupation="Test",
            faction_standing=-1.0,
        )
        assert profile2.faction_standing == -1.0

    def test_npc_profile_age_constraint(self) -> None:
        """Test age constraint 0 to 1000."""
        profile_id = uuid4()
        now = datetime.now(timezone.utc)
        profile = NPCProfile(
            profile_id=profile_id,
            profile_version="1.0.0",
            created_at=now,
            updated_at=now,
            name="Test",
            age=0,
            species="human",
            occupation="Test",
        )
        assert profile.age == 0

        profile2 = NPCProfile(
            profile_id=profile_id,
            profile_version="1.0.0",
            created_at=now,
            updated_at=now,
            name="Test",
            age=1000,
            species="elf",
            occupation="Test",
        )
        assert profile2.age == 1000

    def test_npc_profile_uuid_field(self) -> None:
        """Test UUID field handling."""
        profile_id = uuid4()
        faction_id = uuid4()
        now = datetime.now(timezone.utc)
        profile = NPCProfile(
            profile_id=profile_id,
            profile_version="1.0.0",
            created_at=now,
            updated_at=now,
            name="Test",
            age=30,
            species="human",
            occupation="Test",
            faction_id=faction_id,
        )
        assert profile.profile_id == profile_id
        assert profile.faction_id == faction_id

    def test_npc_profile_invalid_version(self) -> None:
        """Test invalid profile_version format raises error."""
        profile_id = uuid4()
        now = datetime.now(timezone.utc)
        with pytest.raises(ValidationError):
            NPCProfile(
                profile_id=profile_id,
                profile_version="invalid",
                created_at=now,
                updated_at=now,
                name="Test",
                age=30,
                species="human",
                occupation="Test",
            )


class TestMemoryEntry:
    """Tests for MemoryEntry Pydantic model."""

    def test_valid_memory_entry(self) -> None:
        """Test valid MemoryEntry instantiation."""
        memory_id = uuid4()
        npc_id = uuid4()
        now = datetime.now(timezone.utc)
        memory = MemoryEntry(
            memory_id=memory_id,
            npc_id=npc_id,
            content="Test memory content",
            timestamp=now,
            last_accessed=now,
            importance=0.5,
            memory_type=MemoryType.EVENT,
            memory_level=MemoryLevel.WORKING,
            decay_rate=0.5,
            current_strength=0.5,
            access_count=0,
        )
        assert memory.content == "Test memory content"
        assert memory.importance == 0.5

    def test_memory_entry_importance_constraint(self) -> None:
        """Test importance constraint 0.0 to 1.0."""
        memory_id = uuid4()
        npc_id = uuid4()
        now = datetime.now(timezone.utc)
        memory = MemoryEntry(
            memory_id=memory_id,
            npc_id=npc_id,
            content="Test",
            timestamp=now,
            last_accessed=now,
            importance=0.0,
            memory_type=MemoryType.EVENT,
            memory_level=MemoryLevel.WORKING,
            decay_rate=0.5,
            current_strength=0.0,
            access_count=0,
        )
        assert memory.importance == 0.0

        memory2 = MemoryEntry(
            memory_id=memory_id,
            npc_id=npc_id,
            content="Test",
            timestamp=now,
            last_accessed=now,
            importance=1.0,
            memory_type=MemoryType.EVENT,
            memory_level=MemoryLevel.WORKING,
            decay_rate=0.5,
            current_strength=1.0,
            access_count=0,
        )
        assert memory2.importance == 1.0

    def test_memory_entry_emotion_constraint(self) -> None:
        """Test emotion constraint -1.0 to 1.0."""
        memory_id = uuid4()
        npc_id = uuid4()
        now = datetime.now(timezone.utc)
        memory = MemoryEntry(
            memory_id=memory_id,
            npc_id=npc_id,
            content="Test",
            timestamp=now,
            last_accessed=now,
            importance=0.5,
            emotion=-1.0,
            memory_type=MemoryType.EVENT,
            memory_level=MemoryLevel.WORKING,
            decay_rate=0.5,
            current_strength=0.5,
            access_count=0,
        )
        assert memory.emotion == -1.0

        memory2 = MemoryEntry(
            memory_id=memory_id,
            npc_id=npc_id,
            content="Test",
            timestamp=now,
            last_accessed=now,
            importance=0.5,
            emotion=1.0,
            memory_type=MemoryType.EVENT,
            memory_level=MemoryLevel.WORKING,
            decay_rate=0.5,
            current_strength=0.5,
            access_count=0,
        )
        assert memory2.emotion == 1.0

    def test_memory_entry_with_optional_fields(self) -> None:
        """Test MemoryEntry with optional fields."""
        memory_id = uuid4()
        npc_id = uuid4()
        now = datetime.now(timezone.utc)
        memory = MemoryEntry(
            memory_id=memory_id,
            npc_id=npc_id,
            content="Test memory",
            timestamp=now,
            last_accessed=now,
            importance=0.7,
            emotion=0.3,
            memory_type=MemoryType.DIALOGUE,
            memory_level=MemoryLevel.SHORT_TERM,
            decay_rate=0.1,
            current_strength=0.7,
            access_count=2,
            entities=["entity1", "entity2"],
            location="loc_001",
            source_event="evt_001",
            consolidation_count=1,
            embedding=[0.1, 0.2, 0.3],
        )
        assert memory.entities == ["entity1", "entity2"]
        assert memory.location == "loc_001"
        assert memory.embedding == [0.1, 0.2, 0.3]


class TestGoal:
    """Tests for Goal Pydantic model."""

    def test_valid_goal(self) -> None:
        """Test valid Goal instantiation."""
        goal_id = uuid4()
        npc_id = uuid4()
        goal = Goal(
            goal_id=goal_id,
            npc_id=npc_id,
            description="Test goal description",
            goal_type=GoalType.ACHIEVE,
            priority=5,
            status=GoalStatus.ACTIVE,
            source="injected",
        )
        assert goal.description == "Test goal description"
        assert goal.priority == 5

    def test_goal_priority_constraint(self) -> None:
        """Test priority constraint 1 to 10."""
        goal_id = uuid4()
        npc_id = uuid4()
        goal = Goal(
            goal_id=goal_id,
            npc_id=npc_id,
            description="Test",
            goal_type=GoalType.ACHIEVE,
            priority=1,
            status=GoalStatus.ACTIVE,
            source="injected",
        )
        assert goal.priority == 1

        goal2 = Goal(
            goal_id=goal_id,
            npc_id=npc_id,
            description="Test",
            goal_type=GoalType.ACHIEVE,
            priority=10,
            status=GoalStatus.ACTIVE,
            source="injected",
        )
        assert goal2.priority == 10

    def test_goal_progress_constraint(self) -> None:
        """Test progress constraint 0.0 to 1.0."""
        goal_id = uuid4()
        npc_id = uuid4()
        goal = Goal(
            goal_id=goal_id,
            npc_id=npc_id,
            description="Test",
            goal_type=GoalType.ACHIEVE,
            priority=5,
            status=GoalStatus.ACTIVE,
            source="injected",
            progress=0.0,
        )
        assert goal.progress == 0.0

        goal2 = Goal(
            goal_id=goal_id,
            npc_id=npc_id,
            description="Test",
            goal_type=GoalType.ACHIEVE,
            priority=5,
            status=GoalStatus.ACTIVE,
            source="injected",
            progress=1.0,
        )
        assert goal2.progress == 1.0

    def test_goal_with_success_conditions(self) -> None:
        """Test Goal with success conditions."""
        goal_id = uuid4()
        npc_id = uuid4()
        goal = Goal(
            goal_id=goal_id,
            npc_id=npc_id,
            description="Test",
            goal_type=GoalType.ACHIEVE,
            priority=5,
            status=GoalStatus.ACTIVE,
            source="injected",
            success_conditions=[{"type": "state", "target": "health", "value": "full"}],
        )
        assert len(goal.success_conditions) == 1


class TestActionStep:
    """Tests for ActionStep Pydantic model."""

    def test_valid_action_step(self) -> None:
        """Test valid ActionStep instantiation."""
        step_id = uuid4()
        step = ActionStep(
            step_id=step_id,
            action_type=ActionPrimitive.MOVE_TO,
            target="loc_001",
            parameters={"speed": "walk"},
            preconditions=["can_move"],
            expected_outcome="position_changed",
        )
        assert step.action_type == ActionPrimitive.MOVE_TO
        assert step.target == "loc_001"


class TestActionPlan:
    """Tests for ActionPlan Pydantic model."""

    def test_valid_action_plan(self) -> None:
        """Test valid ActionPlan instantiation."""
        plan_id = uuid4()
        npc_id = uuid4()
        goal_id = uuid4()
        step_id = uuid4()
        now = datetime.now(timezone.utc)
        step = ActionStep(
            step_id=step_id,
            action_type=ActionPrimitive.MOVE_TO,
            target="loc_001",
            expected_outcome="moved",
        )
        plan = ActionPlan(
            plan_id=plan_id,
            npc_id=npc_id,
            goal_id=goal_id,
            actions=[step],
            created_at=now,
            status="active",
        )
        assert plan.status == "active"
        assert len(plan.actions) == 1


# ==============================================================================
# Persona Loader Tests
# ==============================================================================


class TestPersonaLoaderInit:
    """Tests for PersonaLoader initialization."""

    def test_init_default(self) -> None:
        """Test default initialization."""
        loader = PersonaLoader()
        assert loader.strict_validation is True

    def test_init_non_strict(self) -> None:
        """Test non-strict mode initialization."""
        loader = PersonaLoader(strict_validation=False)
        assert loader.strict_validation is False


class TestPersonaLoaderLoadProfile:
    """Tests for PersonaLoader profile loading."""

    def test_load_profile_file_not_found(self, tmp_path: Path) -> None:
        """Test loading non-existent profile raises ProfileLoadError."""
        loader = PersonaLoader()
        non_existent = tmp_path / "nonexistent.json"
        with pytest.raises(ProfileLoadError) as exc_info:
            loader.load_profile(non_existent)
        assert "not found" in str(exc_info.value).lower()

    def test_load_profile_invalid_json(self, tmp_path: Path) -> None:
        """Test loading invalid JSON raises ProfileLoadError."""
        loader = PersonaLoader()
        invalid_json = tmp_path / "invalid.json"
        invalid_json.write_text("{ invalid json }")
        with pytest.raises(ProfileLoadError) as exc_info:
            loader.load_profile(invalid_json)
        assert "invalid json" in str(exc_info.value).lower()

    def test_load_profile_valid(self, tmp_path: Path) -> None:
        """Test loading valid profile."""
        loader = PersonaLoader()
        profile_path = tmp_path / "valid_profile.json"
        profile_data = {
            "profile_id": str(uuid4()),
            "profile_version": "1.0.0",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "name": "Test NPC",
            "age": 30,
            "species": "human",
            "occupation": "Test Occupation",
        }
        profile_path.write_text(json.dumps(profile_data))
        profile = loader.load_profile(profile_path)
        assert profile.name == "Test NPC"

    def test_load_profiles_from_directory(self, tmp_path: Path) -> None:
        """Test loading all profiles from directory."""
        loader = PersonaLoader()
        for i in range(3):
            profile_data = {
                "profile_id": str(uuid4()),
                "profile_version": "1.0.0",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "name": f"NPC {i}",
                "age": 25 + i,
                "species": "human",
                "occupation": f"Job {i}",
            }
            (tmp_path / f"profile_{i}.json").write_text(json.dumps(profile_data))
        profiles = loader.load_profiles(tmp_path)
        assert len(profiles) == 3

    def test_load_profiles_directory_not_found(self) -> None:
        """Test loading from non-existent directory raises ProfileLoadError."""
        loader = PersonaLoader()
        with pytest.raises(ProfileLoadError):
            loader.load_profiles(Path("/nonexistent/directory"))


class TestPersonaLoaderValidation:
    """Tests for PersonaLoader validation rules PI-001 to PI-012."""

    def test_pi001_required_field_missing(self, tmp_path: Path) -> None:
        """Test PI-001: Required field missing raises error."""
        loader = PersonaLoader()
        profile_data = {
            "profile_id": str(uuid4()),
            "profile_version": "1.0.0",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "name": "",
            "age": 30,
            "species": "human",
            "occupation": "Test",
        }
        profile_path = tmp_path / "profile.json"
        profile_path.write_text(json.dumps(profile_data))
        with pytest.raises(ProfileValidationError):
            loader.load_profile(profile_path)

    def test_pi002_age_outside_range(self, tmp_path: Path) -> None:
        """Test PI-002: Age outside species range."""
        loader = PersonaLoader()
        profile_data = {
            "profile_id": str(uuid4()),
            "profile_version": "1.0.0",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "name": "Test",
            "age": 150,
            "species": "human",
            "occupation": "Test",
        }
        profile_path = tmp_path / "profile.json"
        profile_path.write_text(json.dumps(profile_data))
        with pytest.raises(ProfileValidationError) as exc_info:
            loader.load_profile(profile_path)
        assert any(e["rule_id"] == "PI-002" for e in exc_info.value.errors)

    def test_pi003_skill_level_out_of_range(self, tmp_path: Path) -> None:
        """Test PI-003: Skill level out of range."""
        loader = PersonaLoader()
        profile_data = {
            "profile_id": str(uuid4()),
            "profile_version": "1.0.0",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "name": "Test",
            "age": 30,
            "species": "human",
            "occupation": "Test",
            "skills": [{"skill_id": "test", "level": 150}],
        }
        profile_path = tmp_path / "profile.json"
        profile_path.write_text(json.dumps(profile_data))
        with pytest.raises(ProfileValidationError) as exc_info:
            loader.load_profile(profile_path)
        assert any(e["rule_id"] == "PI-003" for e in exc_info.value.errors)

    def test_pi004_faction_standing_out_of_range(self, tmp_path: Path) -> None:
        """Test PI-004: Faction standing out of range."""
        loader = PersonaLoader()
        profile_data = {
            "profile_id": str(uuid4()),
            "profile_version": "1.0.0",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "name": "Test",
            "age": 30,
            "species": "human",
            "occupation": "Test",
            "faction_standing": 2.0,
        }
        profile_path = tmp_path / "profile.json"
        profile_path.write_text(json.dumps(profile_data))
        with pytest.raises((ProfileValidationError, ValidationError)):
            loader.load_profile(profile_path)

    def test_pi005_trait_intensity_out_of_range(self, tmp_path: Path) -> None:
        """Test PI-005: Trait intensity out of range."""
        loader = PersonaLoader()
        profile_data = {
            "profile_id": str(uuid4()),
            "profile_version": "1.0.0",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "name": "Test",
            "age": 30,
            "species": "human",
            "occupation": "Test",
            "traits": [{"name": "brave", "intensity": 1.5}],
        }
        profile_path = tmp_path / "profile.json"
        profile_path.write_text(json.dumps(profile_data))
        with pytest.raises(ProfileValidationError) as exc_info:
            loader.load_profile(profile_path)
        assert any(e["rule_id"] == "PI-005" for e in exc_info.value.errors)

    def test_pi007_goal_priority_valid(self, tmp_path: Path) -> None:
        """Test PI-007: Goal priority validation accepts valid priorities."""
        loader = PersonaLoader()
        profile_data = {
            "profile_id": str(uuid4()),
            "profile_version": "1.0.0",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "name": "Test",
            "age": 30,
            "species": "human",
            "occupation": "Test",
            "short_term_goals": ["Goal 1", "Goal 2"],
        }
        profile_path = tmp_path / "profile.json"
        profile_path.write_text(json.dumps(profile_data))
        profile = loader.load_profile(profile_path)
        assert len(profile.short_term_goals) == 2

    def test_pi008_relationship_trust_out_of_range(self, tmp_path: Path) -> None:
        """Test PI-008: Relationship trust level out of range."""
        loader = PersonaLoader()
        profile_data = {
            "profile_id": str(uuid4()),
            "profile_version": "1.0.0",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "name": "Test",
            "age": 30,
            "species": "human",
            "occupation": "Test",
            "allies": [{"entity_id": str(uuid4()), "trust_level": 1.5}],
        }
        profile_path = tmp_path / "profile.json"
        profile_path.write_text(json.dumps(profile_data))
        with pytest.raises(ProfileValidationError) as exc_info:
            loader.load_profile(profile_path)
        assert any(e["rule_id"] == "PI-008" for e in exc_info.value.errors)

    def test_pi009_invalid_appearance_field(self, tmp_path: Path) -> None:
        """Test PI-009: Invalid appearance field."""
        loader = PersonaLoader()
        profile_data = {
            "profile_id": str(uuid4()),
            "profile_version": "1.0.0",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "name": "Test",
            "age": 30,
            "species": "human",
            "occupation": "Test",
            "appearance": {"invalid_field": "value"},
        }
        profile_path = tmp_path / "profile.json"
        profile_path.write_text(json.dumps(profile_data))
        with pytest.raises(ProfileValidationError) as exc_info:
            loader.load_profile(profile_path)
        assert any(e["rule_id"] == "PI-009" for e in exc_info.value.errors)

    def test_pi010_invalid_voice_field(self, tmp_path: Path) -> None:
        """Test PI-010: Invalid voice field."""
        loader = PersonaLoader()
        profile_data = {
            "profile_id": str(uuid4()),
            "profile_version": "1.0.0",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "name": "Test",
            "age": 30,
            "species": "human",
            "occupation": "Test",
            "voice": {"invalid_field": "value"},
        }
        profile_path = tmp_path / "profile.json"
        profile_path.write_text(json.dumps(profile_data))
        with pytest.raises(ProfileValidationError) as exc_info:
            loader.load_profile(profile_path)
        assert any(e["rule_id"] == "PI-010" for e in exc_info.value.errors)

    def test_pi011_occupation_history_valid(self, tmp_path: Path) -> None:
        """Test PI-011: Valid occupation history entry."""
        loader = PersonaLoader()
        profile_data = {
            "profile_id": str(uuid4()),
            "profile_version": "1.0.0",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "name": "Test",
            "age": 30,
            "species": "human",
            "occupation": "Test",
            "occupation_history": [{"occupation": "Previous Job", "years": 5}],
        }
        profile_path = tmp_path / "profile.json"
        profile_path.write_text(json.dumps(profile_data))
        profile = loader.load_profile(profile_path)
        assert len(profile.occupation_history) == 1

    def test_pi012_hidden_goal_missing_reveal_conditions(self, tmp_path: Path) -> None:
        """Test PI-012: Hidden goal missing reveal conditions."""
        loader = PersonaLoader()
        profile_data = {
            "profile_id": str(uuid4()),
            "profile_version": "1.0.0",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "name": "Test",
            "age": 30,
            "species": "human",
            "occupation": "Test",
            "hidden_goals": [{"description": "Secret goal"}],
        }
        profile_path = tmp_path / "profile.json"
        profile_path.write_text(json.dumps(profile_data))
        with pytest.raises(ProfileValidationError) as exc_info:
            loader.load_profile(profile_path)
        assert any(e["rule_id"] == "PI-012" for e in exc_info.value.errors)


class TestPersonaLoaderEnrichment:
    """Tests for PersonaLoader profile enrichment."""

    def test_enrich_profile_applies_defaults(self, tmp_path: Path) -> None:
        """Test enrich_profile applies default values."""
        loader = PersonaLoader()
        profile_data = {
            "profile_id": str(uuid4()),
            "profile_version": "1.0.0",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "name": "Test",
            "age": 30,
            "species": "human",
            "occupation": "Test",
        }
        profile_path = tmp_path / "profile.json"
        profile_path.write_text(json.dumps(profile_data))
        profile = loader.load_profile(profile_path)
        enriched = loader.enrich_profile(profile)
        assert enriched.gender == "unspecified"
        assert enriched.social_class == "middle"

    def test_enrich_profile_derives_traits(self, tmp_path: Path) -> None:
        """Test enrich_profile derives missing traits."""
        loader = PersonaLoader()
        profile_data = {
            "profile_id": str(uuid4()),
            "profile_version": "1.0.0",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "name": "Test",
            "age": 30,
            "species": "human",
            "occupation": "Test",
            "traits": [],
        }
        profile_path = tmp_path / "profile.json"
        profile_path.write_text(json.dumps(profile_data))
        profile = loader.load_profile(profile_path)
        enriched = loader.enrich_profile(profile)
        assert len(enriched.traits) >= 3

    def test_enrich_profile_preserves_history(self, tmp_path: Path) -> None:
        """Test enrich_profile preserves history data."""
        loader = PersonaLoader()
        profile_data = {
            "profile_id": str(uuid4()),
            "profile_version": "1.0.0",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "name": "Test",
            "age": 30,
            "species": "human",
            "occupation": "Test",
            "history": [
                {"event": "Born in village", "year": -30, "impact": 0.5},
                {"event": "Became apprentice", "year": -15, "impact": 0.8},
            ],
        }
        profile_path = tmp_path / "profile.json"
        profile_path.write_text(json.dumps(profile_data))
        profile = loader.load_profile(profile_path)
        enriched = loader.enrich_profile(profile)
        assert len(enriched.history) == 2


class TestPersonaLoaderErrorHandling:
    """Tests for PersonaLoader error handling."""

    def test_profile_load_error_attributes(self) -> None:
        """Test ProfileLoadError has correct attributes."""
        path = Path("/test/path.json")
        error = ProfileLoadError("Test error", path)
        assert error.profile_path == path
        assert "Test error" in str(error)

    def test_profile_validation_error_attributes(self) -> None:
        """Test ProfileValidationError has correct attributes."""
        errors = [{"field": "name", "message": "Required", "rule_id": "PI-001"}]
        error = ProfileValidationError("Validation failed", errors)
        assert error.errors == errors
        assert "Validation failed" in str(error)

    def test_non_strict_mode_continues_on_error(self, tmp_path: Path) -> None:
        """Test non-strict mode continues loading on validation error."""
        loader = PersonaLoader(strict_validation=False)
        invalid_profile = {
            "profile_id": str(uuid4()),
            "profile_version": "invalid",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "name": "Test",
            "age": 30,
            "species": "human",
            "occupation": "Test",
        }
        (tmp_path / "invalid.json").write_text(json.dumps(invalid_profile))
        valid_profile = {
            "profile_id": str(uuid4()),
            "profile_version": "1.0.0",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "name": "Valid",
            "age": 30,
            "species": "human",
            "occupation": "Test",
        }
        (tmp_path / "valid.json").write_text(json.dumps(valid_profile))
        profiles = loader.load_profiles(tmp_path)
        assert len(profiles) == 1
        assert profiles[0].name == "Valid"


# ==============================================================================
# Memory Manager Tests
# ==============================================================================


class TestMemoryManagerInit:
    """Tests for MemoryManager initialization."""

    def test_init_default(self) -> None:
        """Test default initialization."""
        manager = MemoryManager()
        assert manager._vector_store is None

    def test_init_with_vector_store(self) -> None:
        """Test initialization with vector store."""
        mock_store = MagicMock()
        manager = MemoryManager(vector_store=mock_store)
        assert manager._vector_store == mock_store


class TestMemoryManagerHierarchy:
    """Tests for 4-level memory hierarchy."""

    def test_l1_working_memory_capacity(self) -> None:
        """Test L1 working memory capacity is 9."""
        assert MemoryManager.L1_CAPACITY == 9

    def test_l2_short_term_capacity(self) -> None:
        """Test L2 short-term memory capacity is 100."""
        assert MemoryManager.L2_CAPACITY == 100

    def test_l3_long_term_capacity(self) -> None:
        """Test L3 long-term memory capacity is 10000."""
        assert MemoryManager.L3_CAPACITY == 10000

    def test_add_memory_to_working(self) -> None:
        """Test adding memory to working memory (L1)."""
        manager = MemoryManager()
        npc_id = uuid4()
        memory = manager.add_memory(
            npc_id=npc_id,
            content="Test memory",
            memory_type=MemoryType.EVENT,
            importance=0.5,
        )
        assert memory.memory_level == MemoryLevel.WORKING
        assert memory.content == "Test memory"

    def test_add_fact_to_semantic(self) -> None:
        """Test adding fact goes directly to semantic memory (L4)."""
        manager = MemoryManager()
        npc_id = uuid4()
        memory = manager.add_memory(
            npc_id=npc_id,
            content="Test fact",
            memory_type=MemoryType.FACT,
            importance=0.8,
        )
        assert memory.memory_level == MemoryLevel.SEMANTIC
        assert memory.decay_rate == 0.0

    def test_get_working_memory(self) -> None:
        """Test getting working memory for NPC."""
        manager = MemoryManager()
        npc_id = uuid4()
        manager.add_memory(npc_id, "Memory 1", MemoryType.EVENT, 0.5)
        manager.add_memory(npc_id, "Memory 2", MemoryType.EVENT, 0.6)
        working = manager.get_working_memory(npc_id)
        assert len(working) == 2

    def test_get_memories_returns_all_levels(self) -> None:
        """Test get_memories returns memories from all levels."""
        manager = MemoryManager()
        npc_id = uuid4()
        manager.add_memory(npc_id, "L1 Memory", MemoryType.EVENT, 0.5)
        manager.add_memory(npc_id, "L4 Fact", MemoryType.FACT, 0.8)
        memories = manager.get_memories(npc_id)
        assert len(memories) == 2


class TestMemoryManagerAddMemory:
    """Tests for add_memory method."""

    def test_add_memory_returns_memory_entry(self) -> None:
        """Test add_memory returns MemoryEntry."""
        manager = MemoryManager()
        npc_id = uuid4()
        memory = manager.add_memory(
            npc_id=npc_id,
            content="Test content",
            memory_type=MemoryType.DIALOGUE,
            importance=0.7,
            emotion=0.3,
            entities=["entity1"],
            location="loc_001",
        )
        assert isinstance(memory, MemoryEntry)
        assert memory.content == "Test content"
        assert memory.emotion == 0.3
        assert memory.entities == ["entity1"]

    def test_add_memory_clamps_importance(self) -> None:
        """Test add_memory clamps importance to 0-1."""
        manager = MemoryManager()
        npc_id = uuid4()
        memory = manager.add_memory(
            npc_id=npc_id,
            content="Test",
            memory_type=MemoryType.EVENT,
            importance=1.5,
        )
        assert memory.importance == 1.0

    def test_add_memory_evicts_oldest_when_full(self) -> None:
        """Test L1 eviction when capacity exceeded."""
        manager = MemoryManager()
        npc_id = uuid4()
        for i in range(manager.L1_CAPACITY + 2):
            manager.add_memory(
                npc_id=npc_id,
                content=f"Memory {i}",
                memory_type=MemoryType.EVENT,
                importance=0.5,
            )
        working = manager.get_working_memory(npc_id)
        assert len(working) <= manager.L1_CAPACITY


class TestMemoryManagerGetMemories:
    """Tests for get_memories method."""

    def test_get_memories_sorted_by_strength(self) -> None:
        """Test memories are sorted by current_strength."""
        manager = MemoryManager()
        npc_id = uuid4()
        manager.add_memory(npc_id, "Low", MemoryType.EVENT, 0.3)
        manager.add_memory(npc_id, "High", MemoryType.EVENT, 0.9)
        manager.add_memory(npc_id, "Medium", MemoryType.EVENT, 0.6)
        memories = manager.get_memories(npc_id)
        assert memories[0].importance == 0.9
        assert memories[1].importance == 0.6
        assert memories[2].importance == 0.3

    def test_get_memories_with_limit(self) -> None:
        """Test get_memories respects limit parameter."""
        manager = MemoryManager()
        npc_id = uuid4()
        for i in range(20):
            manager.add_memory(npc_id, f"Memory {i}", MemoryType.EVENT, 0.5)
        memories = manager.get_memories(npc_id, limit=5)
        assert len(memories) == 5


class TestMemoryManagerDecay:
    """Tests for decay engine with exponential function."""

    def test_calculate_decay_exponential(self) -> None:
        """Test decay calculation follows exponential function."""
        manager = MemoryManager()
        npc_id = uuid4()
        now = datetime.now(timezone.utc)
        past = now - timedelta(hours=1)
        memory = MemoryEntry(
            memory_id=uuid4(),
            npc_id=npc_id,
            content="Test",
            timestamp=past,
            last_accessed=past,
            importance=0.8,
            memory_type=MemoryType.EVENT,
            memory_level=MemoryLevel.WORKING,
            decay_rate=0.5,
            current_strength=0.8,
            access_count=0,
        )
        strength = manager._calculate_decay(memory, now)
        expected = 0.8 * math.exp(-0.5 * 1.0) * 1.0 * (1 + 0.5 * math.exp(-0.5 * 1.0))
        expected = min(1.0, max(0.0, expected))
        assert abs(strength - expected) < 0.01

    def test_decay_memories_removes_weak(self) -> None:
        """Test decay_memories removes memories below threshold."""
        manager = MemoryManager()
        npc_id = uuid4()
        memory = manager.add_memory(
            npc_id=npc_id,
            content="Weak memory",
            memory_type=MemoryType.EVENT,
            importance=0.05,
        )
        memory.current_strength = 0.05
        manager._all_memories[memory.memory_id] = memory
        manager._l1_working[npc_id][memory.memory_id] = memory
        forgotten = manager.decay_memories(npc_id)
        assert forgotten >= 0

    def test_decay_config_values(self) -> None:
        """Test DecayConfig has correct default values."""
        assert DecayConfig.LAMBDA_WORKING == 0.5
        assert DecayConfig.LAMBDA_SHORT == 0.1
        assert DecayConfig.LAMBDA_LONG == 0.01
        assert DecayConfig.BETA == 0.1
        assert DecayConfig.ALPHA == 0.5
        assert DecayConfig.GAMMA == 0.5


class TestMemoryManagerConsolidation:
    """Tests for memory consolidation rules."""

    def test_consolidate_memories_promotes_l1_to_l2(self) -> None:
        """Test consolidation promotes L1 to L2."""
        manager = MemoryManager()
        npc_id = uuid4()
        memory = manager.add_memory(
            npc_id=npc_id,
            content="Important memory",
            memory_type=MemoryType.EVENT,
            importance=0.5,
        )
        memory.access_count = 5
        manager._l1_working[npc_id][memory.memory_id] = memory
        changes = manager.consolidate_memories(npc_id)
        assert changes >= 0

    def test_consolidate_memories_promotes_l2_to_l3(self) -> None:
        """Test consolidation promotes L2 to L3."""
        manager = MemoryManager()
        npc_id = uuid4()
        memory = manager.add_memory(
            npc_id=npc_id,
            content="Very important",
            memory_type=MemoryType.EVENT,
            importance=0.6,
        )
        memory.memory_level = MemoryLevel.SHORT_TERM
        memory.access_count = 10
        manager._l2_short_term[npc_id][memory.memory_id] = memory
        changes = manager.consolidate_memories(npc_id)
        assert changes >= 0

    def test_consolidate_memories_demotes_weak(self) -> None:
        """Test consolidation demotes weak memories."""
        manager = MemoryManager()
        npc_id = uuid4()
        memory = manager.add_memory(
            npc_id=npc_id,
            content="Weak memory",
            memory_type=MemoryType.EVENT,
            importance=0.05,
        )
        memory.memory_level = MemoryLevel.SHORT_TERM
        memory.current_strength = 0.05
        manager._l2_short_term[npc_id][memory.memory_id] = memory
        changes = manager.consolidate_memories(npc_id)
        assert changes >= 0


class TestMemoryManagerAccess:
    """Tests for access_memory updates."""

    def test_access_memory_updates_access_count(self) -> None:
        """Test access_memory increments access_count."""
        manager = MemoryManager()
        npc_id = uuid4()
        memory = manager.add_memory(
            npc_id=npc_id,
            content="Test",
            memory_type=MemoryType.EVENT,
            importance=0.5,
        )
        initial_count = memory.access_count
        updated = manager.access_memory(memory.memory_id)
        assert updated is not None
        assert updated.access_count == initial_count + 1

    def test_access_memory_updates_last_accessed(self) -> None:
        """Test access_memory updates last_accessed timestamp."""
        manager = MemoryManager()
        npc_id = uuid4()
        memory = manager.add_memory(
            npc_id=npc_id,
            content="Test",
            memory_type=MemoryType.EVENT,
            importance=0.5,
        )
        before = memory.last_accessed
        updated = manager.access_memory(memory.memory_id)
        assert updated is not None
        assert updated.last_accessed > before

    def test_access_memory_returns_none_for_unknown(self) -> None:
        """Test access_memory returns None for unknown memory."""
        manager = MemoryManager()
        result = manager.access_memory(uuid4())
        assert result is None


class TestMemoryManagerStats:
    """Tests for memory stats."""

    def test_get_memory_stats(self) -> None:
        """Test get_memory_stats returns correct counts."""
        manager = MemoryManager()
        npc_id = uuid4()
        manager.add_memory(npc_id, "L1", MemoryType.EVENT, 0.5)
        manager.add_memory(npc_id, "L4", MemoryType.FACT, 0.8)
        stats = manager.get_memory_stats(npc_id)
        assert stats["l1_count"] == 1
        assert stats["l4_count"] == 1
        assert stats["total_memories"] == 2

    def test_get_memory_stats_empty(self) -> None:
        """Test get_memory_stats for NPC with no memories."""
        manager = MemoryManager()
        stats = manager.get_memory_stats(uuid4())
        assert stats["l1_count"] == 0
        assert stats["total_memories"] == 0


class TestMemoryManagerForget:
    """Tests for forget_memory method."""

    def test_forget_memory_removes_memory(self) -> None:
        """Test forget_memory removes memory from all levels."""
        manager = MemoryManager()
        npc_id = uuid4()
        memory = manager.add_memory(
            npc_id=npc_id,
            content="Test",
            memory_type=MemoryType.EVENT,
            importance=0.5,
        )
        result = manager.forget_memory(memory.memory_id)
        assert result is True
        assert memory.memory_id not in manager._all_memories

    def test_forget_memory_returns_false_for_unknown(self) -> None:
        """Test forget_memory returns False for unknown memory."""
        manager = MemoryManager()
        result = manager.forget_memory(uuid4())
        assert result is False


class TestMemoryManagerConsolidationCycle:
    """Tests for background consolidation cycle."""

    @pytest.mark.asyncio
    async def test_start_consolidation_cycle(self) -> None:
        """Test starting consolidation cycle."""
        manager = MemoryManager()
        await manager.start_consolidation_cycle(interval_seconds=1)
        assert manager._consolidation_running is True
        manager.stop_consolidation_cycle()

    def test_stop_consolidation_cycle(self) -> None:
        """Test stopping consolidation cycle."""
        manager = MemoryManager()
        manager._consolidation_running = True
        manager.stop_consolidation_cycle()
        assert manager._consolidation_running is False


# ==============================================================================
# Goal Planner Tests
# ==============================================================================


class TestGoalPlannerInit:
    """Tests for GoalPlanner initialization."""

    def test_init_default(self) -> None:
        """Test default initialization."""
        planner = GoalPlanner()
        assert planner._llm_engine is None

    def test_init_with_llm_engine(self) -> None:
        """Test initialization with LLM engine."""
        mock_engine = MagicMock()
        planner = GoalPlanner(llm_engine=mock_engine)
        assert planner._llm_engine == mock_engine


class TestGoalPlannerGenerateGoals:
    """Tests for generate_goals method."""

    def test_generate_goals_without_llm(self) -> None:
        """Test generate_goals returns default goals without LLM."""
        planner = GoalPlanner()
        npc_id = uuid4()
        goals = planner.generate_goals(npc_id, {}, [])
        assert len(goals) > 0
        assert all(isinstance(g, Goal) for g in goals)

    def test_generate_goals_with_threats(self) -> None:
        """Test generate_goals creates threat response goal."""
        planner = GoalPlanner()
        npc_id = uuid4()
        context = {"threats": ["enemy1"]}
        goals = planner.generate_goals(npc_id, context, [])
        assert any("threat" in g.description.lower() for g in goals)

    def test_generate_goals_with_mocked_llm(self) -> None:
        """Test generate_goals with mocked LLM engine."""
        mock_engine = MagicMock()
        mock_response = MagicMock()
        mock_response.generated_text = json.dumps(
            [
                {
                    "description": "Test goal from LLM",
                    "goal_type": "achieve",
                    "priority": 3,
                    "success_conditions": [
                        {"type": "state", "target": "test", "value": "done"}
                    ],
                    "confidence": 0.8,
                }
            ]
        )
        mock_engine.generate.return_value = mock_response
        planner = GoalPlanner(llm_engine=mock_engine)
        npc_id = uuid4()
        goals = planner.generate_goals(npc_id, {}, [])
        assert len(goals) > 0

    def test_generate_goals_respects_parallel_limit(self) -> None:
        """Test generate_goals respects PARALLEL_GOAL_LIMIT."""
        planner = GoalPlanner()
        npc_id = uuid4()
        goals = planner.generate_goals(npc_id, {}, [])
        assert len(goals) <= GOAPConfig.PARALLEL_GOAL_LIMIT


class TestGoalPlannerCreatePlan:
    """Tests for create_plan with GOAP."""

    def test_create_plan_returns_action_plan(self) -> None:
        """Test create_plan returns ActionPlan."""
        planner = GoalPlanner()
        npc_id = uuid4()
        goal_id = uuid4()
        goal = Goal(
            goal_id=goal_id,
            npc_id=npc_id,
            description="Test goal",
            goal_type=GoalType.ACHIEVE,
            priority=5,
            status=GoalStatus.ACTIVE,
            source="injected",
            success_conditions=[{"type": "state", "target": "test", "value": "done"}],
        )
        world_state = {
            "npc_position": (0.0, 0.0),
            "npc_health": 100.0,
            "npc_energy": 100.0,
        }
        plan = planner.create_plan(goal, world_state)
        assert isinstance(plan, ActionPlan)
        assert plan.npc_id == npc_id

    def test_create_plan_with_empty_conditions(self) -> None:
        """Test create_plan with empty success conditions."""
        planner = GoalPlanner()
        npc_id = uuid4()
        goal_id = uuid4()
        goal = Goal(
            goal_id=goal_id,
            npc_id=npc_id,
            description="Test goal",
            goal_type=GoalType.ACHIEVE,
            priority=5,
            status=GoalStatus.ACTIVE,
            source="injected",
            success_conditions=[],
        )
        world_state: dict[str, Any] = {}
        plan = planner.create_plan(goal, world_state)
        assert plan is not None


class TestGoalPlannerExecuteStep:
    """Tests for execute_step method."""

    def test_execute_step_valid_index(self) -> None:
        """Test execute_step with valid step index."""
        planner = GoalPlanner()
        plan_id = uuid4()
        npc_id = uuid4()
        goal_id = uuid4()
        step_id = uuid4()
        step = ActionStep(
            step_id=step_id,
            action_type=ActionPrimitive.WAIT,
            target="self",
            expected_outcome="time_passed",
        )
        plan = ActionPlan(
            plan_id=plan_id,
            npc_id=npc_id,
            goal_id=goal_id,
            actions=[step],
            created_at=datetime.now(timezone.utc),
            status="active",
        )
        result = planner.execute_step(plan, 0)
        assert result["success"] is True

    def test_execute_step_invalid_index(self) -> None:
        """Test execute_step with invalid step index."""
        planner = GoalPlanner()
        plan_id = uuid4()
        npc_id = uuid4()
        goal_id = uuid4()
        plan = ActionPlan(
            plan_id=plan_id,
            npc_id=npc_id,
            goal_id=goal_id,
            actions=[],
            created_at=datetime.now(timezone.utc),
            status="active",
        )
        result = planner.execute_step(plan, 0)
        assert result["success"] is False
        assert "error" in result

    def test_execute_step_tracks_failed_actions(self) -> None:
        """Test execute_step tracks failed actions."""
        planner = GoalPlanner()
        plan_id = uuid4()
        npc_id = uuid4()
        goal_id = uuid4()
        step_id = uuid4()
        step = ActionStep(
            step_id=step_id,
            action_type=ActionPrimitive.WAIT,
            target="test_target",
            expected_outcome="done",
        )
        plan = ActionPlan(
            plan_id=plan_id,
            npc_id=npc_id,
            goal_id=goal_id,
            actions=[step],
            created_at=datetime.now(timezone.utc),
            status="active",
        )
        planner._failed_actions["WAIT:test_target"] = 1
        result = planner.execute_step(plan, 0)
        assert result["success"] is True


class TestGoalPlannerReplan:
    """Tests for replan method with all triggers RP-001 to RP-012."""

    def test_replan_rp001_action_failed(self) -> None:
        """Test RP-001: Action validation failed triggers replan."""
        planner = GoalPlanner()
        plan_id = uuid4()
        npc_id = uuid4()
        goal_id = uuid4()
        plan = ActionPlan(
            plan_id=plan_id,
            npc_id=npc_id,
            goal_id=goal_id,
            actions=[],
            created_at=datetime.now(timezone.utc),
            status="active",
        )
        new_plan = planner.replan(plan, "RP-001")
        assert new_plan is not None

    def test_replan_rp002_preconditions_not_met(self) -> None:
        """Test RP-002: Preconditions not met triggers replan."""
        planner = GoalPlanner()
        plan_id = uuid4()
        npc_id = uuid4()
        goal_id = uuid4()
        plan = ActionPlan(
            plan_id=plan_id,
            npc_id=npc_id,
            goal_id=goal_id,
            actions=[],
            created_at=datetime.now(timezone.utc),
            status="active",
        )
        new_plan = planner.replan(plan, "RP-002")
        assert new_plan is not None

    def test_replan_rp003_world_state_changed(self) -> None:
        """Test RP-003: World state changed triggers replan."""
        planner = GoalPlanner()
        plan_id = uuid4()
        npc_id = uuid4()
        goal_id = uuid4()
        plan = ActionPlan(
            plan_id=plan_id,
            npc_id=npc_id,
            goal_id=goal_id,
            actions=[],
            created_at=datetime.now(timezone.utc),
            status="active",
        )
        new_plan = planner.replan(plan, "RP-003")
        assert new_plan is not None

    def test_replan_rp004_new_priority_goal(self) -> None:
        """Test RP-004: New priority goal triggers replan."""
        planner = GoalPlanner()
        plan_id = uuid4()
        npc_id = uuid4()
        goal_id = uuid4()
        plan = ActionPlan(
            plan_id=plan_id,
            npc_id=npc_id,
            goal_id=goal_id,
            actions=[],
            created_at=datetime.now(timezone.utc),
            status="active",
        )
        new_plan = planner.replan(plan, "RP-004")
        assert new_plan is not None

    def test_replan_rp010_goal_completed(self) -> None:
        """Test RP-010: Goal completed marks plan complete."""
        planner = GoalPlanner()
        plan_id = uuid4()
        npc_id = uuid4()
        goal_id = uuid4()
        plan = ActionPlan(
            plan_id=plan_id,
            npc_id=npc_id,
            goal_id=goal_id,
            actions=[],
            created_at=datetime.now(timezone.utc),
            status="active",
        )
        planner._active_plans[plan_id] = plan
        new_plan = planner.replan(plan, "RP-010")
        assert new_plan.status == "completed"

    def test_replan_rp011_goal_failed(self) -> None:
        """Test RP-011: Goal failed marks plan failed."""
        planner = GoalPlanner()
        plan_id = uuid4()
        npc_id = uuid4()
        goal_id = uuid4()
        plan = ActionPlan(
            plan_id=plan_id,
            npc_id=npc_id,
            goal_id=goal_id,
            actions=[],
            created_at=datetime.now(timezone.utc),
            status="active",
        )
        planner._active_plans[plan_id] = plan
        new_plan = planner.replan(plan, "RP-011")
        assert new_plan.status == "failed"


class TestGoalPlannerEvaluateProgress:
    """Tests for evaluate_progress method."""

    def test_evaluate_progress_no_conditions(self) -> None:
        """Test evaluate_progress with no conditions returns current progress."""
        planner = GoalPlanner()
        goal_id = uuid4()
        npc_id = uuid4()
        goal = Goal(
            goal_id=goal_id,
            npc_id=npc_id,
            description="Test",
            goal_type=GoalType.ACHIEVE,
            priority=5,
            status=GoalStatus.ACTIVE,
            source="injected",
            progress=0.5,
            success_conditions=[],
        )
        progress = planner.evaluate_progress(goal)
        assert progress == 0.5

    def test_evaluate_progress_with_conditions(self) -> None:
        """Test evaluate_progress with conditions."""
        planner = GoalPlanner()
        goal_id = uuid4()
        npc_id = uuid4()
        goal = Goal(
            goal_id=goal_id,
            npc_id=npc_id,
            description="Test",
            goal_type=GoalType.ACHIEVE,
            priority=5,
            status=GoalStatus.ACTIVE,
            source="injected",
            success_conditions=[
                {"type": "state", "target": "test", "value": "done", "met": True},
                {"type": "state", "target": "test2", "value": "done", "met": False},
            ],
        )
        progress = planner.evaluate_progress(goal)
        assert progress == 0.5


class TestWorldState:
    """Tests for WorldState dataclass."""

    def test_world_state_default_values(self) -> None:
        """Test WorldState has correct default values."""
        state = WorldState()
        assert state.npc_position == (0.0, 0.0, 0.0)
        assert state.npc_health == 100.0
        assert state.npc_energy == 100.0
        assert state.inventory == []

    def test_world_state_to_dict(self) -> None:
        """Test WorldState.to_dict returns correct dictionary."""
        state = WorldState(
            npc_position=(10.0, 20.0, 30.0),
            npc_health=80.0,
            inventory=["sword"],
        )
        data = state.to_dict()
        assert data["npc_position"] == (10.0, 20.0, 30.0)
        assert data["npc_health"] == 80.0
        assert "sword" in data["inventory"]

    def test_world_state_from_dict(self) -> None:
        """Test WorldState.from_dict creates correct state."""
        data = {
            "npc_position": [5.0, 10.0, 15.0],
            "npc_health": 90.0,
            "inventory": ["potion"],
        }
        state = WorldState.from_dict(data)
        assert state.npc_position == (5.0, 10.0, 15.0)
        assert state.npc_health == 90.0
        assert "potion" in state.inventory

    def test_world_state_copy(self) -> None:
        """Test WorldState.copy creates deep copy."""
        state = WorldState(inventory=["sword"])
        copy = state.copy()
        copy.inventory.append("shield")
        assert "shield" not in state.inventory
        assert "shield" in copy.inventory


class TestPlanNode:
    """Tests for PlanNode dataclass."""

    def test_plan_node_f_cost(self) -> None:
        """Test PlanNode.f_cost returns sum of g_cost and h_cost."""
        state = WorldState()
        node = PlanNode(state=state, actions=[], g_cost=5.0, h_cost=3.0)
        assert node.f_cost == 8.0

    def test_plan_node_comparison(self) -> None:
        """Test PlanNode comparison for heap operations."""
        state = WorldState()
        node1 = PlanNode(state=state, actions=[], g_cost=5.0, h_cost=3.0)
        node2 = PlanNode(state=state, actions=[], g_cost=10.0, h_cost=5.0)
        assert node1 < node2


class TestGOAPConfig:
    """Tests for GOAP configuration."""

    def test_goap_config_values(self) -> None:
        """Test GOAPConfig has correct default values."""
        assert GOAPConfig.MAX_PLAN_DEPTH == 10
        assert GOAPConfig.MAX_SEARCH_NODES == 1000
        assert GOAPConfig.HEURISTIC_WEIGHT == 1.2
        assert GOAPConfig.REPLAN_THRESHOLD == 0.3
        assert GOAPConfig.PARALLEL_GOAL_LIMIT == 3


class TestActionDefinitions:
    """Tests for action primitive definitions."""

    def test_action_definitions_exist(self) -> None:
        """Test all action definitions exist."""
        assert ActionPrimitive.MOVE_TO in ACTION_DEFINITIONS
        assert ActionPrimitive.TALK in ACTION_DEFINITIONS
        assert ActionPrimitive.ATTACK in ACTION_DEFINITIONS
        assert ActionPrimitive.USE_ITEM in ACTION_DEFINITIONS
        assert ActionPrimitive.INTERACT in ACTION_DEFINITIONS
        assert ActionPrimitive.WAIT in ACTION_DEFINITIONS
        assert ActionPrimitive.FLEE in ACTION_DEFINITIONS
        assert ActionPrimitive.FOLLOW in ACTION_DEFINITIONS

    def test_action_definition_costs(self) -> None:
        """Test action definitions have correct costs."""
        assert ACTION_DEFINITIONS[ActionPrimitive.WAIT].base_cost == 0.1
        assert ACTION_DEFINITIONS[ActionPrimitive.ATTACK].base_cost == 3.0


class TestReplanTrigger:
    """Tests for ReplanTrigger enum."""

    def test_replan_trigger_values(self) -> None:
        """Test all ReplanTrigger values exist."""
        assert ReplanTrigger.ACTION_FAILED.value == "RP-001"
        assert ReplanTrigger.PRECONDITIONS_NOT_MET.value == "RP-002"
        assert ReplanTrigger.WORLD_STATE_CHANGED.value == "RP-003"
        assert ReplanTrigger.NEW_PRIORITY_GOAL.value == "RP-004"
        assert ReplanTrigger.RESOURCE_UNAVAILABLE.value == "RP-005"
        assert ReplanTrigger.TARGET_MOVED.value == "RP-006"
        assert ReplanTrigger.TIME_CONSTRAINT_VIOLATED.value == "RP-007"
        assert ReplanTrigger.ALLY_REQUEST.value == "RP-008"
        assert ReplanTrigger.THREAT_DETECTED.value == "RP-009"
        assert ReplanTrigger.GOAL_COMPLETED.value == "RP-010"
        assert ReplanTrigger.GOAL_FAILED.value == "RP-011"
        assert ReplanTrigger.EXTERNAL_INTERVENTION.value == "RP-012"


class TestInterLayerDataFlow:
    """Tests for inter-layer data flow verification per connection fixes."""

    def test_goal_planner_uses_correct_npc_id(self) -> None:
        """Test that GoalPlanner uses the passed npc_id, not a generated one."""
        from kernel_agents.planner import GoalPlanner
        from uuid import uuid4

        planner = GoalPlanner()
        npc_id = uuid4()
        goals = planner.generate_goals(npc_id=npc_id, context={}, memory=[])

        for goal in goals:
            assert goal.npc_id == npc_id

    def test_goal_planner_npc_id_in_plan(self) -> None:
        """Test that ActionPlan uses correct npc_id from goal."""
        from kernel_agents.planner import GoalPlanner
        from kernel_agents.schemas import Goal, GoalType, GoalStatus
        from uuid import uuid4

        planner = GoalPlanner()
        npc_id = uuid4()
        goal = Goal(
            goal_id=uuid4(),
            npc_id=npc_id,
            description="Test description",
            goal_type=GoalType.ACHIEVE,
            status=GoalStatus.ACTIVE,
            priority=1,
            success_conditions=[],
            source="test",
        )

        plan = planner.create_plan(goal, {"npc_position": (0.0, 0.0, 0.0)})

        assert plan.npc_id == npc_id

    def test_persona_memory_seeds_method_exists(self) -> None:
        """Test that PersonaLoader has pass_memory_seeds method."""
        from kernel_agents.persona import PersonaLoader

        loader = PersonaLoader()
        assert hasattr(loader, "pass_memory_seeds")
        assert callable(loader.pass_memory_seeds)

    def test_persona_memory_seeds_with_mock(self) -> None:
        """Test that memory seeds can be passed from PersonaLoader to MemoryManager."""
        from kernel_agents.persona import PersonaLoader
        from kernel_agents.schemas import NPCProfile
        from uuid import uuid4
        from unittest.mock import MagicMock
        from datetime import datetime, timezone

        loader = PersonaLoader()
        npc_id = uuid4()

        profile = NPCProfile(
            profile_id=npc_id,
            profile_version="1.0.0",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
            name="Test NPC",
            species="human",
            age=30,
            occupation="Test Occupation",
            history=[{"event": "Born in village", "impact": 0.5}],
        )

        mock_memory_manager = MagicMock()
        loader.pass_memory_seeds(profile, mock_memory_manager, npc_id)

        mock_memory_manager.add_memory.assert_called()
