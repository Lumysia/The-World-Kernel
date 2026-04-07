"""Deterministic local inference adapters for the MVP.

The default adapter is a repeatable stub that derives
grounded NPC recommendations from snapshot facts.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib import import_module
import json
import os
import re
from typing import Any
from typing import Callable
from typing import Mapping
from typing import Protocol
from typing import TypedDict
from typing import cast

from world_kernel.constants import DEFAULT_INFERENCE_PROVIDER
from world_kernel.constants import DEFAULT_LITELLM_MODEL
from world_kernel.constants import ENV_INFERENCE_MODEL
from world_kernel.constants import ENV_INFERENCE_PROVIDER
from world_kernel.constants import EFFECT_TYPE_MEMORY_HINT
from world_kernel.constants import EFFECT_TYPE_PROPOSAL
from world_kernel.constants import INFERENCE_MODE_LITELLM
from world_kernel.constants import INFERENCE_MODE_STUB
from world_kernel.constants import INFERENCE_PROVIDER_LITELLM
from world_kernel.constants import NPC_STATE_RELATIONSHIP_STANCE_WARY
from world_kernel.constants import NPC_STATE_RELATIONSHIP_TARGET_PLAYER
from world_kernel.constants import NPC_STATE_TRUST_GUARDED
from world_kernel.constants import REACTION_INTENT_ACCEPT_WITH_CONSTRAINT
from world_kernel.constants import REACTION_INTENT_ANSWER
from world_kernel.constants import REACTION_INTENT_ASK_CLARIFICATION
from world_kernel.constants import REACTION_INTENT_DECLINE
from world_kernel.constants import SCENE_RELATION_LOCATED_IN
from world_kernel.constants import SCENE_RELATION_RELEVANT_TO
from world_kernel.constants import SCENE_RELATION_REQUESTS
from world_kernel.domain import InteractionRequest
from world_kernel.domain import InteractionResponseCandidate
from world_kernel.domain import NPCProfile
from world_kernel.domain import NPCState
from world_kernel.domain import SceneExtraction
from world_kernel.domain import SceneTriple
from world_kernel.domain import SuggestedEffect
from world_kernel.domain import WorldState
from world_kernel.validation import ValidationError
from world_kernel.validation import validate_response


@dataclass(frozen=True)
class InferenceResult:
    candidate: InteractionResponseCandidate
    inference_mode: str


class InferenceAdapter(Protocol):
    def generate(
        self,
        request: InteractionRequest,
        profile: NPCProfile,
        npc_state: NPCState,
        world_state: WorldState | tuple[str, ...] = WorldState(),
        memory_summaries: tuple[str, ...] = (),
        chronicle_summaries: tuple[str, ...] = (),
    ) -> InferenceResult: ...


@dataclass(frozen=True)
class InferenceConfig:
    provider: str = DEFAULT_INFERENCE_PROVIDER
    model: str = ""

    @classmethod
    def from_env(cls, environment: Mapping[str, str] | None = None) -> InferenceConfig:
        source = os.environ if environment is None else environment
        provider = source.get(ENV_INFERENCE_PROVIDER, DEFAULT_INFERENCE_PROVIDER)
        model = source.get(ENV_INFERENCE_MODEL, "")
        return cls(provider=provider.strip().lower(), model=model.strip())

    @property
    def litellm_enabled(self) -> bool:
        return self.provider == INFERENCE_PROVIDER_LITELLM and bool(self.model)


class LiteLLMConfigurationError(RuntimeError):
    pass


class LiteLLMInferenceError(RuntimeError):
    pass


class LiteLLMPayload(TypedDict):
    utterance: str
    reaction_intent: str
    consistency_notes: tuple[str, ...]


class DeterministicStubInference:
    def generate(
        self,
        request: InteractionRequest,
        profile: NPCProfile,
        npc_state: NPCState,
        world_state: WorldState | tuple[str, ...] = WorldState(),
        memory_summaries: tuple[str, ...] = (),
        chronicle_summaries: tuple[str, ...] = (),
    ) -> InferenceResult:
        if not isinstance(world_state, WorldState):
            chronicle_summaries = memory_summaries
            memory_summaries = world_state
            world_state = WorldState()
        grounding_refs = _select_grounding_refs(
            request, profile, npc_state, world_state
        )
        utterance, reaction_intent, consistency_notes = _build_response_parts(
            request=request,
            profile=profile,
            npc_state=npc_state,
            world_state=world_state,
            memory_summaries=memory_summaries,
            chronicle_summaries=chronicle_summaries,
            grounding_refs=grounding_refs,
        )
        suggested_effects = _build_suggested_effects(
            request, memory_summaries, chronicle_summaries
        )
        scene_extraction = _extract_scene(request)
        candidate = InteractionResponseCandidate(
            utterance=utterance,
            reaction_intent=reaction_intent,
            suggested_state_effects=suggested_effects,
            grounding_refs=grounding_refs,
            consistency_notes=consistency_notes,
            fallback_used=True,
            scene_extraction=scene_extraction,
        )
        return InferenceResult(candidate=candidate, inference_mode=INFERENCE_MODE_STUB)


class LiteLLMInference:
    def __init__(
        self,
        model: str = DEFAULT_LITELLM_MODEL,
        completion_fn: Callable[..., Any] | None = None,
    ) -> None:
        normalized_model = model.strip()
        if not normalized_model:
            raise LiteLLMConfigurationError("LiteLLM model must be configured")
        if completion_fn is None:
            try:
                litellm_module = import_module("litellm")
            except ImportError as error:
                raise LiteLLMConfigurationError("LiteLLM is not available") from error
            try:
                setattr(litellm_module, "suppress_debug_info", True)
            except Exception:
                pass
            try:
                setattr(litellm_module, "set_verbose", False)
            except Exception:
                pass
            try:
                setattr(litellm_module, "drop_params", True)
            except Exception:
                pass
            completion_fn = cast(
                Callable[..., Any], getattr(litellm_module, "completion")
            )
        self.model = normalized_model
        self._completion_fn = completion_fn

    def generate(
        self,
        request: InteractionRequest,
        profile: NPCProfile,
        npc_state: NPCState,
        world_state: WorldState | tuple[str, ...] = WorldState(),
        memory_summaries: tuple[str, ...] = (),
        chronicle_summaries: tuple[str, ...] = (),
    ) -> InferenceResult:
        if not isinstance(world_state, WorldState):
            chronicle_summaries = memory_summaries
            memory_summaries = world_state
            world_state = WorldState()
        grounding_refs = _select_grounding_refs(
            request, profile, npc_state, world_state
        )
        suggested_effects = _build_suggested_effects(
            request, memory_summaries, chronicle_summaries
        )
        scene_extraction = _extract_scene(request)
        try:
            response = self._completion_fn(
                model=self.model,
                temperature=0.3,
                max_tokens=400,
                thinking={"type": "disabled"},
                messages=_build_litellm_messages(
                    request=request,
                    profile=profile,
                    npc_state=npc_state,
                    world_state=world_state,
                    memory_summaries=memory_summaries,
                    chronicle_summaries=chronicle_summaries,
                    grounding_refs=grounding_refs,
                ),
            )
            payload = _parse_litellm_payload(_extract_litellm_content(response))
            candidate = InteractionResponseCandidate(
                utterance=payload["utterance"],
                reaction_intent=payload["reaction_intent"],
                suggested_state_effects=suggested_effects,
                grounding_refs=grounding_refs,
                consistency_notes=payload["consistency_notes"],
                fallback_used=False,
                scene_extraction=scene_extraction,
            )
            validate_response(request, candidate)
        except ValidationError as error:
            raise LiteLLMInferenceError(str(error)) from error
        except LiteLLMInferenceError:
            raise
        except Exception as error:
            raise LiteLLMInferenceError(str(error)) from error
        return InferenceResult(
            candidate=candidate, inference_mode=INFERENCE_MODE_LITELLM
        )


class PrimaryFallbackInference:
    def __init__(
        self,
        primary: InferenceAdapter,
        fallback: InferenceAdapter | None = None,
    ) -> None:
        self.primary = primary
        self.fallback = DeterministicStubInference() if fallback is None else fallback

    def generate(
        self,
        request: InteractionRequest,
        profile: NPCProfile,
        npc_state: NPCState,
        world_state: WorldState | tuple[str, ...] = WorldState(),
        memory_summaries: tuple[str, ...] = (),
        chronicle_summaries: tuple[str, ...] = (),
    ) -> InferenceResult:
        try:
            return self.primary.generate(
                request=request,
                profile=profile,
                npc_state=npc_state,
                world_state=world_state,
                memory_summaries=memory_summaries,
                chronicle_summaries=chronicle_summaries,
            )
        except Exception as _e:
            import sys

            print(f"[LiteLLM fallback] {type(_e).__name__}: {_e}", file=sys.stderr)
            return self.fallback.generate(
                request=request,
                profile=profile,
                npc_state=npc_state,
                world_state=world_state,
                memory_summaries=memory_summaries,
                chronicle_summaries=chronicle_summaries,
            )


def build_inference_adapter(
    config: InferenceConfig | None = None,
    completion_fn: Callable[..., Any] | None = None,
) -> InferenceAdapter:
    resolved_config = config or InferenceConfig.from_env()
    fallback = DeterministicStubInference()
    if not resolved_config.litellm_enabled:
        return fallback
    try:
        primary = LiteLLMInference(
            model=resolved_config.model,
            completion_fn=completion_fn,
        )
    except LiteLLMConfigurationError:
        return fallback
    return PrimaryFallbackInference(primary=primary, fallback=fallback)


def _build_litellm_messages(
    request: InteractionRequest,
    profile: NPCProfile,
    npc_state: NPCState,
    world_state: WorldState,
    memory_summaries: tuple[str, ...],
    chronicle_summaries: tuple[str, ...],
    grounding_refs: tuple[str, ...],
) -> list[dict[str, str]]:
    system_prompt = (
        "You generate a grounded NPC response candidate for a strict game kernel. "
        "Return JSON only with keys utterance, reaction_intent, consistency_notes. "
        "Use one of: answer, ask_clarification, accept, decline, accept_with_constraint, redirect. "
        "Do not claim authoritative world changes. Keep the response concise and grounded in supplied facts."
    )
    recent_history = [
        {"speaker": turn.speaker, "content": turn.content}
        for turn in request.recent_history
    ]
    user_payload: dict[str, Any] = {
        "request": {
            "request_id": request.request_id,
            "scene_id": request.scene_id,
            "action_type": request.player_action.action_type,
            "player_utterance": request.player_action.utterance,
            "addressed_npc_id": request.addressed_npc_id,
        },
        "profile": {
            "npc_id": profile.npc_id,
            "persona_summary": profile.persona_summary,
            "behavior_constraints": list(profile.behavior_constraints),
            "speaking_style_tags": list(profile.speaking_style_tags),
        },
        "npc_state": npc_state.to_dict(),
        "world_state": world_state.to_dict(),
        "memory_summaries": list(memory_summaries),
        "chronicle_summaries": list(chronicle_summaries),
        "grounding_refs": list(grounding_refs),
        "recent_history": recent_history,
    }
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": json.dumps(user_payload)},
    ]


def _extract_litellm_content(response: Any) -> str:
    if isinstance(response, dict):
        response_dict = cast(dict[str, Any], response)
        choices = cast(list[dict[str, Any]], response_dict.get("choices", []))
        if not choices:
            raise LiteLLMInferenceError("LiteLLM returned no choices")
        message = cast(dict[str, Any], choices[0].get("message", {}))
        content: Any = message.get("content", "")
    else:
        choices = cast(list[Any], getattr(response, "choices", []))
        if not choices:
            raise LiteLLMInferenceError("LiteLLM returned no choices")
        message_obj = getattr(choices[0], "message", None)
        if message_obj is None:
            raise LiteLLMInferenceError("LiteLLM returned no message")
        content = getattr(message_obj, "content", "")
    if isinstance(content, list):
        joined_parts: list[str] = []
        for raw_item in cast(list[Any], content):
            item = raw_item
            if isinstance(item, dict):
                item_dict = cast(dict[str, Any], item)
                joined_parts.append(str(item_dict.get("text", "")))
            else:
                joined_parts.append(str(getattr(item, "text", "")))
        content = "".join(joined_parts)
    normalized_content = str(content).strip()
    normalized_content = re.sub(
        r"<think>[\s\S]*?</think>", "", normalized_content
    ).strip()
    if not normalized_content:
        raise LiteLLMInferenceError("LiteLLM returned empty content")
    return normalized_content


def _parse_litellm_payload(content: str) -> LiteLLMPayload:
    normalized_content = _coerce_json_object_text(content)
    try:
        parsed = json.loads(normalized_content)
    except json.JSONDecodeError as error:
        raise LiteLLMInferenceError("LiteLLM response was not valid JSON") from error
    utterance = str(parsed.get("utterance", "")).strip()
    reaction_intent = str(parsed.get("reaction_intent", "")).strip()
    raw_notes = parsed.get("consistency_notes", ())
    consistency_notes: tuple[str, ...]
    if isinstance(raw_notes, str):
        consistency_notes = (raw_notes.strip(),) if raw_notes.strip() else ()
    else:
        consistency_notes = tuple(
            str(note).strip() for note in raw_notes if str(note).strip()
        )
    if not utterance or not reaction_intent:
        raise LiteLLMInferenceError("LiteLLM response omitted required fields")
    if not consistency_notes:
        consistency_notes = ("Response generated from LiteLLM prompt context",)
    return {
        "utterance": utterance,
        "reaction_intent": reaction_intent,
        "consistency_notes": consistency_notes,
    }


def _coerce_json_object_text(content: str) -> str:
    stripped = content.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines:
            first_line = lines[0].strip().lower()
            if first_line in {"```", "```json"}:
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            stripped = "\n".join(lines).strip()
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start != -1 and end != -1 and start < end:
        candidate = stripped[start : end + 1]
        try:
            json.loads(candidate)
        except json.JSONDecodeError:
            return stripped
        return candidate
    return stripped


def _select_grounding_refs(
    request: InteractionRequest,
    profile: NPCProfile,
    npc_state: NPCState,
    world_state: WorldState,
) -> tuple[str, ...]:
    npc_entity = request.world_snapshot.find_entity(request.addressed_npc_id)
    npc_facts = npc_entity.facts if npc_entity is not None else ()
    world_bible_facts = request.world_bible.facts_for_entity(request.addressed_npc_id)
    selected_refs: list[str] = []
    if request.world_snapshot.world_facts:
        selected_refs.append(request.world_snapshot.world_facts[0])
    if npc_facts:
        selected_refs.append(npc_facts[0])
    if world_bible_facts:
        selected_refs.append(world_bible_facts[0])
    if world_state.continuity_summaries:
        selected_refs.append(world_state.continuity_summaries[0])
    if npc_state.obligations:
        selected_refs.append(npc_state.obligations[0].summary)
    if npc_state.values:
        selected_refs.append(npc_state.values[0].principle)
    if not selected_refs and profile.persona_summary:
        selected_refs.append(profile.persona_summary)
    return tuple(selected_refs)


def _build_response_parts(
    request: InteractionRequest,
    profile: NPCProfile,
    npc_state: NPCState,
    world_state: WorldState,
    memory_summaries: tuple[str, ...],
    chronicle_summaries: tuple[str, ...],
    grounding_refs: tuple[str, ...],
) -> tuple[str, str, tuple[str, ...]]:
    npc_entity = request.world_snapshot.find_entity(request.addressed_npc_id)
    display_name = (
        npc_entity.display_name if npc_entity is not None else request.addressed_npc_id
    )
    first_fact = grounding_refs[0] if grounding_refs else "the current scene"
    active_goal = npc_state.goals[0].summary if npc_state.goals else "stay responsive"
    active_obligation = (
        npc_state.obligations[0].summary if npc_state.obligations else "remain grounded"
    )
    player_relationship = npc_state.relationship_for(
        NPC_STATE_RELATIONSHIP_TARGET_PLAYER
    )
    mood = npc_state.emotional_posture.mood
    persona_note = f"Response reflects {display_name}'s persona summary"
    state_note = f"Response reflects kernel NPC state: {active_goal}"
    if request.player_action.action_type == "ask_question":
        utterance = f"Based on {first_fact}, {display_name} answers in a {mood} way while trying to {active_goal.lower()}."
        reaction_intent = REACTION_INTENT_ANSWER
    elif request.player_action.action_type == "request_service":
        utterance = f"Given {first_fact}, {display_name} can help, but only in a way that still honors {active_obligation}."
        reaction_intent = REACTION_INTENT_ACCEPT_WITH_CONSTRAINT
    elif request.player_action.action_type == "offer_item":
        utterance = f"{display_name} considers the offer in light of {first_fact} and responds from a {mood} posture."
        reaction_intent = REACTION_INTENT_ASK_CLARIFICATION
    elif request.player_action.action_type == "inspect":
        utterance = f"{display_name} explains what stands out about {first_fact} and keeps {active_goal.lower()} in mind."
        reaction_intent = REACTION_INTENT_ANSWER
    elif request.player_action.action_type == "use":
        utterance = f"{display_name} reacts to the attempted use with caution, grounding everything in {first_fact}."
        reaction_intent = REACTION_INTENT_ACCEPT_WITH_CONSTRAINT
    elif request.player_action.action_type == "attack":
        utterance = f"{display_name} refuses the aggression, warns the player, and stays grounded in {first_fact}."
        reaction_intent = REACTION_INTENT_DECLINE
    else:
        utterance = f"{display_name} responds with care, keeps {active_goal.lower()} in mind, and stays grounded in {first_fact}."
        reaction_intent = (
            REACTION_INTENT_DECLINE
            if "conflict" in request.player_action.utterance.lower()
            else REACTION_INTENT_ANSWER
        )
    if player_relationship is not None and (
        player_relationship.stance == NPC_STATE_RELATIONSHIP_STANCE_WARY
        or player_relationship.trust == NPC_STATE_TRUST_GUARDED
    ):
        reaction_intent = REACTION_INTENT_ASK_CLARIFICATION
        utterance = f"{display_name} stays cautious because of {first_fact} and asks for a clearer, safer request."
    consistency_notes = [persona_note, state_note]
    if memory_summaries:
        consistency_notes.append("Response incorporates recent kernel memory")
    else:
        consistency_notes.append(
            "Response relies on snapshot facts without prior memory"
        )
    if chronicle_summaries:
        consistency_notes.append("Response considers kernel chronicle continuity")
    if world_state.recent_incidents:
        consistency_notes.append("Response considers evolved world continuity")
    return utterance, reaction_intent, tuple(consistency_notes)


def _extract_scene(request: InteractionRequest) -> SceneExtraction:
    npc_entity = request.world_snapshot.find_entity(request.addressed_npc_id)
    npc_name = (
        npc_entity.display_name if npc_entity is not None else request.addressed_npc_id
    )
    scene_parameters: list[str] = [
        request.world_snapshot.scene_summary,
        request.scene_id,
    ]
    relevant_world_bible_titles = [
        entry.title
        for entry in request.world_bible.entries
        if request.addressed_npc_id in entry.related_entity_ids
    ]
    scene_parameters.extend(relevant_world_bible_titles)
    triples = [
        SceneTriple(
            subject=npc_name,
            relation=SCENE_RELATION_LOCATED_IN,
            object_value=request.scene_id,
        ),
        SceneTriple(
            subject="player", relation=SCENE_RELATION_REQUESTS, object_value=npc_name
        ),
    ]
    if relevant_world_bible_titles:
        triples.append(
            SceneTriple(
                subject=relevant_world_bible_titles[0],
                relation=SCENE_RELATION_RELEVANT_TO,
                object_value=npc_name,
            )
        )
    return SceneExtraction(
        scene_parameters=tuple(scene_parameters), triples=tuple(triples)
    )


def _build_suggested_effects(
    request: InteractionRequest,
    memory_summaries: tuple[str, ...],
    chronicle_summaries: tuple[str, ...],
) -> tuple[SuggestedEffect, ...]:
    proposal_effect = SuggestedEffect(
        effect_type=EFFECT_TYPE_PROPOSAL,
        description=f"Engine may interpret the NPC response for request {request.request_id}",
    )
    if memory_summaries or chronicle_summaries:
        memory_effect = SuggestedEffect(
            effect_type=EFFECT_TYPE_MEMORY_HINT,
            description="Kernel continuity artifacts suggest maintaining consistency with recent history",
        )
        return proposal_effect, memory_effect
    return (proposal_effect,)


__all__ = [
    "DeterministicStubInference",
    "InferenceAdapter",
    "InferenceConfig",
    "InferenceResult",
    "LiteLLMConfigurationError",
    "LiteLLMInference",
    "LiteLLMInferenceError",
    "PrimaryFallbackInference",
    "build_inference_adapter",
]
