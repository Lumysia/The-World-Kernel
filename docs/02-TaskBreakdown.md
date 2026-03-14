# Task Breakdown

The project is broken down into distinct, implementable Python modules.

## Module 1: Core API & State Management (kernel_api)

- Goal: Establish the communication layer, the "DataStates" decoupling framework, and ensure high-performance persistent state management.

- Task 1.1: FastAPI / WebSocket Server Setup. Create the entry point for the game engine to connect locally.

- Task 1.2: Modular State Providers (SPs). Define Pydantic models (JSON schemas) that strictly format incoming engine data (e.g., PlayerPosition, VisibleEntities, InventoryState) into structured JSON strings detailing exactly what is physically visible.

- Task 1.3: The ProxyWar Validator. Create a middleware function that takes the LLM's requested intent, and sends it to the engine as an API request. It must strictly validate actions against physical rules and handle the engine's "Failure/Rejection" callbacks if the action breaks game physics (e.g., blocked paths).

- Task 1.4: Asynchronous Checkpointing Engine. Implement lazy, non-blocking asynchronous snapshots utilizing high-performance background I/O simulating kernel-accelerated libraries like io_uring and executing device-to-host Direct Memory Access transfers. This ensures massive amounts of data, including high-dimensional vector embeddings and SQLite dialogue trees, are saved without interrupting the player's framerate by aggregating fragmented data shards into contiguous on-disk chunks to minimize metadata pressure and maximize storage throughput.

- Task 1.5: JSON Deserialization & Fallback Mechanisms. Implement rigorous try-catch exception handling for LLM outputs. If the LLM produces a malformed JSON string, the integration scripts must default to pre-scripted fallback behaviors to strictly prevent application crashes.

## Module 2: The Genesis & Knowledge Base (kernel_genesis)

- Goal: Build the world lore, the local vector database infrastructure, and the Agentic RAG pipeline.

- Task 2.1: Direct Backend Integration (GGUF) for Runtime Inference. Implement a highly optimized C/C++ backend wrapper such as llama.cpp via native bindings to load compressed, quantized Small Language Models in GGUF format locally on CPUs/GPUs. This explicitly bypasses inefficient ONNX conversions and native engine inference pipelines, ensuring zero operational costs and no internet dependency for continuous real-time NPC interactions.

- Task 2.2: World Bible Synthesizer & Offline Generation. Create the initialization script that operates entirely offline or during the initial loading phase to generate the world's factions, biomes, and history step-by-step. Because generating complex, interconnected chronologies requires high-capacity reasoning, this specific module can utilize external web APIs such as OpenAI's GPT to output strictly validated JSON schemas representing entities, relationships, and events before gameplay begins.

- Task 2.3: Local Vector Store & Automated Directory Watcher. Implement a local lightweight vector store (e.g., ChromaDB or local pgvector). Create an automated directory watcher that monitors the local knowledge folder. When the Genesis Module generates new markdown files or JSON documents, the watcher automatically processes the text through LiteLLM embeddings (e.g., `openai/text-embedding-3-small` or `ollama/nomic-embed-text` for offline) and inserts the vectors alongside critical metadata (source IDs, timestamps).

- Task 2.4: Context Engine & Dynamic Query Router. Develop the dynamic retrieval component for the Agentic RAG pipeline to fetch information based on the immediate gameplay state. Implement an orchestration layer that intercepts real-time events (e.g., a player approaching a ruined tower), formulates targeted queries, and retrieves only the specific high-dimensional vectors corresponding to that immediate context.

## Module 3: NPC Cognitive Architecture (kernel_agents)

- Goal: Implement autonomous NPC logic using generative agent architectures without causing token explosion or hardware overload.

- Task 3.1: Persona Injection Engine. Create a loader that instantiates an NPC object with a highly structured JSON profile detailing their core motivations, physiological constraints, relationship matrices, and faction alignments.

- Task 3.2: Reflective Memory Management (RMM) & Temporal Decay. Implement a hierarchical memory system dividing context into working memory, short-term memory, and long-term persistent memory. Implement a mathematical temporal decay function to consolidate and prune memory based on relevance and recall frequency.

- Task 3.3: Hybrid LLM & Automated Planning (AP) Router. Integrate the LLM's decision-making capabilities with classical Automated Planning (AP) algorithms. The LLM outputs a high-level goal, and the classical AP algorithm generates a sound, deterministic path to execute that goal (e.g., standard engine pathfinding / NavMesh queries).

- Task 3.4: Cloud Synchronization & Cross-Platform Hooks. Implement cloud synchronization databases to maintain cross-platform continuity. This allows players to interact with the exact same persistent NPC via external social platforms like Discord even when the game client is closed.

## Module 4: Semantic Environment Parser (kernel_pcg)

- Goal: Translate text lore into engine-ready map parameters using a deterministic Narrative-to-Scene PCG pipeline.

- Task 4.1: Predicate Extraction Pipeline. Write an LLM orchestration layer parser that analyzes narrative descriptions from the Genesis Module and extracts spatial predicates structured as "Object-Relation-Object" (O-R-O) triples (e.g., [Elven Ruins] -> [Contained Within] -> [Poisoned Marsh]).

- Task 4.2: Procedural Parameter Mapping, Terrain, and Affordance-Layer Alignment. Map the extracted semantic relationships into rigid JSON parameters (e.g., greenTileCount, humidity_threshold, biome_temperature, noise_scale). Configure these parameters to serve as definitive seeds for the engine's overlapping Perlin noise scripts and Cellular Automata algorithms to shape coherent terrain and biomes. Following terrain generation, implement the Affordance-Layer Alignment process to place specific structures and vegetation based on the original O-R-O predicates, utilizing standard 2D tilemap systems and Bitmasking for seamless visual blending.

## Module 5: Evaluation & Profiling (kernel_eval)

- Goal: Establish a specialized evaluation framework to ensure the stability and mitigate the risks of integrating non-deterministic AI models into deterministic game environments.

- Task 5.1: Narrative Coherence & Semantic Grounding Validation. Utilize an "LLM-as-a-judge" framework to audit generated NPC dialogue and procedural maps. Measure the accuracy of the Affordance-Layer Alignment to verify if the procedural map generator successfully satisfied the spatial constraints dictated by the original O-R-O predicates.

- Task 5.2: System Latency & Checkpoint Profiling. Meticulously optimize local SLM inference times to hit a target dialogue response latency of under 1.5 seconds. Utilize the host engine's built-in profilers to monitor the asynchronous checkpointing mechanism, ensuring that saving the vector database and game state does not cause main-thread stuttering or frame-rate degradation.

- Task 5.3: Agent Operational Competence Testing. Assess NPCs on their ability to execute valid, rule-abiding decisions over long temporal horizons, derived directly from the ProxyWar framework. Track the agent's success rate in navigating pathfinding systems, managing its simulated inventory, and adhering to its injected persona without succumbing to repetitive loops.

## Dependency Flowchart

```mermaid
graph LR
    %% Start/Infrastructure
    START((START)) --> T1.1[Task 1.1: FastAPI Setup]
    START --> T2.1[Task 2.1: GGUF Backend]

    %% Lore & Knowledge Base Path
    T2.1 --> T2.2[Task 2.2: World Bible Synthesis]
    T2.2 --> T2.3[Task 2.3: Vector DB & Watcher]
    T2.2 --> T4.1[Task 4.1: Predicate Extraction]
    
    T2.3 --> T2.4[Task 2.4: Context Engine/RAG]

    %% Orchestration & Engine Path
    T1.1 --> T1.2[Task 1.2: State Providers]
    T1.2 --> T1.3[Task 1.3: ProxyWar Validator]
    T1.3 --> T1.5[Task 1.5: JSON Fallbacks]

    %% Narrative PCG Path
    T4.1 --> T4.2[Task 4.2: Terrain & Affordance Alignment]

    %% Agent Intelligence Path (Merge Point)
    T2.4 --> T3.2[Task 3.2: RMM & Memory Decay]
    T1.3 --> T3.3[Task 3.3: Hybrid AP Router]
    T3.1[Task 3.1: Persona Injection] --> T3.2
    T3.1 --> T3.3

    %% Advanced & Persistence
    T3.3 --> T3.4[Task 3.4: Cloud Sync]
    T1.3 --> T1.4[Task 1.4: Async Checkpointing]

    %% Evaluation
    T3.3 --> T5.3[Task 5.3: Operational Competence]
    T1.4 --> T5.2[Task 5.2: Latency & Profiling]
    T4.2 --> T5.1[Task 5.1: Narrative Grounding]
    
    T5.1 --> END((FINISH))
    T5.2 --> END
    T5.3 --> END
```
