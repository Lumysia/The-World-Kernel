import unittest
from typing import cast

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
        simulation.player_position = (6, 5)
        simulation.npc_states["npc.blacksmith.mira"].position = (6, 5)
        simulation.perform_action(
            action_type="attack",
            target_entity_id="npc.blacksmith.mira",
            item_entity_id="",
            utterance="",
        )
        payload = build_interaction_payload(
            simulation,
            action_type="dialogue",
            npc_id="npc.blacksmith.mira",
            utterance="How busy is the forge today?",
            target_entity_id="npc.blacksmith.mira",
            history=[{"speaker": "player", "content": "Hello."}],
        )
        player_action = cast(dict[str, object], payload["player_action"])
        world_snapshot = cast(dict[str, object], payload["world_snapshot"])
        world_bible = cast(dict[str, object], payload["world_bible"])
        world_facts = cast(list[str], world_snapshot["world_facts"])
        self.assertEqual(payload["addressed_npc_id"], "npc.blacksmith.mira")
        self.assertEqual(player_action["action_type"], "ask_question")
        self.assertTrue(world_snapshot["entities"])
        self.assertTrue(world_bible["entries"])
        self.assertTrue(
            any("current item-related condition" in fact for fact in world_facts)
        )
        self.assertTrue(any("current status is shaken" in fact for fact in world_facts))

    def test_simulation_give_and_use_apply_authoritative_item_changes(self) -> None:
        simulation = VillageSimulation.create(seed=7)
        simulation.player_position = (8, 4)
        simulation.npc_states["npc.blacksmith.mira"].position = (8, 4)

        eat_result = simulation.perform_action(
            action_type="use",
            target_entity_id="player",
            item_entity_id="item.bread.ration",
            utterance="",
        )
        self.assertTrue(eat_result.ok)
        self.assertIn("eats the Bread Ration", eat_result.narration)
        self.assertNotIn("item.bread.ration", simulation.inventory_by_holder["player"])

        give_result = simulation.perform_action(
            action_type="offer_item",
            target_entity_id="npc.blacksmith.mira",
            item_entity_id="item.ore.sample",
            utterance="",
        )
        self.assertTrue(give_result.ok)
        self.assertNotIn("item.ore.sample", simulation.inventory_by_holder["player"])
        self.assertIn(
            "item.ore.sample", simulation.inventory_by_holder["npc.blacksmith.mira"]
        )
        self.assertIn("repair queue", give_result.narration)

        use_result = simulation.perform_action(
            action_type="use",
            target_entity_id="npc.blacksmith.mira",
            item_entity_id="item.salve.small",
            utterance="",
        )
        self.assertTrue(use_result.ok)
        self.assertNotIn("item.salve.small", simulation.inventory_by_holder["player"])
        self.assertIn("cough eases", use_result.narration)
        condition = simulation.describe_npc_condition("npc.blacksmith.mira")
        self.assertIsNotNone(condition)
        condition = cast(dict[str, object], condition)
        self.assertTrue(condition["resolved"])

    def test_simulation_inspect_and_attack_are_supported(self) -> None:
        simulation = VillageSimulation.create(seed=7)
        simulation.player_position = (6, 5)
        simulation.npc_states["npc.guard.ren"].position = (6, 5)

        inspect_result = simulation.perform_action(
            action_type="inspect",
            target_entity_id="item.apple.fallen",
            item_entity_id="",
            utterance="",
        )
        self.assertIn("bruised", inspect_result.narration)

        npc_inspect = simulation.perform_action(
            action_type="inspect",
            target_entity_id="npc.guard.ren",
            item_entity_id="",
            utterance="",
        )
        self.assertIn("Watching for items tagged", npc_inspect.narration)

        attack_result = simulation.perform_action(
            action_type="attack",
            target_entity_id="npc.guard.ren",
            item_entity_id="",
            utterance="",
        )
        self.assertTrue(attack_result.ok)
        self.assertIsNotNone(attack_result.event)
        attack_event = attack_result.event
        assert attack_event is not None
        self.assertEqual(attack_event.keywords[0], "attack")
        self.assertIn("shaken", attack_result.narration)
        status = simulation.describe_npc_status("npc.guard.ren")
        self.assertEqual(status["code"], "shaken")
        self.assertFalse(cast(bool, status["is_default"]))

        npc_inspect_after_attack = simulation.perform_action(
            action_type="inspect",
            target_entity_id="npc.guard.ren",
            item_entity_id="",
            utterance="",
        )
        self.assertIn("Current status: shaken", npc_inspect_after_attack.narration)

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

    def test_serialized_state_exposes_npc_item_metadata(self) -> None:
        simulation = VillageSimulation.create(seed=7)
        simulation.player_position = (6, 5)
        simulation.npc_states["npc.blacksmith.mira"].position = (6, 5)
        simulation.perform_action(
            action_type="attack",
            target_entity_id="npc.blacksmith.mira",
            item_entity_id="",
            utterance="",
        )
        state = simulation.serialize()
        npcs = cast(list[dict[str, object]], state["npcs"])
        mira = next(npc for npc in npcs if npc["npc_id"] == "npc.blacksmith.mira")
        self.assertTrue(mira["held_items"])
        self.assertIn("metal", cast(list[object], mira["wanted_item_tags"]))
        self.assertIn("Need:", cast(str, mira["item_focus"]))
        status = cast(dict[str, object], mira["status"])
        self.assertEqual(status["code"], "shaken")
        self.assertFalse(cast(bool, status["is_default"]))


if __name__ == "__main__":
    unittest.main()
