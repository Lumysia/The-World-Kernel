import tempfile
import unittest
from pathlib import Path

from world_kernel.api import handle_interaction


class ApiTestCase(unittest.TestCase):
    def test_handle_interaction_returns_serializable_response(self) -> None:
        payload = {
            "request_id": "req-1",
            "timestamp": "2026-04-01T19:15:00Z",
            "scene_id": "village_square",
            "addressed_npc_id": "npc.blacksmith.mira",
            "player_action": {
                "action_type": "request_service",
                "utterance": "Can you repair this by tonight?",
                "target_entity_id": "npc.blacksmith.mira",
                "player_intent_tags": ["request_service", "urgent"],
            },
            "world_snapshot": {
                "scene_summary": "Evening market with several stalls closing soon",
                "entities": [
                    {
                        "entity_id": "npc.blacksmith.mira",
                        "entity_type": "npc",
                        "display_name": "Mira",
                        "state_tags": ["working", "tired"],
                        "facts": [
                            "Mira owns the forge in the village square",
                            "Mira values punctuality and quality",
                        ],
                    }
                ],
                "world_facts": [
                    "The forge closes at sundown",
                    "The player has enough coin for standard repairs",
                ],
            },
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            response = handle_interaction(payload, data_path=Path(temp_dir))
            self.assertEqual(response["status"], "ok")
            self.assertIn("trace", response)
            self.assertIn("response", response)


if __name__ == "__main__":
    unittest.main()
