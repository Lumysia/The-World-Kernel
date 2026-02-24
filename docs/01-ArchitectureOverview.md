# Architecture Overview

## Architectural Philosophy: The Decoupled DataStates Engine

For this Python-based prototype, The World Kernel operates as an independent, centralized intelligence server grounded in the DataStates-LLM framework. It enforces a strict decoupling of semantic state abstraction from deterministic mechanical execution.

The game engine (e.g., Godot) is the singular source of absolute truth for physical and spatial data. It operates as a "sandbox client" that communicates via a localized API (REST/WebSockets). This implements the ProxyWar orchestration pattern: the engine handles mechanical rules and rendering, while The World Kernel manages high-level narrative intent, ensuring the LLM operates under the same computational constraints as standard scripts.

## High-Level System Components

The Python backend is divided into four autonomous services that handle the heavy lifting of narrative orchestration and high-performance state persistence:

### API & State Orchestrator (The Bridge)

A lightweight asynchronous server (FastAPI) that handles bidirectional data flow.

- Modular State Providers (SPs): Serialize engine memory into structured JSON for LLM consumption.
- Asynchronous Checkpointing: Implements lazy, non-blocking snapshots using kernel-accelerated I/O (like io_uring) to save massive vector and scene states without interrupting the game’s framerate.

### Genesis & Context Engine (Agentic RAG)

Manages the foundational "World Bible" and the local knowledge infrastructure.

- Local Inference (GGUF): Utilizes highly optimized C++ backends to run quantized Small Language Models locally, ensuring zero latency and zero API costs during runtime.

- Incremental Synchronization: Uses an automated directory watcher to update the vector database (ChromaDB) in real-time as the Genesis module evolves the world's history.

### Cognitive Agent Subsystem (Hybrid Intelligence)

Governs NPC behavior through a blend of generative simulation and deterministic planning.

- Reflective Memory Management (RMM): Uses a mathematical temporal decay function to prune and consolidate short-term interactions into dense long-term semantic insights.

- Hybrid Decision-Making: Combines LLM-generated goals with classical Automated Planning (AP) algorithms for physically grounded execution (e.g., pathfinding).

### Semantic PCG Parser (Narrative-to-Scene)

Translates high-level lore into playable space.

- Predicate Extraction: Parses narrative text into Object-Relation-Object (O-R-O) triples.

- Deterministic Translation: Maps these triples into rigid parameters for the engine's Cellular Automata and Perlin noise generators, ensuring every tile reflects the world's historical context.
