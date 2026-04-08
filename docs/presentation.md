# The World Kernel: A Generative Narrative Orchestration System

**Aiju Kinoshita & Livia Zhang**
Ontario Tech University — ENGR 5520G Applied Track Project

---

## Slide 1 — Title

### The World Kernel
#### A Generative Narrative Orchestration System

Aiju Kinoshita & Livia Zhang
Ontario Tech University — ENGR 5520G

**Speaker Notes:**
Hello everyone. Today we are presenting The World Kernel — a system that uses large language models to orchestrate NPC behavior and procedural world generation in games. Our goal is to bridge the gap between hand-crafted narrative depth and procedural scalability.

---

## Slide 2 — The Problem

### Hand-Crafted vs. Procedural: The Game Design Dilemma

- **Hand-crafted worlds**: Rich narrative, but expensive to scale
- **Traditional PCG**: Infinite scale, but semantically shallow
- NPCs in most games run on static scripts — no memory, no personality evolution
- No existing middleware cleanly separates **narrative intelligence** from **engine authority**

**Speaker Notes:**
Game developers face a long-standing trade-off. Hand-crafted worlds have deep story but are very expensive. Traditional procedural generation scales well but lacks meaning. NPCs in most games follow scripted behavior trees — they don't remember you, they don't grow. We wanted to build a system that solves both problems at once.

---

## Slide 3 — Our Solution

### The World Kernel — Overview

A **centralized orchestration layer** that:

1. Takes a world snapshot from the game engine
2. Processes player actions through LLM-powered NPC cognition
3. Returns **grounded, structured response recommendations**
4. The game engine remains the **single source of truth**

> The Kernel recommends. The Engine decides.

**Speaker Notes:**
Our solution is The World Kernel — a Python-based orchestration layer sitting between the game engine and an LLM. The engine sends us a snapshot of the world and a player action. We process it through memory retrieval, context assembly, and LLM inference, then return a structured response recommendation. Critically, the kernel never mutates game state directly. The engine validates everything. This is what we call the ProxyWar pattern.

---

## Slide 4 — Architecture

### Four-Layer Architecture

| Layer | Responsibility |
|-------|---------------|
| **Genesis Module** | LLM generates a "World Bible" — factions, history, biomes |
| **Generative Agent** | NPC cognition with memory hierarchy and persona injection |
| **State Management (The Bridge)** | Bidirectional data flow between engine and kernel via State Providers |
| **Narrative-to-Scene PCG** | O-R-O triple extraction → deterministic tilemap generation |

**Speaker Notes:**
Our architecture has four layers. The Genesis Module creates the foundational lore — what we call the World Bible. The Generative Agent layer handles NPC cognition using a memory hierarchy. The Bridge layer manages data flow between the game engine and the kernel using the ProxyWar pattern. And the PCG layer converts narrative text into playable 2D tile maps through our O-R-O pipeline.

---

## Slide 5 — ProxyWar Pattern

### Engine-Authoritative Design

```
Player Action → Kernel processes → Response Candidate
                                        ↓
                              Engine validates intent
                                        ↓
                              Accept / Reject / Modify
```

- Kernel may: read world snapshots, suggest NPC responses, persist its own memory
- Kernel may NOT: declare world state changes, own inventory/quest state, bypass engine rules

**Speaker Notes:**
The ProxyWar pattern is our key safety mechanism. The kernel only suggests — it never commands. For example, if the LLM generates a response where an NPC says "I give you my sword," the engine checks whether that NPC actually has a sword in inventory before allowing the transaction. This prevents hallucination from becoming game-breaking bugs.

---

## Slide 6 — NPC Cognition: Reflective Memory Management

### RMM — Three-Tier Memory Hierarchy

- **Working Memory**: Current interaction context (scene, nearby entities, active dialogue)
- **Short-term Memory**: Recent interactions, scored by relevance
- **Long-term Memory**: Persistent facts, compacted over time via summarization

Key features:
- Temporal decay function prunes stale memories
- Context scoring: scene match + entity match + intent match
- Memory compaction prevents token bloat

