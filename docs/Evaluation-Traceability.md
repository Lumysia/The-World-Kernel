# Evaluation and Traceability

## Purpose

This MVP should be evaluated as a practical implementation, not as a research platform. The evidence should show that the vertical slice works, is explainable, and is measurable.

## What to evaluate

| Focus | What to check | Evidence |
| --- | --- | --- |
| Grounding | Responses reflect supplied facts | `grounding_refs`, saved examples, validation outcomes |
| NPC consistency | Repeated interactions stay in character | short scenario set with stored traces |
| Latency | End-to-end runtime is acceptable for demo use | `latency_ms` in traces |

## Why the current design supports evaluation

| MVP design choice | Evaluation benefit |
| --- | --- |
| Structured request and response contracts | Easy to inspect inputs and outputs |
| Engine-authoritative boundary | Clear separation between recommendation and applied game state |
| Local persistence of traces and memory | Reproducible evidence for report and demo |
| Deterministic fallback path | Stable tests and repeatable demonstrations |

## Recommended evidence package

For course submission, the current MVP only needs a small practical package:

- one runnable interaction demo
- a few fixed request scenarios
- saved response traces
- a brief latency summary
- examples showing grounded responses and any fallback behavior

## Traceability to the docs set

- [`docs/Architecture.md`](Architecture.md) explains the runtime boundary and module responsibilities
- [`docs/API-Contracts.md`](API-Contracts.md) defines the actual interface status and contract shape
- [`docs/Domain-Model.md`](Domain-Model.md) defines the core owned entities
- [`docs/ADR-001-MVP-Scope-and-Technology.md`](ADR-001-MVP-Scope-and-Technology.md) records the main scope and technology decisions

## Practical conclusion

For this repository, success means demonstrating one clear interaction path with grounded output, stable traces, and understandable constraints. That is enough for an applied-track MVP.
