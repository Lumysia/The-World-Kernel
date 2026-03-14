# kernel_eval/schemas.py
# Pydantic v2 models for Evaluation & Profiling Framework.
# Models match TDD-5-Eval.md specifications exactly.
"""Pydantic models for Evaluation & Profiling Framework."""

from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class EvalStatus(str, Enum):
    """Evaluation test execution status types."""

    passed = "passed"
    failed = "failed"
    skipped = "skipped"
    error = "error"


class EvaluationDimension(str, Enum):
    """Narrative evaluation dimension types."""

    dialogue_coherence = "dialogue_coherence"
    narrative_consistency = "narrative_consistency"
    character_voice = "character_voice"
    world_building = "world_building"
    temporal_logic = "temporal_logic"


class CoherenceEvaluation(BaseModel):
    """Dialogue coherence evaluation result."""

    model_config = ConfigDict(from_attributes=True)

    score: float = Field(..., ge=0.0, le=1.0)
    reasoning: str


class ConsistencyEvaluation(BaseModel):
    """Narrative consistency evaluation result."""

    model_config = ConfigDict(from_attributes=True)

    score: float = Field(..., ge=0.0, le=1.0)
    contradictions: list[str] = Field(default_factory=list)
    reasoning: str


class VoiceAdherenceEvaluation(BaseModel):
    """Character voice adherence evaluation result."""

    model_config = ConfigDict(from_attributes=True)

    score: float = Field(..., ge=0.0, le=1.0)
    violations: list[str] = Field(default_factory=list)
    reasoning: str


class WorldBuildingEvaluation(BaseModel):
    """World-building consistency evaluation result."""

    model_config = ConfigDict(from_attributes=True)

    score: float = Field(..., ge=0.0, le=1.0)
    inconsistencies: list[str] = Field(default_factory=list)
    reasoning: str


class TemporalLogicEvaluation(BaseModel):
    """Temporal logic evaluation result."""

    model_config = ConfigDict(from_attributes=True)

    score: float = Field(..., ge=0.0, le=1.0)
    temporal_errors: list[str] = Field(default_factory=list)
    reasoning: str


class OROMetrics(BaseModel):
    """O-R-O predicate extraction metrics."""

    model_config = ConfigDict(from_attributes=True)

    precision: float = Field(..., ge=0.0, le=1.0)
    recall: float = Field(..., ge=0.0, le=1.0)
    f1_score: float = Field(..., ge=0.0, le=1.0)
    relation_accuracy: float = Field(..., ge=0.0, le=1.0)
    entity_accuracy: float = Field(..., ge=0.0, le=1.0)


class LatencyMetrics(BaseModel):
    """Latency percentile metrics."""

    model_config = ConfigDict(from_attributes=True)

    p50: float = Field(..., ge=0.0)
    p95: float = Field(..., ge=0.0)
    p99: float = Field(..., ge=0.0)
    max_latency: float = Field(..., ge=0.0)


class ResourceMetrics(BaseModel):
    """Resource utilization metrics."""

    model_config = ConfigDict(from_attributes=True)

    cpu_usage: float = Field(..., ge=0.0, le=100.0)
    ram_usage_gb: float = Field(..., ge=0.0)
    gpu_vram_gb: float = Field(..., ge=0.0)
    disk_io_read: float = Field(..., ge=0.0)
    disk_io_write: float = Field(..., ge=0.0)
    network_io: float = Field(..., ge=0.0)
    file_descriptors: int = Field(..., ge=0)


class EvalResult(BaseModel):
    """Individual evaluation test execution result."""

    model_config = ConfigDict(from_attributes=True)

    test_id: str
    status: EvalStatus
    duration: float = Field(..., ge=0.0)
    assertions: list[str] = Field(default_factory=list)


class EvalSuite(BaseModel):
    """Evaluation test suite execution summary."""

    model_config = ConfigDict(from_attributes=True)

    suite_id: str
    name: str
    tests: list[EvalResult] = Field(default_factory=list)
    total_duration: float = Field(..., ge=0.0)
    pass_rate: float = Field(..., ge=0.0, le=1.0)


class NarrativeEvaluation(BaseModel):
    """Complete narrative evaluation across all dimensions."""

    model_config = ConfigDict(from_attributes=True)

    dialogue_coherence: CoherenceEvaluation
    narrative_consistency: ConsistencyEvaluation
    character_voice: VoiceAdherenceEvaluation
    world_building: WorldBuildingEvaluation
    temporal_logic: TemporalLogicEvaluation
    overall_score: float = Field(..., ge=0.0, le=1.0)


class EvaluationReport(BaseModel):
    """Complete evaluation report with all metrics."""

    model_config = ConfigDict(from_attributes=True)

    report_id: UUID
    timestamp: datetime
    narrative: NarrativeEvaluation
    oro_metrics: OROMetrics
    latency: LatencyMetrics
    resources: ResourceMetrics