**Speaker Notes:**
For NPC cognition, we implemented Reflective Memory Management — adapted from Stanford's Generative Agents work. Each NPC has three memory tiers. Working memory holds the current interaction. Short-term memory stores recent events, scored by how relevant they are to the current situation. Long-term memory holds important persistent facts. A temporal decay function prunes old memories, and compaction summarizes older records to save tokens.

---

## Slide 7 — Narrative-to-Scene PCG Pipeline

### From Text to Tilemap via O-R-O Triples

**Input:** "Ancient ruins stand in a dark marsh. A stone tower overlooks the river..."

**Step 1 — O-R-O Extraction:**
- `(ruins, in, marsh)` → marsh biome with ruin features
- `(tower, overlooking, river)` → elevated terrain near water

**Step 2 — Parameter Mapping:**
- Primary biome, secondary biome, water level, elevation bias, feature density

**Step 3 — Deterministic Generation:**
- Cellular Automata smoothing + value noise → 2D tilemap

**Speaker Notes:**
Our PCG pipeline turns narrative text into playable maps. First, we extract Object-Relation-Object triples from the text. For example, "ruins in a marsh" becomes the triple ruins-in-marsh. These triples get mapped to generation parameters — biome type, water level, elevation. Then we use cellular automata and value noise to generate a 2D tilemap that visually reflects the original story. This is what we call Affordance-Layer Alignment — the physical map reflects the semantic lore.

---

## Slide 8 — The Interaction Pipeline

### Full Request-Response Flow

```
1. Player submits action (dialogue, offer_item, inspect, etc.)
2. contracts.py → parse into typed domain objects
3. validation.py → check NPC exists, action supported, size limits
4. application_context.py → score & retrieve relevant memories
5. inference.py → LLM generates response (with fallback to stub)
6. validation.py → policy check (no world mutation, grounding present)
7. persistence.py → store trace, memory records, NPC state
8. Return ResponseEnvelope to engine
```

**Speaker Notes:**
Here is the full interaction pipeline. When a player talks to an NPC, the request is parsed into typed objects, validated, then context is assembled from the NPC's memory and world state. The LLM generates a response candidate, which goes through a second round of validation — we check that the response doesn't claim to change world state and that it's grounded in actual context. Finally, we persist the trace and memory, and return a structured envelope to the engine.

---

## Slide 9 — Technology Stack

### MVP Implementation

| Component | Technology |
|-----------|-----------|
| Language | Python 3.13 |
| LLM Interface | LiteLLM (OpenRouter / GPT-4o-mini) |
| Persistence | Local JSON file store |
| Frontend | Vanilla HTML/CSS/JS (no framework) |
| Server | Python stdlib WSGI |
| Package Manager | uv |
| QA | mypy + pytest + ruff + GitHub Actions CI |

**Design choice:** Minimal dependencies. No database, no framework, no build tools.

**Speaker Notes:**
For our MVP, we prioritized simplicity. Python 3.13 with LiteLLM as the LLM interface — this lets us swap between providers easily. Local JSON files for persistence. Vanilla HTML and JavaScript for the demo UI — no React, no build step. The entire project runs with one command and has zero external infrastructure requirements.

---

## Slide 10 — Evaluation Framework

### Three Experiments

| ID | What We Test | Method | Target |
|----|-------------|--------|--------|
| E1 | Semantic-Geometric Alignment | 20 narratives → PCG → LLM-as-a-judge (GPT-4o) | >90% alignment |
| E2 | NPC Cognitive Consistency | 50-turn interactions, measure recall precision | Zero world-history violations |
| E3 | Real-Time Performance | Latency profiling of inference pipeline | <1.5s dialogue latency |

Additional metrics:
- Grounded response rate
- Fallback utilization rate
- Median response latency

**Speaker Notes:**
We designed three experiments. E1 tests whether our PCG output actually matches the narrative input — we use GPT-4o as a judge to audit alignment. E2 tests whether NPCs stay consistent across 50 turns of conversation — we check for contradictions and hallucinations. E3 profiles latency to make sure the system is fast enough for real-time gameplay. We also track grounded response rate and fallback utilization built into the kernel.

