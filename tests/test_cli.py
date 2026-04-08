import json
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from world_kernel.cli import _dispatch_input_payload
from world_kernel.cli import build_parser
from world_kernel.cli import main
from world_kernel.env import load_env_file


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

    def test_main_routes_world_event_payloads(self) -> None:
        payload = {
            "event_id": "event-1",
            "timestamp": "2026-04-01T19:20:00Z",
            "scene_id": "market_lane",
            "summary": "Smoke from a forge flare drifted across the market lane.",
            "authority": "engine",
            "event_kind": "observation",
            "related_entity_ids": ["npc.blacksmith.mira", "scene.market_lane"],
            "observed_npc_ids": ["npc.blacksmith.mira"],
            "keywords": ["smoke", "warning", "sequence_seed"],
            "evidence_refs": ["market-lantern-watch"],
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            input_path = Path(temp_dir) / "event.json"
            input_path.write_text(json.dumps(payload), encoding="utf-8")
            output = StringIO()
            with patch("sys.stdout", output):
                exit_code = main(["--input", str(input_path), "--data-dir", temp_dir])
            self.assertEqual(exit_code, 0)
            self.assertIn('"status": "ok"', output.getvalue())
            self.assertIn('"event_id": "event-1"', output.getvalue())

    def test_dispatch_uses_interaction_handler_for_interaction_payloads(self) -> None:
        payload = {
            "request_id": "req-1",
            "player_action": {"action_type": "dialogue", "utterance": "Hello"},
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch("world_kernel.cli.handle_interaction") as interaction_handler:
                with patch(
                    "world_kernel.cli.handle_world_event"
                ) as world_event_handler:
                    interaction_handler.return_value = {"status": "ok"}
                    environment = {"WORLD_KERNEL_INFERENCE_PROVIDER": "litellm"}
                    response = _dispatch_input_payload(
                        payload,
                        Path(temp_dir),
                        environment=environment,
                    )
        self.assertEqual(response, {"status": "ok"})
        interaction_handler.assert_called_once_with(
            payload,
            data_path=Path(temp_dir),
            environment=environment,
        )
        world_event_handler.assert_not_called()

    def test_dispatch_uses_world_event_handler_for_world_event_payloads(self) -> None:
        payload = {
            "event_id": "event-1",
            "summary": "Smoke from a forge flare drifted across the market lane.",
            "event_kind": "observation",
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch("world_kernel.cli.handle_interaction") as interaction_handler:
                with patch(
                    "world_kernel.cli.handle_world_event"
                ) as world_event_handler:
                    world_event_handler.return_value = {"status": "ok"}
                    environment = {"WORLD_KERNEL_INFERENCE_PROVIDER": "litellm"}
                    response = _dispatch_input_payload(
                        payload,
                        Path(temp_dir),
                        environment=environment,
                    )
        self.assertEqual(response, {"status": "ok"})
        world_event_handler.assert_called_once_with(
            payload,
            data_path=Path(temp_dir),
            environment=environment,
        )
        interaction_handler.assert_not_called()

    def test_load_env_file_reads_dotenv_assignments(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            env_path = Path(temp_dir) / ".env"
            env_path.write_text(
                "WORLD_KERNEL_PCG_PROVIDER=litellm\nWORLD_KERNEL_PCG_MODEL=gpt-4o-mini\n",
                encoding="utf-8",
            )
            loaded = load_env_file(env_path, environment={})
        self.assertEqual(loaded["WORLD_KERNEL_PCG_PROVIDER"], "litellm")
        self.assertEqual(loaded["WORLD_KERNEL_PCG_MODEL"], "gpt-4o-mini")


if __name__ == "__main__":
    unittest.main()
