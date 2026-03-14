# tests/test_kernel_eval.py
# Comprehensive tests for kernel_eval module per TDD-5-Eval.md.
# Covers schemas, narrative coherence evaluator, and latency profiler.

from __future__ import annotations

import asyncio
import statistics
import time
import uuid
from datetime import datetime
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError

from kernel_eval.schemas import (
    CoherenceEvaluation,
    ConsistencyEvaluation,
    EvaluationDimension,
    EvaluationReport,
    LatencyMetrics,
    NarrativeEvaluation,
    OROMetrics,
    ResourceMetrics,
    TemporalLogicEvaluation,
    EvalResult,
    EvalStatus,
    EvalSuite,
    VoiceAdherenceEvaluation,
    WorldBuildingEvaluation,
)
from kernel_eval.coherence import (
    CHARACTER_VOICE_THRESHOLD,
    CHARACTER_VOICE_WEIGHT,
    DIALOGUE_COHERENCE_THRESHOLD,
    DIALOGUE_COHERENCE_WEIGHT,
    MAX_VARIANCE_THRESHOLD,
    MULTI_PASS_COUNT,
    NARRATIVE_CONSISTENCY_THRESHOLD,
    NARRATIVE_CONSISTENCY_WEIGHT,
    OVERALL_THRESHOLD,
    TEMPORAL_LOGIC_THRESHOLD,
    TEMPORAL_LOGIC_WEIGHT,
    WORLD_BUILDING_THRESHOLD,
    WORLD_BUILDING_WEIGHT,
    NarrativeCoherenceEvaluator,
)
from kernel_eval.profiler import (
    LatencyProfiler,
    profile_async,
    profile_sync,
)


class TestEvalStatus:
    """Test EvalStatus enum values."""

    def test_status_values(self) -> None:
        assert EvalStatus.passed.value == "passed"
        assert EvalStatus.failed.value == "failed"
        assert EvalStatus.skipped.value == "skipped"
        assert EvalStatus.error.value == "error"

    def test_status_count(self) -> None:
        assert len(EvalStatus) == 4


class TestEvaluationDimension:
    """Test EvaluationDimension enum values."""

    def test_dimension_values(self) -> None:
        assert EvaluationDimension.dialogue_coherence.value == "dialogue_coherence"
        assert (
            EvaluationDimension.narrative_consistency.value == "narrative_consistency"
        )
        assert EvaluationDimension.character_voice.value == "character_voice"
        assert EvaluationDimension.world_building.value == "world_building"
        assert EvaluationDimension.temporal_logic.value == "temporal_logic"

    def test_dimension_count(self) -> None:
        assert len(EvaluationDimension) == 5


class TestCoherenceEvaluation:
    """Test CoherenceEvaluation Pydantic model."""

    def test_valid_coherence_evaluation(self) -> None:
        evaluation = CoherenceEvaluation(
            score=0.85,
            reasoning="Test reasoning",
        )
        assert evaluation.score == 0.85
        assert evaluation.reasoning == "Test reasoning"

    def test_score_boundary_min(self) -> None:
        evaluation = CoherenceEvaluation(score=0.0, reasoning="Min score")
        assert evaluation.score == 0.0

    def test_score_boundary_max(self) -> None:
        evaluation = CoherenceEvaluation(score=1.0, reasoning="Max score")
        assert evaluation.score == 1.0

    def test_score_below_min_raises(self) -> None:
        with pytest.raises(ValidationError):
            CoherenceEvaluation(score=-0.1, reasoning="Invalid")

    def test_score_above_max_raises(self) -> None:
        with pytest.raises(ValidationError):
            CoherenceEvaluation(score=1.1, reasoning="Invalid")