---

## Slide 11 — Demo Overview

### The Village Demo

A playable 2D village with:
- **14×10 tile grid** — grass, paths, buildings, water, trees
- **6 unique NPCs** with distinct jobs, personalities, and daily routines
- **Day/night cycle** — dawn, day, dusk, night (NPCs change behavior)
- **Item system** — player inventory, NPC item preferences, condition resolution
- **Full kernel integration** — every interaction goes through the real pipeline
- **Memory visualization** — inspect what the kernel remembers

**Speaker Notes:**
Now let us show you the demo. We built a playable 2D village with six NPCs. Each NPC has a job, a personality, and a daily routine. The village has a day-night cycle. The player can move around, talk to NPCs, give items, and ask questions. Every interaction goes through the full kernel pipeline — this is not a mock. You can also inspect the kernel's memory state to see what it remembers from past interactions.

---

## Slide 12 — Demo: The NPCs

### Six NPCs with Grounded Personalities

| NPC | Role | Personality | Special |
|-----|------|-------------|---------|
| **Mira** | Blacksmith | Focused, practical | Has eye irritation from forge smoke |
| **Toma** | Baker | Cheerful, busy | Shares bread with the guard at dusk |
| **Iris** | Farmer | Steady, weatherwise | Tends the southern field |
| **Ren** | Guard | Watchful, reserved | Patrols the north gate |
| **Sella** | Innkeeper | Warm, observant | Runs the Lantern Tavern |
| **Oren** | Herbalist | Calm, curious | Grows herbs, carries salves |

**Speaker Notes:**
Here are our six NPCs. Each has a specific role in the village, a distinct personality, and unique behaviors. For example, Mira the blacksmith has an eye irritation condition from forge smoke — the player can resolve this by giving her an herb remedy. Toma the baker shares bread with Ren the guard every evening. These grounded details come from the kernel's memory and context system.

---

## Slide 13 — Demo: Genesis PCG

### Narrative-to-Scene in Action

Input a narrative description → system extracts O-R-O triples → generates a colored tilemap

- Visual feedback: triple list, biome parameters, rendered map
- Color-coded tiles with legend

**Speaker Notes:**
The Genesis page demonstrates our PCG pipeline. You type a narrative description, and the system extracts O-R-O triples, maps them to biome parameters, and generates a 2D tilemap. You can see the extracted triples, the computed parameters, and the final colored map. This shows how narrative text translates into a playable environment.

---

# DEMO SCRIPT

---

## Demo Part 1 — Village Exploration (3 minutes)

### Step 1: Launch and Orient

**Action:** Open browser at `http://127.0.0.1:8000`

**Show:**
- The tile grid map with color-coded terrain
- Player avatar on the map
- The NPC chips on the right panel
- The current time-of-day indicator

**Talk:**
"This is our village demo. You can see a 14 by 10 tile map on the left. Each color represents a terrain type — green for grass, brown for paths, blue for water. The player is the arrow icon. On the right, you can see NPC chips showing who is nearby."

### Step 2: Move and Discover NPCs

**Action:** Move the player using arrow controls toward the plaza area.

**Expected Result:** NPC chips appear as you get near NPCs. NPCs are at their routine locations based on current time of day.

**Talk:**
"As I move through the village, notice that nearby NPCs appear as clickable chips. NPCs follow daily routines — during the day, Mira is at the forge, Toma is at the bakery, and so on."

### Step 3: Basic Dialogue

**Action:** Click on an NPC chip (e.g., Toma). Select "dialogue" action type. Type: "Good morning, what are you baking today?"

**Expected Result:** The kernel processes the request through the full pipeline. Toma responds in character — cheerful, mentions baking, stays grounded in his context.

**Talk:**
"Let me talk to Toma the baker. I select dialogue as the action type and type my message. The request goes through the full kernel pipeline — parsing, validation, context assembly, LLM inference, response validation, and persistence. Toma responds in character. Notice the response is grounded — he talks about what he's actually doing in the simulation."

