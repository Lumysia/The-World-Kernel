import io
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any
from typing import cast

from world_kernel.demo_http import create_demo_app


JsonDict = dict[str, Any]


def _request(
    app: Any, method: str, path: str, payload: JsonDict | None = None
) -> tuple[int, JsonDict]:
    query_string = ""
    path_info = path
    if "?" in path:
        path_info, query_string = path.split("?", 1)
    body = json.dumps(payload or {}).encode("utf-8")
    status_line: str | None = None
    headers: list[tuple[str, str]] = []

    def start_response(status: str, response_headers: list[tuple[str, str]]) -> None:
        nonlocal status_line, headers
        status_line = status
        headers = response_headers

    result = app(
        {
            "REQUEST_METHOD": method,
            "PATH_INFO": path_info,
            "QUERY_STRING": query_string,
            "CONTENT_LENGTH": str(len(body)),
            "wsgi.input": io.BytesIO(body),
        },
        start_response,
    )
    result = cast(list[bytes], result)
    raw = b"".join(result)
    if any(
        name == "Content-Type" and value.startswith("text/html")
        for name, value in headers
    ):
        return int((status_line or "500").split()[0]), {"html": raw.decode("utf-8")}
    return int((status_line or "500").split()[0]), json.loads(raw.decode("utf-8"))