class TestConsistencyEvaluation:
    """Test ConsistencyEvaluation Pydantic model."""

    def test_valid_consistency_evaluation(self) -> None:
        evaluation = ConsistencyEvaluation(
            score=0.90,
            contradictions=["contradiction1"],
            reasoning="Test reasoning",
        )
        assert evaluation.score == 0.90
        assert len(evaluation.contradictions) == 1
        assert evaluation.reasoning == "Test reasoning"

    def test_default_contradictions(self) -> None:
        evaluation = ConsistencyEvaluation(score=0.85, reasoning="Test")
        assert evaluation.contradictions == []

    def test_multiple_contradictions(self) -> None:
        evaluation = ConsistencyEvaluation(
            score=0.70,
            contradictions=["c1", "c2", "c3"],
            reasoning="Multiple issues",
        )
        assert len(evaluation.contradictions) == 3


class TestVoiceAdherenceEvaluation:
    """Test VoiceAdherenceEvaluation Pydantic model."""

    def test_valid_voice_evaluation(self) -> None:
        evaluation = VoiceAdherenceEvaluation(
            score=0.88,
            violations=["violation1"],
            reasoning="Test reasoning",
        )
        assert evaluation.score == 0.88
        assert len(evaluation.violations) == 1

    def test_default_violations(self) -> None:
        evaluation = VoiceAdherenceEvaluation(score=0.80, reasoning="Test")
        assert evaluation.violations == []


class TestWorldBuildingEvaluation:
    """Test WorldBuildingEvaluation Pydantic model."""

    def test_valid_world_building_evaluation(self) -> None:
        evaluation = WorldBuildingEvaluation(
            score=0.92,
            inconsistencies=["inc1"],
            reasoning="Test reasoning",
        )
        assert evaluation.score == 0.92
        assert len(evaluation.inconsistencies) == 1

    def test_default_inconsistencies(self) -> None:
        evaluation = WorldBuildingEvaluation(score=0.85, reasoning="Test")
        assert evaluation.inconsistencies == []


class TestTemporalLogicEvaluation:
    """Test TemporalLogicEvaluation Pydantic model."""

    def test_valid_temporal_evaluation(self) -> None:
        evaluation = TemporalLogicEvaluation(
            score=0.87,
            temporal_errors=["error1"],
            reasoning="Test reasoning",
        )
        assert evaluation.score == 0.87
        assert len(evaluation.temporal_errors) == 1

    def test_default_temporal_errors(self) -> None:
        evaluation = TemporalLogicEvaluation(score=0.80, reasoning="Test")
        assert evaluation.temporal_errors == []


class TestOROMetrics:
    """Test OROMetrics Pydantic model."""

    def test_valid_oro_metrics(self) -> None:
        metrics = OROMetrics(
            precision=0.90,
            recall=0.88,
            f1_score=0.89,
            relation_accuracy=0.92,
            entity_accuracy=0.95,
        )
        assert metrics.precision == 0.90
        assert metrics.recall == 0.88
        assert metrics.f1_score == 0.89
        assert metrics.relation_accuracy == 0.92
        assert metrics.entity_accuracy == 0.95

    def test_all_scores_at_boundary(self) -> None:
        metrics = OROMetrics(
            precision=1.0,
            recall=1.0,
            f1_score=1.0,
            relation_accuracy=1.0,
            entity_accuracy=1.0,
        )
        assert metrics.precision == 1.0

    def test_invalid_precision_raises(self) -> None:
        with pytest.raises(ValidationError):
            OROMetrics(
                precision=1.5,
                recall=0.9,
                f1_score=0.9,
                relation_accuracy=0.9,
                entity_accuracy=0.9,
            )


class TestLatencyMetrics:
    """Test LatencyMetrics Pydantic model."""

    def test_valid_latency_metrics(self) -> None:
        metrics = LatencyMetrics(
            p50=400.0,
            p95=800.0,
            p99=1200.0,
            max_latency=1500.0,
        )
        assert metrics.p50 == 400.0
        assert metrics.p95 == 800.0
        assert metrics.p99 == 1200.0
        assert metrics.max_latency == 1500.0

    def test_zero_values_allowed(self) -> None:
        metrics = LatencyMetrics(p50=0.0, p95=0.0, p99=0.0, max_latency=0.0)
        assert metrics.p50 == 0.0

    def test_negative_p50_raises(self) -> None:
        with pytest.raises(ValidationError):
            LatencyMetrics(p50=-1.0, p95=0.0, p99=0.0, max_latency=0.0)


