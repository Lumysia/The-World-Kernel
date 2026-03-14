# kernel_eval/coherence.py
# Narrative Coherence Evaluator implementing LLM-as-Judge pattern.
# Multi-pass evaluation with variance checking per TDD-5-Eval.md Section 3.

from __future__ import annotations

import json
import statistics
import uuid
from pathlib import Path
from typing import Any

from kernel_api.config import load_eval_config
from kernel_eval.schemas import (
    CoherenceEvaluation,
    ConsistencyEvaluation,
    NarrativeEvaluation,
    TemporalLogicEvaluation,
    VoiceAdherenceEvaluation,
    WorldBuildingEvaluation,
)
from kernel_genesis.inference import LLMEngine, ModelConfig
from kernel_genesis.schemas import InferenceRequest
from kernel_genesis.vectordb import VectorStore


DIALOGUE_COHERENCE_WEIGHT = 0.25
NARRATIVE_CONSISTENCY_WEIGHT = 0.20
CHARACTER_VOICE_WEIGHT = 0.20
WORLD_BUILDING_WEIGHT = 0.20
TEMPORAL_LOGIC_WEIGHT = 0.15

DIALOGUE_COHERENCE_THRESHOLD = 0.80
NARRATIVE_CONSISTENCY_THRESHOLD = 0.85
CHARACTER_VOICE_THRESHOLD = 0.80
WORLD_BUILDING_THRESHOLD = 0.85
TEMPORAL_LOGIC_THRESHOLD = 0.80
OVERALL_THRESHOLD = 0.85

_eval_config = load_eval_config()
MAX_VARIANCE_THRESHOLD = _eval_config.max_variance_threshold
MULTI_PASS_COUNT = _eval_config.multi_pass_count


