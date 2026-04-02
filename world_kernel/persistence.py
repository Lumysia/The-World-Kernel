"""Minimal local persistence adapters for traces and memory.

Persistence is intentionally file-backed and stores only
kernel-owned artifacts required by the MVP flow.
"""

from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

from world_kernel.constants import DEFAULT_MEMORY_RETENTION_LIMIT
from world_kernel.constants import MEMORY_COMPACTION_SALIENCE_BONUS
from world_kernel.constants import MEMORY_DIRECTORY_NAME
from world_kernel.constants import MEMORY_RECORD_TYPE_EPISODIC
from world_kernel.constants import MEMORY_RECORD_TYPE_SUMMARY
from world_kernel.constants import TRACE_DIRECTORY_NAME
from world_kernel.constants import TRACE_FILE_EXTENSION
from world_kernel.domain import InteractionTrace
from world_kernel.domain import MemoryRecord
from world_kernel.domain import PolicyCheckResult


class FileKernelStore:
    def __init__(self, base_path: Path) -> None:
        self._base_path = base_path
        self._trace_path = self._base_path / TRACE_DIRECTORY_NAME
        self._memory_path = self._base_path / MEMORY_DIRECTORY_NAME
        self._trace_path.mkdir(parents=True, exist_ok=True)
        self._memory_path.mkdir(parents=True, exist_ok=True)

    def save_trace(self, trace: InteractionTrace) -> Path:
        file_path = self._trace_path / f"{trace.request_id}{TRACE_FILE_EXTENSION}"
        file_path.write_text(json.dumps(trace.to_dict(), indent=2), encoding="utf-8")
        return file_path

    def save_memory(self, memory: MemoryRecord) -> Path:
        file_path = self._memory_path / f"{memory.memory_id}{TRACE_FILE_EXTENSION}"
        file_path.write_text(json.dumps(memory.to_dict(), indent=2), encoding="utf-8")
        self._compact_memory_for_npc(memory.npc_id)
        return file_path

    def load_recent_memory(self, npc_id: str, limit: int) -> tuple[MemoryRecord, ...]:
        return tuple(self._load_memory_records_for_npc(npc_id)[:limit])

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
                )
            )
        return tuple(traces)

    def _load_memory_records_for_npc(self, npc_id: str) -> list[MemoryRecord]:
        matching_records: list[MemoryRecord] = []
        for file_path in sorted(self._memory_path.glob(f"*{TRACE_FILE_EXTENSION}")):
            payload = json.loads(file_path.read_text(encoding="utf-8"))
            if payload.get("npc_id") != npc_id:
                continue
            matching_records.append(
                MemoryRecord(
                    memory_id=str(payload["memory_id"]),
                    npc_id=str(payload["npc_id"]),
                    summary=str(payload["summary"]),
                    source_request_id=str(payload["source_request_id"]),
                    salience=int(payload["salience"]),
                    created_at=str(payload["created_at"]),
                    record_type=str(
                        payload.get("record_type", MEMORY_RECORD_TYPE_EPISODIC)
                    ),
                )
            )
        matching_records.sort(
            key=lambda record: (record.salience, record.created_at), reverse=True
        )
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