class TestResourceMetrics:
    """Test ResourceMetrics Pydantic model."""

    def test_valid_resource_metrics(self) -> None:
        metrics = ResourceMetrics(
            cpu_usage=45.0,
            ram_usage_gb=12.0,
            gpu_vram_gb=6.0,
            disk_io_read=50.0,
            disk_io_write=30.0,
            network_io=1.0,
            file_descriptors=200,
        )
        assert metrics.cpu_usage == 45.0
        assert metrics.ram_usage_gb == 12.0
        assert metrics.gpu_vram_gb == 6.0
        assert metrics.disk_io_read == 50.0
        assert metrics.disk_io_write == 30.0
        assert metrics.network_io == 1.0
        assert metrics.file_descriptors == 200

    def test_cpu_usage_boundary(self) -> None:
        metrics = ResourceMetrics(
            cpu_usage=100.0,
            ram_usage_gb=0.0,
            gpu_vram_gb=0.0,
            disk_io_read=0.0,
            disk_io_write=0.0,
            network_io=0.0,
            file_descriptors=0,
        )
        assert metrics.cpu_usage == 100.0

    def test_cpu_usage_above_100_raises(self) -> None:
        with pytest.raises(ValidationError):
            ResourceMetrics(
                cpu_usage=101.0,
                ram_usage_gb=0.0,
                gpu_vram_gb=0.0,
                disk_io_read=0.0,
                disk_io_write=0.0,
                network_io=0.0,
                file_descriptors=0,
            )


class TestEvalResult:
    """Test EvalResult Pydantic model."""

    def test_valid_test_result(self) -> None:
        result = EvalResult(
            test_id="TEST-001",
            status=EvalStatus.passed,
            duration=1.5,
            assertions=["assert1", "assert2"],
        )
        assert result.test_id == "TEST-001"
        assert result.status == EvalStatus.passed
        assert result.duration == 1.5
        assert len(result.assertions) == 2

    def test_default_assertions(self) -> None:
        result = EvalResult(
            test_id="TEST-002",
            status=EvalStatus.failed,
            duration=0.5,
        )
        assert result.assertions == []


class TestEvalSuite:
    """Test EvalSuite Pydantic model."""

    def test_valid_test_suite(self) -> None:
        result1 = EvalResult(test_id="T1", status=EvalStatus.passed, duration=0.5)
        result2 = EvalResult(test_id="T2", status=EvalStatus.failed, duration=0.3)
        suite = EvalSuite(
            suite_id="SUITE-001",
            name="Test Suite",
            tests=[result1, result2],
            total_duration=0.8,
            pass_rate=0.5,
        )
        assert suite.suite_id == "SUITE-001"
        assert suite.name == "Test Suite"
        assert len(suite.tests) == 2
        assert suite.pass_rate == 0.5

    def test_default_tests(self) -> None:
        suite = EvalSuite(
            suite_id="SUITE-002",
            name="Empty Suite",
            total_duration=0.0,
            pass_rate=0.0,
        )
        assert suite.tests == []


class TestNarrativeEvaluation:
    """Test NarrativeEvaluation Pydantic model."""

    def test_valid_narrative_evaluation(self) -> None:
        dialogue = CoherenceEvaluation(score=0.85, reasoning="test")
        consistency = ConsistencyEvaluation(score=0.90, reasoning="test")
        voice = VoiceAdherenceEvaluation(score=0.80, reasoning="test")
        world = WorldBuildingEvaluation(score=0.88, reasoning="test")
        temporal = TemporalLogicEvaluation(score=0.82, reasoning="test")

        narrative = NarrativeEvaluation(
            dialogue_coherence=dialogue,
            narrative_consistency=consistency,
            character_voice=voice,
            world_building=world,
            temporal_logic=temporal,
            overall_score=0.85,
        )
        assert narrative.dialogue_coherence.score == 0.85
        assert narrative.narrative_consistency.score == 0.90
        assert narrative.overall_score == 0.85


