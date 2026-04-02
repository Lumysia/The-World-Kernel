"""Translation helpers between the village demo and kernel contracts."""

from __future__ import annotations

from world_kernel.constants import ACTION_TYPE_ASK_QUESTION
from world_kernel.constants import ACTION_TYPE_DIALOGUE
from world_kernel.demo_sim import DemoEvent
from world_kernel.demo_sim import VillageSimulation


def build_interaction_payload(
    simulation: VillageSimulation,
    *,
    npc_id: str,
    utterance: str,
    history: list[dict[str, str]] | None = None,
) -> dict[str, object]:
    npc_state = simulation.npc_states[npc_id]
    phase = simulation.phase
    world_facts = [
        f"The village clock reads {simulation.clock_label}.",
        f"The current day phase is {phase}.",
        f"The player is in {simulation.scene_title(simulation.current_scene_id())}.",
    ]
    for event in simulation.event_log[-3:]:
        world_facts.append(event.summary)

    entities: list[dict[str, object]] = [
        {
            "entity_id": "player",
            "entity_type": "player",
            "display_name": "Player",
            "state_tags": ["curious", simulation.current_scene_id()],
            "facts": [
                f"The player is standing at {simulation.player_position}.",
                "The player can walk and speak but does not authoritatively change the world.",
            ],
        }
    ]
    for state in sorted(
        simulation.npc_states.values(), key=lambda item: item.definition.npc_id
    ):
        target = simulation.target_for_npc(state.definition.npc_id)
        entities.append(
            {
                "entity_id": state.definition.npc_id,
                "entity_type": "npc",
                "display_name": state.definition.name,
                "state_tags": [
                    state.definition.role,
                    phase,
                    "near_player"
                    if simulation.distance(state.position, simulation.player_position) <= 1
                    else "distant",
                ]
                + list(state.definition.traits),
                "facts": list(state.definition.facts)
                + [
                    state.definition.role_summary,
                    f"{state.definition.name} is currently at tile {state.position}.",
                    f"{state.definition.name} is heading toward tile {target}.",
                ],
            }
        )

    bible_entries: list[dict[str, object]] = []
    for state in sorted(
        simulation.npc_states.values(), key=lambda item: item.definition.npc_id
    ):
        bible_entries.append(
            {
                "topic_id": f"bio.{state.definition.npc_id}",
                "title": state.definition.name,
                "facts": list(state.definition.facts),
                "related_entity_ids": [state.definition.npc_id],
            }
        )
    bible_entries.append(
        {
            "topic_id": "village.layout",
            "title": "Village layout",
            "facts": [
                "The plaza connects the gate road, forge, and southern field.",
                "Villagers follow simple daily routines between homes and workplaces.",
            ],
            "related_entity_ids": [state.definition.npc_id for state in simulation.npc_states.values()],
        }
    )

    recent_history = history[-4:] if history else []
    action_type = (
        ACTION_TYPE_ASK_QUESTION if utterance.strip().endswith("?") else ACTION_TYPE_DIALOGUE
    )
    return {
        "request_id": f"demo-{simulation.day_index}-{simulation.tick_count}-{npc_id}",
        "timestamp": simulation.timestamp,
        "scene_id": simulation.current_scene_id(),
        "addressed_npc_id": npc_id,
        "player_action": {
            "action_type": action_type,
            "utterance": utterance,
            "target_entity_id": npc_id,
            "player_intent_tags": [action_type, simulation.phase],
        },
        "world_snapshot": {
            "scene_summary": (
                f"{simulation.scene_title(simulation.current_scene_id())} during {phase}; "
                f"nearby NPCs continue their daily village routines."
            ),
            "entities": entities,
            "world_facts": world_facts,
        },
        "world_bible": {"entries": bible_entries},
        "recent_history": recent_history,
        "kernel_options": {"mode": "stub_or_local", "strict_grounding": True},
    }


def build_world_event_payload(event: DemoEvent) -> dict[str, object]:
    return {
        "event_id": event.event_id,
        "timestamp": event.timestamp,
        "scene_id": event.scene_id,
        "summary": event.summary,
        "authority": "engine",
        "event_kind": event.event_kind,
        "related_entity_ids": list(event.related_entity_ids),
        "observed_npc_ids": list(event.observed_npc_ids),
        "keywords": list(event.keywords),
        "evidence_refs": [f"demo:{event.event_id}"],
    }
