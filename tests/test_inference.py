import unittest

from world_kernel.domain import InteractionRequest
from world_kernel.domain import KernelOptions
from world_kernel.domain import NPCProfile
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
        result = DeterministicStubInference().generate(request, profile, ())
        self.assertTrue(result.candidate.fallback_used)
        self.assertEqual(result.inference_mode, "stub")
        self.assertGreaterEqual(len(result.candidate.grounding_refs), 1)
        self.assertIsNotNone(result.candidate.scene_extraction)
        scene_extraction = result.candidate.scene_extraction
        assert scene_extraction is not None
        self.assertEqual(scene_extraction.triples[1].relation, "requests")


if __name__ == "__main__":
    unittest.main()
