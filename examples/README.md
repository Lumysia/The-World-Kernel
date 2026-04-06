# Examples

This directory contains example payloads for manually testing the current backend.

## Run Examples

```sh
set -a && source ./.env && set +a && uv run python main.py --input examples/02_interaction_request_service.json
# Demo
set -a; source .env; set +a; uv run the-world-kernel-demo
# PowerShell
Get-Content .env | Where-Object { $_ -match '^[^#].+=.+' } | ForEach-Object { $k,$v = $_ -split '=',2; [System.Environment]::SetEnvironmentVariable($k.Trim(), $v.Trim()) }; uv run the-world-kernel-demo

```

> Environment Varibles Example

```sh
WORLD_KERNEL_INFERENCE_PROVIDER=litellm
WORLD_KERNEL_INFERENCE_MODEL=openrouter/google/gemini-2.5-flash-lite

OPENROUTER_API_KEY=sk-or-v1-xxxxxxxxxx
OR_SITE_URL=http://localhost
OR_APP_NAME=the-world-kernel
```

## Suggested sequence

Run the interaction examples in this order when persistence under [`.world_kernel/`](../.world_kernel) is enabled:

1. [`01_world_creation_blacksmith.json`](01_world_creation_blacksmith.json)
2. [`02_interaction_request_service.json`](02_interaction_request_service.json)
3. [`04_history_weave_followup.json`](04_history_weave_followup.json)
4. [`05_world_event_smoke.json`](05_world_event_smoke.json)
5. [`06_post_event_interaction.json`](06_post_event_interaction.json)
6. [`03_interaction_ask_question.json`](03_interaction_ask_question.json)
7. [`07_conflict_guarded_npc.json`](07_conflict_guarded_npc.json)

## Notes

- Files `01`, `02`, and `04` form the Mira blacksmith dialogue/service sequence.
- File `05` is a world-event payload, not a normal interaction request.
- File `06` is intended as a follow-up after `05`.
- Files `03` and `07` form the Ren guard baseline/follow-up sequence.
- If you want isolated single-shot behavior, clear persisted state in [`.world_kernel/`](../.world_kernel) before each run.
