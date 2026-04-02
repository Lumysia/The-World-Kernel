import io
import json
import tempfile
import unittest
from pathlib import Path

from world_kernel.demo_http import create_demo_app
from world_kernel.persistence import FileKernelStore


def _request(app, method: str, path: str, payload: dict | None = None) -> dict:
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
            npc_id = state["state"]["nearby_npc_ids"][0]

            interaction = _request(
                app,
                "POST",
                "/api/demo/interact",
                {"npc_id": npc_id, "utterance": "What should I know before tonight?"},
            )
            self.assertEqual(interaction["last_kernel_response"]["status"], "ok")
            self.assertGreaterEqual(len(interaction["dialogue"]), 2)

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
            self.assertEqual(traces[-1].request_id, interaction["last_kernel_response"]["request_id"])

            world_state = store.load_world_state()
            self.assertGreaterEqual(world_state.tension, 1)
            self.assertTrue(world_state.recent_incidents)


if __name__ == "__main__":
    unittest.main()
