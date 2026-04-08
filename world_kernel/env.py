"""Environment loading helpers for local `.env`-driven workflows."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Mapping


def load_env_file(
    path: str | Path = ".env",
    *,
    override: bool = False,
    environment: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Load simple KEY=VALUE entries from a local `.env` file.

    The returned mapping mirrors the active process environment plus any values
    discovered in the file. Existing values are preserved unless `override=True`.
    """

    base_environment = dict(os.environ) if environment is None else dict(environment)
    env_path = Path(path)
    if not env_path.exists():
        return base_environment

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        normalized_key = key.strip()
        if not normalized_key:
            continue
        normalized_value = _strip_wrapping_quotes(value.strip())
        if override or normalized_key not in base_environment:
            base_environment[normalized_key] = normalized_value
            os.environ[normalized_key] = normalized_value
    return base_environment


def _strip_wrapping_quotes(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value


__all__ = ["load_env_file"]
