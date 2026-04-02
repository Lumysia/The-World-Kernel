import unittest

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


class InferenceTestCase(unittest.TestCase):
    def test_deterministic_stub_returns_grounded_candidate(self) -> None:
        request = InteractionRequest(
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
        profile = NPCProfile(
            npc_id="npc.1",
            persona_summary="Mira values quality",
            behavior_constraints=("Stay grounded",),
            speaking_style_tags=(),
        )
        npc_state = NPCState(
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
        result = DeterministicStubInference().generate(request, profile, npc_state, (), ())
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
        request = InteractionRequest(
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
            player_action=PlayerAction("dialogue", "This sounds like conflict", "npc.1"),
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
        result = DeterministicStubInference().generate(request, profile, npc_state, (), ())
        self.assertEqual(result.candidate.reaction_intent, "ask_clarification")
        self.assertIn("asks for a clearer, safer request", result.candidate.utterance)


if __name__ == "__main__":
    unittest.main()