class DemoHttpTestCase(unittest.TestCase):
    def test_bootstrap_state_and_html_endpoint(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            app = create_demo_app(data_path=Path(temp_dir), seed=7, environment={})
            status, page = _request(app, "GET", "/")
            self.assertEqual(status, 200)
            self.assertIn("Village Demo", cast(str, page["html"]))

            status, payload = _request(app, "GET", "/api/demo/bootstrap?seed=9")
            self.assertEqual(status, 200)
            self.assertEqual(payload["state"]["seed"], 9)
            self.assertIn("map", payload["state"])

    def test_move_tick_and_interact_flow(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            app = create_demo_app(data_path=Path(temp_dir), seed=7, environment={})
            _request(app, "GET", "/api/demo/bootstrap?seed=7")
            status, moved = _request(
                app, "POST", "/api/demo/move", {"direction": "right"}
            )
            self.assertEqual(status, 200)
            self.assertTrue(moved["moved"])

            _request(app, "POST", "/api/demo/tick", {"steps": 4})
            _, state = _request(app, "GET", "/api/demo/state")
            nearby = cast(list[str], state["state"]["nearby_npc_ids"])
            self.assertTrue(nearby)

            status, interaction = _request(
                app,
                "POST",
                "/api/demo/interact",
                {
                    "action_type": "ask_question",
                    "target_entity_id": nearby[0],
                    "utterance": "How is work going today?",
                },
            )
            self.assertEqual(status, 200)
            self.assertTrue(interaction["dialogue"])
            self.assertEqual(interaction["last_kernel_response"]["status"], "ok")

    def test_item_actions_flow_through_http(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            app = create_demo_app(data_path=Path(temp_dir), seed=7, environment={})
            _request(app, "GET", "/api/demo/bootstrap?seed=7")
            _request(app, "POST", "/api/demo/move", {"direction": "right"})
            status, state = _request(app, "GET", "/api/demo/state")
            self.assertEqual(status, 200)
            self.assertIn("npc.blacksmith.mira", state["state"]["nearby_npc_ids"])
            npcs = cast(list[JsonDict], state["state"]["npcs"])
            mira = next(npc for npc in npcs if npc["npc_id"] == "npc.blacksmith.mira")
            self.assertTrue(mira["held_items"])
            self.assertIn("repair", cast(list[object], mira["wanted_item_tags"]))

            status, given = _request(
                app,
                "POST",
                "/api/demo/interact",
                {
                    "action_type": "offer_item",
                    "target_entity_id": "npc.blacksmith.mira",
                    "item_entity_id": "item.ore.sample",
                    "utterance": "",
                },
            )
            self.assertEqual(status, 200)
            self.assertNotIn(
                "item.ore.sample",
                [
                    item["item_id"]
                    for item in cast(list[JsonDict], given["state"]["player_inventory"])
                ],
            )
            given_npcs = cast(list[JsonDict], given["state"]["npcs"])
            mira_after_give = next(
                npc for npc in given_npcs if npc["npc_id"] == "npc.blacksmith.mira"
            )
            self.assertTrue(
                any(
                    item["item_id"] == "item.ore.sample"
                    for item in cast(list[JsonDict], mira_after_give["held_items"])
                )
            )

            status, used = _request(
                app,
                "POST",
                "/api/demo/interact",
                {
                    "action_type": "use",
                    "target_entity_id": "player",
                    "item_entity_id": "item.bread.ration",
                    "utterance": "",
                },
            )
            self.assertEqual(status, 200)
            self.assertNotIn(
                "item.bread.ration",
                [
                    item["item_id"]
                    for item in cast(list[JsonDict], used["state"]["player_inventory"])
                ],
            )

            status, used = _request(
                app,
                "POST",
                "/api/demo/interact",
                {
                    "action_type": "use",
                    "target_entity_id": "npc.blacksmith.mira",
                    "item_entity_id": "item.salve.small",
                    "utterance": "",
                },
            )
            self.assertEqual(status, 200)
            self.assertNotIn(
                "item.salve.small",
                [
                    item["item_id"]
                    for item in cast(list[JsonDict], used["state"]["player_inventory"])
                ],
            )
            used_npcs = cast(list[JsonDict], used["state"]["npcs"])
            mira_after_use = next(
                npc for npc in used_npcs if npc["npc_id"] == "npc.blacksmith.mira"
            )
            self.assertTrue(cast(JsonDict, mira_after_use["condition"])["resolved"])

            status, attacked = _request(
                app,
                "POST",
                "/api/demo/interact",
                {
                    "action_type": "attack",
                    "target_entity_id": "npc.blacksmith.mira",
                    "utterance": "",
                },
            )
            self.assertEqual(status, 200)
            attacked_npcs = cast(list[JsonDict], attacked["state"]["npcs"])
            mira_after_attack = next(
                npc for npc in attacked_npcs if npc["npc_id"] == "npc.blacksmith.mira"
            )
            self.assertEqual(
                cast(JsonDict, mira_after_attack["status"])["code"], "shaken"
            )
            self.assertFalse(cast(JsonDict, mira_after_attack["status"])["is_default"])
            recent_events = cast(list[JsonDict], attacked["state"]["recent_events"])
            self.assertTrue(
                any("left shaken" in str(event["summary"]) for event in recent_events)
            )

    def test_pcg_extract_and_generate(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            app = create_demo_app(data_path=Path(temp_dir), seed=7, environment={})
            status, data = _request(
                app,
                "POST",
                "/api/demo/pcg/extract",
                {"narrative": "Ruins in the marsh near a forest."},
            )
            self.assertEqual(status, 200)
            self.assertGreater(len(data["triples"]), 0)
            self.assertEqual(data["triples"][0]["subject"], "ruins")

            status, tilemap = _request(
                app,
                "POST",
                "/api/demo/pcg/generate",
                {
                    "narrative": "Ruins in the marsh near a forest.",
                    "width": 12,
                    "height": 8,
                    "seed": 42,
                },
            )
            self.assertEqual(status, 200)
            self.assertEqual(tilemap["width"], 12)
            self.assertEqual(tilemap["height"], 8)
            self.assertIn("tiles", tilemap)
            self.assertIn("parameters", tilemap)

    def test_memory_endpoint_returns_structure(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            app = create_demo_app(data_path=Path(temp_dir), seed=7, environment={})
            _request(app, "GET", "/api/demo/bootstrap?seed=7")
            status, data = _request(app, "GET", "/api/demo/memory")
            self.assertEqual(status, 200)
            self.assertIn("npcs", data)
            self.assertIn("npc.blacksmith.mira", data["npcs"])

    def test_genesis_page_returns_html(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            app = create_demo_app(data_path=Path(temp_dir), seed=7, environment={})
            status, page = _request(app, "GET", "/genesis")
            self.assertEqual(status, 200)
            self.assertIn("Genesis PCG", cast(str, page["html"]))

    def test_manual_event_ingests_into_kernel_world_state(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            app = create_demo_app(data_path=Path(temp_dir), seed=7, environment={})
            _request(app, "GET", "/api/demo/bootstrap?seed=7")
            status, payload = _request(
                app,
                "POST",
                "/api/demo/events",
                {
                    "summary": "Smoke rises from the forge roof.",
                    "keywords": ["smoke", "strain"],
                    "observed_npc_ids": ["npc.blacksmith.mira"],
                    "related_entity_ids": ["scene.forge"],
                },
            )
            self.assertEqual(status, 200)
            self.assertEqual(payload["ingested_event"]["status"], "ok")
            self.assertEqual(payload["kernel_world_state"]["tension"], 1)


if __name__ == "__main__":
    unittest.main()
