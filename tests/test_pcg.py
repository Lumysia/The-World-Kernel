"""Tests for the Narrative-to-Scene PCG pipeline."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from world_kernel.pcg import (
    OROTriple,
    PCG_EXTRACTION_MODE_DETERMINISTIC,
    PCG_EXTRACTION_MODE_LITELLM,
    PCGExtractionConfig,
    extract_triples,
    extract_triples_with_inference,
    generate_tilemap,
    narrative_to_tilemap,
    triples_to_parameters,
)


class ExtractTriplesTestCase(unittest.TestCase):
    def test_simple_sentence(self) -> None:
        text = "Ancient ruins in the marsh."
        triples = extract_triples(text)
        self.assertEqual(len(triples), 1)
        self.assertEqual(triples[0].subject, "ruins")
        self.assertEqual(triples[0].relation, "in")
        self.assertEqual(triples[0].object_, "marsh")

    def test_multiple_triples(self) -> None:
        text = "A village near the forest, with ruins beside the river."
        triples = extract_triples(text)
        self.assertGreaterEqual(len(triples), 2)
        subjects = {t.subject for t in triples}
        self.assertIn("village", subjects)
        self.assertIn("ruins", subjects)

    def test_no_recognized_objects(self) -> None:
        text = "The sky was blue and the air was crisp."
        triples = extract_triples(text)
        self.assertEqual(len(triples), 0)

    def test_synonyms(self) -> None:
        text = "A swamp next to the woods."
        triples = extract_triples(text)
        self.assertEqual(len(triples), 1)
        self.assertEqual(triples[0].subject, "marsh")
        self.assertEqual(triples[0].object_, "forest")

    def test_directional_relation(self) -> None:
        text = "The castle north of the village."
        triples = extract_triples(text)
        self.assertEqual(len(triples), 1)
        self.assertEqual(triples[0].relation, "north_of")

    def test_deduplication(self) -> None:
        text = "Ruins in marsh. The ruins sit in the marsh."
        triples = extract_triples(text)
        self.assertEqual(len(triples), 1)


class TriplesToParametersTestCase(unittest.TestCase):
    def test_empty_triples(self) -> None:
        params = triples_to_parameters([])
        self.assertEqual(params.primary_biome, "grass")
        self.assertEqual(len(params.feature_placements), 0)

    def test_water_objects_raise_water_level(self) -> None:
        triples = [OROTriple("village", "near", "river")]
        params = triples_to_parameters(triples)
        self.assertGreater(params.water_level, 0.15)

    def test_mountain_objects_raise_elevation(self) -> None:
        triples = [OROTriple("castle", "overlooking", "mountain")]
        params = triples_to_parameters(triples)
        self.assertGreater(params.elevation_bias, 0.0)

    def test_feature_placements_created(self) -> None:
        triples = [
            OROTriple("ruins", "in", "marsh"),
            OROTriple("tower", "near", "forest"),
        ]
        params = triples_to_parameters(triples)
        self.assertEqual(len(params.feature_placements), 2)


class GenerateTilemapTestCase(unittest.TestCase):
    def test_deterministic_output(self) -> None:
        triples = [OROTriple("ruins", "in", "marsh")]
        params = triples_to_parameters(triples)
        map_a = generate_tilemap(params, triples, seed=42)
        map_b = generate_tilemap(params, triples, seed=42)
        self.assertEqual(map_a.tiles, map_b.tiles)

    def test_correct_dimensions(self) -> None:
        triples = [OROTriple("village", "near", "forest")]
        params = triples_to_parameters(triples)
        tilemap = generate_tilemap(params, triples, width=12, height=8, seed=1)
        self.assertEqual(tilemap.width, 12)
        self.assertEqual(tilemap.height, 8)
        self.assertEqual(len(tilemap.tiles), 8)
        self.assertEqual(len(tilemap.tiles[0]), 12)

    def test_features_present(self) -> None:
        triples = [OROTriple("ruins", "in", "marsh")]
        params = triples_to_parameters(triples)
        tilemap = generate_tilemap(params, triples, seed=42)
        all_tiles = {tile for row in tilemap.tiles for tile in row}
        self.assertIn("ruins", all_tiles)

    def test_serialization(self) -> None:
        triples = [OROTriple("village", "near", "forest")]
        params = triples_to_parameters(triples)
        tilemap = generate_tilemap(params, triples, seed=7)
        data = tilemap.to_dict()
        self.assertIn("tiles", data)
        self.assertIn("parameters", data)
        self.assertIn("triples", data)


class NarrativeToTilemapTestCase(unittest.TestCase):
    def test_full_pipeline(self) -> None:
        narrative = (
            "An ancient temple stands in the heart of a dark forest. "
            "Crumbling ruins lie near the river, which winds south of the village."
        )
        tilemap = narrative_to_tilemap(narrative, width=20, height=16, seed=123)
        self.assertEqual(tilemap.width, 20)
        self.assertEqual(tilemap.height, 16)
        self.assertGreater(len(tilemap.triples), 0)
        all_tiles = {tile for row in tilemap.tiles for tile in row}
        # At least some non-grass tiles should be generated
        self.assertGreater(len(all_tiles), 1)

    def test_deterministic_seed_from_text(self) -> None:
        narrative = "A village near a mountain."
        map_a = narrative_to_tilemap(narrative)
        map_b = narrative_to_tilemap(narrative)
        self.assertEqual(map_a.tiles, map_b.tiles)

    def test_uses_litellm_extraction_when_configured(self) -> None:
        def completion_fn(**_: object) -> dict[str, object]:
            return {
                "choices": [
                    {
                        "message": {
                            "content": (
                                '[{"subject":"temple","relation":"center_of","object":"forest"}]'
                            )
                        }
                    }
                ]
            }

        tilemap = narrative_to_tilemap(
            "A sacred site hidden in the woods.",
            extraction_config=PCGExtractionConfig(
                provider="litellm", model="fake-model"
            ),
            completion_fn=completion_fn,
            seed=123,
        )
        self.assertEqual(tilemap.extraction_mode, PCG_EXTRACTION_MODE_LITELLM)
        self.assertFalse(tilemap.extraction_fallback_used)
        self.assertEqual(tilemap.triples[0].subject, "temple")

    def test_litellm_falls_back_to_deterministic_extraction(self) -> None:
        def completion_fn(**_: object) -> dict[str, object]:
            return {"choices": [{"message": {"content": "not valid json"}}]}

        tilemap = narrative_to_tilemap(
            "Ancient ruins in the marsh.",
            extraction_config=PCGExtractionConfig(
                provider="litellm", model="fake-model"
            ),
            completion_fn=completion_fn,
            seed=42,
        )
        self.assertEqual(tilemap.extraction_mode, PCG_EXTRACTION_MODE_DETERMINISTIC)
        self.assertTrue(tilemap.extraction_fallback_used)
        self.assertEqual(tilemap.triples[0].subject, "ruins")

    def test_accepts_unknown_llm_object_without_fallback(self) -> None:
        def completion_fn(**_: object) -> dict[str, object]:
            return {
                "choices": [
                    {
                        "message": {
                            "content": (
                                '[{"subject":"temple","relation":"near","object":"shore"}]'
                            )
                        }
                    }
                ]
            }

        tilemap = narrative_to_tilemap(
            "The village temple sits near the shore.",
            extraction_config=PCGExtractionConfig(
                provider="litellm", model="fake-model"
            ),
            completion_fn=completion_fn,
            seed=101,
        )
        self.assertEqual(tilemap.extraction_mode, PCG_EXTRACTION_MODE_LITELLM)
        self.assertFalse(tilemap.extraction_fallback_used)
        self.assertEqual(tilemap.triples[0].object_, "shore")

    def test_accepts_unknown_llm_relation_without_fallback(self) -> None:
        def completion_fn(**_: object) -> dict[str, object]:
            return {
                "choices": [
                    {
                        "message": {
                            "content": (
                                '[{"subject":"temple","relation":"faces","object":"shore"}]'
                            )
                        }
                    }
                ]
            }

        tilemap = narrative_to_tilemap(
            "The temple faces the shore.",
            extraction_config=PCGExtractionConfig(
                provider="litellm", model="fake-model"
            ),
            completion_fn=completion_fn,
            seed=102,
        )
        self.assertEqual(tilemap.extraction_mode, PCG_EXTRACTION_MODE_LITELLM)
        self.assertFalse(tilemap.extraction_fallback_used)
        self.assertEqual(tilemap.triples[0].relation, "faces")


class TripleExtractionConfigTestCase(unittest.TestCase):
    def test_from_env_reuses_inference_settings(self) -> None:
        config = PCGExtractionConfig.from_env(
            {
                "WORLD_KERNEL_INFERENCE_PROVIDER": "litellm",
                "WORLD_KERNEL_INFERENCE_MODEL": "gpt-4o-mini",
            }
        )
        self.assertTrue(config.litellm_enabled)
        self.assertEqual(config.model, "gpt-4o-mini")

    def test_extract_triples_with_inference_defaults_to_deterministic(self) -> None:
        result = extract_triples_with_inference(
            "A village near the forest.",
            environment={"WORLD_KERNEL_PCG_PROVIDER": "deterministic"},
        )
        self.assertEqual(result.extraction_mode, PCG_EXTRACTION_MODE_DETERMINISTIC)
        self.assertFalse(result.fallback_used)
        self.assertEqual(result.triples[0].subject, "village")

    def test_debug_logging_reports_litellm_parse_failures(self) -> None:
        def completion_fn(**_: object) -> dict[str, object]:
            return {
                "choices": [
                    {
                        "message": {
                            "content": (
                                '[{"subject":"shore","relation":"near","object":"village"}]'
                            )
                        }
                    }
                ]
            }

        with patch("sys.stderr") as mock_stderr:
            result = extract_triples_with_inference(
                "A village near the shore.",
                environment={
                    "WORLD_KERNEL_PCG_PROVIDER": "litellm",
                    "WORLD_KERNEL_PCG_MODEL": "fake-model",
                    "WORLD_KERNEL_PCG_DEBUG": "true",
                },
                completion_fn=completion_fn,
            )
        self.assertEqual(result.extraction_mode, PCG_EXTRACTION_MODE_LITELLM)
        self.assertFalse(result.fallback_used)
        written = "".join(call.args[0] for call in mock_stderr.write.call_args_list)
        self.assertIn("litellm raw content", written)
        self.assertIn("litellm parsed triples", written)


if __name__ == "__main__":
    unittest.main()
