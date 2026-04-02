"""Deterministic local inference adapters for the MVP.

The default adapter is a repeatable stub that derives
grounded NPC recommendations from snapshot facts.
"""

from __future__ import annotations

from dataclasses import dataclass

from world_kernel.constants import EFFECT_TYPE_MEMORY_HINT
from world_kernel.constants import EFFECT_TYPE_PROPOSAL
from world_kernel.constants import INFERENCE_MODE_STUB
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
from world_kernel.domain import SceneExtraction
from world_kernel.domain import SceneTriple
from world_kernel.domain import SuggestedEffect


@dataclass(frozen=True)
class InferenceResult:
    candidate: InteractionResponseCandidate
    inference_mode: str


class DeterministicStubInference:
    def generate(
        self,
        request: InteractionRequest,
        profile: NPCProfile,
        memory_summaries: tuple[str, ...],
    ) -> InferenceResult:
        grounding_refs = _select_grounding_refs(request, profile)
        utterance, reaction_intent, consistency_notes = _build_response_parts(
            request=request,
            profile=profile,
            memory_summaries=memory_summaries,
            grounding_refs=grounding_refs,
        )
        suggested_effects = _build_suggested_effects(request, memory_summaries)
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


def _select_grounding_refs(
    request: InteractionRequest, profile: NPCProfile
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
    if not selected_refs and profile.persona_summary:
        selected_refs.append(profile.persona_summary)
    return tuple(selected_refs)


def _build_response_parts(
    request: InteractionRequest,
    profile: NPCProfile,
    memory_summaries: tuple[str, ...],
    grounding_refs: tuple[str, ...],
) -> tuple[str, str, tuple[str, ...]]:
    npc_entity = request.world_snapshot.find_entity(request.addressed_npc_id)
    display_name = (
        npc_entity.display_name if npc_entity is not None else request.addressed_npc_id
    )
    first_fact = grounding_refs[0] if grounding_refs else "the current scene"
    persona_note = f"Response reflects {display_name}'s persona summary"
    if request.player_action.action_type == "ask_question":
        utterance = f"Based on {first_fact}, {display_name} answers carefully and stays within what is known right now."
        reaction_intent = REACTION_INTENT_ANSWER
    elif request.player_action.action_type == "request_service":
        utterance = f"Given {first_fact}, {display_name} can help, but only within the limits of the current situation."
        reaction_intent = REACTION_INTENT_ACCEPT_WITH_CONSTRAINT
    elif request.player_action.action_type == "offer_item":
        utterance = f"{display_name} considers the offer in light of {first_fact} and responds cautiously."
        reaction_intent = REACTION_INTENT_ASK_CLARIFICATION
    else:
        utterance = (
            f"{display_name} responds with care and stays grounded in {first_fact}."
        )
        reaction_intent = (
            REACTION_INTENT_DECLINE
            if "conflict" in request.player_action.utterance.lower()
            else REACTION_INTENT_ANSWER
        )
    consistency_notes = [persona_note]
    if memory_summaries:
        consistency_notes.append("Response incorporates recent kernel memory")
    else:
        consistency_notes.append(
            "Response relies on snapshot facts without prior memory"
        )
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
) -> tuple[SuggestedEffect, ...]:
    proposal_effect = SuggestedEffect(
        effect_type=EFFECT_TYPE_PROPOSAL,
        description=f"Engine may interpret the NPC response for request {request.request_id}",
    )
    if memory_summaries:
        memory_effect = SuggestedEffect(
            effect_type=EFFECT_TYPE_MEMORY_HINT,
            description="Kernel memory suggests maintaining continuity with the recent interaction",
        )
        return proposal_effect, memory_effect
    return (proposal_effect,)
