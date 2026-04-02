"""Command line entry point for the World Kernel MVP.

The CLI exercises the same transport-neutral request
path used by the direct Python integration surface.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from world_kernel.api import handle_interaction


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the World Kernel MVP interaction flow"
    )
    parser.add_argument(
        "--input", required=True, help="Path to a JSON interaction request"
    )
    parser.add_argument(
        "--data-dir",
        default=".world_kernel",
        help="Directory used for local trace and memory persistence",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    arguments = parser.parse_args(argv)
    payload = _read_json(Path(arguments.input))
    response = handle_interaction(payload, data_path=Path(arguments.data_dir))
    print(json.dumps(response, indent=2))
    return 0


def _read_json(file_path: Path) -> dict[str, Any]:
    return json.loads(file_path.read_text(encoding="utf-8"))