class TestEvaluationReport:
    """Test EvaluationReport Pydantic model."""

    def test_valid_evaluation_report(self) -> None:
        report_id = uuid.uuid4()
        timestamp = datetime.now()

        dialogue = CoherenceEvaluation(score=0.85, reasoning="test")
        consistency = ConsistencyEvaluation(score=0.90, reasoning="test")
        voice = VoiceAdherenceEvaluation(score=0.80, reasoning="test")
        world = WorldBuildingEvaluation(score=0.88, reasoning="test")
        temporal = TemporalLogicEvaluation(score=0.82, reasoning="test")

        narrative = NarrativeEvaluation(
            dialogue_coherence=dialogue,
            narrative_consistency=consistency,
            character_voice=voice,
            world_building=world,
            temporal_logic=temporal,
            overall_score=0.85,
        )

        oro = OROMetrics(
            precision=0.90,
            recall=0.88,
            f1_score=0.89,
            relation_accuracy=0.92,
            entity_accuracy=0.95,
        )

        latency = LatencyMetrics(p50=400.0, p95=800.0, p99=1200.0, max_latency=1500.0)

        resources = ResourceMetrics(
            cpu_usage=45.0,
            ram_usage_gb=12.0,
            gpu_vram_gb=6.0,
            disk_io_read=50.0,
            disk_io_write=30.0,
            network_io=1.0,
            file_descriptors=200,
        )

        report = EvaluationReport(
            report_id=report_id,
            timestamp=timestamp,
            narrative=narrative,
            oro_metrics=oro,
            latency=latency,
            resources=resources,
        )
        assert report.report_id == report_id
        assert report.timestamp == timestamp
        assert report.narrative.overall_score == 0.85


class TestNarrativeCoherenceEvaluatorInit:
    """Test NarrativeCoherenceEvaluator initialization."""

    def test_init_default(self) -> None:
        evaluator = NarrativeCoherenceEvaluator()
        assert evaluator._vector_store is None
        assert evaluator._judge_engine is None

    def test_init_with_custom_model_path(self) -> None:
        evaluator = NarrativeCoherenceEvaluator(judge_model_path="custom/path.gguf")
        assert evaluator._judge_model_path.name == "path.gguf"

    def test_init_with_vector_store(self) -> None:
        mock_store = MagicMock(spec="kernel_genesis.vectordb.VectorStore")
        evaluator = NarrativeCoherenceEvaluator(vector_store=mock_store)
        assert evaluator._vector_store is mock_store


class TestNarrativeCoherenceEvaluatorVariance:
    """Test NarrativeCoherenceEvaluator variance checking."""

    def test_check_variance_acceptable(self) -> None:
        evaluator = NarrativeCoherenceEvaluator()
        scores = [0.80, 0.82, 0.81]
        assert evaluator.check_variance(scores) is True

    def test_check_variance_unacceptable(self) -> None:
        evaluator = NarrativeCoherenceEvaluator()
        scores = [0.0, 1.0, 0.5]
        variance = statistics.variance(scores)
        assert variance > MAX_VARIANCE_THRESHOLD
        assert evaluator.check_variance(scores) is False

    def test_check_variance_single_score(self) -> None:
        evaluator = NarrativeCoherenceEvaluator()
        scores = [0.85]
        assert evaluator.check_variance(scores) is True

    def test_check_variance_two_scores(self) -> None:
        evaluator = NarrativeCoherenceEvaluator()
        scores = [0.80, 0.85]
        assert evaluator.check_variance(scores) is True


