import json
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from world_kernel.cli import build_parser
from world_kernel.cli import main


class CliTestCase(unittest.TestCase):
    def test_build_parser_requires_input(self) -> None:
        parser = build_parser()
        arguments = parser.parse_args(["--input", "request.json"])
        self.assertEqual(arguments.input, "request.json")

    def test_main_prints_response_json(self) -> None:
        payload = {
            "request_id": "req-1",
            "timestamp": "2026-04-01T19:15:00Z",
            "scene_id": "village_square",
            "addressed_npc_id": "npc.blacksmith.mira",
            "player_action": {
                "action_type": "dialogue",
                "utterance": "Hello",
                "target_entity_id": "npc.blacksmith.mira",
                "player_intent_tags": ["greet"],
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
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            input_path = Path(temp_dir) / "request.json"
            input_path.write_text(json.dumps(payload), encoding="utf-8")
            output = StringIO()
            with patch("sys.stdout", output):
                exit_code = main(["--input", str(input_path), "--data-dir", temp_dir])
            self.assertEqual(exit_code, 0)
            self.assertIn('"status": "ok"', output.getvalue())


if __name__ == "__main__":
    unittest.main()
