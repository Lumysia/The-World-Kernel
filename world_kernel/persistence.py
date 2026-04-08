"""Minimal local persistence adapters for traces and memory.

Persistence is intentionally file-backed and stores only
kernel-owned artifacts required by the MVP flow.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from typing import Iterable
from typing import cast
from uuid import uuid4

from world_kernel.constants import DEFAULT_MEMORY_RETENTION_LIMIT
from world_kernel.constants import DEFAULT_NPC_STATE_PRIORITY
from world_kernel.constants import CHRONICLE_DIRECTORY_NAME
from world_kernel.constants import CHRONICLE_RECORD_TYPE_WORLD_EVENT
from world_kernel.constants import MEMORY_COMPACTION_SALIENCE_BONUS
from world_kernel.constants import MEMORY_DIRECTORY_NAME
from world_kernel.constants import MEMORY_RECORD_TYPE_EPISODIC
from world_kernel.constants import MEMORY_RECORD_TYPE_SUMMARY
from world_kernel.constants import NPC_STATE_DIRECTORY_NAME
from world_kernel.constants import TRACE_DIRECTORY_NAME
from world_kernel.constants import TRACE_FILE_EXTENSION
from world_kernel.constants import WORLD_STATE_DIRECTORY_NAME
from world_kernel.constants import WORLD_STATE_FILE_NAME
from world_kernel.domain import ChronicleRecord
from world_kernel.domain import ChronicleRetrieval
from world_kernel.domain import ContextRecordSelection
from world_kernel.domain import InteractionTrace
from world_kernel.domain import MemoryRecord
from world_kernel.domain import MemoryRetrieval
from world_kernel.domain import NPCEmotionalPosture
from world_kernel.domain import NPCGoal
from world_kernel.domain import NPCObligation
from world_kernel.domain import NPCRelationship
from world_kernel.domain import NPCState
from world_kernel.domain import NPCValue
from world_kernel.domain import PolicyCheckResult
from world_kernel.domain import WorkingContext
from world_kernel.domain import WorldIncident
from world_kernel.domain import WorldState


class FileKernelStore:
    def __init__(self, base_path: Path) -> None:
        self._base_path = base_path
        self._trace_path = self._base_path / TRACE_DIRECTORY_NAME
        self._memory_path = self._base_path / MEMORY_DIRECTORY_NAME
        self._chronicle_path = self._base_path / CHRONICLE_DIRECTORY_NAME
        self._npc_state_path = self._base_path / NPC_STATE_DIRECTORY_NAME
        self._world_state_path = self._base_path / WORLD_STATE_DIRECTORY_NAME
        self._trace_path.mkdir(parents=True, exist_ok=True)
        self._memory_path.mkdir(parents=True, exist_ok=True)
        self._chronicle_path.mkdir(parents=True, exist_ok=True)
        self._npc_state_path.mkdir(parents=True, exist_ok=True)
        self._world_state_path.mkdir(parents=True, exist_ok=True)

    def save_trace(self, trace: InteractionTrace) -> Path:
        file_path = self._trace_path / f"{trace.request_id}{TRACE_FILE_EXTENSION}"
        file_path.write_text(json.dumps(trace.to_dict(), indent=2), encoding="utf-8")
        return file_path

    def save_memory(self, memory: MemoryRecord) -> Path:
        file_path = self._memory_path / f"{memory.memory_id}{TRACE_FILE_EXTENSION}"
        file_path.write_text(json.dumps(memory.to_dict(), indent=2), encoding="utf-8")
        self._compact_memory_for_npc(memory.npc_id)
        return file_path

    def save_chronicle(self, chronicle_record: ChronicleRecord) -> Path:
        file_path = (
            self._chronicle_path
            / f"{chronicle_record.chronicle_id}{TRACE_FILE_EXTENSION}"
        )
        file_path.write_text(
            json.dumps(chronicle_record.to_dict(), indent=2), encoding="utf-8"
        )
        return file_path

    def save_npc_state(self, npc_state: NPCState) -> Path:
        file_path = self._npc_state_path / f"{npc_state.npc_id}{TRACE_FILE_EXTENSION}"
        file_path.write_text(
            json.dumps(npc_state.to_dict(), indent=2), encoding="utf-8"
        )
        return file_path

    def load_npc_state(self, npc_id: str) -> NPCState:
        file_path = self._npc_state_path / f"{npc_id}{TRACE_FILE_EXTENSION}"
        if not file_path.exists():
            return NPCState(npc_id=npc_id)
        payload = json.loads(file_path.read_text(encoding="utf-8"))
        return _npc_state_from_payload(payload, npc_id)

    def save_world_state(self, world_state: WorldState) -> Path:
        file_path = self._world_state_path / WORLD_STATE_FILE_NAME
        file_path.write_text(
            json.dumps(world_state.to_dict(), indent=2), encoding="utf-8"
        )
        return file_path

    def load_world_state(self) -> WorldState:
        file_path = self._world_state_path / WORLD_STATE_FILE_NAME
        if not file_path.exists():
            return WorldState()
        payload = json.loads(file_path.read_text(encoding="utf-8"))
        return _world_state_from_payload(_payload_mapping(payload))

    def load_recent_memory(self, npc_id: str, limit: int) -> tuple[MemoryRecord, ...]:
        return tuple(self._load_memory_records_for_npc(npc_id)[:limit])

    def load_memory_retrieval(
        self,
        npc_id: str,
        limit: int,
        record_types: tuple[str, ...] = (),
    ) -> MemoryRetrieval:
        memory_records = self._load_memory_records_for_npc(npc_id)
        if record_types:
            allowed_record_types = set(record_types)
            memory_records = [
                record
                for record in memory_records
                if record.record_type in allowed_record_types
            ]
        return MemoryRetrieval(npc_id=npc_id, records=tuple(memory_records[:limit]))

    def load_chronicle_retrieval(self, npc_id: str, limit: int) -> ChronicleRetrieval:
        chronicle_records = self._load_chronicle_records_for_npc(npc_id)
        return ChronicleRetrieval(
            npc_id=npc_id, records=tuple(chronicle_records[:limit])
        )

    def load_traces(self) -> tuple[InteractionTrace, ...]:
        traces: list[InteractionTrace] = []
        for file_path in sorted(self._trace_path.glob(f"*{TRACE_FILE_EXTENSION}")):
            payload = json.loads(file_path.read_text(encoding="utf-8"))
            traces.append(
                InteractionTrace(
                    request_id=str(payload["request_id"]),
                    status=str(payload["status"]),
                    inference_mode=str(payload["inference_mode"]),
                    latency_ms=int(payload["latency_ms"]),
                    policy_checks=tuple(
                        PolicyCheckResult(
                            name=str(check_payload["name"]),
                            passed=bool(check_payload["passed"]),
                            detail=str(check_payload["detail"]),
                        )
                        for check_payload in payload.get("policy_results", [])
                    ),
                    created_at=str(payload["created_at"]),
                    working_context=_working_context_from_payload(
                        payload.get("working_context")
                    ),
                )
            )
        return tuple(traces)

    def _load_memory_records_for_npc(self, npc_id: str) -> list[MemoryRecord]:
        matching_records: list[MemoryRecord] = []
        for file_path in sorted(self._memory_path.glob(f"*{TRACE_FILE_EXTENSION}")):
            payload = json.loads(file_path.read_text(encoding="utf-8"))
            if payload.get("npc_id") != npc_id:
                continue
            matching_records.append(_memory_record_from_payload(payload))
        matching_records.sort(key=lambda record: record.memory_id)
        matching_records.sort(key=lambda record: record.created_at, reverse=True)
        matching_records.sort(key=lambda record: record.salience, reverse=True)
        return matching_records

    def _load_chronicle_records_for_npc(self, npc_id: str) -> list[ChronicleRecord]:
        matching_records: list[ChronicleRecord] = []
        for file_path in sorted(self._chronicle_path.glob(f"*{TRACE_FILE_EXTENSION}")):
            payload = json.loads(file_path.read_text(encoding="utf-8"))
            if payload.get("npc_id") != npc_id:
                continue
            matching_records.append(_chronicle_record_from_payload(payload))
        matching_records.sort(key=lambda record: record.chronicle_id)
        matching_records.sort(key=lambda record: record.occurred_at, reverse=True)
        return matching_records

    def _compact_memory_for_npc(self, npc_id: str) -> None:
        memory_records = self._load_memory_records_for_npc(npc_id)
        if len(memory_records) <= DEFAULT_MEMORY_RETENTION_LIMIT:
            return
        compacted_records = memory_records[DEFAULT_MEMORY_RETENTION_LIMIT - 1 :]
        summary_record = MemoryRecord(
            memory_id=str(uuid4()),
            npc_id=npc_id,
            summary=_summarize_memory_records(compacted_records),
            source_request_id=compacted_records[0].source_request_id,
            salience=max(record.salience for record in compacted_records)
            + MEMORY_COMPACTION_SALIENCE_BONUS,
            created_at=max(record.created_at for record in compacted_records),
            record_type=MEMORY_RECORD_TYPE_SUMMARY,
            context=_merge_memory_contexts(compacted_records),
            metadata=_merge_memory_metadata(compacted_records),
        )
        for memory_record in compacted_records:
            file_path = (
                self._memory_path / f"{memory_record.memory_id}{TRACE_FILE_EXTENSION}"
            )
            if file_path.exists():
                file_path.unlink()
        summary_path = (
            self._memory_path / f"{summary_record.memory_id}{TRACE_FILE_EXTENSION}"
        )
        summary_path.write_text(
            json.dumps(summary_record.to_dict(), indent=2), encoding="utf-8"
        )


def _summarize_memory_records(memory_records: list[MemoryRecord]) -> str:
    ordered_summaries: list[str] = []
    seen_summaries: set[str] = set()
    for memory_record in sorted(memory_records, key=lambda record: record.created_at):
        if memory_record.summary in seen_summaries:
            continue
        seen_summaries.add(memory_record.summary)
        ordered_summaries.append(memory_record.summary)
    return "Summary of prior continuity: " + " | ".join(ordered_summaries)


def _memory_record_from_payload(payload: dict[str, object]) -> MemoryRecord:
    context_payload = payload.get("context")
    metadata_payload = payload.get("metadata")
    payload_dict = _payload_mapping(payload)
    return MemoryRecord(
        memory_id=str(payload_dict["memory_id"]),
        npc_id=str(payload_dict["npc_id"]),
        summary=str(payload_dict["summary"]),
        source_request_id=str(payload_dict["source_request_id"]),
        salience=_int_value(payload_dict.get("salience"), 0),
        created_at=str(payload_dict["created_at"]),
        record_type=str(payload_dict.get("record_type", MEMORY_RECORD_TYPE_EPISODIC)),
        context=_memory_context_from_payload(context_payload),
        metadata=_memory_metadata_from_payload(metadata_payload),
    )


def _npc_state_from_payload(payload: dict[str, object], npc_id: str) -> NPCState:
    emotional_payload = payload.get("emotional_posture")
    goals_payload = _payload_sequence(payload.get("goals"))
    obligations_payload = _payload_sequence(payload.get("obligations"))
    relationships_payload = _payload_sequence(payload.get("relationships"))
    values_payload = _payload_sequence(payload.get("values"))
    stable_traits_payload = _payload_sequence(payload.get("stable_traits"))
    return NPCState(
        npc_id=str(payload.get("npc_id", npc_id)),
        updated_at=str(payload.get("updated_at", "")),
        goals=tuple(_npc_goal_from_payload(item) for item in goals_payload),
        obligations=tuple(
            _npc_obligation_from_payload(item) for item in obligations_payload
        ),
        emotional_posture=_npc_emotional_posture_from_payload(emotional_payload),
        relationships=tuple(
            _npc_relationship_from_payload(item) for item in relationships_payload
        ),
        values=tuple(_npc_value_from_payload(item) for item in values_payload),
        stable_traits=tuple(
            str(stable_trait) for stable_trait in stable_traits_payload
        ),
    )


def _npc_goal_from_payload(payload: object) -> NPCGoal:
    if not isinstance(payload, dict):
        return NPCGoal(summary="")
    payload_dict = _payload_mapping(cast(dict[str, object], payload))
    return NPCGoal(
        summary=str(payload_dict.get("summary", "")),
        priority=int(payload_dict.get("priority", DEFAULT_NPC_STATE_PRIORITY)),
        status=str(payload_dict.get("status", "active")),
    )


def _npc_obligation_from_payload(payload: object) -> NPCObligation:
    if not isinstance(payload, dict):
        return NPCObligation(summary="", source="")
    payload_dict = _payload_mapping(cast(dict[str, object], payload))
    return NPCObligation(
        summary=str(payload_dict.get("summary", "")),
        source=str(payload_dict.get("source", "")),
    )


def _npc_emotional_posture_from_payload(payload: object) -> NPCEmotionalPosture:
    default_posture = NPCEmotionalPosture()
    if not isinstance(payload, dict):
        return default_posture
    payload_dict = _payload_mapping(cast(dict[str, object], payload))
    return NPCEmotionalPosture(
        mood=str(payload_dict.get("mood", default_posture.mood)),
        intensity=str(payload_dict.get("intensity", default_posture.intensity)),
        focus=str(payload_dict.get("focus", "")),
    )


def _npc_relationship_from_payload(payload: object) -> NPCRelationship:
    default_relationship = NPCRelationship(target_entity_id="")
    if not isinstance(payload, dict):
        return default_relationship
    payload_dict = _payload_mapping(cast(dict[str, object], payload))
    return NPCRelationship(
        target_entity_id=str(payload_dict.get("target_entity_id", "")),
        stance=str(payload_dict.get("stance", default_relationship.stance)),
        trust=str(payload_dict.get("trust", default_relationship.trust)),
        basis=str(payload_dict.get("basis", "")),
    )


def _npc_value_from_payload(payload: object) -> NPCValue:
    if not isinstance(payload, dict):
        return NPCValue(principle="")
    payload_dict = _payload_mapping(cast(dict[str, object], payload))
    return NPCValue(
        principle=str(payload_dict.get("principle", "")),
        priority=_int_value(payload_dict.get("priority"), DEFAULT_NPC_STATE_PRIORITY),
    )


def _memory_context_from_payload(payload: object) -> MemoryRecord.Context:
    if not isinstance(payload, dict):
        return MemoryRecord.Context()
    payload_dict = _payload_mapping(cast(dict[str, object], payload))
    return MemoryRecord.Context(
        scene_id=str(payload_dict.get("scene_id", "")),
        related_entity_ids=tuple(
            str(entity_id)
            for entity_id in _payload_sequence(payload_dict.get("related_entity_ids"))
        ),
        player_intent_tags=tuple(
            str(intent_tag)
            for intent_tag in _payload_sequence(payload_dict.get("player_intent_tags"))
        ),
    )


def _chronicle_record_from_payload(payload: dict[str, object]) -> ChronicleRecord:
    context_payload = payload.get("context")
    metadata_payload = payload.get("metadata")
    payload_dict = _payload_mapping(payload)
    return ChronicleRecord(
        chronicle_id=str(payload_dict["chronicle_id"]),
        npc_id=str(payload_dict["npc_id"]),
        summary=str(payload_dict["summary"]),
        occurred_at=str(payload_dict["occurred_at"]),
        record_type=str(
            payload_dict.get("record_type", CHRONICLE_RECORD_TYPE_WORLD_EVENT)
        ),
        context=_chronicle_context_from_payload(context_payload),
        metadata=_chronicle_metadata_from_payload(metadata_payload),
    )


def _chronicle_context_from_payload(payload: object) -> ChronicleRecord.Context:
    if not isinstance(payload, dict):
        return ChronicleRecord.Context()
    payload_dict = _payload_mapping(cast(dict[str, object], payload))
    return ChronicleRecord.Context(
        scene_id=str(payload_dict.get("scene_id", "")),
        related_entity_ids=tuple(
            str(entity_id)
            for entity_id in _payload_sequence(payload_dict.get("related_entity_ids"))
        ),
        request_id=str(payload_dict.get("request_id", "")),
    )


def _chronicle_metadata_from_payload(payload: object) -> ChronicleRecord.Metadata:
    if not isinstance(payload, dict):
        return ChronicleRecord.Metadata()
    payload_dict = _payload_mapping(cast(dict[str, object], payload))
    return ChronicleRecord.Metadata(
        evidence_refs=tuple(
            str(evidence_ref)
            for evidence_ref in _payload_sequence(payload_dict.get("evidence_refs"))
        ),
        keywords=tuple(
            str(keyword) for keyword in _payload_sequence(payload_dict.get("keywords"))
        ),
    )


def _memory_metadata_from_payload(payload: object) -> MemoryRecord.Metadata:
    if not isinstance(payload, dict):
        return MemoryRecord.Metadata()
    payload_dict = _payload_mapping(cast(dict[str, object], payload))
    return MemoryRecord.Metadata(
        evidence_refs=tuple(
            str(evidence_ref)
            for evidence_ref in _payload_sequence(payload_dict.get("evidence_refs"))
        ),
        keywords=tuple(
            str(keyword) for keyword in _payload_sequence(payload_dict.get("keywords"))
        ),
    )


def _working_context_from_payload(payload: object) -> WorkingContext | None:
    if not isinstance(payload, dict):
        return None
    payload_dict = _payload_mapping(cast(dict[str, object], payload))
    return WorkingContext(
        scene_id=str(payload_dict.get("scene_id", "")),
        player_intent_tags=tuple(
            str(item)
            for item in _payload_sequence(payload_dict.get("player_intent_tags"))
        ),
        related_entity_ids=tuple(
            str(item)
            for item in _payload_sequence(payload_dict.get("related_entity_ids"))
        ),
        memory=_memory_retrieval_from_payload(payload_dict.get("memory")),
        chronicle=_chronicle_retrieval_from_payload(payload_dict.get("chronicle")),
        npc_state=_npc_state_from_payload(
            _payload_mapping_or_empty(payload_dict.get("npc_state")), ""
        ),
        world_state=_world_state_from_payload(
            _payload_mapping_or_empty(payload_dict.get("world_state"))
        ),
        selected_memory=tuple(
            _context_record_selection_from_payload(item)
            for item in _payload_sequence(payload_dict.get("selected_memory"))
        ),
        selected_chronicle=tuple(
            _context_record_selection_from_payload(item)
            for item in _payload_sequence(payload_dict.get("selected_chronicle"))
        ),
    )


def _memory_retrieval_from_payload(payload: object) -> MemoryRetrieval:
    if not isinstance(payload, dict):
        return MemoryRetrieval(npc_id="", records=())
    payload_dict = _payload_mapping(cast(dict[str, object], payload))
    default_ordering = MemoryRetrieval(npc_id="", records=()).ordering
    ordering = tuple(
        str(item) for item in _payload_sequence(payload_dict.get("ordering"))
    )
    return MemoryRetrieval(
        npc_id=str(payload_dict.get("npc_id", "")),
        records=tuple(
            _memory_record_from_payload(_payload_mapping_or_empty(item))
            for item in _payload_sequence(payload_dict.get("records"))
        ),
        ordering=ordering or default_ordering,
    )


def _chronicle_retrieval_from_payload(payload: object) -> ChronicleRetrieval:
    if not isinstance(payload, dict):
        return ChronicleRetrieval(npc_id="", records=())
    payload_dict = _payload_mapping(cast(dict[str, object], payload))
    default_ordering = ChronicleRetrieval(npc_id="", records=()).ordering
    ordering = tuple(
        str(item) for item in _payload_sequence(payload_dict.get("ordering"))
    )
    return ChronicleRetrieval(
        npc_id=str(payload_dict.get("npc_id", "")),
        records=tuple(
            _chronicle_record_from_payload(_payload_mapping_or_empty(item))
            for item in _payload_sequence(payload_dict.get("records"))
        ),
        ordering=ordering or default_ordering,
    )


def _context_record_selection_from_payload(payload: object) -> ContextRecordSelection:
    if not isinstance(payload, dict):
        return ContextRecordSelection(record_id="", record_type="", score=0, reasons=())
    payload_dict = _payload_mapping(cast(dict[str, object], payload))
    return ContextRecordSelection(
        record_id=str(payload_dict.get("record_id", "")),
        record_type=str(payload_dict.get("record_type", "")),
        score=_int_value(payload_dict.get("score"), 0),
        reasons=tuple(
            str(item) for item in _payload_sequence(payload_dict.get("reasons"))
        ),
    )


def _world_state_from_payload(payload: dict[str, object]) -> WorldState:
    incidents_payload = _payload_sequence(payload.get("recent_incidents"))
    return WorldState(
        updated_at=str(payload.get("updated_at", "")),
        last_event_at=str(payload.get("last_event_at", "")),
        tension=_int_value(payload.get("tension"), 0),
        recent_incidents=tuple(
            _world_incident_from_payload(_payload_mapping_or_empty(item))
            for item in incidents_payload
        ),
    )


def _world_incident_from_payload(payload: dict[str, object]) -> WorldIncident:
    return WorldIncident(
        summary=str(payload.get("summary", "")),
        occurred_at=str(payload.get("occurred_at", "")),
        scene_id=str(payload.get("scene_id", "")),
        related_entity_ids=tuple(
            str(item) for item in _payload_sequence(payload.get("related_entity_ids"))
        ),
        keywords=tuple(
            str(item) for item in _payload_sequence(payload.get("keywords"))
        ),
    )


def _payload_mapping_or_empty(payload: object) -> dict[str, object]:
    if not isinstance(payload, dict):
        return {}
    return cast(dict[str, object], payload)


def _payload_mapping(payload: dict[str, object]) -> dict[str, Any]:
    return cast(dict[str, Any], payload)


def _payload_sequence(payload: object) -> tuple[Any, ...]:
    if isinstance(payload, list):
        return tuple(cast(list[Any], payload))
    if isinstance(payload, tuple):
        return cast(tuple[Any, ...], payload)
    return ()


def _int_value(value: object, default: int) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        return int(value)
    return default


def _merge_memory_contexts(memory_records: list[MemoryRecord]) -> MemoryRecord.Context:
    return MemoryRecord.Context(
        scene_id=_most_recent_non_empty_value(
            memory_record.context.scene_id for memory_record in memory_records
        ),
        related_entity_ids=_ordered_unique_values(
            entity_id
            for memory_record in memory_records
            for entity_id in memory_record.context.related_entity_ids
        ),
        player_intent_tags=_ordered_unique_values(
            intent_tag
            for memory_record in memory_records
            for intent_tag in memory_record.context.player_intent_tags
        ),
    )


def _merge_memory_metadata(memory_records: list[MemoryRecord]) -> MemoryRecord.Metadata:
    return MemoryRecord.Metadata(
        evidence_refs=_ordered_unique_values(
            evidence_ref
            for memory_record in memory_records
            for evidence_ref in memory_record.metadata.evidence_refs
        ),
        keywords=_ordered_unique_values(
            keyword
            for memory_record in memory_records
            for keyword in memory_record.metadata.keywords
        ),
    )


def _ordered_unique_values(values: Iterable[str]) -> tuple[str, ...]:
    ordered_values: list[str] = []
    seen_values: set[str] = set()
    for value in values:
        if value in seen_values:
            continue
        seen_values.add(value)
        ordered_values.append(value)
    return tuple(ordered_values)


def _most_recent_non_empty_value(values: Iterable[str]) -> str:
    for value in reversed(tuple(values)):
        if value:
            return value
    return ""
