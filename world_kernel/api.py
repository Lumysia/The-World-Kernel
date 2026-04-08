"""Adapter-facing API boundary for direct Python integrations.

The API layer accepts transport-neutral payloads,
normalizes them, and returns serializable envelopes.
It also exposes a reusable adapter object for external
engine or mod bridges that need a narrow stable surface.
"""

from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from world_kernel.application import InteractionService
from world_kernel.contracts import parse_interaction_request
from world_kernel.contracts import parse_world_event_request
from world_kernel.domain import InteractionRequest
from world_kernel.domain import ResponseEnvelope
from world_kernel.domain import WorldEventEnvelope
from world_kernel.domain import WorldEventRequest
from world_kernel.inference import InferenceConfig
from world_kernel.inference import build_inference_adapter
from world_kernel.persistence import FileKernelStore


Payload = dict[str, Any]


@dataclass(frozen=True)
class WorldKernelAdapter:
    service: InteractionService

    def respond(self, payload: Payload) -> Payload:
        request = parse_interaction_request(payload)
        return self.respond_request(request).to_dict()

    def ingest_event(self, payload: Payload) -> Payload:
        request = parse_world_event_request(payload)
        return self.ingest_event_request(request).to_dict()

    def respond_request(self, request: InteractionRequest) -> ResponseEnvelope:
        return self.service.handle(request)

    def ingest_event_request(self, request: WorldEventRequest) -> WorldEventEnvelope:
        return self.service.ingest_world_event(request)


def create_service(
    data_path: Path | None = None,
    environment: Mapping[str, str] | None = None,
) -> InteractionService:
    storage_path = data_path if data_path is not None else Path(".world_kernel")
    return InteractionService(
        store=FileKernelStore(storage_path),
        inference_adapter=build_inference_adapter(
            config=InferenceConfig.from_env(environment)
        ),
    )


def create_adapter(
    data_path: Path | None = None,
    environment: Mapping[str, str] | None = None,
) -> WorldKernelAdapter:
    return WorldKernelAdapter(
        service=create_service(data_path=data_path, environment=environment)
    )


def handle_interaction(
    payload: dict[str, Any],
    data_path: Path | None = None,
    environment: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    return create_adapter(data_path=data_path, environment=environment).respond(payload)


def handle_world_event(
    payload: dict[str, Any],
    data_path: Path | None = None,
    environment: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    return create_adapter(data_path=data_path, environment=environment).ingest_event(
        payload
    )


__all__ = [
    "Payload",
    "WorldKernelAdapter",
    "create_adapter",
    "create_service",
    "handle_interaction",
    "handle_world_event",
]