class NarrativeCoherenceEvaluator:
    """LLM-as-Judge evaluator for narrative coherence validation."""

    def __init__(
        self,
        judge_model_path: str | None = None,
        vector_store: VectorStore | None = None,
    ) -> None:
        self._vector_store = vector_store
        self._judge_engine: LLMEngine | None = None
        self._config = load_eval_config()
        self._judge_model_path = (
            Path(judge_model_path)
            if judge_model_path
            else self._config.judge_model_path
        )

    def _get_judge_engine(self) -> LLMEngine:
        if self._judge_engine is None:
            config = ModelConfig(
                model_path=self._judge_model_path,
                quantization="Q4_K_M",
            )
            self._judge_engine = LLMEngine(primary_config=config)
        return self._judge_engine

    def _assemble_context(self, context: dict[str, Any]) -> str:
        parts: list[str] = []
        if "world_context" in context:
            parts.append(f"World Context: {context['world_context']}")
        if "conversation_history" in context:
            parts.append(f"Conversation History: {context['conversation_history']}")
        if "npc_persona" in context:
            parts.append(f"NPC Persona: {context['npc_persona']}")
        if "world_state" in context:
            parts.append(f"World State: {context['world_state']}")
        if "established_facts" in context:
            parts.append(f"Established Facts: {context['established_facts']}")
        if "recent_events" in context:
            parts.append(f"Recent Events: {context['recent_events']}")
        return "\n".join(parts)

    def _retrieve_relevant_context(self, query: str, collection: str) -> str:
        if self._vector_store is None:
            return ""
        results = self._vector_store.query(
            collection=collection,
            query_text=query,
            n_results=3,
        )
        return "\n".join([r.get("document", "") for r in results])

    def _parse_evaluation_response(self, response: str) -> dict[str, Any]:
        try:
            start = response.find("{")
            end = response.rfind("}") + 1
            if start != -1 and end > start:
                json_str = response[start:end]
                return json.loads(json_str)
        except json.JSONDecodeError:
            pass
        return {"score": 0.5, "reasoning": response}

    def _run_multi_pass_evaluation(
        self, system_prompt: str, evaluation_prompt: str
    ) -> list[float]:
        engine = self._get_judge_engine()
        scores: list[float] = []
        for _ in range(self._config.multi_pass_count):
            full_prompt = f"{system_prompt}\n\n{evaluation_prompt}"
            request = InferenceRequest(
                prompt=full_prompt,
                max_tokens=256,
                temperature=0.1,
                request_id=str(uuid.uuid4()),
            )
            response = engine.generate(request)
            result = self._parse_evaluation_response(response.generated_text)
            scores.append(float(result.get("score", 0.5)))
        return scores

    def check_variance(self, scores: list[float]) -> bool:
        if len(scores) < 2:
            return True
        variance = statistics.variance(scores)
        return variance <= self._config.max_variance_threshold

    def evaluate_dialogue(
        self, dialogue: str, context: dict[str, Any]
    ) -> CoherenceEvaluation:
        assembled_context = self._assemble_context(context)
        world_bible = self._retrieve_relevant_context(dialogue, "world_lore")

        system_prompt = (
            "You are an expert narrative evaluator. "
            "Score dialogue coherence on a 0-1 scale where 1 is perfectly coherent."
        )
        evaluation_prompt = (
            f"{assembled_context}\n"
            f"World Bible: {world_bible}\n\n"
            f"Evaluate the following NPC response for dialogue coherence:\n\n"
            f"Player Input: {context.get('player_input', '')}\n"
            f"NPC Response: {dialogue}\n\n"
            f"Score from 0-1 based on:\n"
            f"- Logical flow from player input\n"
            f"- No contradictions with conversation history\n"
            f"- Appropriate for NPC persona\n\n"
            f"Output format: {{'score': float, 'reasoning': string}}"
        )

        scores = self._run_multi_pass_evaluation(system_prompt, evaluation_prompt)
        final_score = statistics.mean(scores)

        return CoherenceEvaluation(
            score=final_score,
            reasoning=f"Multi-pass evaluation with {len(scores)} passes",
        )

    def evaluate_consistency(
        self, narrative: str, world_state: dict[str, Any]
    ) -> ConsistencyEvaluation:
        system_prompt = (
            "You are an expert narrative evaluator. "
            "Score narrative consistency on a 0-1 scale where 1 is perfectly consistent."
        )
        evaluation_prompt = (
            f"World State: {json.dumps(world_state, default=str)}\n\n"
            f"Evaluate the following narrative content for consistency:\n\n"
            f"Content: {narrative}\n\n"
            f"Verify:\n"
            f"- No contradictions with established facts\n"
            f"- Events follow logical causality\n"
            f"- Character behaviors are consistent\n\n"
            f"Output format: {{'score': float, 'contradictions': list, 'reasoning': string}}"
        )

        scores = self._run_multi_pass_evaluation(system_prompt, evaluation_prompt)
        final_score = statistics.mean(scores)

        return ConsistencyEvaluation(
            score=final_score,
            contradictions=[],
            reasoning=f"Multi-pass evaluation with {len(scores)} passes",
        )

    def evaluate_voice(
        self, dialogue: str, persona: dict[str, Any]
    ) -> VoiceAdherenceEvaluation:
        system_prompt = (
            "You are an expert character voice evaluator. "
            "Score adherence on a 0-1 scale where 1 is perfect adherence."
        )
        evaluation_prompt = (
            f"NPC Profile: {json.dumps(persona, default=str)}\n\n"
            f"Evaluate the following dialogue for character voice adherence:\n\n"
            f"NPC Dialogue: {dialogue}\n\n"
            f"Check:\n"
            f"- Speech pattern consistency\n"
            f"- Vocabulary appropriateness\n"
            f"- Personality alignment\n\n"
            f"Output format: {{'score': float, 'violations': list, 'reasoning': string}}"
        )

        scores = self._run_multi_pass_evaluation(system_prompt, evaluation_prompt)
        final_score = statistics.mean(scores)

        return VoiceAdherenceEvaluation(
            score=final_score,
            violations=[],
            reasoning=f"Multi-pass evaluation with {len(scores)} passes",
        )

    def evaluate_world_building(
        self, narrative: str, lore: dict[str, Any]
    ) -> WorldBuildingEvaluation:
        system_prompt = (
            "You are an expert world-building evaluator. "
            "Score consistency on a 0-1 scale where 1 is perfectly consistent."
        )
        evaluation_prompt = (
            f"World Bible: {json.dumps(lore, default=str)}\n\n"
            f"Evaluate the following content for world-building consistency:\n\n"
            f"Content: {narrative}\n\n"
            f"Verify:\n"
            f"- Faction behavior alignment\n"
            f"- Geographic accuracy\n"
            f"- Lore reference correctness\n\n"
            f"Output format: {{'score': float, 'inconsistencies': list, 'reasoning': string}}"
        )

        scores = self._run_multi_pass_evaluation(system_prompt, evaluation_prompt)
        final_score = statistics.mean(scores)

        return WorldBuildingEvaluation(
            score=final_score,
            inconsistencies=[],
            reasoning=f"Multi-pass evaluation with {len(scores)} passes",
        )

    def evaluate_temporal(
        self, events: list[dict[str, Any]]
    ) -> TemporalLogicEvaluation:
        system_prompt = (
            "You are an expert temporal logic evaluator. "
            "Score temporal consistency on a 0-1 scale where 1 is perfectly logical."
        )
        evaluation_prompt = (
            f"Event Timeline: {json.dumps(events, default=str)}\n\n"
            f"Evaluate the following content for temporal logic:\n\n"
            f"Check:\n"
            f"- Event ordering is logical\n"
            f"- No anachronisms\n"
            f"- Causal chains are valid\n\n"
            f"Output format: {{'score': float, 'temporal_errors': list, 'reasoning': string}}"
        )

        scores = self._run_multi_pass_evaluation(system_prompt, evaluation_prompt)
        final_score = statistics.mean(scores)

        return TemporalLogicEvaluation(
            score=final_score,
            temporal_errors=[],
            reasoning=f"Multi-pass evaluation with {len(scores)} passes",
        )

    def evaluate_all(
        self, dialogue: str, context: dict[str, Any]
    ) -> NarrativeEvaluation:
        dialogue_eval = self.evaluate_dialogue(dialogue, context)
        consistency_eval = self.evaluate_consistency(
            dialogue, context.get("world_state", {})
        )
        voice_eval = self.evaluate_voice(dialogue, context.get("persona", {}))
        world_eval = self.evaluate_world_building(dialogue, context.get("lore", {}))
        temporal_eval = self.evaluate_temporal(context.get("events", []))

        overall_score = (
            dialogue_eval.score * DIALOGUE_COHERENCE_WEIGHT
            + consistency_eval.score * NARRATIVE_CONSISTENCY_WEIGHT
            + voice_eval.score * CHARACTER_VOICE_WEIGHT
            + world_eval.score * WORLD_BUILDING_WEIGHT
            + temporal_eval.score * TEMPORAL_LOGIC_WEIGHT
        )

        return NarrativeEvaluation(
            dialogue_coherence=dialogue_eval,
            narrative_consistency=consistency_eval,
            character_voice=voice_eval,
            world_building=world_eval,
            temporal_logic=temporal_eval,
            overall_score=overall_score,
        )
