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
from world_kernel.constants import DEFAULT_MEMORY_SALIENCE
from world_kernel.constants import ERROR_INTERNAL_ERROR
from world_kernel.constants import INFERENCE_MODE_NOT_STARTED
from world_kernel.constants import MEMORY_RECORD_TYPE_EPISODIC
from world_kernel.constants import STATUS_ERROR
from world_kernel.constants import STATUS_OK
from world_kernel.domain import ErrorPayload
from world_kernel.domain import InteractionRequest
from world_kernel.domain import InteractionTrace
from world_kernel.domain import MemoryRecord
from world_kernel.domain import NPCProfile
from world_kernel.domain import PolicyCheckResult
from world_kernel.domain import ResponseEnvelope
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
            memory_records = self.store.load_recent_memory(
                request.addressed_npc_id, DEFAULT_MEMORY_LIMIT
            )
            profile = self._build_profile(request)
            inference_result = self.inference_adapter.generate(
                request=request,
                profile=profile,
                memory_summaries=tuple(record.summary for record in memory_records),
            )
            inference_mode = inference_result.inference_mode
            policy_checks.extend(validate_response(request, inference_result.candidate))
            trace = self._build_trace(
                request_id=request.request_id,
                status=STATUS_OK,
                inference_mode=inference_mode,
                policy_checks=tuple(policy_checks),
                started_at=started_at,
            )
            self.store.save_trace(trace)
            self.store.save_memory(
                self._build_memory_record(request, inference_result.candidate.utterance)
            )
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
        )

    def _build_trace(
        self,
        request_id: str,
        status: str,
        inference_mode: str,
        policy_checks: tuple[PolicyCheckResult, ...],
        started_at: float,
    ) -> InteractionTrace:
        latency_ms = int((perf_counter() - started_at) * 1000)
        return InteractionTrace(
            request_id=request_id,
            status=status,
            inference_mode=inference_mode,
            latency_ms=latency_ms,
            policy_checks=policy_checks,
            created_at=_utc_now(),
        )


def _utc_now() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )
