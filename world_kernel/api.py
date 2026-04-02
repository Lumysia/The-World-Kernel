"""API façade for direct Python and CLI integration.

The API layer accepts transport-neutral payloads,
normalizes them, and returns serializable envelopes.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from world_kernel.application import InteractionService
from world_kernel.contracts import parse_interaction_request
from world_kernel.inference import DeterministicStubInference
from world_kernel.persistence import FileKernelStore


def create_service(data_path: Path | None = None) -> InteractionService:
    storage_path = data_path if data_path is not None else Path(".world_kernel")
    return InteractionService(
        store=FileKernelStore(storage_path),
        inference_adapter=DeterministicStubInference(),
    )


def handle_interaction(
    payload: dict[str, Any], data_path: Path | None = None
) -> dict[str, Any]:
    request = parse_interaction_request(payload)
    service = create_service(data_path=data_path)
    return service.handle(request).to_dict()
