"""Domain entities and value objects for the MVP.

The model stays intentionally small and maps directly
to engine contracts, kernel traces, and memory records.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from world_kernel.constants import MEMORY_RECORD_TYPE_EPISODIC


@dataclass(frozen=True)
class DialogueTurn:
    speaker: str
    content: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PlayerAction:
    action_type: str
    utterance: str
    target_entity_id: str
    player_intent_tags: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["player_intent_tags"] = list(self.player_intent_tags)
        return payload


@dataclass(frozen=True)
class WorldEntity:
    entity_id: str
    entity_type: str
    display_name: str
    state_tags: tuple[str, ...] = ()
    facts: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "entity_id": self.entity_id,
            "entity_type": self.entity_type,
            "display_name": self.display_name,
            "state_tags": list(self.state_tags),
            "facts": list(self.facts),
        }


@dataclass(frozen=True)
class WorldSnapshot:
    scene_summary: str
    entities: tuple[WorldEntity, ...]
    world_facts: tuple[str, ...]

    def find_entity(self, entity_id: str) -> WorldEntity | None:
        for entity in self.entities:
            if entity.entity_id == entity_id:
                return entity
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "scene_summary": self.scene_summary,
            "entities": [entity.to_dict() for entity in self.entities],
            "world_facts": list(self.world_facts),
        }


@dataclass(frozen=True)
class WorldBibleEntry:
    topic_id: str
    title: str
    facts: tuple[str, ...]
    related_entity_ids: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "topic_id": self.topic_id,
            "title": self.title,
            "facts": list(self.facts),
            "related_entity_ids": list(self.related_entity_ids),
        }


@dataclass(frozen=True)
class WorldBible:
    entries: tuple[WorldBibleEntry, ...] = ()

    def facts_for_entity(self, entity_id: str) -> tuple[str, ...]:
        facts: list[str] = []
        for entry in self.entries:
            if entity_id in entry.related_entity_ids:
                facts.extend(entry.facts)
        return tuple(facts)

    def all_facts(self) -> tuple[str, ...]:
        facts: list[str] = []
        for entry in self.entries:
            facts.extend(entry.facts)
        return tuple(facts)

    def to_dict(self) -> dict[str, Any]:
        return {"entries": [entry.to_dict() for entry in self.entries]}


@dataclass(frozen=True)
class KernelOptions:
    mode: str = "stub_or_local"
    strict_grounding: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class InteractionRequest:
    request_id: str
    timestamp: str
    scene_id: str
    player_action: PlayerAction
    addressed_npc_id: str
    world_snapshot: WorldSnapshot
    world_bible: WorldBible = field(default_factory=WorldBible)
    recent_history: tuple[DialogueTurn, ...] = ()
    options: KernelOptions = field(default_factory=KernelOptions)

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "timestamp": self.timestamp,
            "scene_id": self.scene_id,
            "player_action": self.player_action.to_dict(),
            "addressed_npc_id": self.addressed_npc_id,
            "world_snapshot": self.world_snapshot.to_dict(),
            "world_bible": self.world_bible.to_dict(),
            "recent_history": [turn.to_dict() for turn in self.recent_history],
            "kernel_options": self.options.to_dict(),
        }


@dataclass(frozen=True)
class NPCProfile:
    npc_id: str
    persona_summary: str
    behavior_constraints: tuple[str, ...]
    speaking_style_tags: tuple[str, ...]


@dataclass(frozen=True)
class MemoryRecord:
    memory_id: str
    npc_id: str
    summary: str
    source_request_id: str
    salience: int
    created_at: str
    record_type: str = MEMORY_RECORD_TYPE_EPISODIC

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SceneTriple:
    subject: str
    relation: str
    object_value: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "subject": self.subject,
            "relation": self.relation,
            "object": self.object_value,
        }


@dataclass(frozen=True)
class SceneExtraction:
    scene_parameters: tuple[str, ...]
    triples: tuple[SceneTriple, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "scene_parameters": list(self.scene_parameters),
            "triples": [triple.to_dict() for triple in self.triples],
        }


@dataclass(frozen=True)
class SuggestedEffect:
    effect_type: str
    description: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class InteractionResponseCandidate:
    utterance: str
    reaction_intent: str
    suggested_state_effects: tuple[SuggestedEffect, ...]
    grounding_refs: tuple[str, ...]
    consistency_notes: tuple[str, ...]
    fallback_used: bool
    scene_extraction: SceneExtraction | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = {
            "utterance": self.utterance,
            "reaction_intent": self.reaction_intent,
            "suggested_state_effects": [
                effect.to_dict() for effect in self.suggested_state_effects
            ],
            "grounding_refs": list(self.grounding_refs),
            "consistency_notes": list(self.consistency_notes),
            "fallback_used": self.fallback_used,
        }
        if self.scene_extraction is not None:
            payload["scene_extraction"] = self.scene_extraction.to_dict()
        return payload


@dataclass(frozen=True)
class PolicyCheckResult:
    name: str
    passed: bool
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class InteractionTrace:
    request_id: str
    status: str
    inference_mode: str
    latency_ms: int
    policy_checks: tuple[PolicyCheckResult, ...]
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "status": self.status,
            "inference_mode": self.inference_mode,
            "latency_ms": self.latency_ms,
            "policy_checks": [
                check.name for check in self.policy_checks if check.passed
            ],
            "policy_results": [check.to_dict() for check in self.policy_checks],
            "created_at": self.created_at,
        }


@dataclass(frozen=True)
class ErrorPayload:
    code: str
    message: str
    details: dict[str, Any]
    retryable: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ResponseEnvelope:
    request_id: str
    status: str
    trace: InteractionTrace
    response: InteractionResponseCandidate | None = None
    error: ErrorPayload | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "request_id": self.request_id,
            "status": self.status,
            "trace": self.trace.to_dict(),
        }
        if self.response is not None:
            payload["response"] = self.response.to_dict()
        if self.error is not None:
            payload["error"] = self.error.to_dict()
        return payload