class TestNarrativeCoherenceEvaluatorDialogue:
    """Test NarrativeCoherenceEvaluator evaluate_dialogue."""

    def test_evaluate_dialogue_mocked(self) -> None:
        evaluator = NarrativeCoherenceEvaluator()
        mock_engine = MagicMock()
        mock_engine.generate.return_value = MagicMock(
            generated_text='{"score": 0.85, "reasoning": "Good coherence"}'
        )
        evaluator._judge_engine = mock_engine

        result = evaluator.evaluate_dialogue(
            dialogue="Hello traveler!",
            context={"player_input": "Hi there", "npc_persona": "Friendly NPC"},
        )

        assert isinstance(result, CoherenceEvaluation)
        assert 0.0 <= result.score <= 1.0
        assert mock_engine.generate.call_count == MULTI_PASS_COUNT

    def test_evaluate_dialogue_with_world_context(self) -> None:
        evaluator = NarrativeCoherenceEvaluator()
        mock_engine = MagicMock()
        mock_engine.generate.return_value = MagicMock(
            generated_text='{"score": 0.90, "reasoning": "Excellent"}'
        )
        evaluator._judge_engine = mock_engine

        result = evaluator.evaluate_dialogue(
            dialogue="The forest is dangerous at night.",
            context={
                "player_input": "What about the forest?",
                "world_context": "A dark forest",
                "conversation_history": "Previous talk",
                "npc_persona": "Wise guide",
            },
        )

        assert isinstance(result, CoherenceEvaluation)


class TestNarrativeCoherenceEvaluatorConsistency:
    """Test NarrativeCoherenceEvaluator evaluate_consistency."""

    def test_evaluate_consistency_mocked(self) -> None:
        evaluator = NarrativeCoherenceEvaluator()
        mock_engine = MagicMock()
        mock_engine.generate.return_value = MagicMock(
            generated_text='{"score": 0.88, "contradictions": [], "reasoning": "Consistent"}'
        )
        evaluator._judge_engine = mock_engine

        result = evaluator.evaluate_consistency(
            narrative="The king ruled for 20 years.",
            world_state={"ruler": "King Aldric", "years": 20},
        )

        assert isinstance(result, ConsistencyEvaluation)
        assert 0.0 <= result.score <= 1.0


class TestNarrativeCoherenceEvaluatorVoice:
    """Test NarrativeCoherenceEvaluator evaluate_voice."""

    def test_evaluate_voice_mocked(self) -> None:
        evaluator = NarrativeCoherenceEvaluator()
        mock_engine = MagicMock()
        mock_engine.generate.return_value = MagicMock(
            generated_text='{"score": 0.82, "violations": [], "reasoning": "Good voice"}'
        )
        evaluator._judge_engine = mock_engine

        result = evaluator.evaluate_voice(
            dialogue="Greetings, noble traveler.",
            persona={"name": "Butler", "formality": "high"},
        )

        assert isinstance(result, VoiceAdherenceEvaluation)
        assert 0.0 <= result.score <= 1.0


class TestNarrativeCoherenceEvaluatorWorldBuilding:
    """Test NarrativeCoherenceEvaluator evaluate_world_building."""

    def test_evaluate_world_building_mocked(self) -> None:
        evaluator = NarrativeCoherenceEvaluator()
        mock_engine = MagicMock()
        mock_engine.generate.return_value = MagicMock(
            generated_text='{"score": 0.91, "inconsistencies": [], "reasoning": "Accurate"}'
        )
        evaluator._judge_engine = mock_engine

        result = evaluator.evaluate_world_building(
            narrative="The Dragon Peaks tower over the eastern lands.",
            lore={"geography": "Dragon Peaks in the east"},
        )

        assert isinstance(result, WorldBuildingEvaluation)
        assert 0.0 <= result.score <= 1.0


class TestNarrativeCoherenceEvaluatorTemporal:
    """Test NarrativeCoherenceEvaluator evaluate_temporal."""

    def test_evaluate_temporal_mocked(self) -> None:
        evaluator = NarrativeCoherenceEvaluator()
        mock_engine = MagicMock()
        mock_engine.generate.return_value = MagicMock(
            generated_text='{"score": 0.87, "temporal_errors": [], "reasoning": "Logical"}'
        )
        evaluator._judge_engine = mock_engine

        result = evaluator.evaluate_temporal(
            events=[
                {"event": "Battle", "time": "1000"},
                {"event": "Victory", "time": "1001"},
            ]
        )

        assert isinstance(result, TemporalLogicEvaluation)
        assert 0.0 <= result.score <= 1.0


