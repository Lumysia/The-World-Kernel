"""Thin HTTP wrapper for the minimal village web demo."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
import os
from pathlib import Path
from typing import Any
from typing import cast
from urllib.parse import parse_qs

from wsgiref.simple_server import make_server

from world_kernel.api import WorldKernelAdapter
from world_kernel.api import create_adapter
from world_kernel.demo_bridge import build_interaction_payload
from world_kernel.demo_bridge import build_world_event_payload
from world_kernel.demo_sim import DemoEvent
from world_kernel.demo_sim import VillageSimulation
from world_kernel.env import load_env_file
from world_kernel.pcg import narrative_to_tilemap


@dataclass
class DemoState:
    adapter: WorldKernelAdapter
    simulation: VillageSimulation
    environment: dict[str, str]
    history_by_npc: dict[str, list[dict[str, str]]] = field(default_factory=lambda: {})
    dialogue: list[dict[str, str]] = field(default_factory=lambda: [])
    last_kernel_response: dict[str, Any] | None = None
    last_kernel_events: list[dict[str, Any]] = field(default_factory=lambda: [])

    @classmethod
    def create(
        cls,
        *,
        seed: int = 7,
        data_path: Path | None = None,
        environment: dict[str, str] | None = None,
    ) -> DemoState:
        resolved_environment = (
            dict(os.environ) if environment is None else dict(environment)
        )
        return cls(
            adapter=create_adapter(
                data_path=data_path, environment=resolved_environment
            ),
            simulation=VillageSimulation.create(seed=seed),
            environment=resolved_environment,
        )

    def reset(self, seed: int) -> None:
        self.simulation = VillageSimulation.create(seed=seed)
        self.history_by_npc.clear()
        self.dialogue.clear()
        self.last_kernel_response = None
        self.last_kernel_events.clear()

    def advance(self, steps: int) -> None:
        generated = self.simulation.advance(steps=steps)
        for event in generated:
            self._ingest_event(event)

    def move_player(self, direction: str) -> bool:
        return self.simulation.move_player(direction)

    def interact(
        self,
        *,
        action_type: str,
        target_entity_id: str,
        utterance: str,
        item_entity_id: str = "",
    ) -> dict[str, Any]:
        result = self.simulation.perform_action(
            action_type=action_type,
            target_entity_id=target_entity_id,
            utterance=utterance,
            item_entity_id=item_entity_id,
        )
        if result.event is not None:
            self._ingest_event(result.event)
        if result.addressed_npc_id is None:
            self.last_kernel_response = None
            self.dialogue = [{"speaker": "system", "content": result.narration}]
            return {"status": "ok", "mode": "local_only"}

        npc_id = result.addressed_npc_id
        history = self.history_by_npc.setdefault(npc_id, [])
        player_line = result.player_line or utterance
        payload = build_interaction_payload(
            self.simulation,
            action_type=action_type,
            npc_id=npc_id,
            utterance=player_line,
            target_entity_id=target_entity_id,
            item_entity_id=item_entity_id,
            history=history,
        )
        response = self.adapter.respond(payload)
        self.last_kernel_response = response
        history.append({"speaker": "player", "content": player_line})
        if result.narration and action_type not in {"dialogue", "ask_question"}:
            history.append({"speaker": "system", "content": result.narration})
        if response.get("response") is not None:
            history.append(
                {
                    "speaker": self.simulation.npc_states[npc_id].definition.name,
                    "content": str(response["response"]["utterance"]),
                }
            )
        self.history_by_npc[npc_id] = history[-6:]
        self.dialogue = self.history_by_npc[npc_id]
        return response

    def ingest_manual_event(
        self,
        summary: str,
        *,
        keywords: tuple[str, ...] = (),
        observed_npc_ids: tuple[str, ...] = (),
        related_entity_ids: tuple[str, ...] = (),
        event_kind: str = "observation",
    ) -> dict[str, Any]:
        event = self.simulation.inject_manual_event(
            summary,
            keywords=keywords,
            observed_npc_ids=observed_npc_ids,
            related_entity_ids=related_entity_ids,
            event_kind=event_kind,
        )
        return self._ingest_event(event)

    def serialize(self) -> dict[str, Any]:
        world_state = None
        if self.last_kernel_events:
            world_state = self.last_kernel_events[-1].get("world_state")
        return {
            "state": self.simulation.serialize(),
            "dialogue": self.dialogue,
            "last_kernel_response": self.last_kernel_response,
            "kernel_world_state": world_state,
            "kernel_events": self.last_kernel_events[-6:],
        }

    def _ingest_event(self, event: DemoEvent) -> dict[str, Any]:
        payload = build_world_event_payload(event)
        envelope = self.adapter.ingest_event(payload)
        self.last_kernel_events.append(envelope)
        self.last_kernel_events = self.last_kernel_events[-10:]
        return envelope


class DemoHttpApp:
    def __init__(self, state: DemoState) -> None:
        self._state = state
        self._index_html = (
            Path(__file__).with_name("demo_index.html").read_text(encoding="utf-8")
        )
        self._genesis_html = (
            Path(__file__).with_name("demo_genesis.html").read_text(encoding="utf-8")
        )

    def _collect_memory_state(self) -> dict[str, Any]:
        """Collect kernel memory/chronicle/NPC state for the UI."""
        store = self._state.adapter.service.store
        result: dict[str, Any] = {"npcs": {}, "world_state": None}
        try:
            world_state = store.load_world_state()
            result["world_state"] = world_state.to_dict()
        except Exception:
            pass
        for npc_id in self._state.simulation.npc_states:
            npc_data: dict[str, Any] = {
                "memories": [],
                "chronicles": [],
                "state": None,
            }
            try:
                mem_retrieval = store.load_memory_retrieval(npc_id, limit=10)
                npc_data["memories"] = [m.to_dict() for m in mem_retrieval.records]
            except Exception:
                pass
            try:
                chr_retrieval = store.load_chronicle_retrieval(npc_id, limit=10)
                npc_data["chronicles"] = [c.to_dict() for c in chr_retrieval.records]
            except Exception:
                pass
            try:
                npc_state = store.load_npc_state(npc_id)
                npc_data["state"] = npc_state.to_dict()
            except Exception:
                pass
            result["npcs"][npc_id] = npc_data
        return result

    def __call__(self, environ: dict[str, Any], start_response: Any) -> list[bytes]:
        method = str(environ.get("REQUEST_METHOD", "GET")).upper()
        path = str(environ.get("PATH_INFO", "/"))
        query = parse_qs(str(environ.get("QUERY_STRING", "")))
        try:
            if method == "GET" and path in {"/", "/demo"}:
                return self._html(start_response, self._index_html)
            if method == "GET" and path == "/api/demo/bootstrap":
                seed = int(query.get("seed", ["7"])[0])
                self._state.reset(seed)
                return self._json(start_response, 200, self._state.serialize())
            if method == "GET" and path == "/api/demo/state":
                return self._json(start_response, 200, self._state.serialize())
            if method == "POST" and path == "/api/demo/tick":
                payload = _read_json_body(environ)
                self._state.advance(int(payload.get("steps", 1)))
                return self._json(start_response, 200, self._state.serialize())
            if method == "POST" and path == "/api/demo/move":
                payload = _read_json_body(environ)
                moved = self._state.move_player(str(payload.get("direction", "")))
                return self._json(
                    start_response,
                    200,
                    self._state.serialize() | {"moved": moved},
                )
            if method == "POST" and path == "/api/demo/interact":
                payload = _read_json_body(environ)
                self._state.interact(
                    action_type=str(payload.get("action_type", "dialogue")),
                    target_entity_id=str(
                        payload.get("target_entity_id") or payload.get("npc_id", "")
                    ),
                    utterance=str(payload.get("utterance", "")).strip(),
                    item_entity_id=str(payload.get("item_entity_id", "")).strip(),
                )
                return self._json(start_response, 200, self._state.serialize())
            if method == "POST" and path == "/api/demo/events":
                payload = _read_json_body(environ)
                envelope = self._state.ingest_manual_event(
                    str(payload.get("summary", "")),
                    keywords=tuple(str(item) for item in payload.get("keywords", [])),
                    observed_npc_ids=tuple(
                        str(item) for item in payload.get("observed_npc_ids", [])
                    ),
                    related_entity_ids=tuple(
                        str(item) for item in payload.get("related_entity_ids", [])
                    ),
                    event_kind=str(payload.get("event_kind", "observation")),
                )
                return self._json(
                    start_response,
                    200,
                    self._state.serialize() | {"ingested_event": envelope},
                )
            if method == "POST" and path == "/api/demo/pcg/extract":
                payload = _read_json_body(environ)
                narrative = str(payload.get("narrative", ""))
                tilemap = narrative_to_tilemap(
                    narrative,
                    width=1,
                    height=1,
                    environment=self._state.environment,
                )
                return self._json(
                    start_response,
                    200,
                    {
                        "narrative": narrative,
                        "triples": [t.to_dict() for t in tilemap.triples],
                        "extraction_mode": tilemap.extraction_mode,
                        "extraction_fallback_used": tilemap.extraction_fallback_used,
                    },
                )
            if method == "POST" and path == "/api/demo/pcg/generate":
                payload = _read_json_body(environ)
                narrative = str(payload.get("narrative", ""))
                width = int(payload.get("width", 20))
                height = int(payload.get("height", 16))
                seed_raw = payload.get("seed")
                seed_int = int(seed_raw) if seed_raw is not None else None
                tilemap = narrative_to_tilemap(
                    narrative,
                    width=width,
                    height=height,
                    seed=seed_int,
                    environment=self._state.environment,
                )
                return self._json(start_response, 200, tilemap.to_dict())
            if method == "GET" and path == "/api/demo/memory":
                memory_data = self._collect_memory_state()
                return self._json(start_response, 200, memory_data)
            if method == "GET" and path == "/genesis":
                return self._html(start_response, self._genesis_html)
            return self._json(start_response, 404, {"error": "not_found"})
        except ValueError as error:
            return self._json(start_response, 400, {"error": str(error)})
        except Exception as error:
            return self._json(start_response, 500, {"error": str(error)})

    @staticmethod
    def _json(start_response: Any, status: int, payload: dict[str, Any]) -> list[bytes]:
        body = json.dumps(payload).encode("utf-8")
        start_response(
            f"{status} {'OK' if status < 400 else 'ERROR'}",
            [
                ("Content-Type", "application/json; charset=utf-8"),
                ("Content-Length", str(len(body))),
            ],
        )
        return [body]

    @staticmethod
    def _html(start_response: Any, html: str) -> list[bytes]:
        body = html.encode("utf-8")
        start_response(
            "200 OK",
            [
                ("Content-Type", "text/html; charset=utf-8"),
                ("Content-Length", str(len(body))),
            ],
        )
        return [body]


def create_demo_app(
    *,
    seed: int = 7,
    data_path: Path | None = None,
    environment: dict[str, str] | None = None,
) -> DemoHttpApp:
    return DemoHttpApp(
        DemoState.create(seed=seed, data_path=data_path, environment=environment)
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the World Kernel village demo")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--data-dir", default=".world_kernel_demo")
    return parser


def main(argv: list[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    environment = load_env_file()
    app = create_demo_app(
        seed=arguments.seed,
        data_path=Path(arguments.data_dir),
        environment=environment,
    )
    pcg_provider = environment.get("WORLD_KERNEL_PCG_PROVIDER") or environment.get(
        "WORLD_KERNEL_INFERENCE_PROVIDER",
        "deterministic",
    )
    pcg_model = environment.get("WORLD_KERNEL_PCG_MODEL") or environment.get(
        "WORLD_KERNEL_INFERENCE_MODEL",
        "",
    )
    with make_server(arguments.host, arguments.port, app) as server:
        print(f"Serving village demo on http://{arguments.host}:{arguments.port}")
        print(
            "PCG extraction backend: "
            f"{pcg_provider}{f' ({pcg_model})' if pcg_model else ''}"
        )
        server.serve_forever()
    return 0


def _read_json_body(environ: dict[str, Any]) -> dict[str, Any]:
    length = int(environ.get("CONTENT_LENGTH") or 0)
    raw = environ["wsgi.input"].read(length) if length else b"{}"
    if not raw:
        return {}
    payload = json.loads(raw.decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("json body must be an object")
    return dict(cast(dict[str, Any], payload))


if __name__ == "__main__":
    raise SystemExit(main())
