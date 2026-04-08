"""Domain entities and value objects for the MVP.

The model stays intentionally small and maps directly
to engine contracts, kernel traces, and memory records.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from world_kernel.constants import MEMORY_RECORD_TYPE_EPISODIC
from world_kernel.constants import CHRONICLE_RECORD_TYPE_WORLD_EVENT
from world_kernel.constants import CHRONICLE_RETRIEVAL_ORDER_CHRONICLE_ID_ASC
from world_kernel.constants import CHRONICLE_RETRIEVAL_ORDER_OCCURRED_AT_DESC
from world_kernel.constants import CONTEXT_REASON_RECENCY_FALLBACK
from world_kernel.constants import DEFAULT_NPC_STATE_PRIORITY
from world_kernel.constants import MEMORY_RETRIEVAL_ORDER_CREATED_AT_DESC
from world_kernel.constants import MEMORY_RETRIEVAL_ORDER_MEMORY_ID_ASC
from world_kernel.constants import MEMORY_RETRIEVAL_ORDER_SALIENCE_DESC
from world_kernel.constants import NPC_STATE_INTENSITY_LOW
from world_kernel.constants import NPC_STATE_MOOD_STEADY
from world_kernel.constants import NPC_STATE_RELATIONSHIP_STANCE_NEUTRAL
from world_kernel.constants import NPC_STATE_TRUST_UNKNOWN
from world_kernel.constants import WORLD_EVENT_AUTHORITY_ENGINE
from world_kernel.constants import WORLD_EVENT_KIND_OBSERVATION
from world_kernel.constants import WORLD_TENSION_MIN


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
    item_entity_id: str = ""
    secondary_target_entity_id: str = ""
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
class WorldEventRequest:
    event_id: str
    timestamp: str
    scene_id: str
    summary: str
    authority: str = WORLD_EVENT_AUTHORITY_ENGINE
    event_kind: str = WORLD_EVENT_KIND_OBSERVATION
    related_entity_ids: tuple[str, ...] = ()
    observed_npc_ids: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()
    evidence_refs: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "timestamp": self.timestamp,
            "scene_id": self.scene_id,
            "summary": self.summary,
            "authority": self.authority,
            "event_kind": self.event_kind,
            "related_entity_ids": list(self.related_entity_ids),
            "observed_npc_ids": list(self.observed_npc_ids),
            "keywords": list(self.keywords),
            "evidence_refs": list(self.evidence_refs),
        }


@dataclass(frozen=True)
class NPCProfile:
    npc_id: str
    persona_summary: str
    behavior_constraints: tuple[str, ...]
    speaking_style_tags: tuple[str, ...]


@dataclass(frozen=True)
class NPCGoal:
    summary: str
    priority: int = DEFAULT_NPC_STATE_PRIORITY
    status: str = "active"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class NPCObligation:
    summary: str
    source: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class NPCEmotionalPosture:
    mood: str = NPC_STATE_MOOD_STEADY
    intensity: str = NPC_STATE_INTENSITY_LOW
    focus: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class NPCRelationship:
    target_entity_id: str
    stance: str = NPC_STATE_RELATIONSHIP_STANCE_NEUTRAL
    trust: str = NPC_STATE_TRUST_UNKNOWN
    basis: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class NPCValue:
    principle: str
    priority: int = DEFAULT_NPC_STATE_PRIORITY

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class NPCState:
    npc_id: str
    updated_at: str = ""
    goals: tuple[NPCGoal, ...] = ()
    obligations: tuple[NPCObligation, ...] = ()
    emotional_posture: NPCEmotionalPosture = field(default_factory=NPCEmotionalPosture)
    relationships: tuple[NPCRelationship, ...] = ()
    values: tuple[NPCValue, ...] = ()
    stable_traits: tuple[str, ...] = ()

    def relationship_for(self, target_entity_id: str) -> NPCRelationship | None:
        for relationship in self.relationships:
            if relationship.target_entity_id == target_entity_id:
                return relationship
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "npc_id": self.npc_id,
            "updated_at": self.updated_at,
            "goals": [goal.to_dict() for goal in self.goals],
            "obligations": [obligation.to_dict() for obligation in self.obligations],
            "emotional_posture": self.emotional_posture.to_dict(),
            "relationships": [
                relationship.to_dict() for relationship in self.relationships
            ],
            "values": [value.to_dict() for value in self.values],
            "stable_traits": list(self.stable_traits),
        }


@dataclass(frozen=True)
class MemoryRecord:
    @dataclass(frozen=True)
    class Context:
        scene_id: str = ""
        related_entity_ids: tuple[str, ...] = ()
        player_intent_tags: tuple[str, ...] = ()

        def to_dict(self) -> dict[str, Any]:
            return {
                "scene_id": self.scene_id,
                "related_entity_ids": list(self.related_entity_ids),
                "player_intent_tags": list(self.player_intent_tags),
            }

    @dataclass(frozen=True)
    class Metadata:
        evidence_refs: tuple[str, ...] = ()
        keywords: tuple[str, ...] = ()

        def to_dict(self) -> dict[str, Any]:
            return {
                "evidence_refs": list(self.evidence_refs),
                "keywords": list(self.keywords),
            }

    memory_id: str
    npc_id: str
    summary: str
    source_request_id: str
    salience: int
    created_at: str
    record_type: str = MEMORY_RECORD_TYPE_EPISODIC
    context: Context = field(default_factory=Context)
    metadata: Metadata = field(default_factory=Metadata)

    def to_dict(self) -> dict[str, Any]:
        return {
            "memory_id": self.memory_id,
            "npc_id": self.npc_id,
            "summary": self.summary,
            "source_request_id": self.source_request_id,
            "salience": self.salience,
            "created_at": self.created_at,
            "record_type": self.record_type,
            "context": self.context.to_dict(),
            "metadata": self.metadata.to_dict(),
        }


@dataclass(frozen=True)
class MemoryRetrieval:
    npc_id: str
    records: tuple[MemoryRecord, ...]
    ordering: tuple[str, ...] = (
        MEMORY_RETRIEVAL_ORDER_SALIENCE_DESC,
        MEMORY_RETRIEVAL_ORDER_CREATED_AT_DESC,
        MEMORY_RETRIEVAL_ORDER_MEMORY_ID_ASC,
    )

    @property
    def summaries(self) -> tuple[str, ...]:
        return tuple(record.summary for record in self.records)

    def to_dict(self) -> dict[str, Any]:
        return {
            "npc_id": self.npc_id,
            "ordering": list(self.ordering),
            "record_count": len(self.records),
            "record_ids": [record.memory_id for record in self.records],
            "record_types": [record.record_type for record in self.records],
            "summaries": list(self.summaries),
            "records": [record.to_dict() for record in self.records],
        }


@dataclass(frozen=True)
class ChronicleRecord:
    @dataclass(frozen=True)
    class Context:
        scene_id: str = ""
        related_entity_ids: tuple[str, ...] = ()
        request_id: str = ""

        def to_dict(self) -> dict[str, Any]:
            return {
                "scene_id": self.scene_id,
                "related_entity_ids": list(self.related_entity_ids),
                "request_id": self.request_id,
            }

    @dataclass(frozen=True)
    class Metadata:
        evidence_refs: tuple[str, ...] = ()
        keywords: tuple[str, ...] = ()

        def to_dict(self) -> dict[str, Any]:
            return {
                "evidence_refs": list(self.evidence_refs),
                "keywords": list(self.keywords),
            }

    chronicle_id: str
    npc_id: str
    summary: str
    occurred_at: str
    record_type: str = CHRONICLE_RECORD_TYPE_WORLD_EVENT
    context: Context = field(default_factory=Context)
    metadata: Metadata = field(default_factory=Metadata)

    def to_dict(self) -> dict[str, Any]:
        return {
            "chronicle_id": self.chronicle_id,
            "npc_id": self.npc_id,
            "summary": self.summary,
            "occurred_at": self.occurred_at,
            "record_type": self.record_type,
            "context": self.context.to_dict(),
            "metadata": self.metadata.to_dict(),
        }


@dataclass(frozen=True)
class ChronicleRetrieval:
    npc_id: str
    records: tuple[ChronicleRecord, ...]
    ordering: tuple[str, ...] = (
        CHRONICLE_RETRIEVAL_ORDER_OCCURRED_AT_DESC,
        CHRONICLE_RETRIEVAL_ORDER_CHRONICLE_ID_ASC,
    )

    @property
    def summaries(self) -> tuple[str, ...]:
        return tuple(record.summary for record in self.records)

    def to_dict(self) -> dict[str, Any]:
        return {
            "npc_id": self.npc_id,
            "ordering": list(self.ordering),
            "record_count": len(self.records),
            "record_ids": [record.chronicle_id for record in self.records],
            "record_types": [record.record_type for record in self.records],
            "summaries": list(self.summaries),
            "records": [record.to_dict() for record in self.records],
        }


@dataclass(frozen=True)
class WorldIncident:
    summary: str
    occurred_at: str
    scene_id: str
    related_entity_ids: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "summary": self.summary,
            "occurred_at": self.occurred_at,
            "scene_id": self.scene_id,
            "related_entity_ids": list(self.related_entity_ids),
            "keywords": list(self.keywords),
        }


@dataclass(frozen=True)
class WorldState:
    updated_at: str = ""
    last_event_at: str = ""
    tension: int = WORLD_TENSION_MIN
    recent_incidents: tuple[WorldIncident, ...] = ()

    @property
    def continuity_summaries(self) -> tuple[str, ...]:
        summaries: list[str] = []
        if self.last_event_at:
            summaries.append(
                f"World tension is {self.tension} after recent engine events"
            )
        summaries.extend(incident.summary for incident in self.recent_incidents)
        return tuple(summaries)

    def to_dict(self) -> dict[str, Any]:
        return {
            "updated_at": self.updated_at,
            "last_event_at": self.last_event_at,
            "tension": self.tension,
            "continuity_summaries": list(self.continuity_summaries),
            "recent_incidents": [
                incident.to_dict() for incident in self.recent_incidents
            ],
        }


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
class ContextRecordSelection:
    record_id: str
    record_type: str
    score: int
    reasons: tuple[str, ...] = (CONTEXT_REASON_RECENCY_FALLBACK,)

    def to_dict(self) -> dict[str, Any]:
        return {
            "record_id": self.record_id,
            "record_type": self.record_type,
            "score": self.score,
            "reasons": list(self.reasons),
        }


@dataclass(frozen=True)
class WorkingContext:
    scene_id: str
    player_intent_tags: tuple[str, ...]
    related_entity_ids: tuple[str, ...]
    memory: MemoryRetrieval
    chronicle: ChronicleRetrieval
    npc_state: NPCState
    world_state: WorldState = field(default_factory=WorldState)
    selected_memory: tuple[ContextRecordSelection, ...] = ()
    selected_chronicle: tuple[ContextRecordSelection, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "scene_id": self.scene_id,
            "player_intent_tags": list(self.player_intent_tags),
            "related_entity_ids": list(self.related_entity_ids),
            "memory": self.memory.to_dict(),
            "chronicle": self.chronicle.to_dict(),
            "npc_state": self.npc_state.to_dict(),
            "world_state": self.world_state.to_dict(),
            "selected_memory": [item.to_dict() for item in self.selected_memory],
            "selected_chronicle": [item.to_dict() for item in self.selected_chronicle],
        }
        return payload


@dataclass(frozen=True)
class WorldEventEnvelope:
    event_id: str
    status: str
    persisted_chronicle_ids: tuple[str, ...]
    world_state: WorldState

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "status": self.status,
            "persisted_chronicle_ids": list(self.persisted_chronicle_ids),
            "world_state": self.world_state.to_dict(),
        }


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
    working_context: WorkingContext | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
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
        if self.working_context is not None:
            payload["working_context"] = self.working_context.to_dict()
        return payload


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