class TestNarrativeCoherenceEvaluatorAll:
    """Test NarrativeCoherenceEvaluator evaluate_all."""

    def test_evaluate_all_mocked(self) -> None:
        evaluator = NarrativeCoherenceEvaluator()
        mock_engine = MagicMock()
        mock_engine.generate.return_value = MagicMock(
            generated_text='{"score": 0.85, "reasoning": "Good"}'
        )
        evaluator._judge_engine = mock_engine

        result = evaluator.evaluate_all(
            dialogue="Welcome to our village!",
            context={
                "player_input": "Hello",
                "world_state": {"location": "village"},
                "persona": {"name": "Villager"},
                "lore": {"village": "Small settlement"},
                "events": [{"event": "arrival", "time": "1"}],
            },
        )

        assert isinstance(result, NarrativeEvaluation)
        assert 0.0 <= result.overall_score <= 1.0

    def test_evaluate_all_weighted_scoring(self) -> None:
        evaluator = NarrativeCoherenceEvaluator()
        mock_engine = MagicMock()
        mock_engine.generate.return_value = MagicMock(
            generated_text='{"score": 0.80, "reasoning": "Test"}'
        )
        evaluator._judge_engine = mock_engine

        result = evaluator.evaluate_all(
            dialogue="Test dialogue",
            context={},
        )

        expected_score = (
            0.80 * DIALOGUE_COHERENCE_WEIGHT
            + 0.80 * NARRATIVE_CONSISTENCY_WEIGHT
            + 0.80 * CHARACTER_VOICE_WEIGHT
            + 0.80 * WORLD_BUILDING_WEIGHT
            + 0.80 * TEMPORAL_LOGIC_WEIGHT
        )
        assert abs(result.overall_score - expected_score) < 0.01


class TestNarrativeCoherenceThresholds:
    """Test threshold constants."""

    def test_dialogue_coherence_threshold(self) -> None:
        assert DIALOGUE_COHERENCE_THRESHOLD == 0.80

    def test_narrative_consistency_threshold(self) -> None:
        assert NARRATIVE_CONSISTENCY_THRESHOLD == 0.85

    def test_character_voice_threshold(self) -> None:
        assert CHARACTER_VOICE_THRESHOLD == 0.80

    def test_world_building_threshold(self) -> None:
        assert WORLD_BUILDING_THRESHOLD == 0.85

    def test_temporal_logic_threshold(self) -> None:
        assert TEMPORAL_LOGIC_THRESHOLD == 0.80

    def test_overall_threshold(self) -> None:
        assert OVERALL_THRESHOLD == 0.85

    def test_weights_sum_to_one(self) -> None:
        total = (
            DIALOGUE_COHERENCE_WEIGHT
            + NARRATIVE_CONSISTENCY_WEIGHT
            + CHARACTER_VOICE_WEIGHT
            + WORLD_BUILDING_WEIGHT
            + TEMPORAL_LOGIC_WEIGHT
        )
        assert total == 1.0


class TestLatencyProfilerInit:
    """Test LatencyProfiler initialization."""

    def test_init(self) -> None:
        profiler = LatencyProfiler()
        assert profiler._latencies == {}
        assert profiler._active_timers == {}
        assert profiler._timer_counter == 0


class TestLatencyProfilerTimer:
    """Test LatencyProfiler start_timer and stop_timer."""

    def test_start_timer_returns_id(self) -> None:
        profiler = LatencyProfiler()
        timer_id = profiler.start_timer("test_op")
        assert timer_id == "test_op_0"

    def test_start_timer_increments_counter(self) -> None:
        profiler = LatencyProfiler()
        profiler.start_timer("op1")
        profiler.start_timer("op2")
        assert profiler._timer_counter == 2

    def test_stop_timer_returns_duration(self) -> None:
        profiler = LatencyProfiler()
        timer_id = profiler.start_timer("test_op")
        time.sleep(0.01)
        duration = profiler.stop_timer(timer_id)
        assert duration >= 10.0

    def test_stop_timer_removes_from_active(self) -> None:
        profiler = LatencyProfiler()
        timer_id = profiler.start_timer("test_op")
        profiler.stop_timer(timer_id)
        assert timer_id not in profiler._active_timers

    def test_stop_timer_invalid_raises(self) -> None:
        profiler = LatencyProfiler()
        with pytest.raises(KeyError):
            profiler.stop_timer("invalid_id")


