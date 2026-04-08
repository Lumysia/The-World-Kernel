"""Transport-neutral contract parsing and serialization.

This module converts dictionary payloads into typed
domain objects used by the application layer.
"""

from __future__ import annotations

from typing import Any

from world_kernel.domain import DialogueTurn
from world_kernel.domain import InteractionRequest
from world_kernel.domain import KernelOptions
from world_kernel.domain import PlayerAction
from world_kernel.domain import WorldEventRequest
from world_kernel.domain import WorldBible
from world_kernel.domain import WorldBibleEntry
from world_kernel.domain import WorldEntity
from world_kernel.domain import WorldSnapshot


def parse_interaction_request(payload: dict[str, Any]) -> InteractionRequest:
    player_action_payload = dict(payload.get("player_action", {}))
    player_action = PlayerAction(
        action_type=str(player_action_payload.get("action_type", "")),
        utterance=str(player_action_payload.get("utterance", "")),
        target_entity_id=str(player_action_payload.get("target_entity_id", "")),
        item_entity_id=str(player_action_payload.get("item_entity_id", "")),
        secondary_target_entity_id=str(
            player_action_payload.get("secondary_target_entity_id", "")
        ),
        player_intent_tags=tuple(
            str(tag) for tag in player_action_payload.get("player_intent_tags", [])
        ),
    )

    world_snapshot_payload = dict(payload.get("world_snapshot", {}))
    entities = tuple(
        WorldEntity(
            entity_id=str(entity_payload.get("entity_id", "")),
            entity_type=str(entity_payload.get("entity_type", "")),
            display_name=str(entity_payload.get("display_name", "")),
            state_tags=tuple(str(tag) for tag in entity_payload.get("state_tags", [])),
            facts=tuple(str(fact) for fact in entity_payload.get("facts", [])),
        )
        for entity_payload in world_snapshot_payload.get("entities", [])
    )
    world_snapshot = WorldSnapshot(
        scene_summary=str(world_snapshot_payload.get("scene_summary", "")),
        entities=entities,
        world_facts=tuple(
            str(fact) for fact in world_snapshot_payload.get("world_facts", [])
        ),
    )

    world_bible_payload = dict(payload.get("world_bible", {}))
    world_bible = WorldBible(
        entries=tuple(
            WorldBibleEntry(
                topic_id=str(entry_payload.get("topic_id", "")),
                title=str(entry_payload.get("title", "")),
                facts=tuple(str(fact) for fact in entry_payload.get("facts", [])),
                related_entity_ids=tuple(
                    str(entity_id)
                    for entity_id in entry_payload.get("related_entity_ids", [])
                ),
            )
            for entry_payload in world_bible_payload.get("entries", [])
        )
    )

    recent_history = tuple(
        DialogueTurn(
            speaker=str(turn_payload.get("speaker", "")),
            content=str(turn_payload.get("content", "")),
        )
        for turn_payload in payload.get("recent_history", [])
    )

    kernel_options_payload = dict(payload.get("kernel_options", {}))
    options = KernelOptions(
        mode=str(kernel_options_payload.get("mode", "stub_or_local")),
        strict_grounding=bool(kernel_options_payload.get("strict_grounding", True)),
    )

    return InteractionRequest(
        request_id=str(payload.get("request_id", "")),
        timestamp=str(payload.get("timestamp", "")),
        scene_id=str(payload.get("scene_id", "")),
        player_action=player_action,
        addressed_npc_id=str(payload.get("addressed_npc_id", "")),
        world_snapshot=world_snapshot,
        world_bible=world_bible,
        recent_history=recent_history,
        options=options,
    )


def parse_world_event_request(payload: dict[str, Any]) -> WorldEventRequest:
    return WorldEventRequest(
        event_id=str(payload.get("event_id", "")),
        timestamp=str(payload.get("timestamp", "")),
        scene_id=str(payload.get("scene_id", "")),
        summary=str(payload.get("summary", "")),
        authority=str(payload.get("authority", "engine")),
        event_kind=str(payload.get("event_kind", "observation")),
        related_entity_ids=tuple(
            str(entity_id) for entity_id in payload.get("related_entity_ids", [])
        ),
        observed_npc_ids=tuple(
            str(npc_id) for npc_id in payload.get("observed_npc_ids", [])
        ),
        keywords=tuple(str(keyword) for keyword in payload.get("keywords", [])),
        evidence_refs=tuple(
            str(evidence_ref) for evidence_ref in payload.get("evidence_refs", [])
        ),
    )
