"""Validation helpers for request and response contracts.

Validation is deterministic and enforces the strict,
engine-authoritative contract required by the MVP.
"""

from __future__ import annotations

from datetime import datetime

from world_kernel.constants import ALLOWED_EFFECT_TYPES
from world_kernel.constants import ALLOWED_REACTION_INTENTS
from world_kernel.constants import ENTITY_TYPE_NPC
from world_kernel.constants import MAX_ENTITY_FACTS
from world_kernel.constants import MAX_RECENT_HISTORY_TURNS
from world_kernel.constants import MAX_SUGGESTED_EFFECTS
from world_kernel.constants import MAX_WORLD_FACTS
from world_kernel.constants import MAX_WORLD_BIBLE_ENTRY_FACTS
from world_kernel.constants import POLICY_CHECK_ALLOWED_REACTION_INTENT
from world_kernel.constants import POLICY_CHECK_GROUNDING_PRESENT
from world_kernel.constants import POLICY_CHECK_NO_AUTHORITATIVE_WORLD_MUTATION
from world_kernel.constants import POLICY_CHECK_NPC_TARGET_VALID
from world_kernel.constants import SUPPORTED_ACTION_TYPES
from world_kernel.constants import WORLD_EVENT_AUTHORITY_ENGINE
from world_kernel.constants import WORLD_EVENT_SUPPORTED_KINDS
from world_kernel.constants import WORLD_BIBLE_MAX_ENTRIES
from world_kernel.domain import InteractionRequest
from world_kernel.domain import InteractionResponseCandidate
from world_kernel.domain import PolicyCheckResult
from world_kernel.domain import WorldEventRequest


class ValidationError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        details: dict[str, object],
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details
        self.retryable = retryable


def validate_request(request: InteractionRequest) -> list[PolicyCheckResult]:
    _require_non_empty(request.request_id, "request_id")
    _require_non_empty(request.timestamp, "timestamp")
    _require_non_empty(request.scene_id, "scene_id")
    _require_non_empty(request.addressed_npc_id, "addressed_npc_id")
    _validate_timestamp(request.timestamp)
    _validate_action_type(request.player_action.action_type)
    _validate_history_size(len(request.recent_history))
    _validate_snapshot_size(request)
    _validate_world_bible(request)
    npc_entity = request.world_snapshot.find_entity(request.addressed_npc_id)
    if npc_entity is None:
        raise ValidationError(
            code="TARGET_NOT_FOUND",
            message="addressed_npc_id was not found in world_snapshot.entities",
            details={"addressed_npc_id": request.addressed_npc_id},
        )
    if npc_entity.entity_type != ENTITY_TYPE_NPC:
        raise ValidationError(
            code="INVALID_REQUEST",
            message="addressed_npc_id must refer to an NPC entity",
            details={"addressed_npc_id": request.addressed_npc_id},
        )
    return [
        PolicyCheckResult(
            name=POLICY_CHECK_NPC_TARGET_VALID,
            passed=True,
            detail="NPC target resolved",
        )
    ]


def validate_response(
    request: InteractionRequest,
    candidate: InteractionResponseCandidate,
) -> list[PolicyCheckResult]:
    _require_non_empty(candidate.utterance, "utterance")
    if candidate.reaction_intent not in ALLOWED_REACTION_INTENTS:
        raise ValidationError(
            code="POLICY_REJECTION",
            message="reaction_intent is outside the MVP enum",
            details={"reaction_intent": candidate.reaction_intent},
        )
    if len(candidate.suggested_state_effects) > MAX_SUGGESTED_EFFECTS:
        raise ValidationError(
            code="POLICY_REJECTION",
            message="too many suggested_state_effects",
            details={"max_suggested_effects": MAX_SUGGESTED_EFFECTS},
        )
    for effect in candidate.suggested_state_effects:
        if effect.effect_type not in ALLOWED_EFFECT_TYPES:
            raise ValidationError(
                code="POLICY_REJECTION",
                message="unsupported effect_type",
                details={"effect_type": effect.effect_type},
            )
        _assert_non_authoritative_language(effect.description)
    _assert_non_authoritative_language(candidate.utterance)
    if request.options.strict_grounding and not candidate.grounding_refs:
        raise ValidationError(
            code="POLICY_REJECTION",
            message="grounding references are required in strict mode",
            details={"strict_grounding": request.options.strict_grounding},
        )
    return [
        PolicyCheckResult(
            name=POLICY_CHECK_GROUNDING_PRESENT,
            passed=not request.options.strict_grounding
            or bool(candidate.grounding_refs),
            detail="Grounding references present when required",
        ),
        PolicyCheckResult(
            name=POLICY_CHECK_ALLOWED_REACTION_INTENT,
            passed=True,
            detail="Reaction intent is allowed",
        ),
        PolicyCheckResult(
            name=POLICY_CHECK_NO_AUTHORITATIVE_WORLD_MUTATION,
            passed=True,
            detail="Output does not claim authoritative mutation",
        ),
    ]


