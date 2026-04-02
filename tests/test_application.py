import tempfile
import unittest
from pathlib import Path

from world_kernel.application import InteractionService
from world_kernel.domain import InteractionRequest
from world_kernel.domain import KernelOptions
from world_kernel.domain import PlayerAction
from world_kernel.domain import WorldBible
from world_kernel.domain import WorldBibleEntry
from world_kernel.domain import WorldEntity
from world_kernel.domain import WorldSnapshot
from world_kernel.inference import DeterministicStubInference
from world_kernel.persistence import FileKernelStore


def build_request() -> InteractionRequest:
    return InteractionRequest(
        request_id="req-1",
        timestamp="2026-04-01T19:15:00Z",
        scene_id="forge",
        player_action=PlayerAction("request_service", "Can you repair this?", "npc.1"),
        addressed_npc_id="npc.1",
        world_snapshot=WorldSnapshot(
            scene_summary="Forge",
            entities=(
                WorldEntity(
                    "npc.1", "npc", "Mira", ("working",), ("Mira values quality",)
                ),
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


class ApplicationTestCase(unittest.TestCase):
    def test_handle_returns_successful_response(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            service = InteractionService(
                FileKernelStore(Path(temp_dir)), DeterministicStubInference()
            )
            envelope = service.handle(build_request())
            self.assertEqual(envelope.status, "ok")
            self.assertIsNotNone(envelope.response)
            response = envelope.response
            assert response is not None
            self.assertEqual(envelope.trace.inference_mode, "stub")
            self.assertIn(
                "Mira avoids rushed masterwork promises",
                response.grounding_refs,
            )

    def test_handle_returns_error_envelope_for_invalid_request(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            service = InteractionService(
                FileKernelStore(Path(temp_dir)), DeterministicStubInference()
            )
            invalid_request = InteractionRequest(
                request_id="req-2",
                timestamp="invalid",
                scene_id="forge",
                player_action=PlayerAction(
                    "request_service", "Can you repair this?", "npc.1"
                ),
                addressed_npc_id="npc.1",
                world_snapshot=build_request().world_snapshot,
                options=KernelOptions(),
            )
            envelope = service.handle(invalid_request)
            self.assertEqual(envelope.status, "error")
            error = envelope.error
            assert error is not None
            self.assertEqual(error.code, "INVALID_REQUEST")


if __name__ == "__main__":
    unittest.main()
