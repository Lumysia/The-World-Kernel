# ADR-001: MVP Scope and Technology Decisions

## Status

Accepted

## Context

The World Kernel is being developed as an applied-track graduate project focused on a demonstrable prototype. The repository currently contains minimal implementation material, and the project constraints emphasize Python, local or offline-friendly execution, an engine-authoritative world model, and evaluation centered on semantic grounding, NPC consistency, and latency.

The team needs a small set of decisions that reduce ambiguity before implementation begins.

## Decision

### 1. Use a modular monolith

The first implementation will be a single Python application with clear internal module boundaries rather than a distributed service architecture.

### 2. Limit the MVP to one vertical slice

The MVP will support one main orchestration flow: given an authoritative world snapshot and a player interaction targeting one NPC, the kernel returns a structured NPC response recommendation with grounding metadata.

### 3. Preserve the engine-as-source-of-truth boundary

The kernel will not directly own or mutate authoritative game state. It may return suggested effects or interpretations, but the engine decides whether any change is applied.

### 4. Prefer local inference, with mandatory fallback

The system will be designed to work with local or offline-friendly inference. A deterministic stub or template fallback will be included so the prototype remains demonstrable even if local model quality or availability is limited.

### 5. Keep persistence minimal and local

The MVP will persist only kernel-owned data such as traces and compact memory summaries using local files or SQLite.

### 6. Build evaluation hooks into the main path

Each handled request should capture enough trace data to support later analysis of grounding, consistency, and latency.

## Consequences

### Positive

- feasible for a single graduate student team
- easier to implement, test, and explain in a course setting
- reliable demo path without mandatory network services
- strong separation between engine authority and narrative recommendation logic
- easier collection of evidence for the project report

### Negative

- less extensible than a broader service platform
- limited feature scope in the first release
- local inference may be weaker than hosted alternatives
- some future integrations may require contract refinement later

## Rejected alternatives

| Alternative | Reason rejected |
| --- | --- |
| Microservice architecture | Too much operational complexity for the applied-track scope |
| Cloud-only inference | Conflicts with offline-friendly bias and demo reliability |
| Autonomous kernel-owned world state | Violates the stated engine authority boundary |
| Broad multi-agent orchestration MVP | Risks failing to produce a polished demonstrable prototype |
| Advanced database and retrieval stack from the start | Adds implementation burden before core value is proven |

## Follow-up implications for implementation

The implementation phase should begin by creating:

1. a narrow validated request and response schema
2. a single orchestration service for NPC interaction response generation
3. a stub inference adapter and a local persistence adapter
4. trace logging for evaluation data

## Related documents

- [`docs/Architecture.md`](docs/Architecture.md)
- [`docs/API-Contracts.md`](docs/API-Contracts.md)
- [`docs/Domain-Model.md`](docs/Domain-Model.md)
- [`docs/Evaluation-Traceability.md`](docs/Evaluation-Traceability.md)
