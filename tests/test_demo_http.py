import io
import json
import tempfile
import unittest
from pathlib import Path

from world_kernel.demo_http import create_demo_app


def _request(app, method: str, path: str, payload: dict | None = None) -> tuple[int, dict]:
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
    raw = b"".join(result)
    if any(name == "Content-Type" and value.startswith("text/html") for name, value in headers):
        return int((status_line or "500").split()[0]), {"html": raw.decode("utf-8")}
    return int((status_line or "500").split()[0]), json.loads(raw.decode("utf-8"))


class DemoHttpTestCase(unittest.TestCase):
    def test_bootstrap_state_and_html_endpoint(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            app = create_demo_app(data_path=Path(temp_dir), seed=7, environment={})
            status, page = _request(app, "GET", "/")
            self.assertEqual(status, 200)
            self.assertIn("Living Village", page["html"])

            status, payload = _request(app, "GET", "/api/demo/bootstrap?seed=9")
            self.assertEqual(status, 200)
            self.assertEqual(payload["state"]["seed"], 9)
            self.assertIn("map", payload["state"])

    def test_move_tick_and_interact_flow(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            app = create_demo_app(data_path=Path(temp_dir), seed=7, environment={})
            _request(app, "GET", "/api/demo/bootstrap?seed=7")
            status, moved = _request(app, "POST", "/api/demo/move", {"direction": "right"})
            self.assertEqual(status, 200)
            self.assertTrue(moved["moved"])

            _request(app, "POST", "/api/demo/tick", {"steps": 4})
            _, state = _request(app, "GET", "/api/demo/state")
            nearby = state["state"]["nearby_npc_ids"]
            self.assertTrue(nearby)

            status, interaction = _request(
                app,
                "POST",
                "/api/demo/interact",
                {
                    "npc_id": nearby[0],
                    "utterance": "How is work going today?",
                },
            )
            self.assertEqual(status, 200)
            self.assertTrue(interaction["dialogue"])
            self.assertEqual(interaction["last_kernel_response"]["status"], "ok")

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
