import unittest

from world_kernel.domain import DialogueTurn
from world_kernel.domain import ChronicleRecord
from world_kernel.domain import ChronicleRetrieval
from world_kernel.domain import InteractionRequest
from world_kernel.domain import KernelOptions
from world_kernel.domain import MemoryRecord
from world_kernel.domain import MemoryRetrieval
from world_kernel.domain import NPCEmotionalPosture
from world_kernel.domain import NPCGoal
from world_kernel.domain import NPCObligation
from world_kernel.domain import NPCRelationship
from world_kernel.domain import NPCState
from world_kernel.domain import NPCValue
from world_kernel.domain import PlayerAction
from world_kernel.domain import SceneExtraction
from world_kernel.domain import SceneTriple
from world_kernel.domain import WorldEventRequest
from world_kernel.domain import WorldIncident
from world_kernel.domain import WorldState
from world_kernel.domain import WorldBible
from world_kernel.domain import WorldBibleEntry
from world_kernel.domain import WorldEntity
from world_kernel.domain import WorldSnapshot


class DomainTestCase(unittest.TestCase):
    def test_world_snapshot_can_find_entity(self) -> None:
        npc = WorldEntity("npc.1", "npc", "Mira", (), ("Values quality",))
        snapshot = WorldSnapshot("Forge", (npc,), ("The forge closes at sundown",))
        self.assertEqual(snapshot.find_entity("npc.1"), npc)

    def test_interaction_request_serializes_to_contract_shape(self) -> None:
        request = InteractionRequest(
            request_id="req-1",
            timestamp="2026-04-01T19:15:00Z",
            scene_id="forge",
            player_action=PlayerAction(
                "dialogue", "Hello", "npc.1", player_intent_tags=("greet",)
            ),
            addressed_npc_id="npc.1",
            world_snapshot=WorldSnapshot(
                "Forge", (WorldEntity("npc.1", "npc", "Mira"),), ("Fact",)
            ),
            world_bible=WorldBible(
                (
                    WorldBibleEntry(
                        "topic-1",
                        "Forge Rules",
                        ("Mira keeps the forge orderly",),
                        ("npc.1",),
                    ),
                )
            ),
            recent_history=(DialogueTurn("player", "Hello"),),
            options=KernelOptions(),
        )
        serialized = request.to_dict()
        self.assertEqual(serialized["request_id"], "req-1")
        self.assertEqual(serialized["player_action"]["target_entity_id"], "npc.1")
        self.assertEqual(serialized["recent_history"][0]["speaker"], "player")
        self.assertEqual(
            serialized["world_bible"]["entries"][0]["title"], "Forge Rules"
        )

    def test_world_bible_can_lookup_facts_for_entity(self) -> None:
        world_bible = WorldBible(
            (
                WorldBibleEntry(
                    "topic-1",
                    "Forge Rules",
                    ("Mira keeps the forge orderly",),
                    ("npc.1",),
                ),
                WorldBibleEntry(
                    "topic-2", "Town Lore", ("The square is busiest at dusk",), ()
                ),
            )
        )
        self.assertEqual(
            world_bible.facts_for_entity("npc.1"), ("Mira keeps the forge orderly",)
        )

    def test_scene_extraction_serializes_triples(self) -> None:
        extraction = SceneExtraction(
            scene_parameters=("Forge", "forge"),
            triples=(SceneTriple("player", "requests", "Mira"),),
        )
        serialized = extraction.to_dict()
        self.assertEqual(serialized["triples"][0]["object"], "Mira")

    def test_memory_record_serializes_richer_metadata(self) -> None:
        memory = MemoryRecord(
            memory_id="memory-1",
            npc_id="npc.1",
            summary="Mira offered a constrained repair",
            source_request_id="req-1",
            salience=2,
            created_at="2026-04-01T19:15:00Z",
            context=MemoryRecord.Context(
                scene_id="forge",
                related_entity_ids=("npc.1", "anvil.1"),
                player_intent_tags=("repair",),
            ),
            metadata=MemoryRecord.Metadata(
                evidence_refs=("The forge closes at sundown",),
                keywords=("request_service", "forge"),
            ),
        )
        serialized = memory.to_dict()
        self.assertEqual(serialized["context"]["scene_id"], "forge")
        self.assertEqual(
            serialized["metadata"]["keywords"], ["request_service", "forge"]
        )

    def test_memory_retrieval_exposes_inspectable_summary_view(self) -> None:
        retrieval = MemoryRetrieval(
            npc_id="npc.1",
            records=(
                MemoryRecord(
                    memory_id="memory-1",
                    npc_id="npc.1",
                    summary="Mira offered a constrained repair",
                    source_request_id="req-1",
                    salience=2,
                    created_at="2026-04-01T19:15:00Z",
                ),
            ),
        )
        serialized = retrieval.to_dict()
        self.assertEqual(retrieval.summaries, ("Mira offered a constrained repair",))
        self.assertEqual(serialized["record_ids"], ["memory-1"])

    def test_chronicle_record_serializes_kernel_owned_world_event(self) -> None:
        chronicle = ChronicleRecord(
            chronicle_id="chronicle-1",
            npc_id="npc.1",
            summary="Player used request_service with npc.1: Can you repair this?",
            occurred_at="2026-04-01T19:15:00Z",
            context=ChronicleRecord.Context(
                scene_id="forge",
                related_entity_ids=("npc.1",),
                request_id="req-1",
            ),
            metadata=ChronicleRecord.Metadata(
                evidence_refs=("The forge closes at sundown",),
                keywords=("request_service", "forge"),
            ),
        )
        serialized = chronicle.to_dict()
        self.assertEqual(serialized["record_type"], "world_event")
        self.assertEqual(serialized["context"]["request_id"], "req-1")

    def test_chronicle_retrieval_exposes_inspectable_summary_view(self) -> None:
        retrieval = ChronicleRetrieval(
            npc_id="npc.1",
            records=(
                ChronicleRecord(
                    chronicle_id="chronicle-1",
                    npc_id="npc.1",
                    summary="Player used request_service with npc.1: Can you repair this?",
                    occurred_at="2026-04-01T19:15:00Z",
                ),
            ),
        )
        serialized = retrieval.to_dict()
        self.assertEqual(
            retrieval.summaries,
            ("Player used request_service with npc.1: Can you repair this?",),
        )
        self.assertEqual(serialized["record_ids"], ["chronicle-1"])

    def test_npc_state_serializes_lean_reasoning_shape(self) -> None:
        npc_state = NPCState(
            npc_id="npc.1",
            updated_at="2026-04-01T19:15:00Z",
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
                    basis="request_service",
                ),
            ),
            values=(NPCValue(principle="Mira values quality"),),
            stable_traits=("working",),
        )
        serialized = npc_state.to_dict()
        self.assertEqual(
            serialized["goals"][0]["summary"], "Address the player's request_service"
        )
        self.assertEqual(serialized["emotional_posture"]["focus"], "forge")
        relationship = npc_state.relationship_for("player")
        assert relationship is not None
        self.assertEqual(relationship.trust, "open")

    def test_world_event_request_serializes_transport_neutral_shape(self) -> None:
        request = WorldEventRequest(
            event_id="event-1",
            timestamp="2026-04-01T19:20:00Z",
            scene_id="forge",
            summary="A forge fire caused smoke in the market lane",
            related_entity_ids=("npc.1", "forge.1"),
            observed_npc_ids=("npc.1",),
            keywords=("fire", "smoke"),
            evidence_refs=("simulation.tick.120",),
        )
        serialized = request.to_dict()
        self.assertEqual(serialized["event_id"], "event-1")
        self.assertEqual(serialized["observed_npc_ids"], ["npc.1"])

    def test_world_state_serializes_continuity_summary(self) -> None:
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
        serialized = world_state.to_dict()
        self.assertEqual(serialized["tension"], 2)
        self.assertIn(
            "World tension is 2 after recent engine events",
            serialized["continuity_summaries"],
        )


if __name__ == "__main__":
    unittest.main()
