# kernel_agents/persona.py
# PersonaLoader for NPC profile loading, validation, and enrichment.
# Implements PI-001 to PI-012 validation rules from TDD-3-Agents.md.
"""Persona injection engine for NPC profile management."""

import json
import re
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from kernel_agents.schemas import NPCProfile


class ProfileLoadError(Exception):
    """Raised when profile loading fails."""

    def __init__(self, message: str, profile_path: Path | None = None):
        self.profile_path = profile_path
        super().__init__(message)


class ProfileValidationError(Exception):
    """Raised when profile validation fails."""

    def __init__(self, message: str, errors: list[dict[str, Any]]):
        self.errors = errors
        super().__init__(message)


SPECIES_AGE_RANGES: dict[str, tuple[int, int]] = {
    "human": (0, 120),
    "elf": (0, 1000),
    "dwarf": (0, 400),
    "orc": (0, 80),
    "halfling": (0, 150),
    "gnome": (0, 500),
    "tiefling": (0, 150),
    "dragonborn": (0, 100),
}


class PersonaLoader:
    """Loads, validates, and enriches NPC profiles."""

    def __init__(self, strict_validation: bool = True):
        self.strict_validation = strict_validation
        self._validation_errors: list[dict[str, Any]] = []

    def load_profile(self, profile_path: Path) -> NPCProfile:
        """Load a single NPC profile from a JSON file."""
        self._validation_errors = []

        if not profile_path.exists():
            raise ProfileLoadError(
                f"Profile file not found: {profile_path}", profile_path
            )

        try:
            with open(profile_path, encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            raise ProfileLoadError(
                f"Invalid JSON in profile: {e.msg}", profile_path
            ) from e

        self._validate_profile_version(data, profile_path)
        profile = self._parse_profile(data, profile_path)
        validated_profile = self._validate_profile(profile)
        return validated_profile

    def load_profiles(self, directory: Path) -> list[NPCProfile]:
        """Load all NPC profiles from a directory."""
        if not directory.exists():
            raise ProfileLoadError(f"Directory not found: {directory}")

        if not directory.is_dir():
            raise ProfileLoadError(f"Path is not a directory: {directory}")

        profiles: list[NPCProfile] = []
        profile_files = list(directory.glob("*.json"))

        for profile_path in profile_files:
            try:
                profile = self.load_profile(profile_path)
                profiles.append(profile)
            except (ProfileLoadError, ProfileValidationError):
                if self.strict_validation:
                    raise

        return profiles

    def enrich_profile(self, profile: NPCProfile) -> NPCProfile:
        """Enrich profile with derived traits and default values."""
        profile_data = profile.model_dump()
        profile_data = self._apply_defaults(profile_data)
        profile_data = self._derive_traits(profile_data)
        profile_data = self._create_memory_seeds(profile_data)
        return NPCProfile(**profile_data)

    def pass_memory_seeds(
        self, profile: NPCProfile, memory_manager: Any, npc_id: Any
    ) -> None:
        """Pass memory seeds from profile history to MemoryManager.

        Args:
            profile: NPCProfile containing history to seed memories.
            memory_manager: MemoryManager instance to receive seeds.
            npc_id: UUID of the NPC for memory association.
        """
        from kernel_agents.schemas import MemoryType

        for event in profile.history:
            if isinstance(event, dict) and event.get("event"):
                memory_manager.add_memory(
                    npc_id=npc_id,
                    content=event.get("event", ""),
                    memory_type=MemoryType.EVENT,
                    importance=event.get("impact", 0.5),
                )

    def _validate_profile_version(self, data: dict[str, Any], path: Path) -> None:
        """Validate profile version follows semver format."""
        version = data.get("profile_version", "")
        semver_pattern = r"^\d+\.\d+\.\d+$"
        if not re.match(semver_pattern, version):
            self._add_error(
                "profile_version",
                f"Invalid semver format: {version}",
                "PI-001",
            )

    def _parse_profile(self, data: dict[str, Any], path: Path) -> NPCProfile:
        """Parse raw data into NPCProfile with error handling."""
        try:
            return NPCProfile(**data)
        except ValidationError as e:
            errors = []
            for error in e.errors():
                field_path = ".".join(str(loc) for loc in error["loc"])
                errors.append(
                    {
                        "field": field_path,
                        "message": error["msg"],
                        "rule_id": "PI-001",
                    }
                )
            raise ProfileValidationError(
                f"Profile validation failed: {path}", errors
            ) from e

    def _validate_profile(self, profile: NPCProfile) -> NPCProfile:
        """Apply all validation rules PI-001 to PI-012."""
        self._validate_required_fields(profile)
        self._validate_age_range(profile)
        self._validate_skill_levels(profile)
        self._validate_faction_standing(profile)
        self._validate_trait_intensity(profile)
        self._validate_goal_priorities(profile)
        self._validate_relationship_trust(profile)
        self._validate_appearance(profile)
        self._validate_voice(profile)
        self._validate_occupation_history(profile)
        self._validate_hidden_goals(profile)

        if self._validation_errors and self.strict_validation:
            raise ProfileValidationError(
                "Profile validation failed",
                self._validation_errors.copy(),
            )

        return profile

    def _validate_required_fields(self, profile: NPCProfile) -> None:
        """PI-001: Validate required fields are present."""
        if not profile.name:
            self._add_error("name", "Required field missing", "PI-001")
        if profile.age is None:
            self._add_error("age", "Required field missing", "PI-001")
        if not profile.species:
            self._add_error("species", "Required field missing", "PI-001")

    def _validate_age_range(self, profile: NPCProfile) -> None:
        """PI-002: Validate age within species range."""
        species = profile.species.lower()
        age_range = SPECIES_AGE_RANGES.get(species, (0, 1000))
        min_age, max_age = age_range

        if not (min_age <= profile.age <= max_age):
            self._add_error(
                "age",
                f"Age {profile.age} outside range {min_age}-{max_age} for {species}",
                "PI-002",
            )

    def _validate_skill_levels(self, profile: NPCProfile) -> None:
        """PI-003: Validate skill levels are clamped to 0-100."""
        for i, skill in enumerate(profile.skills):
            level = skill.get("level", 0)
            if not isinstance(level, (int, float)):
                self._add_error(
                    f"skills[{i}].level",
                    f"Invalid skill level type: {type(level)}",
                    "PI-003",
                )
            elif not (0 <= level <= 100):
                self._add_error(
                    f"skills[{i}].level",
                    f"Skill level {level} out of range 0-100",
                    "PI-003",
                )

    def _validate_faction_standing(self, profile: NPCProfile) -> None:
        """PI-004: Validate faction standing in range -1.0 to 1.0."""
        standing = profile.faction_standing
        if not isinstance(standing, (int, float)):
            self._add_error(
                "faction_standing",
                f"Invalid faction standing type: {type(standing)}",
                "PI-004",
            )
        elif not (-1.0 <= standing <= 1.0):
            self._add_error(
                "faction_standing",
                f"Faction standing {standing} out of range -1.0 to 1.0",
                "PI-004",
            )

    def _validate_trait_intensity(self, profile: NPCProfile) -> None:
        """PI-005: Validate trait intensity in range 0.0 to 1.0."""
        for i, trait in enumerate(profile.traits):
            intensity = trait.get("intensity")
            if intensity is not None:
                if not isinstance(intensity, (int, float)):
                    self._add_error(
                        f"traits[{i}].intensity",
                        f"Invalid intensity type: {type(intensity)}",
                        "PI-005",
                    )
                elif not (0.0 <= intensity <= 1.0):
                    self._add_error(
                        f"traits[{i}].intensity",
                        f"Trait intensity {intensity} out of range 0.0-1.0",
                        "PI-005",
                    )

    def _validate_goal_priorities(self, profile: NPCProfile) -> None:
        """PI-007: Validate goal priorities are in range 1-10."""
        for i, goal in enumerate(profile.short_term_goals):
            if isinstance(goal, dict):
                priority = goal.get("priority")
                if priority is not None and not (1 <= priority <= 10):
                    self._add_error(
                        f"short_term_goals[{i}].priority",
                        f"Goal priority {priority} out of range 1-10",
                        "PI-007",
                    )

        for i, goal in enumerate(profile.long_term_goals):
            if isinstance(goal, dict):
                priority = goal.get("priority")
                if priority is not None and not (1 <= priority <= 10):
                    self._add_error(
                        f"long_term_goals[{i}].priority",
                        f"Goal priority {priority} out of range 1-10",
                        "PI-007",
                    )

    def _validate_relationship_trust(self, profile: NPCProfile) -> None:
        """PI-008: Validate relationship trust levels are in range 0-1."""
        for i, ally in enumerate(profile.allies):
            trust = ally.get("trust_level")
            if trust is not None:
                if not isinstance(trust, (int, float)):
                    self._add_error(
                        f"allies[{i}].trust_level",
                        f"Invalid trust level type: {type(trust)}",
                        "PI-008",
                    )
                elif not (0.0 <= trust <= 1.0):
                    self._add_error(
                        f"allies[{i}].trust_level",
                        f"Trust level {trust} out of range 0.0-1.0",
                        "PI-008",
                    )

    def _validate_appearance(self, profile: NPCProfile) -> None:
        """PI-009: Validate appearance fields."""
        valid_keys = {
            "height",
            "build",
            "hair_color",
            "eye_color",
            "distinguishing_features",
            "skin_tone",
            "age_appearance",
        }
        for key in profile.appearance:
            if key not in valid_keys:
                self._add_error(
                    f"appearance.{key}",
                    f"Unknown appearance field: {key}",
                    "PI-009",
                )

    def _validate_voice(self, profile: NPCProfile) -> None:
        """PI-010: Validate voice fields."""
        valid_keys = {"tone", "accent", "speech_patterns", "pitch", "volume"}
        for key in profile.voice:
            if key not in valid_keys:
                self._add_error(
                    f"voice.{key}",
                    f"Unknown voice field: {key}",
                    "PI-010",
                )

    def _validate_occupation_history(self, profile: NPCProfile) -> None:
        """PI-011: Validate occupation history entries."""
        for i, entry in enumerate(profile.occupation_history):
            if not isinstance(entry, dict):
                self._add_error(
                    f"occupation_history[{i}]",
                    "Occupation history entry must be a dict",
                    "PI-011",
                )
                continue
            if "occupation" not in entry:
                self._add_error(
                    f"occupation_history[{i}].occupation",
                    "Missing occupation field",
                    "PI-011",
                )

    def _validate_hidden_goals(self, profile: NPCProfile) -> None:
        """PI-012: Validate hidden goal reveal conditions."""
        for i, goal in enumerate(profile.hidden_goals):
            if not isinstance(goal, dict):
                self._add_error(
                    f"hidden_goals[{i}]",
                    "Hidden goal must be a dict",
                    "PI-012",
                )
                continue
            conditions = goal.get("reveal_conditions")
            if conditions is None or not conditions:
                self._add_error(
                    f"hidden_goals[{i}].reveal_conditions",
                    "Hidden goal missing reveal conditions",
                    "PI-012",
                )

    def _add_error(self, field: str, message: str, rule_id: str) -> None:
        """Add a validation error to the error list."""
        self._validation_errors.append(
            {
                "field": field,
                "message": message,
                "rule_id": rule_id,
            }
        )

    def _apply_defaults(self, data: dict[str, Any]) -> dict[str, Any]:
        """Apply default values for missing optional fields."""
        defaults = {
            "full_name": data.get("name", ""),
            "gender": "unspecified",
            "appearance": {},
            "voice": {},
            "quirks": [],
            "fears": [],
            "desires": [],
            "education": None,
            "social_class": "middle",
            "faction_standing": 0.0,
            "allies": [],
            "enemies": [],
            "family": [],
            "knowledge": [],
            "limitations": [],
            "combat_proficiency": {},
            "magic_affinity": {},
        }

        for key, default in defaults.items():
            if key not in data or data[key] is None:
                data[key] = default

        return data

    def _derive_traits(self, data: dict[str, Any]) -> dict[str, Any]:
        """Generate derived traits from existing traits."""
        if not data.get("traits"):
            data["traits"] = [{"name": "neutral", "intensity": 0.5}]

        if len(data.get("traits", [])) < 3:
            existing_names = {t.get("name") for t in data.get("traits", [])}
            default_traits = [
                {"name": "cautious", "intensity": 0.3},
                {"name": "curious", "intensity": 0.4},
            ]
            for trait in default_traits:
                if trait["name"] not in existing_names:
                    data.setdefault("traits", []).append(trait)
                if len(data.get("traits", [])) >= 3:
                    break

        return data

    def _create_memory_seeds(self, data: dict[str, Any]) -> dict[str, Any]:
        """Create memory seeds from background history."""
        memory_seeds = []
        for event in data.get("history", []):
            if isinstance(event, dict) and event.get("event"):
                memory_seeds.append(
                    {
                        "content": event.get("event", ""),
                        "importance": event.get("impact", 0.5),
                        "memory_type": "event",
                    }
                )
        data["memory_seeds"] = memory_seeds
        return data
