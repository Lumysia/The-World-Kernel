# The World Kernel

## Minimal village demo

Run the playable demo server with [`the-world-kernel-demo`](pyproject.toml):

```bash
python -m world_kernel.demo_http --host 127.0.0.1 --port 8000 --data-dir .world_kernel_demo
```

Open `http://127.0.0.1:8000` in a browser. The demo serves a deterministic 2D village, supports player movement, a generic interaction panel for dialogue, questions, inspection, item giving, constrained item use, and lightweight attack escalation, plus authoritative item/world-event handling for continuity.

Lean Python MVP for engine-authoritative NPC interaction orchestration.

## What this project is

The repository implements a narrow vertical slice: given an authoritative world snapshot and a player action, the kernel returns a structured NPC response with grounding and trace metadata.

The project is intentionally small and transport-neutral. It is designed for a graduate applied-track MVP, not a production game backend.

## MVP scope

Implemented in the current repository:

- transport-neutral request and response contracts
- reusable adapter boundary through [`WorldKernelAdapter`](world_kernel/api.py:24) and [`create_adapter()`](world_kernel/api.py:49)
- direct Python integration through [`handle_interaction()`](world_kernel/api.py:26)
- CLI execution through [`main()`](world_kernel/cli.py:28)
- optional LiteLLM-backed inference with deterministic fallback
- validation, policy checks, trace capture, and local file persistence

Out of scope for the current MVP:

- shipped HTTP server or web API
- engine plugin package
- authoritative world-state mutation by the kernel
- broad simulation systems or multi-agent planning

## Run

Use the example request in [`request.example.json`](request.example.json).

```bash
uv run python main.py --input request.example.json
```

Equivalent CLI entry point:

```bash
uv run the-world-kernel --input request.example.json
```

Artifacts are written to [`.world_kernel/`](.world_kernel).

## Test

```bash
uv run python -m unittest discover -s tests -v
```

## Optional LiteLLM inference

The default runtime path remains deterministic. To enable LiteLLM as the primary inference provider, configure these environment variables before calling [`create_adapter()`](world_kernel/api.py), [`create_service()`](world_kernel/api.py), [`handle_interaction()`](world_kernel/api.py), or the CLI entrypoint.

```bash
export WORLD_KERNEL_INFERENCE_PROVIDER=litellm
export WORLD_KERNEL_INFERENCE_MODEL=openai/gpt-4o-mini
```

When LiteLLM is configured, the backend will attempt a LiteLLM completion first and will fall back to [`DeterministicStubInference.generate()`](world_kernel/inference.py:78) if LiteLLM is unavailable, unconfigured, returns invalid output, or raises an error. Existing validation and engine-authoritative response constraints still apply after generation.

## Current interface status

| Interface | Status | Notes |
| --- | --- | --- |
| Reusable adapter object | Implemented | Use [`create_adapter()`](world_kernel/api.py:49) and call [`WorldKernelAdapter.respond()`](world_kernel/api.py:27) or [`WorldKernelAdapter.ingest_event()`](world_kernel/api.py:31) |
| Direct Python call | Implemented | Use [`handle_interaction()`](world_kernel/api.py:26) with a dictionary payload |
| CLI | Implemented | Use [`world_kernel/cli.py`](world_kernel/cli.py) or [`main.py`](main.py) |
| HTTP endpoint | Not shipped | The contracts can be wrapped by HTTP later, but this repo does not currently expose a server |

The current API surface is therefore contract-first and transport-neutral, with direct-call and CLI entry points only.

For external engine or mod integrations, prefer the reusable adapter object so engine-specific mapping stays outside the core backend.

## Essential docs

- [`docs/Architecture.md`](docs/Architecture.md) — short system overview and runtime boundary
- [`docs/API-Contracts.md`](docs/API-Contracts.md) — implemented interfaces, contract shape, HTTP status, and Godot integration note
- [`docs/Domain-Model.md`](docs/Domain-Model.md) — core ownership and essential entities
- [`docs/Evaluation-Traceability.md`](docs/Evaluation-Traceability.md) — practical evaluation notes for the MVP
- [`docs/ADR-001-MVP-Scope-and-Technology.md`](docs/ADR-001-MVP-Scope-and-Technology.md) — scope and technology rationale
