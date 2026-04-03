import unittest
from unittest.mock import Mock

from world_kernel.domain import InteractionRequest
from world_kernel.domain import KernelOptions
from world_kernel.domain import NPCEmotionalPosture
from world_kernel.domain import NPCGoal
from world_kernel.domain import NPCObligation
from world_kernel.domain import NPCProfile
from world_kernel.domain import NPCRelationship
from world_kernel.domain import NPCState
from world_kernel.domain import NPCValue
from world_kernel.domain import PlayerAction
from world_kernel.domain import WorldBible
from world_kernel.domain import WorldBibleEntry
from world_kernel.domain import WorldEntity
from world_kernel.domain import WorldSnapshot
from world_kernel.inference import DeterministicStubInference
from world_kernel.inference import InferenceConfig
from world_kernel.inference import LiteLLMInference
from world_kernel.inference import PrimaryFallbackInference
from world_kernel.inference import build_inference_adapter


class InferenceTestCase(unittest.TestCase):
    def _build_request(self) -> InteractionRequest:
        return InteractionRequest(
            request_id="req-1",
            timestamp="2026-04-01T19:15:00Z",
            scene_id="forge",
            player_action=PlayerAction(
                "request_service", "Can you repair this?", "npc.1"
            ),
            addressed_npc_id="npc.1",
            world_snapshot=WorldSnapshot(
                scene_summary="Forge",
                entities=(
                    WorldEntity("npc.1", "npc", "Mira", (), ("Mira values quality",)),
                ),
                world_facts=("The forge closes at sundown",),
            ),
            world_bible=WorldBible(
                (
                    WorldBibleEntry(
                        "forge-rules",
                        "Forge Rules",
                        ("Mira avoids rushed masterwork promises",),
                        ("npc.1",),
                    ),
                )
            ),
            options=KernelOptions(),
        )

    def _build_profile(self) -> NPCProfile:
        return NPCProfile(
            npc_id="npc.1",
            persona_summary="Mira values quality",
            behavior_constraints=("Stay grounded",),
            speaking_style_tags=(),
        )

    def _build_npc_state(self) -> NPCState:
        return NPCState(
            npc_id="npc.1",
            goals=(NPCGoal(summary="Address the player's request_service"),),
            obligations=(
                NPCObligation(
                    summary="Mira avoids rushed masterwork promises",
                    source="world_bible",
                ),
            ),
            emotional_posture=NPCEmotionalPosture(
                mood="focused",
                intensity="medium",
                focus="forge",
            ),
            relationships=(
                NPCRelationship(
                    target_entity_id="player",
                    stance="cooperative",
                    trust="open",
                ),
            ),
            values=(NPCValue(principle="Mira values quality"),),
        )

    def test_deterministic_stub_returns_grounded_candidate(self) -> None:
        request = self._build_request()
        profile = self._build_profile()
        npc_state = self._build_npc_state()
        result = DeterministicStubInference().generate(
            request, profile, npc_state, (), ()
        )
        self.assertTrue(result.candidate.fallback_used)
        self.assertEqual(result.inference_mode, "stub")
        self.assertGreaterEqual(len(result.candidate.grounding_refs), 1)
        self.assertIsNotNone(result.candidate.scene_extraction)
        scene_extraction = result.candidate.scene_extraction
        assert scene_extraction is not None
        self.assertEqual(scene_extraction.triples[1].relation, "requests")
        self.assertIn(
            "Mira avoids rushed masterwork promises",
            result.candidate.utterance,
        )

    def test_deterministic_stub_adds_chronicle_continuity_note(self) -> None:
        request = self._build_request()
        profile = self._build_profile()
        npc_state = NPCState(
            npc_id="npc.1",
            goals=(NPCGoal(summary="Address the player's request_service"),),
            emotional_posture=NPCEmotionalPosture(
                mood="focused",
                intensity="medium",
                focus="forge",
            ),
            relationships=(
                NPCRelationship(
                    target_entity_id="player",
                    stance="cooperative",
                    trust="open",
                ),
            ),
        )
        result = DeterministicStubInference().generate(
            request,
            profile,
            npc_state,
            (),
            ("Player used request_service with npc.1: Can you repair this?",),
        )
        self.assertIn(
            "Response considers kernel chronicle continuity",
            result.candidate.consistency_notes,
        )
        self.assertEqual(len(result.candidate.suggested_state_effects), 2)

    def test_deterministic_stub_uses_wary_relationship_for_clarification(self) -> None:
        request = InteractionRequest(
            request_id="req-3",
            timestamp="2026-04-01T19:15:00Z",
            scene_id="forge",
            player_action=PlayerAction(
                "dialogue", "This sounds like conflict", "npc.1"
            ),
            addressed_npc_id="npc.1",
            world_snapshot=WorldSnapshot(
                scene_summary="Forge",
                entities=(
                    WorldEntity("npc.1", "npc", "Mira", (), ("Mira values quality",)),
                ),
                world_facts=("The forge closes at sundown",),
            ),
            world_bible=WorldBible(),
            options=KernelOptions(),
        )
        profile = NPCProfile(
            npc_id="npc.1",
            persona_summary="Mira values quality",
            behavior_constraints=("Stay grounded",),
            speaking_style_tags=(),
        )
        npc_state = NPCState(
            npc_id="npc.1",
            goals=(NPCGoal(summary="Stay safe"),),
            emotional_posture=NPCEmotionalPosture(
                mood="guarded",
                intensity="medium",
                focus="forge",
            ),
            relationships=(
                NPCRelationship(
                    target_entity_id="player",
                    stance="wary",
                    trust="guarded",
                ),
            ),
        )
        result = DeterministicStubInference().generate(
            request, profile, npc_state, (), ()
        )
        self.assertEqual(result.candidate.reaction_intent, "ask_clarification")
        self.assertIn("asks for a clearer, safer request", result.candidate.utterance)

    def test_inference_config_reads_litellm_environment(self) -> None:
        config = InferenceConfig.from_env(
            {
                "WORLD_KERNEL_INFERENCE_PROVIDER": "litellm",
                "WORLD_KERNEL_INFERENCE_MODEL": "openai/gpt-4o-mini",
            }
        )
        self.assertTrue(config.litellm_enabled)
        self.assertEqual(config.provider, "litellm")
        self.assertEqual(config.model, "openai/gpt-4o-mini")

    def test_build_inference_adapter_returns_stub_when_unconfigured(self) -> None:
        adapter = build_inference_adapter(config=InferenceConfig())
        self.assertIsInstance(adapter, DeterministicStubInference)

    def test_litellm_inference_returns_candidate_from_json_response(self) -> None:
        request = self._build_request()
        profile = self._build_profile()
        npc_state = self._build_npc_state()
        completion_fn = Mock(
            return_value={
                "choices": [
                    {
                        "message": {
                            "content": '{"utterance": "Mira can help before sundown if the repair stays modest.", "reaction_intent": "accept_with_constraint", "consistency_notes": ["Response reflects Mira\'s caution about rushed work"]}'
                        }
                    }
                ]
            }
        )
        result = LiteLLMInference(
            model="openai/gpt-4o-mini",
            completion_fn=completion_fn,
        ).generate(request, profile, npc_state)
        self.assertEqual(result.inference_mode, "litellm")
        self.assertFalse(result.candidate.fallback_used)
        self.assertEqual(result.candidate.reaction_intent, "accept_with_constraint")
        self.assertGreaterEqual(len(result.candidate.grounding_refs), 1)

    def test_litellm_inference_accepts_fenced_json_response(self) -> None:
        request = self._build_request()
        profile = self._build_profile()
        npc_state = self._build_npc_state()
        completion_fn = Mock(
            return_value={
                "choices": [
                    {
                        "message": {
                            "content": "```json\n{\"utterance\": \"Mira says the forge is busy but manageable.\", \"reaction_intent\": \"answer\", \"consistency_notes\": [\"Response reflects Mira's current forge workload\"]}\n```"
                        }
                    }
                ]
            }
        )
        result = LiteLLMInference(
            model="openai/gpt-4o-mini",
            completion_fn=completion_fn,
        ).generate(request, profile, npc_state)
        self.assertEqual(result.inference_mode, "litellm")
        self.assertFalse(result.candidate.fallback_used)
        self.assertEqual(result.candidate.reaction_intent, "answer")

    def test_primary_fallback_inference_uses_stub_when_primary_errors(self) -> None:
        request = self._build_request()
        profile = self._build_profile()
        npc_state = self._build_npc_state()
        primary = LiteLLMInference(
            model="openai/gpt-4o-mini",
            completion_fn=Mock(side_effect=RuntimeError("provider error")),
        )
        adapter = PrimaryFallbackInference(primary=primary)
        result = adapter.generate(request, profile, npc_state)
        self.assertEqual(result.inference_mode, "stub")
        self.assertTrue(result.candidate.fallback_used)

    def test_primary_fallback_inference_uses_stub_when_primary_response_is_invalid(
        self,
    ) -> None:
        request = self._build_request()
        profile = self._build_profile()
        npc_state = self._build_npc_state()
        primary = LiteLLMInference(
            model="openai/gpt-4o-mini",
            completion_fn=Mock(
                return_value={
                    "choices": [
                        {
                            "message": {
                                "content": '{"utterance": "World state changed.", "reaction_intent": "accept", "consistency_notes": ["invalid"]}'
                            }
                        }
                    ]
                }
            ),
        )
        adapter = PrimaryFallbackInference(primary=primary)
        result = adapter.generate(request, profile, npc_state)
        self.assertEqual(result.inference_mode, "stub")
        self.assertTrue(result.candidate.fallback_used)


if __name__ == "__main__":
    unittest.main()
