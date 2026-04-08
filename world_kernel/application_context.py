"""Working-context assembly and deterministic record selection."""

from __future__ import annotations

from world_kernel.constants import CONTEXT_REASON_ENTITY_MATCH
from world_kernel.constants import CONTEXT_REASON_INTENT_MATCH
from world_kernel.constants import CONTEXT_REASON_RECENCY_FALLBACK
from world_kernel.constants import CONTEXT_REASON_SCENE_MATCH
from world_kernel.constants import CONTEXT_SCORE_ENTITY_MATCH
from world_kernel.constants import CONTEXT_SCORE_INTENT_MATCH
from world_kernel.constants import CONTEXT_SCORE_SCENE_MATCH
from world_kernel.constants import DEFAULT_CHRONICLE_LIMIT
from world_kernel.constants import DEFAULT_MEMORY_LIMIT
from world_kernel.domain import ChronicleRecord
from world_kernel.domain import ChronicleRetrieval
from world_kernel.domain import ContextRecordSelection
from world_kernel.domain import InteractionRequest
from world_kernel.domain import MemoryRecord
from world_kernel.domain import MemoryRetrieval
from world_kernel.domain import NPCState
from world_kernel.domain import WorkingContext
from world_kernel.domain import WorldState


def build_working_context(
    request: InteractionRequest,
    memory_retrieval: MemoryRetrieval,
    chronicle_retrieval: ChronicleRetrieval,
    npc_state: NPCState,
    world_state: WorldState,
) -> WorkingContext:
    selected_memory = select_memory_records(request, memory_retrieval.records)
    selected_chronicle = select_chronicle_records(request, chronicle_retrieval.records)
    return WorkingContext(
        scene_id=request.scene_id,
        player_intent_tags=request.player_action.player_intent_tags,
        related_entity_ids=collect_related_entity_ids(request),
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
        world_state=world_state,
        selected_memory=tuple(
            item[1] for item in selected_memory[:DEFAULT_MEMORY_LIMIT]
        ),
        selected_chronicle=tuple(
            item[1] for item in selected_chronicle[:DEFAULT_CHRONICLE_LIMIT]
        ),
    )


def collect_related_entity_ids(request: InteractionRequest) -> tuple[str, ...]:
    ordered_entity_ids: list[str] = []
    for entity_id in (
        request.addressed_npc_id,
        request.player_action.target_entity_id,
    ):
        if entity_id and entity_id not in ordered_entity_ids:
            ordered_entity_ids.append(entity_id)
    return tuple(ordered_entity_ids)


def select_memory_records(
    request: InteractionRequest, records: tuple[MemoryRecord, ...]
) -> list[tuple[MemoryRecord, ContextRecordSelection]]:
    scored_records = [
        (record, build_memory_selection(request, record)) for record in records
    ]
    scored_records.sort(key=lambda item: item[0].memory_id)
    scored_records.sort(key=lambda item: item[0].created_at, reverse=True)
    scored_records.sort(key=lambda item: item[1].score, reverse=True)
    return scored_records


def select_chronicle_records(
    request: InteractionRequest, records: tuple[ChronicleRecord, ...]
) -> list[tuple[ChronicleRecord, ContextRecordSelection]]:
    scored_records = [
        (record, build_chronicle_selection(request, record)) for record in records
    ]
    scored_records.sort(key=lambda item: item[0].chronicle_id)
    scored_records.sort(key=lambda item: item[0].occurred_at, reverse=True)
    scored_records.sort(key=lambda item: item[1].score, reverse=True)
    return scored_records


def build_memory_selection(
    request: InteractionRequest, record: MemoryRecord
) -> ContextRecordSelection:
    score, reasons = score_context_match(
        scene_id=request.scene_id,
        related_entity_ids=collect_related_entity_ids(request),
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


def build_chronicle_selection(
    request: InteractionRequest, record: ChronicleRecord
) -> ContextRecordSelection:
    score, reasons = score_context_match(
        scene_id=request.scene_id,
        related_entity_ids=collect_related_entity_ids(request),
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


def score_context_match(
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
