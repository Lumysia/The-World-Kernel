import unittest

from world_kernel.domain import InteractionRequest
from world_kernel.domain import InteractionResponseCandidate
from world_kernel.domain import KernelOptions
from world_kernel.domain import PlayerAction
from world_kernel.domain import SuggestedEffect
from world_kernel.domain import WorldEntity
from world_kernel.domain import WorldSnapshot
from world_kernel.validation import ValidationError
from world_kernel.validation import validate_request
from world_kernel.validation import validate_response


def build_request() -> InteractionRequest:
    return InteractionRequest(
        request_id="req-1",
        timestamp="2026-04-01T19:15:00Z",
        scene_id="forge",
        player_action=PlayerAction("dialogue", "Hello", "npc.1"),
        addressed_npc_id="npc.1",
        world_snapshot=WorldSnapshot(
            scene_summary="Forge",
            entities=(
                WorldEntity("npc.1", "npc", "Mira", (), ("Mira values quality",)),
            ),
            world_facts=("The forge closes at sundown",),
        ),
        options=KernelOptions(strict_grounding=True),
    )


class ValidationTestCase(unittest.TestCase):
    def test_validate_request_accepts_valid_payload(self) -> None:
        checks = validate_request(build_request())
        self.assertEqual(checks[0].name, "npc_target_valid")

    def test_validate_request_rejects_missing_npc(self) -> None:
        invalid_request = build_request()
        invalid_request = InteractionRequest(
            request_id=invalid_request.request_id,
            timestamp=invalid_request.timestamp,
            scene_id=invalid_request.scene_id,
            player_action=invalid_request.player_action,
            addressed_npc_id="npc.unknown",
            world_snapshot=invalid_request.world_snapshot,
            options=invalid_request.options,
        )
        with self.assertRaises(ValidationError):
            validate_request(invalid_request)

    def test_validate_response_rejects_missing_grounding_in_strict_mode(self) -> None:
        candidate = InteractionResponseCandidate(
            utterance="Mira answers.",
            reaction_intent="answer",
            suggested_state_effects=(
                SuggestedEffect("proposal", "Engine may interpret this answer"),
            ),
            grounding_refs=(),
            consistency_notes=(),
            fallback_used=True,
        )
        with self.assertRaises(ValidationError):
            validate_response(build_request(), candidate)


if __name__ == "__main__":
    unittest.main()
