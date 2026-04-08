"""Application service for the MVP interaction flow.

The service validates input, assembles narrow context,
invokes deterministic inference, and persists artifacts.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from time import perf_counter
from typing import cast
from uuid import uuid4

from world_kernel.application_context import build_working_context
from world_kernel.application_context import collect_related_entity_ids
from world_kernel.constants import DEFAULT_MEMORY_SALIENCE
from world_kernel.constants import ERROR_INTERNAL_ERROR
from world_kernel.constants import INFERENCE_MODE_NOT_STARTED
from world_kernel.constants import CHRONICLE_RECORD_TYPE_WORLD_EVENT
from world_kernel.constants import DEFAULT_CONTEXT_CANDIDATE_LIMIT
from world_kernel.constants import MEMORY_RECORD_TYPE_EPISODIC
from world_kernel.constants import NPC_STATE_INTENSITY_MEDIUM
from world_kernel.constants import NPC_STATE_MOOD_FOCUSED
from world_kernel.constants import NPC_STATE_MOOD_GUARDED
from world_kernel.constants import NPC_STATE_RELATIONSHIP_STANCE_COOPERATIVE
from world_kernel.constants import NPC_STATE_RELATIONSHIP_STANCE_WARY
from world_kernel.constants import NPC_STATE_RELATIONSHIP_TARGET_PLAYER
from world_kernel.constants import NPC_STATE_TRUST_GUARDED
from world_kernel.constants import NPC_STATE_TRUST_OPEN
from world_kernel.constants import STATUS_ERROR
from world_kernel.constants import STATUS_OK
from world_kernel.constants import WORLD_EVENT_NPC_ID
from world_kernel.constants import WORLD_STATE_MAX_INCIDENTS
from world_kernel.constants import WORLD_TENSION_KEYWORDS_CONCERN
from world_kernel.constants import WORLD_TENSION_KEYWORDS_EASE
from world_kernel.constants import WORLD_TENSION_KEYWORDS_ESCALATE
from world_kernel.constants import WORLD_TENSION_MAX
from world_kernel.constants import WORLD_TENSION_MIN
from world_kernel.domain import ChronicleRecord
from world_kernel.domain import ErrorPayload
from world_kernel.domain import InteractionRequest
from world_kernel.domain import InteractionTrace
from world_kernel.domain import MemoryRecord
from world_kernel.domain import NPCEmotionalPosture
from world_kernel.domain import NPCGoal
from world_kernel.domain import NPCObligation
from world_kernel.domain import NPCProfile
from world_kernel.domain import NPCRelationship
from world_kernel.domain import NPCState
from world_kernel.domain import NPCValue
from world_kernel.domain import PolicyCheckResult
from world_kernel.domain import ResponseEnvelope
from world_kernel.domain import WorkingContext
from world_kernel.domain import WorldEventEnvelope
from world_kernel.domain import WorldEventRequest
from world_kernel.domain import WorldIncident
from world_kernel.domain import WorldState
from world_kernel.inference import InferenceAdapter
from world_kernel.persistence import FileKernelStore
from world_kernel.validation import ValidationError
from world_kernel.validation import validate_request
from world_kernel.validation import validate_response
from world_kernel.validation import validate_world_event


@dataclass
class InteractionService:
    store: FileKernelStore
    inference_adapter: InferenceAdapter

    def handle(self, request: InteractionRequest) -> ResponseEnvelope:
        started_at = perf_counter()
        inference_mode = INFERENCE_MODE_NOT_STARTED
        policy_checks: list[PolicyCheckResult] = []
        try:
            policy_checks.extend(validate_request(request))
            memory_retrieval = self.store.load_memory_retrieval(
                request.addressed_npc_id, DEFAULT_CONTEXT_CANDIDATE_LIMIT
            )
            chronicle_retrieval = self.store.load_chronicle_retrieval(
                request.addressed_npc_id, DEFAULT_CONTEXT_CANDIDATE_LIMIT
            )
            npc_state = self._build_npc_state(request)
            world_state = self.store.load_world_state()
            working_context = cast(
                WorkingContext,
                build_working_context(
                    request,
                    memory_retrieval,
                    chronicle_retrieval,
                    npc_state,
                    world_state,
                ),
            )
            profile = self._build_profile(request)
            inference_result = self.inference_adapter.generate(
                request=request,
                profile=profile,
                npc_state=working_context.npc_state,
                world_state=working_context.world_state,
                memory_summaries=working_context.memory.summaries,
                chronicle_summaries=working_context.chronicle.summaries,
            )
            inference_mode = inference_result.inference_mode
            policy_checks.extend(validate_response(request, inference_result.candidate))
            trace = self._build_trace(
                request_id=request.request_id,
                status=STATUS_OK,
                inference_mode=inference_mode,
                policy_checks=tuple(policy_checks),
                started_at=started_at,
                working_context=working_context,
            )
            self.store.save_trace(trace)
            self.store.save_memory(
                self._build_memory_record(request, inference_result.candidate.utterance)
            )
            self.store.save_chronicle(self._build_chronicle_record(request))
            self.store.save_npc_state(self._evolve_npc_state(request, npc_state))
            return ResponseEnvelope(
                request_id=request.request_id,
                status=STATUS_OK,
                response=inference_result.candidate,
                error=None,
                trace=trace,
            )
        except ValidationError as error:
            trace = self._build_trace(
                request_id=request.request_id or "unknown-request",
                status=STATUS_ERROR,
                inference_mode=inference_mode,
                policy_checks=tuple(policy_checks),
                started_at=started_at,
                working_context=None,
            )
            self.store.save_trace(trace)
            return ResponseEnvelope(
                request_id=request.request_id or "unknown-request",
                status=STATUS_ERROR,
                response=None,
                error=ErrorPayload(
                    code=error.code,
                    message=error.message,
                    details=error.details,
                    retryable=error.retryable,
                ),
                trace=trace,
            )
        except Exception as error:
            trace = self._build_trace(
                request_id=request.request_id or "unknown-request",
                status=STATUS_ERROR,
                inference_mode=inference_mode,
                policy_checks=tuple(policy_checks),
                started_at=started_at,
                working_context=None,
            )
            self.store.save_trace(trace)
            return ResponseEnvelope(
                request_id=request.request_id or "unknown-request",
                status=STATUS_ERROR,
                response=None,
                error=ErrorPayload(
                    code=ERROR_INTERNAL_ERROR,
                    message=str(error),
                    details={},
                    retryable=False,
                ),
                trace=trace,
            )

    def ingest_world_event(self, request: WorldEventRequest) -> WorldEventEnvelope:
        validate_world_event(request)
        chronicle_records = self._build_world_event_chronicles(request)
        persisted_chronicle_ids: list[str] = []
        for chronicle_record in chronicle_records:
            self.store.save_chronicle(chronicle_record)
            persisted_chronicle_ids.append(chronicle_record.chronicle_id)
        world_state = _evolve_world_state(self.store.load_world_state(), request)
        self.store.save_world_state(world_state)
        return WorldEventEnvelope(
            event_id=request.event_id,
            status=STATUS_OK,
            persisted_chronicle_ids=tuple(persisted_chronicle_ids),
            world_state=world_state,
        )

    def _build_profile(self, request: InteractionRequest) -> NPCProfile:
        npc_entity = request.world_snapshot.find_entity(request.addressed_npc_id)
        if npc_entity is None:
            return NPCProfile(
                npc_id=request.addressed_npc_id,
                persona_summary="Unknown NPC",
                behavior_constraints=("Stay grounded in supplied facts",),
                speaking_style_tags=(),
            )
        persona_summary = (
            "; ".join(npc_entity.facts) if npc_entity.facts else npc_entity.display_name
        )
        world_bible_facts = request.world_bible.facts_for_entity(
            request.addressed_npc_id
        )
        if world_bible_facts:
            persona_summary = "; ".join((persona_summary, *world_bible_facts))
        behavior_constraints = (
            "Do not claim authoritative world mutation",
            "Use supplied world facts only",
        )
        return NPCProfile(
            npc_id=npc_entity.entity_id,
            persona_summary=persona_summary,
            behavior_constraints=behavior_constraints,
            speaking_style_tags=npc_entity.state_tags,
        )

    def _build_npc_state(self, request: InteractionRequest) -> NPCState:
        stored_state = self.store.load_npc_state(request.addressed_npc_id)
        npc_entity = request.world_snapshot.find_entity(request.addressed_npc_id)
        stable_traits = stored_state.stable_traits
        if not stable_traits and npc_entity is not None:
            stable_traits = npc_entity.state_tags
        values = stored_state.values
        if not values and npc_entity is not None:
            values = tuple(NPCValue(principle=fact) for fact in npc_entity.facts[:2])
        obligations = stored_state.obligations or _build_state_obligations(request)
        relationships = stored_state.relationships or (
            _build_player_relationship(request),
        )
        goals = stored_state.goals or (_build_active_goal(request),)
        emotional_posture = stored_state.emotional_posture
        if not stored_state.updated_at:
            emotional_posture = _build_emotional_posture(request)
        return NPCState(
            npc_id=request.addressed_npc_id,
            updated_at=stored_state.updated_at,
            goals=tuple(goal for goal in goals if goal.summary),
            obligations=tuple(
                obligation for obligation in obligations if obligation.summary
            ),
            emotional_posture=emotional_posture,
            relationships=tuple(
                relationship
                for relationship in relationships
                if relationship.target_entity_id
            ),
            values=tuple(value for value in values if value.principle),
            stable_traits=stable_traits,
        )

    def _evolve_npc_state(
        self, request: InteractionRequest, npc_state: NPCState
    ) -> NPCState:
        return NPCState(
            npc_id=npc_state.npc_id,
            updated_at=_utc_now(),
            goals=(_build_active_goal(request),),
            obligations=_build_state_obligations(request) or npc_state.obligations,
            emotional_posture=_build_emotional_posture(request),
            relationships=(_build_player_relationship(request),),
            values=npc_state.values,
            stable_traits=npc_state.stable_traits,
        )

    def _build_memory_record(
        self, request: InteractionRequest, utterance: str
    ) -> MemoryRecord:
        player_said = request.player_action.utterance.strip()
        if player_said and request.player_action.action_type in {
            "dialogue",
            "ask_question",
        }:
            summary = f"Player said: {player_said} | NPC replied: {utterance}"
        else:
            summary = utterance
        return MemoryRecord(
            memory_id=str(uuid4()),
            npc_id=request.addressed_npc_id,
            summary=summary,
            source_request_id=request.request_id,
            salience=DEFAULT_MEMORY_SALIENCE,
            created_at=_utc_now(),
            record_type=MEMORY_RECORD_TYPE_EPISODIC,
            context=MemoryRecord.Context(
                scene_id=request.scene_id,
                related_entity_ids=cast(
                    tuple[str, ...], collect_related_entity_ids(request)
                ),
                player_intent_tags=request.player_action.player_intent_tags,
            ),
            metadata=MemoryRecord.Metadata(
                evidence_refs=_build_memory_evidence_refs(request),
                keywords=_build_memory_keywords(request),
            ),
        )

    def _build_trace(
        self,
        request_id: str,
        status: str,
        inference_mode: str,
        policy_checks: tuple[PolicyCheckResult, ...],
        started_at: float,
        working_context: WorkingContext | None,
    ) -> InteractionTrace:
        latency_ms = int((perf_counter() - started_at) * 1000)
        return InteractionTrace(
            request_id=request_id,
            status=status,
            inference_mode=inference_mode,
            latency_ms=latency_ms,
            policy_checks=policy_checks,
            created_at=_utc_now(),
            working_context=working_context,
        )

    def _build_chronicle_record(self, request: InteractionRequest) -> ChronicleRecord:
        return ChronicleRecord(
            chronicle_id=str(uuid4()),
            npc_id=request.addressed_npc_id,
            summary=_build_chronicle_summary(request),
            occurred_at=request.timestamp,
            record_type=CHRONICLE_RECORD_TYPE_WORLD_EVENT,
            context=ChronicleRecord.Context(
                scene_id=request.scene_id,
                related_entity_ids=cast(
                    tuple[str, ...], collect_related_entity_ids(request)
                ),
                request_id=request.request_id,
            ),
            metadata=ChronicleRecord.Metadata(
                evidence_refs=_build_memory_evidence_refs(request),
                keywords=_build_memory_keywords(request),
            ),
        )

    def _build_world_event_chronicles(
        self, request: WorldEventRequest
    ) -> tuple[ChronicleRecord, ...]:
        npc_ids = request.observed_npc_ids or (WORLD_EVENT_NPC_ID,)
        return tuple(
            ChronicleRecord(
                chronicle_id=f"{request.event_id}-{index}",
                npc_id=npc_id,
                summary=request.summary,
                occurred_at=request.timestamp,
                record_type=CHRONICLE_RECORD_TYPE_WORLD_EVENT,
                context=ChronicleRecord.Context(
                    scene_id=request.scene_id,
                    related_entity_ids=request.related_entity_ids,
                    request_id=request.event_id,
                ),
                metadata=ChronicleRecord.Metadata(
                    evidence_refs=request.evidence_refs,
                    keywords=request.keywords,
                ),
            )
            for index, npc_id in enumerate(npc_ids, start=1)
        )


def _utc_now() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _build_memory_evidence_refs(request: InteractionRequest) -> tuple[str, ...]:
    evidence_refs: list[str] = []
    if request.world_snapshot.world_facts:
        evidence_refs.append(request.world_snapshot.world_facts[0])
    npc_entity = request.world_snapshot.find_entity(request.addressed_npc_id)
    if npc_entity is not None and npc_entity.facts:
        evidence_refs.append(npc_entity.facts[0])
    world_bible_facts = request.world_bible.facts_for_entity(request.addressed_npc_id)
    if world_bible_facts:
        evidence_refs.append(world_bible_facts[0])
    return tuple(evidence_refs)


def _build_memory_keywords(request: InteractionRequest) -> tuple[str, ...]:
    keywords: list[str] = [request.player_action.action_type, request.scene_id]
    keywords.extend(request.player_action.player_intent_tags)
    return tuple(keyword for keyword in keywords if keyword)


def _build_chronicle_summary(request: InteractionRequest) -> str:
    target_entity_id = request.player_action.target_entity_id
    if target_entity_id and target_entity_id != request.addressed_npc_id:
        return (
            f"Player used {request.player_action.action_type} toward {target_entity_id} "
            f"through {request.addressed_npc_id}: {request.player_action.utterance}"
        )
    return (
        f"Player used {request.player_action.action_type} with "
        f"{request.addressed_npc_id}: {request.player_action.utterance}"
    )


def _build_active_goal(request: InteractionRequest) -> NPCGoal:
    return NPCGoal(summary=f"Address the player's {request.player_action.action_type}")


def _build_state_obligations(request: InteractionRequest) -> tuple[NPCObligation, ...]:
    world_bible_facts = request.world_bible.facts_for_entity(request.addressed_npc_id)
    if not world_bible_facts:
        return ()
    return (NPCObligation(summary=world_bible_facts[0], source="world_bible"),)


def _build_player_relationship(request: InteractionRequest) -> NPCRelationship:
    lowered_utterance = request.player_action.utterance.lower()
    if "conflict" in lowered_utterance:
        return NPCRelationship(
            target_entity_id=NPC_STATE_RELATIONSHIP_TARGET_PLAYER,
            stance=NPC_STATE_RELATIONSHIP_STANCE_WARY,
            trust=NPC_STATE_TRUST_GUARDED,
            basis=request.player_action.action_type,
        )
    return NPCRelationship(
        target_entity_id=NPC_STATE_RELATIONSHIP_TARGET_PLAYER,
        stance=NPC_STATE_RELATIONSHIP_STANCE_COOPERATIVE,
        trust=NPC_STATE_TRUST_OPEN,
        basis=request.player_action.action_type,
    )


def _build_emotional_posture(request: InteractionRequest) -> NPCEmotionalPosture:
    lowered_utterance = request.player_action.utterance.lower()
    mood = (
        NPC_STATE_MOOD_GUARDED
        if "conflict" in lowered_utterance
        else NPC_STATE_MOOD_FOCUSED
    )
    return NPCEmotionalPosture(
        mood=mood,
        intensity=NPC_STATE_INTENSITY_MEDIUM,
        focus=request.scene_id,
    )


def _evolve_world_state(
    prior_world_state: WorldState, request: WorldEventRequest
) -> WorldState:
    incident = WorldIncident(
        summary=request.summary,
        occurred_at=request.timestamp,
        scene_id=request.scene_id,
        related_entity_ids=request.related_entity_ids,
        keywords=request.keywords,
    )
    incidents = _merge_recent_incidents(prior_world_state.recent_incidents, incident)
    next_tension = _clamp_world_tension(
        prior_world_state.tension + _world_tension_delta(request)
    )
    return WorldState(
        updated_at=request.timestamp,
        last_event_at=request.timestamp,
        tension=next_tension,
        recent_incidents=incidents,
    )


def _merge_recent_incidents(
    existing_incidents: tuple[WorldIncident, ...], new_incident: WorldIncident
) -> tuple[WorldIncident, ...]:
    ordered: list[WorldIncident] = [new_incident]
    for incident in existing_incidents:
        if incident.summary == new_incident.summary:
            continue
        ordered.append(incident)
    return tuple(ordered[:WORLD_STATE_MAX_INCIDENTS])


def _world_tension_delta(request: WorldEventRequest) -> int:
    keyword_set = {keyword.lower() for keyword in request.keywords}
    summary_tokens = {
        token.lower() for token in request.summary.replace("-", " ").split()
    }
    signal_words = keyword_set.union(summary_tokens)
    if signal_words.intersection(WORLD_TENSION_KEYWORDS_ESCALATE):
        return 2
    if signal_words.intersection(WORLD_TENSION_KEYWORDS_CONCERN):
        return 1
    if signal_words.intersection(WORLD_TENSION_KEYWORDS_EASE):
        return -1
    return 0


def _clamp_world_tension(value: int) -> int:
    return max(WORLD_TENSION_MIN, min(WORLD_TENSION_MAX, value))
