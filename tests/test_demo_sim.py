import unittest

from world_kernel.demo_bridge import build_interaction_payload
from world_kernel.demo_bridge import build_world_event_payload
from world_kernel.demo_sim import VillageSimulation
from world_kernel.demo_sim import generate_village


class DemoSimulationTestCase(unittest.TestCase):
    def test_generate_village_is_deterministic_for_same_seed(self) -> None:
        first = generate_village(seed=11)
        second = generate_village(seed=11)
        self.assertEqual(first.tiles, second.tiles)
        self.assertEqual(first.npcs[0].facts, second.npcs[0].facts)
        self.assertEqual(len(first.npcs), 6)

    def test_simulation_advances_clock_and_moves_npcs(self) -> None:
        simulation = VillageSimulation.create(seed=7)
        before = simulation.npc_states["npc.guard.ren"].position
        simulation.advance(steps=2)
        after = simulation.npc_states["npc.guard.ren"].position
        self.assertNotEqual(before, after)
        self.assertEqual(simulation.clock_label, "Day 1 07:30")

    def test_bridge_builds_kernel_interaction_payload(self) -> None:
        simulation = VillageSimulation.create(seed=7)
        payload = build_interaction_payload(
            simulation,
            npc_id="npc.blacksmith.mira",
            utterance="How busy is the forge today?",
            history=[{"speaker": "player", "content": "Hello."}],
        )
        self.assertEqual(payload["addressed_npc_id"], "npc.blacksmith.mira")
        self.assertEqual(payload["player_action"]["action_type"], "ask_question")
        self.assertTrue(payload["world_snapshot"]["entities"])
        self.assertTrue(payload["world_bible"]["entries"])

    def test_bridge_builds_world_event_payload(self) -> None:
        simulation = VillageSimulation.create(seed=7)
        event = simulation.inject_manual_event(
            "Villagers gather around the well.",
            keywords=("crowd", "gossip"),
            observed_npc_ids=("npc.innkeeper.sella",),
        )
        payload = build_world_event_payload(event)
        self.assertEqual(payload["authority"], "engine")
        self.assertEqual(payload["summary"], "Villagers gather around the well.")
        self.assertEqual(payload["keywords"], ["crowd", "gossip"])


if __name__ == "__main__":
    unittest.main()
