import unittest
from pathlib import Path
import tempfile

from world_kernel.domain import InteractionResponseCandidate
from world_kernel.domain import SceneExtraction
from world_kernel.domain import SceneTriple
from world_kernel.domain import InteractionTrace
from world_kernel.domain import PolicyCheckResult
from world_kernel.domain import ResponseEnvelope
from world_kernel.evaluation import build_repeated_turn_consistency_report
from world_kernel.evaluation import build_saved_trace_report
from world_kernel.evaluation import fallback_utilization_rate
from world_kernel.evaluation import grounded_response_rate
from world_kernel.evaluation import median_latency_ms


class EvaluationTestCase(unittest.TestCase):
    def test_grounded_and_fallback_rates_are_computed(self) -> None:
        response = InteractionResponseCandidate(
            utterance="Mira responds.",
            reaction_intent="answer",
            suggested_state_effects=(),
            grounding_refs=("Fact",),
            consistency_notes=("Response reflects Mira's persona summary",),
            fallback_used=True,
            scene_extraction=SceneExtraction(
                ("Forge",), (SceneTriple("player", "requests", "Mira"),)
            ),
        )
        trace = InteractionTrace(
            "req-1",
            "ok",
            "stub",
            10,
            (PolicyCheckResult("a", True, "b"),),
            "2026-04-01T19:15:00Z",
        )
        envelope = ResponseEnvelope("req-1", "ok", trace, response=response)
        self.assertEqual(grounded_response_rate([envelope]), 1.0)
        self.assertEqual(fallback_utilization_rate([envelope]), 1.0)

    def test_median_latency_ms_returns_integer_median(self) -> None:
        traces = [
            InteractionTrace("req-1", "ok", "stub", 10, (), "2026-04-01T19:15:00Z"),
            InteractionTrace("req-2", "ok", "stub", 20, (), "2026-04-01T19:15:00Z"),
            InteractionTrace("req-3", "ok", "stub", 30, (), "2026-04-01T19:15:00Z"),
        ]
        self.assertEqual(median_latency_ms(traces), 20)

    def test_repeated_turn_consistency_report_counts_persona_and_memory_signals(
        self,
    ) -> None:
        trace = InteractionTrace("req-1", "ok", "stub", 10, (), "2026-04-01T19:15:00Z")
        first_response = InteractionResponseCandidate(
            utterance="Mira responds.",
            reaction_intent="answer",
            suggested_state_effects=(),
            grounding_refs=("Fact",),
            consistency_notes=("Response reflects Mira's persona summary",),
            fallback_used=True,
        )
        second_response = InteractionResponseCandidate(
            utterance="Mira follows up.",
            reaction_intent="answer",
            suggested_state_effects=(),
            grounding_refs=("Fact",),
            consistency_notes=("Response incorporates recent kernel memory",),
            fallback_used=True,
        )
        report = build_repeated_turn_consistency_report(
            [
                ResponseEnvelope("req-1", "ok", trace, response=first_response),
                ResponseEnvelope("req-2", "ok", trace, response=second_response),
            ]
        )
        self.assertEqual(report["turn_count"], 2)
        self.assertEqual(report["grounding_reuse_count"], 1)
        self.assertEqual(report["persona_consistent_turn_count"], 1)
        self.assertEqual(report["memory_continuity_turn_count"], 1)

    def test_saved_trace_report_reads_trace_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            trace_path = Path(temp_dir) / "req-1.json"
            trace_path.write_text(
                '{"request_id": "req-1", "status": "ok", "inference_mode": "stub", "latency_ms": 12, "policy_results": [{"name": "grounding_present", "passed": true, "detail": "ok"}], "created_at": "2026-04-01T19:15:00Z"}',
                encoding="utf-8",
            )
            report = build_saved_trace_report(Path(temp_dir))
            self.assertEqual(report["trace_count"], 1)
            self.assertEqual(report["passed_policy_checks"], ["grounding_present"])


if __name__ == "__main__":
    unittest.main()
