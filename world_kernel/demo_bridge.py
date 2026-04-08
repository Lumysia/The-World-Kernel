"""Translation helpers between the village demo and kernel contracts."""

from __future__ import annotations

from typing import cast

from world_kernel.constants import ACTION_TYPE_ASK_QUESTION
from world_kernel.constants import ACTION_TYPE_DIALOGUE
from world_kernel.constants import ACTION_TYPE_INSPECT
from world_kernel.constants import ACTION_TYPE_USE
from world_kernel.demo_sim import DemoEvent
from world_kernel.demo_sim import VillageSimulation


def _coerce_inventory_names(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    entries = cast(list[object], value)
    names: list[str] = []
    for item in entries:
        if isinstance(item, dict) and "display_name" in item:
            item_dict = cast(dict[str, object], item)
            names.append(str(item_dict["display_name"]))
    return names


def _coerce_str_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    entries = cast(list[object], value)
    return [str(entry) for entry in entries]


def build_interaction_payload(
    simulation: VillageSimulation,
    *,
    action_type: str,
    npc_id: str,
    utterance: str,
    target_entity_id: str | None = None,
    item_entity_id: str | None = None,
    history: list[dict[str, str]] | None = None,
) -> dict[str, object]:
    phase = simulation.phase
    serialized = simulation.serialize()
    player_inventory_names = _coerce_inventory_names(
        serialized.get("player_inventory", [])
    )
    resolved_target_entity_id = target_entity_id or npc_id
    resolved_action_type = action_type
    if resolved_action_type == ACTION_TYPE_DIALOGUE and utterance.strip().endswith("?"):
        resolved_action_type = ACTION_TYPE_ASK_QUESTION
    world_facts = [
        f"The village clock reads {simulation.clock_label}.",
        f"The current day phase is {phase}.",
        f"The player is in {simulation.scene_title(simulation.current_scene_id())}.",
        (
            "The player inventory currently holds: "
            + ", ".join(player_inventory_names)
            + "."
            if player_inventory_names
            else "The player inventory is currently empty."
        ),
    ]
    if item_entity_id:
        item = simulation.describe_item(item_entity_id)
        if item is not None:
            world_facts.append(
                f"The selected item is {item['display_name']}: {item['description']}"
            )
    npc_condition = simulation.describe_npc_condition(npc_id)
    if npc_condition is not None:
        world_facts.append(
            f"{simulation.npc_states[npc_id].definition.name}'s current item-related condition: {npc_condition['summary']}"
        )
    npc_status = simulation.describe_npc_status(npc_id)
    if not bool(npc_status["is_default"]):
        world_facts.append(
            f"{simulation.npc_states[npc_id].definition.name}'s current status is {npc_status['code']}: {npc_status['summary']}"
        )
    if resolved_action_type in {ACTION_TYPE_INSPECT, ACTION_TYPE_USE}:
        world_facts.append(
            "Items and world-state consequences remain authoritative in the simulation layer."
        )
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
                (
                    "The player is carrying: " + ", ".join(player_inventory_names) + "."
                    if player_inventory_names
                    else "The player is not carrying any items."
                ),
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
                    str(
                        simulation.describe_npc_status(state.definition.npc_id)["code"]
                    ),
                    "near_player"
                    if simulation.distance(state.position, simulation.player_position)
                    <= 1
                    else "distant",
                ]
                + list(state.definition.traits),
                "facts": list(state.definition.facts)
                + [
                    state.definition.role_summary,
                    f"{state.definition.name} is currently at tile {state.position}.",
                    f"{state.definition.name} is heading toward tile {target}.",
                    state.definition.preference_summary,
                    simulation.npc_status_text(state.definition.npc_id),
                    simulation.npc_item_focus_text(state.definition.npc_id),
                ],
            }
        )
    for item in simulation.all_visible_items():
        entities.append(
            {
                "entity_id": item["item_id"],
                "entity_type": "item",
                "display_name": item["display_name"],
                "state_tags": _coerce_str_list(item.get("tags", [])),
                "facts": [item["description"], item["location_summary"]],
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
            "related_entity_ids": [
                state.definition.npc_id for state in simulation.npc_states.values()
            ],
        }
    )

    recent_history = history[-4:] if history else []
    return {
        "request_id": f"demo-{simulation.day_index}-{simulation.tick_count}-{npc_id}",
        "timestamp": simulation.timestamp,
        "scene_id": simulation.current_scene_id(),
        "addressed_npc_id": npc_id,
        "player_action": {
            "action_type": resolved_action_type,
            "utterance": utterance,
            "target_entity_id": resolved_target_entity_id,
            "item_entity_id": item_entity_id or "",
            "secondary_target_entity_id": resolved_target_entity_id,
            "player_intent_tags": [resolved_action_type, simulation.phase],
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