class TestLatencyProfilerRecord:
    """Test LatencyProfiler record_latency and get_metrics."""

    def test_record_latency(self) -> None:
        profiler = LatencyProfiler()
        profiler.record_latency("test_op", 100.0)
        profiler.record_latency("test_op", 200.0)
        assert len(profiler._latencies["test_op"]) == 2

    def test_get_metrics_empty(self) -> None:
        profiler = LatencyProfiler()
        metrics = profiler.get_metrics("nonexistent")
        assert metrics.p50 == 0.0
        assert metrics.p95 == 0.0
        assert metrics.p99 == 0.0
        assert metrics.max_latency == 0.0

    def test_get_metrics_single_value(self) -> None:
        profiler = LatencyProfiler()
        profiler.record_latency("test_op", 100.0)
        metrics = profiler.get_metrics("test_op")
        assert metrics.p50 == 100.0
        assert metrics.p95 == 100.0
        assert metrics.p99 == 100.0
        assert metrics.max_latency == 100.0

    def test_get_metrics_percentiles(self) -> None:
        profiler = LatencyProfiler()
        for i in range(1, 101):
            profiler.record_latency("test_op", float(i))
        metrics = profiler.get_metrics("test_op")
        assert metrics.p50 >= 49.0
        assert metrics.p95 >= 94.0
        assert metrics.p99 >= 98.0
        assert metrics.max_latency == 100.0

    def test_get_all_metrics(self) -> None:
        profiler = LatencyProfiler()
        profiler.record_latency("op1", 100.0)
        profiler.record_latency("op2", 200.0)
        all_metrics = profiler.get_all_metrics()
        assert "op1" in all_metrics
        assert "op2" in all_metrics


class TestLatencyProfilerRegression:
    """Test LatencyProfiler check_regression."""

    def test_check_regression_no_regression(self) -> None:
        profiler = LatencyProfiler()
        for i in range(10):
            profiler.record_latency("test_op", 100.0)
        baseline = LatencyMetrics(p50=80.0, p95=100.0, p99=120.0, max_latency=150.0)
        assert profiler.check_regression("test_op", baseline) is False

    def test_check_regression_detected(self) -> None:
        profiler = LatencyProfiler()
        for i in range(10):
            profiler.record_latency("test_op", 200.0)
        baseline = LatencyMetrics(p50=80.0, p95=100.0, p99=120.0, max_latency=150.0)
        assert profiler.check_regression("test_op", baseline) is True

    def test_check_regression_empty_data(self) -> None:
        profiler = LatencyProfiler()
        baseline = LatencyMetrics(p50=80.0, p95=100.0, p99=120.0, max_latency=150.0)
        assert profiler.check_regression("nonexistent", baseline) is False


class TestLatencyProfilerReset:
    """Test LatencyProfiler reset."""

    def test_reset_clears_latencies(self) -> None:
        profiler = LatencyProfiler()
        profiler.record_latency("test_op", 100.0)
        profiler.reset()
        assert profiler._latencies == {}

    def test_reset_clears_timers(self) -> None:
        profiler = LatencyProfiler()
        profiler.start_timer("test_op")
        profiler.reset()
        assert profiler._active_timers == {}

    def test_reset_resets_counter(self) -> None:
        profiler = LatencyProfiler()
        profiler.start_timer("test_op")
        profiler.reset()
        assert profiler._timer_counter == 0


