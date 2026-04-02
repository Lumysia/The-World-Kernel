# Architecture

## System overview

The World Kernel is a single-process Python modular monolith. It accepts an authoritative interaction request, validates it, generates a structured NPC response, applies policy checks, and persists trace artifacts.

The core runtime path is:

1. caller submits a transport-neutral payload
2. contracts layer parses it into typed objects
3. application service orchestrates inference and policy checks
4. application assembles a deterministic working context from scene, entity, intent, memory, chronicle, and NPC state inputs
5. persistence stores traces, short memory, chronicle records, and lean NPC state
6. caller receives a serializable response envelope

## Module responsibilities

| Module | Responsibility |
| --- | --- |
| [`world_kernel/api.py`](../world_kernel/api.py) | Direct Python-facing entry point and service construction |
| [`world_kernel/cli.py`](../world_kernel/cli.py) | CLI wrapper over the same request path |
| [`world_kernel/contracts.py`](../world_kernel/contracts.py) | Parse transport-neutral payloads into domain objects |
| [`world_kernel/application.py`](../world_kernel/application.py) | Main orchestration flow |
| [`world_kernel/domain.py`](../world_kernel/domain.py) | Core request, response, trace, and memory models |
| [`world_kernel/inference.py`](../world_kernel/inference.py) | Deterministic stub, optional LiteLLM adapter, and fallback composition |
| [`world_kernel/persistence.py`](../world_kernel/persistence.py) | File-backed trace and memory storage |
| [`world_kernel/validation.py`](../world_kernel/validation.py) | Input and policy validation rules |
| [`world_kernel/evaluation.py`](../world_kernel/evaluation.py) | Evaluation-facing helpers |

## Runtime boundary

The engine or caller remains the source of truth for world state.

The kernel may:

- read the supplied world snapshot
- derive a response candidate
- return suggested effects and grounding references
- persist its own traces and memory summaries

The kernel may not:

- declare authoritative world changes as completed
- own canonical scene, inventory, quest, or simulation state
- replace the engine as the runtime authority

## Inference selection

[`create_service()`](../world_kernel/api.py) builds a minimal `generate()`-compatible adapter. By default this is the deterministic stub. If `WORLD_KERNEL_INFERENCE_PROVIDER=litellm` and `WORLD_KERNEL_INFERENCE_MODEL` are set, the runtime uses LiteLLM as the primary provider and keeps the deterministic stub as an in-process fallback. This preserves offline-safe behavior for local development, tests, invalid provider responses, and unconfigured deployments.

## Persistence

Current persistence is local and file-backed through [`FileKernelStore`](../world_kernel/persistence.py). The persisted data is limited to kernel-owned artifacts:

- request and response traces
- compact NPC memory records
- kernel-owned chronicle world-event records
- kernel-owned NPC reasoning state for inspectable fallback behavior
- deterministic working-context selections embedded in traces for inspection
- evaluation-supporting metadata

This keeps the MVP inspectable, offline-friendly, and easy to demonstrate. NPC
state remains interpretive support state rather than authoritative live world
mutation state.

## Optional but secondary fields

The implementation also includes optional support around [`world_bible`](../world_kernel/contracts.py:47) and response-side [`scene_extraction`](../world_kernel/domain.py:212). These exist in the model but are secondary to the main MVP interaction path.

## Explicit non-goals

This repository does not currently aim to provide:

- a shipped HTTP service
- distributed deployment or networking
- a complete Godot or engine plugin
- cloud infrastructure
- broad autonomous world simulation
- long-horizon planning or complex retrieval systems

## Summary

Architecturally, this is a lean, local-first, contract-driven MVP with direct Python and CLI entry points and a strict engine-authority boundary.
