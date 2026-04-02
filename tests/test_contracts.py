import unittest

from world_kernel.contracts import parse_interaction_request
from world_kernel.contracts import parse_world_event_request


class ContractsTestCase(unittest.TestCase):
    def test_parse_interaction_request_builds_typed_request(self) -> None:
        payload = {
            "request_id": "req-1",
            "timestamp": "2026-04-01T19:15:00Z",
            "scene_id": "village_square",
            "addressed_npc_id": "npc.blacksmith.mira",
            "player_action": {
                "action_type": "dialogue",
                "utterance": "Can you help?",
                "target_entity_id": "npc.blacksmith.mira",
                "player_intent_tags": ["request_service"],
            },
            "world_snapshot": {
                "scene_summary": "Evening market",
                "entities": [
                    {
                        "entity_id": "npc.blacksmith.mira",
                        "entity_type": "npc",
                        "display_name": "Mira",
                        "state_tags": ["working"],
                        "facts": ["Mira owns the forge"],
                    }
                ],
                "world_facts": ["The forge closes at sundown"],
            },
            "world_bible": {
                "entries": [
                    {
                        "topic_id": "forge-rules",
                        "title": "Forge Rules",
                        "facts": ["Mira does not promise rushed masterwork repairs"],
                        "related_entity_ids": ["npc.blacksmith.mira"],
                    }
                ]
            },
        }
        request = parse_interaction_request(payload)
        self.assertEqual(request.request_id, "req-1")
        self.assertEqual(request.world_snapshot.entities[0].display_name, "Mira")
        self.assertEqual(request.world_bible.entries[0].title, "Forge Rules")
        self.assertTrue(request.options.strict_grounding)

    def test_parse_world_event_request_builds_typed_request(self) -> None:
        payload = {
            "event_id": "event-1",
            "timestamp": "2026-04-01T19:20:00Z",
            "scene_id": "forge",
            "summary": "A forge fire caused smoke in the market lane",
            "authority": "engine",
            "event_kind": "observation",
            "related_entity_ids": ["npc.blacksmith.mira", "forge.1"],
            "observed_npc_ids": ["npc.blacksmith.mira"],
            "keywords": ["fire", "smoke"],
            "evidence_refs": ["simulation.tick.120"],
        }
        request = parse_world_event_request(payload)
        self.assertEqual(request.event_id, "event-1")
        self.assertEqual(request.observed_npc_ids, ("npc.blacksmith.mira",))
        self.assertEqual(request.keywords, ("fire", "smoke"))


if __name__ == "__main__":
    unittest.main()