def validate_world_event(request: WorldEventRequest) -> None:
    _require_non_empty(request.event_id, "event_id")
    _require_non_empty(request.timestamp, "timestamp")
    _require_non_empty(request.scene_id, "scene_id")
    _require_non_empty(request.summary, "summary")
    _validate_timestamp(request.timestamp)
    if request.authority != WORLD_EVENT_AUTHORITY_ENGINE:
        raise ValidationError(
            code="INVALID_REQUEST",
            message="world events must remain engine-authored",
            details={"authority": request.authority},
        )
    if request.event_kind not in WORLD_EVENT_SUPPORTED_KINDS:
        raise ValidationError(
            code="INVALID_REQUEST",
            message="world event kind is unsupported",
            details={"event_kind": request.event_kind},
        )


def _require_non_empty(value: str, field_name: str) -> None:
    if not value.strip():
        raise ValidationError(
            code="INVALID_REQUEST",
            message=f"{field_name} must be non-empty",
            details={"field": field_name},
        )


def _validate_timestamp(raw_value: str) -> None:
    normalized_value = raw_value.replace("Z", "+00:00")
    try:
        datetime.fromisoformat(normalized_value)
    except ValueError as error:
        raise ValidationError(
            code="INVALID_REQUEST",
            message="timestamp must be a valid ISO 8601 value",
            details={"timestamp": raw_value},
        ) from error


def _validate_action_type(action_type: str) -> None:
    if action_type not in SUPPORTED_ACTION_TYPES:
        raise ValidationError(
            code="UNSUPPORTED_ACTION",
            message="player_action.action_type is unsupported",
            details={"action_type": action_type},
        )


def _validate_history_size(history_size: int) -> None:
    if history_size > MAX_RECENT_HISTORY_TURNS:
        raise ValidationError(
            code="INVALID_REQUEST",
            message="recent_history exceeds the bounded MVP limit",
            details={"max_recent_history_turns": MAX_RECENT_HISTORY_TURNS},
        )


def _validate_snapshot_size(request: InteractionRequest) -> None:
    if len(request.world_snapshot.world_facts) > MAX_WORLD_FACTS:
        raise ValidationError(
            code="INVALID_REQUEST",
            message="world_facts exceeds the bounded MVP limit",
            details={"max_world_facts": MAX_WORLD_FACTS},
        )
    for entity in request.world_snapshot.entities:
        if len(entity.facts) > MAX_ENTITY_FACTS:
            raise ValidationError(
                code="INVALID_REQUEST",
                message="entity facts exceed the bounded MVP limit",
                details={
                    "entity_id": entity.entity_id,
                    "max_entity_facts": MAX_ENTITY_FACTS,
                },
            )


def _validate_world_bible(request: InteractionRequest) -> None:
    if len(request.world_bible.entries) > WORLD_BIBLE_MAX_ENTRIES:
        raise ValidationError(
            code="INVALID_REQUEST",
            message="world_bible entries exceed the bounded MVP limit",
            details={"max_world_bible_entries": WORLD_BIBLE_MAX_ENTRIES},
        )
    for entry in request.world_bible.entries:
        _require_non_empty(entry.topic_id, "world_bible.topic_id")
        _require_non_empty(entry.title, "world_bible.title")
        if len(entry.facts) > MAX_WORLD_BIBLE_ENTRY_FACTS:
            raise ValidationError(
                code="INVALID_REQUEST",
                message="world_bible entry facts exceed the bounded MVP limit",
                details={
                    "topic_id": entry.topic_id,
                    "max_world_bible_entry_facts": MAX_WORLD_BIBLE_ENTRY_FACTS,
                },
            )


def _assert_non_authoritative_language(content: str) -> None:
    authoritative_markers = (
        "has been added",
        "has been removed",
        "quest completed",
        "inventory updated",
        "world state changed",
    )
    lowered_content = content.lower()
    for marker in authoritative_markers:
        if marker in lowered_content:
            raise ValidationError(
                code="POLICY_REJECTION",
                message="output claims authoritative world mutation",
                details={"marker": marker},
            )
