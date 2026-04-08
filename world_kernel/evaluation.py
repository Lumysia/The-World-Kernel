"""Evaluation helpers for traceability-focused MVP outputs.

These functions derive compact metrics from traces and
responses to support grounding and latency assessment.
"""

from __future__ import annotations

import json
from pathlib import Path
from statistics import median

from world_kernel.domain import InteractionTrace
from world_kernel.domain import ResponseEnvelope


def grounded_response_rate(envelopes: list[ResponseEnvelope]) -> float:
    if not envelopes:
        return 0.0
    grounded_count = sum(
        1
        for envelope in envelopes
        if envelope.response and envelope.response.grounding_refs
    )
    return grounded_count / len(envelopes)


def fallback_utilization_rate(envelopes: list[ResponseEnvelope]) -> float:
    if not envelopes:
        return 0.0
    fallback_count = sum(
        1
        for envelope in envelopes
        if envelope.response and envelope.response.fallback_used
    )
    return fallback_count / len(envelopes)


def median_latency_ms(traces: list[InteractionTrace]) -> int:
    if not traces:
        return 0
    return int(median(trace.latency_ms for trace in traces))


def build_repeated_turn_consistency_report(
    envelopes: list[ResponseEnvelope],
) -> dict[str, object]:
    successful_responses = [
        envelope.response for envelope in envelopes if envelope.response is not None
    ]
    if not successful_responses:
        return {
            "turn_count": 0,
            "grounded_turn_count": 0,
            "persona_consistent_turn_count": 0,
            "memory_continuity_turn_count": 0,
            "grounding_reuse_count": 0,
        }
    all_grounding_refs = [
        grounding_ref
        for response in successful_responses
        for grounding_ref in response.grounding_refs
    ]
    unique_grounding_refs = set(all_grounding_refs)
    return {
        "turn_count": len(successful_responses),
        "grounded_turn_count": sum(
            bool(response.grounding_refs) for response in successful_responses
        ),
        "persona_consistent_turn_count": sum(
            any("persona" in note.lower() for note in response.consistency_notes)
            for response in successful_responses
        ),
        "memory_continuity_turn_count": sum(
            any("memory" in note.lower() for note in response.consistency_notes)
            for response in successful_responses
        ),
        "grounding_reuse_count": len(all_grounding_refs) - len(unique_grounding_refs),
    }


def build_saved_trace_report(trace_directory: Path) -> dict[str, object]:
    trace_payloads = []
    for file_path in sorted(trace_directory.glob("*.json")):
        trace_payloads.append(json.loads(file_path.read_text(encoding="utf-8")))
    ok_count = sum(1 for payload in trace_payloads if payload.get("status") == "ok")
    policy_check_names = sorted(
        {
            check_payload["name"]
            for payload in trace_payloads
            for check_payload in payload.get("policy_results", [])
            if check_payload.get("passed")
        }
    )
    return {
        "trace_count": len(trace_payloads),
        "ok_count": ok_count,
        "error_count": len(trace_payloads) - ok_count,
        "median_latency_ms": int(
            median(int(payload["latency_ms"]) for payload in trace_payloads)
        )
        if trace_payloads
        else 0,
        "passed_policy_checks": policy_check_names,
    }