class TestLatencyProfilerResources:
    """Test LatencyProfiler get_resource_metrics."""

    def test_get_resource_metrics(self) -> None:
        profiler = LatencyProfiler()
        metrics = profiler.get_resource_metrics()
        assert isinstance(metrics, ResourceMetrics)
        assert 0.0 <= metrics.cpu_usage <= 100.0
        assert metrics.ram_usage_gb >= 0.0
        assert metrics.gpu_vram_gb >= 0.0
        assert metrics.disk_io_read >= 0.0
        assert metrics.disk_io_write >= 0.0
        assert metrics.network_io >= 0.0
        assert metrics.file_descriptors >= 0


class TestLatencyProfilerMonitoring:
    """Test LatencyProfiler background monitoring."""

    def test_start_stop_monitoring(self) -> None:
        profiler = LatencyProfiler()
        profiler.start_monitoring(interval_ms=50)
        assert profiler._monitoring is True
        assert profiler._monitor_thread is not None
        profiler.stop_monitoring()
        assert profiler._monitoring is False

    def test_monitoring_collects_samples(self) -> None:
        profiler = LatencyProfiler()
        profiler.start_monitoring(interval_ms=10)
        time.sleep(0.05)
        profiler.stop_monitoring()
        assert len(profiler._resource_samples) > 0


class TestProfileSyncDecorator:
    """Test profile_sync decorator."""

    def test_profile_sync_decorator(self) -> None:
        profiler = LatencyProfiler()

        @profile_sync(profiler, "test_operation")
        def test_function() -> str:
            time.sleep(0.01)
            return "result"

        result = test_function()
        assert result == "result"
        metrics = profiler.get_metrics("test_operation")
        assert metrics.p50 >= 10.0

    def test_profile_sync_decorator_with_exception(self) -> None:
        profiler = LatencyProfiler()

        @profile_sync(profiler, "failing_operation")
        def failing_function() -> None:
            raise ValueError("Test error")

        with pytest.raises(ValueError):
            failing_function()
        metrics = profiler.get_metrics("failing_operation")
        assert metrics.max_latency > 0


class TestProfileAsyncDecorator:
    """Test profile_async decorator."""

    def test_profile_async_decorator(self) -> None:
        profiler = LatencyProfiler()

        @profile_async(profiler, "async_operation")
        async def async_function() -> str:
            await asyncio.sleep(0.01)
            return "async_result"

        result = asyncio.run(async_function())
        assert result == "async_result"
        metrics = profiler.get_metrics("async_operation")
        assert metrics.p50 >= 10.0

    def test_profile_async_decorator_with_exception(self) -> None:
        profiler = LatencyProfiler()

        @profile_async(profiler, "failing_async")
        async def failing_async() -> None:
            await asyncio.sleep(0.001)
            raise RuntimeError("Async error")

        async def run_test() -> None:
            with pytest.raises(RuntimeError):
                await failing_async()

        asyncio.run(run_test())
        metrics = profiler.get_metrics("failing_async")
        assert metrics.max_latency > 0


class TestLatencyTargets:
    """Test latency targets per TDD-5-Eval.md."""

    def test_dialogue_p95_target(self) -> None:
        profiler = LatencyProfiler()
        for _ in range(100):
            profiler.record_latency("dialogue", 1200.0)
        metrics = profiler.get_metrics("dialogue")
        assert metrics.p95 < 1500.0

    def test_llm_p95_target(self) -> None:
        profiler = LatencyProfiler()
        for _ in range(100):
            profiler.record_latency("llm_inference", 700.0)
        metrics = profiler.get_metrics("llm_inference")
        assert metrics.p95 < 800.0


class TestQualityTargets:
    """Test quality targets per TDD-5-Eval.md."""

    def test_overall_coherence_target(self) -> None:
        assert OVERALL_THRESHOLD >= 0.85

    def test_coherence_evaluation_passes_threshold(self) -> None:
        evaluation = CoherenceEvaluation(
            score=0.86,
            reasoning="Meets threshold",
        )
        assert evaluation.score >= OVERALL_THRESHOLD
