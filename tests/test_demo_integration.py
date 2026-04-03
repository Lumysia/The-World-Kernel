import io
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any
from typing import cast

from world_kernel.demo_http import create_demo_app
from world_kernel.persistence import FileKernelStore


JsonDict = dict[str, Any]


def _request(
    app: Any, method: str, path: str, payload: JsonDict | None = None
) -> JsonDict:
    query_string = ""
    path_info = path
    if "?" in path:
        path_info, query_string = path.split("?", 1)
    body = json.dumps(payload or {}).encode("utf-8")
    status_line: str | None = None

    def start_response(status: str, _headers: list[tuple[str, str]]) -> None:
        nonlocal status_line
        status_line = status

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
    if status_line is None or not status_line.startswith("200"):
        raise AssertionError(status_line)
    return json.loads(b"".join(result).decode("utf-8"))


class DemoIntegrationTestCase(unittest.TestCase):
    def test_interaction_and_world_event_flow_persist_continuity(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            data_path = Path(temp_dir)
            app = create_demo_app(data_path=data_path, seed=7, environment={})
            _request(app, "GET", "/api/demo/bootstrap?seed=7")
            _request(app, "POST", "/api/demo/tick", {"steps": 4})
            state = _request(app, "GET", "/api/demo/state")
            nearby_npc_ids = cast(list[str], state["state"]["nearby_npc_ids"])
            npc_id = nearby_npc_ids[0]

            interaction = _request(
                app,
                "POST",
                "/api/demo/interact",
                {
                    "action_type": "ask_question",
                    "target_entity_id": npc_id,
                    "utterance": "What should I know before tonight?",
                },
            )
            self.assertEqual(interaction["last_kernel_response"]["status"], "ok")
            self.assertGreaterEqual(len(cast(list[object], interaction["dialogue"])), 2)

            _request(app, "POST", "/api/demo/move", {"direction": "right"})
            item_interaction = _request(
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
            self.assertEqual(item_interaction["last_kernel_response"]["status"], "ok")
            item_npcs = cast(list[JsonDict], item_interaction["state"]["npcs"])
            mira = next(
                npc
                for npc in item_npcs
                if npc["npc_id"] == "npc.blacksmith.mira"
            )
            self.assertTrue(
                any(
                    item["item_id"] == "item.ore.sample"
                    for item in cast(list[JsonDict], mira["held_items"])
                )
            )

            used_interaction = _request(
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
            used_npcs = cast(list[JsonDict], used_interaction["state"]["npcs"])
            mira_after_use = next(
                npc
                for npc in used_npcs
                if npc["npc_id"] == "npc.blacksmith.mira"
            )
            self.assertTrue(cast(JsonDict, mira_after_use["condition"])["resolved"])

            event_payload = _request(
                app,
                "POST",
                "/api/demo/events",
                {
                    "summary": "A late crowd forms near the tavern after the bell.",
                    "keywords": ["crowd", "delay"],
                    "observed_npc_ids": [npc_id],
                    "related_entity_ids": ["scene.tavern"],
                },
            )
            self.assertEqual(event_payload["ingested_event"]["status"], "ok")

            store = FileKernelStore(data_path)
            traces = store.load_traces()
            self.assertTrue(traces)
            self.assertEqual(
                traces[-1].request_id, item_interaction["last_kernel_response"]["request_id"]
            )

            world_state = store.load_world_state()
            self.assertGreaterEqual(world_state.tension, 1)
            self.assertTrue(world_state.recent_incidents)


if __name__ == "__main__":
    unittest.main()
