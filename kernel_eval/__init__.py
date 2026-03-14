# kernel_eval/__init__.py
# Evaluation & Profiling Framework for The World Kernel.
"""Evaluation & Profiling Framework module."""

from kernel_eval.coherence import NarrativeCoherenceEvaluator
from kernel_eval.profiler import LatencyProfiler, profile_async, profile_sync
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

__all__ = [
    "CoherenceEvaluation",
    "ConsistencyEvaluation",
    "EvaluationDimension",
    "EvaluationReport",
    "LatencyMetrics",
    "LatencyProfiler",
    "NarrativeCoherenceEvaluator",
    "NarrativeEvaluation",
    "OROMetrics",
    "ResourceMetrics",
    "TemporalLogicEvaluation",
    "EvalResult",
    "EvalStatus",
    "EvalSuite",
    "VoiceAdherenceEvaluation",
    "WorldBuildingEvaluation",
    "profile_async",
    "profile_sync",
]
