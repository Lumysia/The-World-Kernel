# API Contracts

## Current status

This repository ships transport-neutral contracts plus two usable integration paths:

| Interface | Status | Entry point |
| --- | --- | --- |
| Direct Python call | Implemented | [`handle_interaction()`](../world_kernel/api.py:26) |
| CLI | Implemented | [`main()`](../world_kernel/cli.py:28) |
| HTTP endpoint | Not shipped | Possible future wrapper only |

The important clarification is that the current repo does **not** expose a running HTTP server or packaged web endpoint. It exposes contracts and direct-call integration.

## Implemented contract surface

The implemented request path parses a dictionary payload in [`parse_interaction_request()`](../world_kernel/contracts.py:21), passes it through the application layer, and returns a serializable response envelope.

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
- kernel returns a structured recommendation
- kernel can persist traces and memory it owns
- caller alone decides what becomes real game state
