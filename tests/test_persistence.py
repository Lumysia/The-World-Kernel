import tempfile
import unittest
import json
from pathlib import Path

from world_kernel.domain import InteractionTrace
from world_kernel.domain import ChronicleRecord
from world_kernel.domain import MemoryRecord
from world_kernel.domain import NPCGoal
from world_kernel.domain import NPCState
from world_kernel.domain import PolicyCheckResult
from world_kernel.domain import WorldIncident
from world_kernel.domain import WorldState
from world_kernel.persistence import FileKernelStore


class PersistenceTestCase(unittest.TestCase):
    def test_store_saves_and_loads_memory(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = FileKernelStore(Path(temp_dir))
            memory = MemoryRecord(
                memory_id="memory-1",
                npc_id="npc.1",
                summary="Mira offered a constrained repair",
                source_request_id="req-1",
                salience=1,
                created_at="2026-04-01T19:15:00Z",
            )
            store.save_memory(memory)
            loaded = store.load_recent_memory("npc.1", 3)
            self.assertEqual(loaded[0].summary, memory.summary)

    def test_store_loads_legacy_memory_payload_with_compatible_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            base_path = Path(temp_dir)
            store = FileKernelStore(base_path)
            memory_directory = base_path / "memory"
            (memory_directory / "memory-legacy.json").write_text(
                json.dumps(
                    {
                        "memory_id": "memory-legacy",
                        "npc_id": "npc.1",
                        "summary": "Legacy memory payload",
                        "source_request_id": "req-legacy",
                        "salience": 1,
                        "created_at": "2026-04-01T19:15:00Z",
                    }
                ),
                encoding="utf-8",
            )
            loaded = store.load_recent_memory("npc.1", 3)
            self.assertEqual(loaded[0].record_type, "episodic")
            self.assertEqual(loaded[0].context.scene_id, "")
            self.assertEqual(loaded[0].metadata.keywords, ())

    def test_store_loads_memory_retrieval_with_deterministic_ordering(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = FileKernelStore(Path(temp_dir))
            store.save_memory(
                MemoryRecord(
                    memory_id="memory-2",
                    npc_id="npc.1",
                    summary="Lower salience recent memory",
                    source_request_id="req-2",
                    salience=1,
                    created_at="2026-04-01T19:15:02Z",
                    context=MemoryRecord.Context(scene_id="forge"),
                )
            )
            store.save_memory(
                MemoryRecord(
                    memory_id="memory-1",
                    npc_id="npc.1",
                    summary="Higher salience older memory",
                    source_request_id="req-1",
                    salience=2,
                    created_at="2026-04-01T19:15:01Z",
                    metadata=MemoryRecord.Metadata(keywords=("repair",)),
                )
            )
            retrieval = store.load_memory_retrieval("npc.1", 5)
            self.assertEqual(
                tuple(record.memory_id for record in retrieval.records),
                ("memory-1", "memory-2"),
            )
            self.assertEqual(retrieval.summaries[0], "Higher salience older memory")
            self.assertEqual(retrieval.to_dict()["record_count"], 2)

    def test_store_saves_and_loads_chronicle_retrieval_deterministically(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = FileKernelStore(Path(temp_dir))
            store.save_chronicle(
                ChronicleRecord(
                    chronicle_id="chronicle-2",
                    npc_id="npc.1",
                    summary="Later world event",
                    occurred_at="2026-04-01T19:15:02Z",
                )
            )
            store.save_chronicle(
                ChronicleRecord(
                    chronicle_id="chronicle-1",
                    npc_id="npc.1",
                    summary="Earlier world event",
                    occurred_at="2026-04-01T19:15:01Z",
                    context=ChronicleRecord.Context(request_id="req-1"),
                )
            )
            retrieval = store.load_chronicle_retrieval("npc.1", 5)
            self.assertEqual(
                tuple(record.chronicle_id for record in retrieval.records),
                ("chronicle-2", "chronicle-1"),
            )
            self.assertEqual(retrieval.records[1].context.request_id, "req-1")

    def test_store_loads_legacy_chronicle_payload_with_compatible_defaults(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            base_path = Path(temp_dir)
            store = FileKernelStore(base_path)
            chronicle_directory = base_path / "chronicle"
            (chronicle_directory / "chronicle-legacy.json").write_text(
                json.dumps(
                    {
                        "chronicle_id": "chronicle-legacy",
                        "npc_id": "npc.1",
                        "summary": "Legacy chronicle payload",
                        "occurred_at": "2026-04-01T19:15:00Z",
                    }
                ),
                encoding="utf-8",
            )
            retrieval = store.load_chronicle_retrieval("npc.1", 3)
            self.assertEqual(retrieval.records[0].record_type, "world_event")
            self.assertEqual(retrieval.records[0].context.scene_id, "")
            self.assertEqual(retrieval.records[0].metadata.keywords, ())

    def test_store_compacts_older_memory_into_summary_record(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = FileKernelStore(Path(temp_dir))
            for index in range(5):
                store.save_memory(
                    MemoryRecord(
                        memory_id=f"memory-{index}",
                        npc_id="npc.1",
                        summary=f"memory summary {index}",
                        source_request_id=f"req-{index}",
                        salience=1,
                        created_at=f"2026-04-01T19:15:0{index}Z",
                    )
                )
            loaded = store.load_recent_memory("npc.1", 10)
            self.assertEqual(len(loaded), 4)
            self.assertTrue(any(record.record_type == "summary" for record in loaded))
            summary_record = next(
                record for record in loaded if record.record_type == "summary"
            )
            self.assertEqual(summary_record.context.scene_id, "")

    def test_store_saves_trace(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = FileKernelStore(Path(temp_dir))
            trace = InteractionTrace(
                request_id="req-1",
                status="ok",
                inference_mode="stub",
                latency_ms=12,
                policy_checks=(PolicyCheckResult("npc_target_valid", True, "valid"),),
                created_at="2026-04-01T19:15:00Z",
            )
            trace_path = store.save_trace(trace)
            self.assertTrue(trace_path.exists())

    def test_store_saves_and_loads_npc_state(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = FileKernelStore(Path(temp_dir))
            npc_state = NPCState(
                npc_id="npc.1",
                updated_at="2026-04-01T19:15:00Z",
                goals=(NPCGoal(summary="Address the player's request_service"),),
                stable_traits=("working",),
            )
            store.save_npc_state(npc_state)
            loaded = store.load_npc_state("npc.1")
            self.assertEqual(loaded.goals[0].summary, npc_state.goals[0].summary)
            self.assertEqual(loaded.stable_traits, ("working",))

    def test_store_loads_missing_npc_state_with_compatible_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = FileKernelStore(Path(temp_dir))
            loaded = store.load_npc_state("npc.1")
            self.assertEqual(loaded.npc_id, "npc.1")
            self.assertEqual(loaded.goals, ())
            self.assertEqual(loaded.stable_traits, ())

    def test_store_loads_saved_traces(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = FileKernelStore(Path(temp_dir))
            trace = InteractionTrace(
                request_id="req-1",
                status="ok",
                inference_mode="stub",
                latency_ms=12,
                policy_checks=(PolicyCheckResult("npc_target_valid", True, "valid"),),
                created_at="2026-04-01T19:15:00Z",
            )
            store.save_trace(trace)
            loaded = store.load_traces()
            self.assertEqual(loaded[0].request_id, "req-1")

    def test_store_saves_and_loads_world_state(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = FileKernelStore(Path(temp_dir))
            world_state = WorldState(
                updated_at="2026-04-01T19:20:00Z",
                last_event_at="2026-04-01T19:20:00Z",
                tension=2,
                recent_incidents=(
                    WorldIncident(
                        summary="A forge fire caused smoke in the market lane",
                        occurred_at="2026-04-01T19:20:00Z",
                        scene_id="forge",
                        related_entity_ids=("npc.1",),
                        keywords=("fire",),
                    ),
                ),
            )
            store.save_world_state(world_state)
            loaded = store.load_world_state()
            self.assertEqual(loaded.tension, 2)
            self.assertEqual(loaded.recent_incidents[0].scene_id, "forge")


if __name__ == "__main__":
    unittest.main()
