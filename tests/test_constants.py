import unittest

from world_kernel.constants import ALLOWED_EFFECT_TYPES
from world_kernel.constants import ALLOWED_REACTION_INTENTS
from world_kernel.constants import MEMORY_RECORD_TYPE_SUMMARY
from world_kernel.constants import SCENE_RELATION_REQUESTS
from world_kernel.constants import SUPPORTED_ACTION_TYPES


class ConstantsTestCase(unittest.TestCase):
    def test_supported_action_types_are_defined(self) -> None:
        self.assertIn("dialogue", SUPPORTED_ACTION_TYPES)
        self.assertIn("request_service", SUPPORTED_ACTION_TYPES)
        self.assertIn("inspect", SUPPORTED_ACTION_TYPES)
        self.assertIn("use", SUPPORTED_ACTION_TYPES)
        self.assertIn("attack", SUPPORTED_ACTION_TYPES)

    def test_allowed_reaction_intents_are_defined(self) -> None:
        self.assertIn("answer", ALLOWED_REACTION_INTENTS)
        self.assertIn("accept_with_constraint", ALLOWED_REACTION_INTENTS)

    def test_allowed_effect_types_are_defined(self) -> None:
        self.assertIn("proposal", ALLOWED_EFFECT_TYPES)
        self.assertIn("memory_hint", ALLOWED_EFFECT_TYPES)

    def test_new_mvp_support_constants_are_defined(self) -> None:
        self.assertEqual(MEMORY_RECORD_TYPE_SUMMARY, "summary")
        self.assertEqual(SCENE_RELATION_REQUESTS, "requests")


if __name__ == "__main__":
    unittest.main()
