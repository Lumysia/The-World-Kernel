"""Deterministic local inference adapters for the MVP.

The default adapter is a repeatable stub that derives
grounded NPC recommendations from snapshot facts.
"""

from __future__ import annotations

from dataclasses import dataclass

from world_kernel.constants import EFFECT_TYPE_MEMORY_HINT
from world_kernel.constants import EFFECT_TYPE_PROPOSAL
from world_kernel.constants import INFERENCE_MODE_STUB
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


@dataclass(frozen=True)
class InferenceResult:
    candidate: InteractionResponseCandidate
    inference_mode: str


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
        grounding_refs = _select_grounding_refs(request, profile, npc_state, world_state)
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
        utterance = (
            f"Based on {first_fact}, {display_name} answers in a {mood} way while trying to {active_goal.lower()}."
        )
        reaction_intent = REACTION_INTENT_ANSWER
    elif request.player_action.action_type == "request_service":
        utterance = (
            f"Given {first_fact}, {display_name} can help, but only in a way that still honors {active_obligation}."
        )
        reaction_intent = REACTION_INTENT_ACCEPT_WITH_CONSTRAINT
    elif request.player_action.action_type == "offer_item":
        utterance = (
            f"{display_name} considers the offer in light of {first_fact} and responds from a {mood} posture."
        )
        reaction_intent = REACTION_INTENT_ASK_CLARIFICATION
    else:
        utterance = (
            f"{display_name} responds with care, keeps {active_goal.lower()} in mind, and stays grounded in {first_fact}."
        )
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
        utterance = (
            f"{display_name} stays cautious because of {first_fact} and asks for a clearer, safer request."
        )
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
