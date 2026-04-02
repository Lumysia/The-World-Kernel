import tempfile
import unittest
from pathlib import Path

from world_kernel.domain import InteractionTrace
from world_kernel.domain import MemoryRecord
from world_kernel.domain import PolicyCheckResult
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


if __name__ == "__main__":
    unittest.main()
