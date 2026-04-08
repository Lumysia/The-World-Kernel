"""Command line entry point for the World Kernel MVP.

The CLI exercises the same transport-neutral request
path used by the direct Python integration surface.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from world_kernel.env import load_env_file
from world_kernel.api import handle_interaction
from world_kernel.api import handle_world_event


WORLD_EVENT_FIELDS = frozenset({"event_id", "summary", "event_kind"})


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the World Kernel MVP request flow"
    )
    parser.add_argument("--input", required=True, help="Path to a JSON request payload")
    parser.add_argument(
        "--data-dir",
        default=".world_kernel",
        help="Directory used for local trace and memory persistence",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    arguments = parser.parse_args(argv)
    environment = load_env_file()
    payload = _read_json(Path(arguments.input))
    response = _dispatch_input_payload(
        payload,
        data_path=Path(arguments.data_dir),
        environment=environment,
    )
    print(json.dumps(response, indent=2))
    return 0


def _read_json(file_path: Path) -> dict[str, Any]:
    return json.loads(file_path.read_text(encoding="utf-8"))


def _dispatch_input_payload(
    payload: dict[str, Any],
    data_path: Path,
    environment: dict[str, str] | None = None,
) -> dict[str, Any]:
    if _is_world_event_payload(payload):
        return handle_world_event(payload, data_path=data_path, environment=environment)
    return handle_interaction(payload, data_path=data_path, environment=environment)


def _is_world_event_payload(payload: dict[str, Any]) -> bool:
    return WORLD_EVENT_FIELDS.issubset(payload)
