import tempfile
import unittest
from pathlib import Path

from world_kernel.api import WorldKernelAdapter
from world_kernel.api import create_adapter
from world_kernel.api import handle_interaction
from world_kernel.api import handle_world_event
from world_kernel.contracts import parse_interaction_request
from world_kernel.contracts import parse_world_event_request
from world_kernel.inference import DeterministicStubInference
from world_kernel.inference import PrimaryFallbackInference


class ApiTestCase(unittest.TestCase):
    def test_create_adapter_returns_reusable_adapter(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            adapter = create_adapter(data_path=Path(temp_dir))
            self.assertIsInstance(adapter, WorldKernelAdapter)

    def test_create_adapter_uses_stub_inference_when_environment_is_unconfigured(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            adapter = create_adapter(data_path=Path(temp_dir), environment={})
            self.assertIsInstance(
                adapter.service.inference_adapter, DeterministicStubInference
            )

    def test_create_adapter_prefers_litellm_with_stub_fallback_when_configured(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            adapter = create_adapter(
                data_path=Path(temp_dir),
                environment={
                    "WORLD_KERNEL_INFERENCE_PROVIDER": "litellm",
                    "WORLD_KERNEL_INFERENCE_MODEL": "openai/gpt-4o-mini",
                },
            )
            self.assertIsInstance(
                adapter.service.inference_adapter, PrimaryFallbackInference
            )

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

    def test_adapter_respond_matches_function_wrapper(self) -> None:
        payload = {
            "request_id": "req-2",
            "timestamp": "2026-04-01T19:16:00Z",
            "scene_id": "village_square",
            "addressed_npc_id": "npc.blacksmith.mira",
            "player_action": {
                "action_type": "request_service",
                "utterance": "Good evening, Mira.",
                "target_entity_id": "npc.blacksmith.mira",
                "player_intent_tags": ["request_service"],
            },
            "world_snapshot": {
                "scene_summary": "Shops are closing for the evening.",
                "entities": [
                    {
                        "entity_id": "npc.blacksmith.mira",
                        "entity_type": "npc",
                        "display_name": "Mira",
                        "state_tags": ["working"],
                        "facts": ["Mira keeps the forge tidy."],
                    }
                ],
                "world_facts": ["Evening bells will ring soon."],
            },
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            adapter = create_adapter(data_path=Path(temp_dir))
            adapter_response = adapter.respond(payload)
            wrapper_response = handle_interaction(payload, data_path=Path(temp_dir))
            self.assertEqual(adapter_response["status"], "ok")
            self.assertEqual(adapter_response["status"], wrapper_response["status"])
            self.assertEqual(
                adapter_response["request_id"], wrapper_response["request_id"]
            )

    def test_adapter_supports_typed_interaction_requests(self) -> None:
        payload = {
            "request_id": "req-3",
            "timestamp": "2026-04-01T19:17:00Z",
            "scene_id": "gate",
            "addressed_npc_id": "npc.guard.ren",
            "player_action": {
                "action_type": "ask_question",
                "utterance": "Has anyone suspicious passed through?",
                "target_entity_id": "npc.guard.ren",
                "player_intent_tags": ["ask_question"],
            },
            "world_snapshot": {
                "scene_summary": "A quiet gate at dusk.",
                "entities": [
                    {
                        "entity_id": "npc.guard.ren",
                        "entity_type": "npc",
                        "display_name": "Ren",
                        "state_tags": ["watchful"],
                        "facts": ["Ren patrols the eastern gate."],
                    }
                ],
                "world_facts": ["Travelers are sparse this evening."],
            },
        }
        request = parse_interaction_request(payload)
        with tempfile.TemporaryDirectory() as temp_dir:
            adapter = create_adapter(data_path=Path(temp_dir))
            response = adapter.respond_request(request)
            self.assertEqual(response.status, "ok")
            self.assertEqual(response.request_id, "req-3")

    def test_handle_world_event_returns_serializable_response(self) -> None:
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
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            response = handle_world_event(payload, data_path=Path(temp_dir))
            self.assertEqual(response["status"], "ok")
            self.assertEqual(response["event_id"], "event-1")
            self.assertEqual(response["world_state"]["tension"], 2)

    def test_adapter_ingest_event_matches_function_wrapper(self) -> None:
        payload = {
            "event_id": "event-2",
            "timestamp": "2026-04-01T19:25:00Z",
            "scene_id": "market_lane",
            "summary": "A crowd gathered around a broken cart.",
            "authority": "engine",
            "event_kind": "observation",
            "related_entity_ids": ["cart.9", "scene.market_lane"],
            "observed_npc_ids": ["npc.merchant.toma"],
            "keywords": ["crowd", "delay"],
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            adapter = create_adapter(data_path=Path(temp_dir))
            adapter_response = adapter.ingest_event(payload)
            wrapper_response = handle_world_event(payload, data_path=Path(temp_dir))
            self.assertEqual(adapter_response["status"], "ok")
            self.assertEqual(adapter_response["event_id"], wrapper_response["event_id"])
            self.assertEqual(
                adapter_response["persisted_chronicle_ids"],
                wrapper_response["persisted_chronicle_ids"],
            )

    def test_adapter_supports_typed_world_event_requests(self) -> None:
        payload = {
            "event_id": "event-3",
            "timestamp": "2026-04-01T19:27:00Z",
            "scene_id": "watchtower",
            "summary": "Signal lanterns were lit along the ridge.",
            "authority": "engine",
            "event_kind": "fact",
            "related_entity_ids": ["tower.watch.1"],
            "observed_npc_ids": ["npc.guard.ren"],
            "keywords": ["signal", "alert"],
        }
        request = parse_world_event_request(payload)
        with tempfile.TemporaryDirectory() as temp_dir:
            adapter = create_adapter(data_path=Path(temp_dir))
            response = adapter.ingest_event_request(request)
            self.assertEqual(response.status, "ok")
            self.assertEqual(response.event_id, "event-3")


if __name__ == "__main__":
    unittest.main()
