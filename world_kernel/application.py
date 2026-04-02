"""Application service for the MVP interaction flow.

The service validates input, assembles narrow context,
invokes deterministic inference, and persists artifacts.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from world_kernel.constants import DEFAULT_MEMORY_LIMIT
from world_kernel.constants import DEFAULT_CHRONICLE_LIMIT
from world_kernel.constants import DEFAULT_MEMORY_SALIENCE
from world_kernel.constants import ERROR_INTERNAL_ERROR
from world_kernel.constants import INFERENCE_MODE_NOT_STARTED
from world_kernel.constants import CHRONICLE_RECORD_TYPE_WORLD_EVENT
from world_kernel.constants import CONTEXT_REASON_ENTITY_MATCH
from world_kernel.constants import CONTEXT_REASON_INTENT_MATCH
from world_kernel.constants import CONTEXT_REASON_RECENCY_FALLBACK
from world_kernel.constants import CONTEXT_REASON_SCENE_MATCH
from world_kernel.constants import CONTEXT_SCORE_ENTITY_MATCH
from world_kernel.constants import CONTEXT_SCORE_INTENT_MATCH
from world_kernel.constants import CONTEXT_SCORE_SCENE_MATCH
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
from world_kernel.domain import ChronicleRecord
from world_kernel.domain import ChronicleRetrieval
from world_kernel.domain import ContextRecordSelection
from world_kernel.domain import ErrorPayload
from world_kernel.domain import InteractionRequest
from world_kernel.domain import InteractionTrace
from world_kernel.domain import MemoryRecord
from world_kernel.domain import MemoryRetrieval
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
from world_kernel.inference import DeterministicStubInference
from world_kernel.persistence import FileKernelStore
from world_kernel.validation import ValidationError
from world_kernel.validation import validate_request
from world_kernel.validation import validate_response


@dataclass
class InteractionService:
    store: FileKernelStore
    inference_adapter: DeterministicStubInference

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
            working_context = self._build_working_context(
                request, memory_retrieval, chronicle_retrieval, npc_state
            )
            profile = self._build_profile(request)
            inference_result = self.inference_adapter.generate(
                request=request,
                profile=profile,
                npc_state=working_context.npc_state,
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
        relationships = stored_state.relationships or (_build_player_relationship(request),)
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
        return MemoryRecord(
            memory_id=str(uuid4()),
            npc_id=request.addressed_npc_id,
            summary=utterance,
            source_request_id=request.request_id,
            salience=DEFAULT_MEMORY_SALIENCE,
            created_at=_utc_now(),
            record_type=MEMORY_RECORD_TYPE_EPISODIC,
            context=MemoryRecord.Context(
                scene_id=request.scene_id,
                related_entity_ids=_collect_related_entity_ids(request),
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

    def _build_working_context(
        self,
        request: InteractionRequest,
        memory_retrieval: MemoryRetrieval,
        chronicle_retrieval: ChronicleRetrieval,
        npc_state: NPCState,
    ) -> WorkingContext:
        selected_memory = _select_memory_records(request, memory_retrieval.records)
        selected_chronicle = _select_chronicle_records(request, chronicle_retrieval.records)
        return WorkingContext(
            scene_id=request.scene_id,
            player_intent_tags=request.player_action.player_intent_tags,
            related_entity_ids=_collect_related_entity_ids(request),
            memory=MemoryRetrieval(
                npc_id=memory_retrieval.npc_id,
                records=tuple(item[0] for item in selected_memory[:DEFAULT_MEMORY_LIMIT]),
                ordering=memory_retrieval.ordering,
            ),
            chronicle=ChronicleRetrieval(
                npc_id=chronicle_retrieval.npc_id,
                records=tuple(
                    item[0] for item in selected_chronicle[:DEFAULT_CHRONICLE_LIMIT]
                ),
                ordering=chronicle_retrieval.ordering,
            ),
            npc_state=npc_state,
            selected_memory=tuple(
                item[1] for item in selected_memory[:DEFAULT_MEMORY_LIMIT]
            ),
            selected_chronicle=tuple(
                item[1] for item in selected_chronicle[:DEFAULT_CHRONICLE_LIMIT]
            ),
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
                related_entity_ids=_collect_related_entity_ids(request),
                request_id=request.request_id,
            ),
            metadata=ChronicleRecord.Metadata(
                evidence_refs=_build_memory_evidence_refs(request),
                keywords=_build_memory_keywords(request),
            ),
        )


def _utc_now() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _collect_related_entity_ids(request: InteractionRequest) -> tuple[str, ...]:
    ordered_entity_ids: list[str] = []
    for entity_id in (
        request.addressed_npc_id,
        request.player_action.target_entity_id,
    ):
        if entity_id and entity_id not in ordered_entity_ids:
            ordered_entity_ids.append(entity_id)
    return tuple(ordered_entity_ids)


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
        NPC_STATE_MOOD_GUARDED if "conflict" in lowered_utterance else NPC_STATE_MOOD_FOCUSED
    )
    return NPCEmotionalPosture(
        mood=mood,
        intensity=NPC_STATE_INTENSITY_MEDIUM,
        focus=request.scene_id,
    )


def _select_memory_records(
    request: InteractionRequest, records: tuple[MemoryRecord, ...]
) -> list[tuple[MemoryRecord, ContextRecordSelection]]:
    scored_records = [
        (record, _build_memory_selection(request, record)) for record in records
    ]
    scored_records.sort(key=lambda item: item[0].memory_id)
    scored_records.sort(key=lambda item: item[0].created_at, reverse=True)
    scored_records.sort(key=lambda item: item[1].score, reverse=True)
    return scored_records


def _select_chronicle_records(
    request: InteractionRequest, records: tuple[ChronicleRecord, ...]
) -> list[tuple[ChronicleRecord, ContextRecordSelection]]:
    scored_records = [
        (record, _build_chronicle_selection(request, record)) for record in records
    ]
    scored_records.sort(key=lambda item: item[0].chronicle_id)
    scored_records.sort(key=lambda item: item[0].occurred_at, reverse=True)
    scored_records.sort(key=lambda item: item[1].score, reverse=True)
    return scored_records


def _build_memory_selection(
    request: InteractionRequest, record: MemoryRecord
) -> ContextRecordSelection:
    score, reasons = _score_context_match(
        scene_id=request.scene_id,
        related_entity_ids=_collect_related_entity_ids(request),
        player_intent_tags=request.player_action.player_intent_tags,
        record_scene_id=record.context.scene_id,
        record_related_entity_ids=record.context.related_entity_ids,
        record_intent_tags=record.context.player_intent_tags,
    )
    return ContextRecordSelection(
        record_id=record.memory_id,
        record_type=record.record_type,
        score=score,
        reasons=reasons,
    )


def _build_chronicle_selection(
    request: InteractionRequest, record: ChronicleRecord
) -> ContextRecordSelection:
    score, reasons = _score_context_match(
        scene_id=request.scene_id,
        related_entity_ids=_collect_related_entity_ids(request),
        player_intent_tags=request.player_action.player_intent_tags,
        record_scene_id=record.context.scene_id,
        record_related_entity_ids=record.context.related_entity_ids,
        record_intent_tags=record.metadata.keywords,
    )
    return ContextRecordSelection(
        record_id=record.chronicle_id,
        record_type=record.record_type,
        score=score,
        reasons=reasons,
    )


def _score_context_match(
    scene_id: str,
    related_entity_ids: tuple[str, ...],
    player_intent_tags: tuple[str, ...],
    record_scene_id: str,
    record_related_entity_ids: tuple[str, ...],
    record_intent_tags: tuple[str, ...],
) -> tuple[int, tuple[str, ...]]:
    score = 0
    reasons: list[str] = []
    if scene_id and scene_id == record_scene_id:
        score += CONTEXT_SCORE_SCENE_MATCH
        reasons.append(CONTEXT_REASON_SCENE_MATCH)
    if set(related_entity_ids).intersection(record_related_entity_ids):
        score += CONTEXT_SCORE_ENTITY_MATCH
        reasons.append(CONTEXT_REASON_ENTITY_MATCH)
    if set(player_intent_tags).intersection(record_intent_tags):
        score += CONTEXT_SCORE_INTENT_MATCH
        reasons.append(CONTEXT_REASON_INTENT_MATCH)
    if not reasons:
        reasons.append(CONTEXT_REASON_RECENCY_FALLBACK)
    return score, tuple(reasons)
