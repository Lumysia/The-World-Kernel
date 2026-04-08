import tempfile
import unittest
from pathlib import Path

from world_kernel.constants import CONTEXT_REASON_ENTITY_MATCH
from world_kernel.constants import CONTEXT_REASON_INTENT_MATCH
from world_kernel.constants import CONTEXT_REASON_SCENE_MATCH
from world_kernel.application import InteractionService
from world_kernel.domain import ChronicleRecord
from world_kernel.domain import InteractionRequest
from world_kernel.domain import KernelOptions
from world_kernel.domain import MemoryRecord
from world_kernel.domain import PlayerAction
from world_kernel.domain import WorldEventRequest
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

    def test_handle_persists_richer_memory_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = FileKernelStore(Path(temp_dir))
            service = InteractionService(store, DeterministicStubInference())
            service.handle(build_request())
            loaded = store.load_recent_memory("npc.1", 3)
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0].context.scene_id, "forge")
            self.assertEqual(loaded[0].context.related_entity_ids, ("npc.1",))
            self.assertEqual(
                loaded[0].metadata.keywords,
                ("request_service", "forge"),
            )
            self.assertIn(
                "Mira avoids rushed masterwork promises",
                loaded[0].metadata.evidence_refs,
            )

    def test_handle_persists_kernel_owned_chronicle_context(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = FileKernelStore(Path(temp_dir))
            service = InteractionService(store, DeterministicStubInference())
            service.handle(build_request())
            retrieval = store.load_chronicle_retrieval("npc.1", 3)
            self.assertEqual(len(retrieval.records), 1)
            self.assertEqual(retrieval.records[0].context.request_id, "req-1")
            self.assertEqual(retrieval.records[0].context.scene_id, "forge")
            self.assertEqual(
                retrieval.records[0].summary,
                "Player used request_service with npc.1: Can you repair this?",
            )

    def test_handle_persists_kernel_owned_npc_state(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = FileKernelStore(Path(temp_dir))
            service = InteractionService(store, DeterministicStubInference())
            service.handle(build_request())
            npc_state = store.load_npc_state("npc.1")
            self.assertEqual(
                npc_state.goals[0].summary,
                "Address the player's request_service",
            )
            self.assertEqual(npc_state.obligations[0].source, "world_bible")
            self.assertEqual(npc_state.relationships[0].target_entity_id, "player")
            self.assertEqual(npc_state.emotional_posture.focus, "forge")

    def test_handle_selects_scene_entity_and_intent_relevant_context(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = FileKernelStore(Path(temp_dir))
            service = InteractionService(store, DeterministicStubInference())
            store.save_memory(
                MemoryRecord(
                    memory_id="memory-1",
                    npc_id="npc.1",
                    summary="Relevant forge repair memory",
                    source_request_id="req-memory-1",
                    salience=1,
                    created_at="2026-04-01T19:15:01Z",
                    context=MemoryRecord.Context(
                        scene_id="forge",
                        related_entity_ids=("npc.1",),
                        player_intent_tags=("repair",),
                    ),
                )
            )
            store.save_memory(
                MemoryRecord(
                    memory_id="memory-2",
                    npc_id="npc.1",
                    summary="Less relevant market memory",
                    source_request_id="req-memory-2",
                    salience=2,
                    created_at="2026-04-01T19:15:02Z",
                    context=MemoryRecord.Context(
                        scene_id="market",
                        related_entity_ids=("merchant.2",),
                        player_intent_tags=("trade",),
                    ),
                )
            )
            store.save_chronicle(
                ChronicleRecord(
                    chronicle_id="chronicle-1",
                    npc_id="npc.1",
                    summary="Forge continuity record",
                    occurred_at="2026-04-01T19:15:03Z",
                    context=ChronicleRecord.Context(
                        scene_id="forge",
                        related_entity_ids=("npc.1",),
                        request_id="req-history-1",
                    ),
                    metadata=ChronicleRecord.Metadata(keywords=("repair",)),
                )
            )
            store.save_chronicle(
                ChronicleRecord(
                    chronicle_id="chronicle-2",
                    npc_id="npc.1",
                    summary="Irrelevant market continuity record",
                    occurred_at="2026-04-01T19:15:04Z",
                    context=ChronicleRecord.Context(
                        scene_id="market",
                        related_entity_ids=("merchant.2",),
                        request_id="req-history-2",
                    ),
                    metadata=ChronicleRecord.Metadata(keywords=("trade",)),
                )
            )
            request = build_request()
            request = InteractionRequest(
                request_id=request.request_id,
                timestamp=request.timestamp,
                scene_id=request.scene_id,
                player_action=PlayerAction(
                    action_type=request.player_action.action_type,
                    utterance=request.player_action.utterance,
                    target_entity_id=request.player_action.target_entity_id,
                    player_intent_tags=("repair",),
                ),
                addressed_npc_id=request.addressed_npc_id,
                world_snapshot=request.world_snapshot,
                world_bible=request.world_bible,
                options=request.options,
            )

            envelope = service.handle(request)

            self.assertEqual(envelope.status, "ok")
            trace = envelope.trace
            assert trace.working_context is not None
            self.assertEqual(
                trace.working_context.memory.records[0].summary,
                "Relevant forge repair memory",
            )
            self.assertEqual(
                trace.working_context.chronicle.records[0].summary,
                "Forge continuity record",
            )
            self.assertEqual(
                trace.working_context.selected_memory[0].reasons,
                (
                    CONTEXT_REASON_SCENE_MATCH,
                    CONTEXT_REASON_ENTITY_MATCH,
                    CONTEXT_REASON_INTENT_MATCH,
                ),
            )

    def test_handle_persists_trace_working_context(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = FileKernelStore(Path(temp_dir))
            service = InteractionService(store, DeterministicStubInference())
            service.handle(build_request())
            loaded_traces = store.load_traces()
            self.assertEqual(len(loaded_traces), 1)
            self.assertIsNotNone(loaded_traces[0].working_context)
            working_context = loaded_traces[0].working_context
            assert working_context is not None
            self.assertEqual(working_context.scene_id, "forge")
            self.assertEqual(working_context.npc_state.npc_id, "npc.1")

    def test_ingest_world_event_persists_chronicle_and_world_state(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = FileKernelStore(Path(temp_dir))
            service = InteractionService(store, DeterministicStubInference())
            envelope = service.ingest_world_event(
                WorldEventRequest(
                    event_id="event-1",
                    timestamp="2026-04-01T19:20:00Z",
                    scene_id="forge",
                    summary="A forge fire caused smoke in the market lane",
                    related_entity_ids=("npc.1", "forge.1"),
                    observed_npc_ids=("npc.1",),
                    keywords=("fire", "smoke"),
                    evidence_refs=("simulation.tick.120",),
                )
            )
            self.assertEqual(envelope.status, "ok")
            retrieval = store.load_chronicle_retrieval("npc.1", 3)
            self.assertEqual(
                retrieval.records[0].summary,
                envelope.world_state.recent_incidents[0].summary,
            )
            self.assertEqual(retrieval.records[0].context.request_id, "event-1")
            self.assertEqual(store.load_world_state().tension, 2)

    def test_handle_includes_evolved_world_continuity_after_ingestion(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = FileKernelStore(Path(temp_dir))
            service = InteractionService(store, DeterministicStubInference())
            service.ingest_world_event(
                WorldEventRequest(
                    event_id="event-1",
                    timestamp="2026-04-01T19:20:00Z",
                    scene_id="forge",
                    summary="A forge fire caused smoke in the market lane",
                    related_entity_ids=("npc.1", "forge.1"),
                    observed_npc_ids=("npc.1",),
                    keywords=("fire", "smoke"),
                )
            )

            envelope = service.handle(build_request())

            self.assertEqual(envelope.status, "ok")
            assert envelope.response is not None
            self.assertIn(
                "World tension is 2 after recent engine events",
                envelope.response.grounding_refs,
            )
            assert envelope.trace.working_context is not None
            self.assertEqual(envelope.trace.working_context.world_state.tension, 2)
            self.assertEqual(
                envelope.trace.working_context.world_state.recent_incidents[0].summary,
                "A forge fire caused smoke in the market lane",
            )


if __name__ == "__main__":
    unittest.main()