### Step 4: Show Memory Building

**Action:** Have another conversation with the same NPC. Then click the memory visualization.

**Expected Result:** Memory panel shows the kernel has stored records of both interactions. Relevance scoring is visible.

**Talk:**
"Now I'll talk to Toma again. After two interactions, I can open the memory visualization and you can see the kernel has stored both conversations. Each memory record has relevance scores. This is the RMM system in action — the kernel builds up context over time."

---

## Demo Part 2 — Item Interaction and NPC Conditions (2 minutes)

### Step 5: Offer an Item

**Action:** Select Mira (blacksmith). Select "offer_item" action type. Choose the herb remedy / small salve from inventory. Type: "I brought this for your eyes."

**Expected Result:** Mira acknowledges the gift. Her condition (eye irritation) is addressed. Response references the item and her condition.

**Talk:**
"Mira has an eye irritation condition from forge smoke. I can offer her a salve from my inventory. Watch how the kernel integrates the item system with dialogue — Mira's response acknowledges both the gift and her condition. The engine validates the item transfer; the kernel just recommends the narrative response."

### Step 6: Try Different Action Types

**Action:** Select an NPC. Try "ask_question" with "What do you think about the village guard?" or "inspect" to examine the NPC.

**Expected Result:** Different action types produce different response structures. Ask_question yields informational response. Inspect yields descriptive details about the NPC.

**Talk:**
"The kernel supports multiple action types. Ask-question gives informational answers. Inspect gives you descriptive details. Each action type goes through the same pipeline but produces contextually appropriate responses."

---

## Demo Part 3 — Genesis PCG Pipeline (2 minutes)

### Step 7: Navigate to Genesis Page

**Action:** Go to `http://127.0.0.1:8000/genesis`

**Show:** The narrative input text area and the empty result panels.

**Talk:**
"Now let me show the PCG pipeline. This is the Genesis page — our narrative-to-scene generator."

### Step 8: Generate a Map from Narrative

**Action:** Type a narrative: "A dark swamp surrounds ancient stone ruins. A watchtower stands on a hill overlooking a winding river. Dense forest covers the northern edge."

**Expected Result:**
- O-R-O triples extracted: (swamp, surrounds, ruins), (watchtower, on, hill), (river, winding, through), (forest, covers, north)
- Biome parameters calculated: swamp primary, forest secondary, high water level
- A colored 2D tilemap generated with water, swamp, forest, and ruin features

**Talk:**
"I type a narrative description. The system first extracts O-R-O triples — object-relation-object. You can see it found swamp-surrounds-ruins, watchtower-on-hill, and so on. These triples map to generation parameters — biome types, water level, elevation. Then cellular automata and value noise produce the final tilemap. Notice how the generated map actually reflects the narrative — water features, swamp terrain, forested areas."

### Step 9: Try Another Narrative (Optional)

**Action:** Clear and type a contrasting narrative: "A sunlit meadow stretches between two mountains. A small village sits by a clear lake."

**Expected Result:** Very different tilemap — bright grass, mountain terrain, lake, village features.

**Talk:**
"Let me try a completely different narrative. A bright meadow between mountains with a lake. You can see the generated map is totally different — the pipeline produces distinct results based on the semantic content of the text."

---

## Slide 14 — Results

### What the System Demonstrated

| Metric | Target | Actual |
|--------|--------|--------|
| **E3 — Dialogue latency** | < 1,500 ms | **735 ms** (LiteLLM) |
| **Policy checks passed** | All pass | **100%** (4/4 checks every response) |
| **Grounded response rate** | Grounding refs present | **100%** of responses carry grounding refs |
| **Memory persistence** | Records saved | **4 memory** + **15 chronicle** records persisted |
| **Fallback resilience** | Demo still works without LLM | Deterministic stub tested in full CI suite |

**E1 & E2** — PCG alignment (20 narratives) and NPC 50-turn consistency: evaluation framework is built and instrumented. Full LLM-as-judge run is ongoing; framework results will be in the final report.

