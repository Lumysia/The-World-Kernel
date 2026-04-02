import unittest

from world_kernel.domain import DialogueTurn
from world_kernel.domain import InteractionRequest
from world_kernel.domain import KernelOptions
from world_kernel.domain import PlayerAction
from world_kernel.domain import SceneExtraction
from world_kernel.domain import SceneTriple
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
            player_action=PlayerAction("dialogue", "Hello", "npc.1", ("greet",)),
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


if __name__ == "__main__":
    unittest.main()
