# API Contracts

## Current status

This repository ships transport-neutral contracts plus two usable integration paths:

| Interface | Status | Entry point |
| --- | --- | --- |
| Reusable adapter object | Implemented | [`WorldKernelAdapter`](../world_kernel/api.py:24) via [`create_adapter()`](../world_kernel/api.py:49) |
| Direct Python interaction call | Implemented | [`handle_interaction()`](../world_kernel/api.py:53) |
| Direct Python world-event call | Implemented | [`handle_world_event()`](../world_kernel/api.py:59) |
| CLI | Implemented | [`main()`](../world_kernel/cli.py:28) |
| HTTP endpoint | Not shipped | Possible future wrapper only |

The important clarification is that the current repo does **not** expose a running HTTP server or packaged web endpoint. It exposes contracts and direct-call integration.

## Adapter boundary

External engine or mod integrations should treat [`WorldKernelAdapter`](../world_kernel/api.py:24) as the narrow backend boundary.

Recommended adapter construction:

```python
from pathlib import Path

from world_kernel.api import create_adapter

adapter = create_adapter(data_path=Path(".world_kernel"))
```

Recommended entrypoints:

| Adapter entrypoint | Input | Output | Purpose |
| --- | --- | --- | --- |
| [`WorldKernelAdapter.respond()`](../world_kernel/api.py:27) | dictionary payload | serializable dictionary | External adapters sending interaction requests |
| [`WorldKernelAdapter.ingest_event()`](../world_kernel/api.py:31) | dictionary payload | serializable dictionary | External adapters sending authoritative world events |
| [`WorldKernelAdapter.respond_request()`](../world_kernel/api.py:35) | typed [`InteractionRequest`](../world_kernel/domain.py:172) | typed [`ResponseEnvelope`](../world_kernel/domain.py:282) | Internal or strongly typed Python callers |
| [`WorldKernelAdapter.ingest_event_request()`](../world_kernel/api.py:38) | typed [`WorldEventRequest`](../world_kernel/domain.py:313) | typed [`WorldEventEnvelope`](../world_kernel/domain.py:331) | Internal or strongly typed Python callers |

Compatibility wrappers remain available through [`handle_interaction()`](../world_kernel/api.py:53) and [`handle_world_event()`](../world_kernel/api.py:59). They now delegate to the reusable adapter object rather than defining a separate boundary.

## Inference provider configuration

Interaction handling still depends on a narrow `generate()`-compatible inference adapter. Runtime selection is environment-driven:

| Environment variable | Meaning |
| --- | --- |
| `WORLD_KERNEL_INFERENCE_PROVIDER` | Set to `litellm` to enable LiteLLM as the primary provider |
| `WORLD_KERNEL_INFERENCE_MODEL` | LiteLLM model string such as `openai/gpt-4o-mini` |

If these variables are absent or LiteLLM fails, [`create_service()`](../world_kernel/api.py:50) falls back to [`DeterministicStubInference`](../world_kernel/inference.py:40). Returned outputs still pass through the same response validation and non-authoritative policy checks.

## Implemented contract surface

The implemented request paths parse dictionary payloads in [`parse_interaction_request()`](../world_kernel/contracts.py:22) and [`parse_world_event_request()`](../world_kernel/contracts.py:95), pass them through the application layer, and return serializable envelopes.

Core request fields:

| Field | Purpose |
| --- | --- |
| `request_id` | Traceable request identifier |
| `timestamp` | Request creation time |
| `scene_id` | Scene context |
| `addressed_npc_id` | NPC expected to respond |
| `player_action` | Structured player action |
| `world_snapshot` | Authoritative scene subset |
| `recent_history` | Optional recent dialogue turns |
| `kernel_options` | Optional execution flags |

Core response shape:

| Field | Purpose |
| --- | --- |
| `request_id` | Echoes the request |
| `status` | `ok` or `error` |
| `response` | Structured NPC response candidate |
| `trace` | Latency and policy metadata |
| `error` | Error payload when execution fails |

Important response semantics:

- outputs are recommendations, not committed world changes
- `grounding_refs` show which supplied facts supported the response
- suggested effects remain non-authoritative
- traces exist for evaluation and diagnostics

World-event ingestion fields:

| Field | Purpose |
| --- | --- |
| `event_id` | Traceable engine event identifier |
| `timestamp` | Event time |
| `scene_id` | Scene where the event was observed |
| `summary` | Engine-authored event fact or accepted observation |
| `authority` | Must remain `engine` |
| `event_kind` | `fact` or `observation` |
| `related_entity_ids` | Relevant entities |
| `observed_npc_ids` | NPC chronicle targets when applicable |
| `keywords` | Deterministic continuity and world-tension signals |

World-event response semantics:

- ingested events become kernel-owned chronicle records
- a lightweight persisted world-state summary evolves deterministically from engine events
- the evolved world continuity is later available during interaction context assembly
- the kernel still does not author live world mutation

## Adapter usage

Dictionary-based interaction call:

```python
from pathlib import Path

from world_kernel.api import create_adapter

adapter = create_adapter(data_path=Path(".world_kernel"))
response = adapter.respond(payload)
```

Dictionary-based world-event ingestion:

```python
from pathlib import Path

from world_kernel.api import create_adapter

adapter = create_adapter(data_path=Path(".world_kernel"))
result = adapter.ingest_event(event_payload)
```

Typed Python call:

```python
from pathlib import Path

from world_kernel.api import create_adapter
from world_kernel.contracts import parse_interaction_request

adapter = create_adapter(data_path=Path(".world_kernel"))
request = parse_interaction_request(payload)
envelope = adapter.respond_request(request)
```

## Implemented usage today

Direct Python integration:

```python
from world_kernel.api import handle_interaction

response = handle_interaction(payload)
```

CLI integration:

```bash
uv run the-world-kernel --input request.example.json
```

## HTTP endpoints: possible later, not part of the current repo

The existing contracts are suitable for wrapping in HTTP later, for example behind a local endpoint such as `POST /kernel/v1/interactions/respond`. That would be an adapter around the current contract and service path, not a separate API design.

For this MVP, HTTP is best described as a deployment option for a future iteration, not a delivered feature.

## Godot integration approach

The practical Godot path is to keep the current contract unchanged and add a thin adapter on the engine side.

Recommended approach:

1. build the payload in Godot from authoritative scene data
2. call the kernel either through a local process/CLI bridge or a future local HTTP wrapper
3. consume the returned structured response
4. let Godot decide whether to apply any suggested effects

## Godot integration difficulty

Expected difficulty: **low to moderate**.

Why:

- the request and response are plain JSON-shaped structures
- the kernel already has stable direct-call and CLI paths
- the main work is adapter plumbing, process management, and data mapping

What makes it harder:

- if real-time HTTP/service hosting is required, that server layer still needs to be added
- scene data must be filtered into a compact, authoritative snapshot
- engine-side ownership must remain clear so the kernel does not become the world-state authority

## Optional but secondary fields

The implementation also contains optional [`world_bible`](../world_kernel/contracts.py:47) input support and optional [`scene_extraction`](../world_kernel/domain.py:212) output support. They are secondary to the core MVP contract and do not change the current interface status.

## Boundary summary

- caller sends authoritative facts
- external adapter code owns engine-specific mapping and transport
- kernel returns a structured recommendation
- kernel can persist traces and memory it owns
- kernel ingests authoritative world events without taking live world authority
- caller alone decides what becomes real game state