**Speaker Notes:**
Here are our concrete results. For latency — our target was 1.5 seconds, we measured 735 milliseconds. Every response passed all four policy checks: NPC target valid, grounding present, allowed reaction intent, and no authoritative world mutation. All responses carry grounding references back to world facts. The memory system persisted records across multiple sessions. For E1 and E2 — we have the evaluation framework built, and results will be in the written report. We wanted to be transparent about what is measured versus what is in progress.

---

## Slide 15 — Key Contributions

### What We Built

1. **ProxyWar pattern** — LLM suggests, engine validates. Zero hallucination-caused state corruption.
2. **Reflective Memory Management** — NPCs remember, forget, and evolve across interactions.
3. **O-R-O PCG pipeline** — Narrative text becomes playable geometry.
4. **Decoupled architecture** — Kernel is engine-agnostic, transport-neutral, offline-capable.
5. **Full working prototype** — Not a paper design. A playable, testable demo.

**Speaker Notes:**
To summarize our contributions. The ProxyWar pattern prevents hallucination from corrupting game state. RMM gives NPCs real memory that evolves. The O-R-O pipeline converts narrative to playable maps. The architecture is fully decoupled — you could plug this into Unity, Unreal, or Godot. And most importantly, this is not just a paper — it's a working system you can play right now.

---

## Slide 16 — Limitations and Future Work

### Honest Assessment

**Current limitations:**
- MVP scope: single interaction flow, no multi-NPC conversations
- JSON file persistence — not production-scalable
- No vector database in MVP (planned ChromaDB integration)
- 2D tilemap only — no 3D mesh generation

**Future directions:**
- Godot engine integration with full State Provider bridge
- ChromaDB vector store for Agentic RAG
- Local SLM inference (GGUF/llama.cpp) for offline play
- Multi-agent NPC-to-NPC interactions
- 3D narrative-to-scene extension

**Speaker Notes:**
We want to be honest about limitations. This is an MVP — we focused on one clean vertical slice rather than trying to do everything. Persistence is file-based, not a real database. We don't have vector search in the MVP yet. The PCG pipeline generates 2D tilemaps, not 3D worlds. For future work, we plan to integrate with Godot, add ChromaDB for vector retrieval, enable local inference for offline play, and extend to multi-agent NPC conversations.

---

## Slide 17 — Q&A

### Thank You

**The World Kernel** — Narrative Intelligence, Engine Authority.

Questions?

**Speaker Notes:**
Thank you for your attention. We're happy to answer any questions. We can also run any part of the demo again if you'd like to see something specific.

---

# APPENDIX — Quick Reference for Demo

### Before the Presentation
- [ ] Run `uv run the-world-kernel-demo` to start the demo server
- [ ] Open `http://127.0.0.1:8000` in browser — verify the tile map renders
- [ ] Verify LLM API key is set in `.env` — or confirm fallback stub works (run one interaction first)
- [ ] Open `http://127.0.0.1:8000/genesis` in a **second browser tab**, ready to switch
- [ ] Open `http://127.0.0.1:8000/api/demo/memory` in a third tab (shows memory JSON if needed for Q&A)
- [ ] Do a warm-up interaction with Mira so memory records exist before the live demo

### If Something Goes Wrong During Demo
- **LLM timeout:** "The system has a deterministic fallback — if the LLM is slow, it returns a grounded template response. This is the PrimaryFallbackInference pattern."
- **Unexpected NPC response:** "This is actually a good demonstration of why we have the ProxyWar validation layer — the engine would catch any response that violates game rules."
- **UI glitch:** Switch to explaining the architecture slide. Come back to demo later.

### Key Talking Points to Hit
1. The kernel **recommends**, the engine **decides** — say this at least twice
2. Every interaction goes through the **full pipeline** — not a mock
3. Memory is **persistent and scored** — show the memory visualization
4. PCG is **semantically grounded** — the map reflects the story
5. Minimal dependencies — the whole thing runs with one command
