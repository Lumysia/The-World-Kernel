# Domain Model

## Ownership first

The most important domain rule is ownership.

| Owned by engine/caller | Owned by kernel |
| --- | --- |
| world snapshot | response candidate |
| scene and entity truth | trace records |
| actual game-state changes | compact memory records |

The kernel reads authoritative inputs and returns recommendations. It does not own canonical world state.

## Essential entities

| Entity | Role |
| --- | --- |
| [`InteractionRequest`](../world_kernel/domain.py:122) | One interaction call with scene, action, target NPC, history, and options |
| [`WorldSnapshot`](../world_kernel/domain.py:55) | Authoritative subset of scene data used for grounding |
| [`WorldEntity`](../world_kernel/domain.py:37) | Relevant entity inside the snapshot |
| [`InteractionResponseCandidate`](../world_kernel/domain.py:205) | Proposed NPC utterance, intent, effects, and grounding refs |
| [`MemoryRecord`](../world_kernel/domain.py:156) | Kernel-owned short memory for continuity |
| [`InteractionTrace`](../world_kernel/domain.py:238) | Evaluation-facing execution metadata |
| [`ResponseEnvelope`](../world_kernel/domain.py:271) | Serializable success or error wrapper |

## Request-side essentials

[`InteractionRequest`](../world_kernel/domain.py:122) is the main input object. To understand the MVP, these fields matter most:

- request identity and timestamp
- scene id
- addressed NPC id
- [`PlayerAction`](../world_kernel/domain.py:25)
- [`WorldSnapshot`](../world_kernel/domain.py:55)
- optional recent dialogue history
- [`KernelOptions`](../world_kernel/domain.py:112)

## Response-side essentials

[`InteractionResponseCandidate`](../world_kernel/domain.py:205) captures what the kernel recommends:

- `utterance`
- `reaction_intent`
- `suggested_state_effects`
- `grounding_refs`
- `consistency_notes`
- `fallback_used`

These are recommendation fields only. The caller decides whether to use them.

## Kernel-owned records

[`MemoryRecord`](../world_kernel/domain.py:156) and [`InteractionTrace`](../world_kernel/domain.py:238) are the persistent kernel artifacts that support continuity, evaluation, and debugging.

That is the practical data model for the MVP: request in, recommendation out, trace and memory stored locally.

## Optional but secondary model elements

The implementation also includes [`WorldBible`](../world_kernel/domain.py:92) and optional response-side [`SceneExtraction`](../world_kernel/domain.py:184). These are real parts of the model but secondary to understanding the main MVP path.

## Minimal invariants

- the addressed NPC must exist in the supplied snapshot
- outputs should remain grounded in supplied facts
- suggested effects cannot be treated as authoritative world mutation
- traces and memories must remain attributable to a request
