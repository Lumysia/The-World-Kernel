#import "@preview/charged-ieee:0.1.4": ieee

#show: ieee.with(
  title: [The World Kernel: A Generative Narrative Orchestration System - Project Proposal],
  abstract: [
    Current Procedural Content Generation (PCG) often lacks semantic depth. The World Kernel is a centralized orchestration system that utilizes Large Language Models (LLMs) to generate cohesive world history, NPC behaviors, and dynamic virtual environments. By decoupling semantic state abstraction from computational mechanics, this project establishes a persistent, scalable narrative ecosystem.
  ],
  authors: (
    (
      name: "Aiju Kinoshita",
      organization: [Ontario Tech University],
      location: [Ontario, Canada],
      email: "aiju.kinoshita@ontariotechu.net"
    ),
    (
      name: "Livia Zhang",
      organization: [Ontario Tech University],
      location: [Ontario, Canada],
      email: "livia.zhang@ontariotechu.net"
    ),
  ),
  index-terms: (),
  bibliography: bibliography("refs.bib"),
  figure-supplement: [Fig.],
)

= Project Objectives

The objective of this applied track project is to implement a functional prototype of The World Kernel software development lifecycle. By utilizing state-of-the-art advancements in Agentic Retrieval-Augmented Generation (RAG) @grafsvw2025, DataStates-LLM @maurya2024 for scalable state management, ProxyWar @wang2026 architecture for engine-level constraints, and Narrative-to-Scene PCG @munk2025 pipelines, this proposal outlines a comprehensive blueprint for creating a self-sustaining, narrative-driven game ecosystem. The resulting framework will demonstrate how artificial intelligence can be safely constrained, mathematically orchestrated, and integrated directly into game engines to produce interactive experiences that are both infinitely scalable and rich in persistent narrative logic.

= Technical Architecture

- Layer 1: Genesis Module & Agentic RAG

The Genesis Module synthesizes a "World Bible", including JSON schemas of factions, history, and biomes of the world. To prevent context window collapse, we implement Agentic RAG, where the system autonomously fetches high-dimensional vectors based on the immediate gameplay state.

- Layer 2: Generative Agent

NPCs exhibit complex behaviors using Reflective Memory Management (RMM), integrated with optimized Generative Agents @park2023 framework. Memory is tiered into working, short-term, and long-term persistent storage. A background reflection mechanism synthesizes dialogue into dense semantic summaries, preventing token bloat while allowing agents to evolve nuanced personalities over time.

- Layer 3: Explicit State Management

To synchronize the LLM’s semantic understanding with the engine’s physical state, we utilize DataStates-LLM. The game engine remains the source of truth; the LLM merely requests state transitions through an API, ensuring it cannot execute magic solutions like teleportation.

- Layer 4: Narrative-to-Scene PCG

A "Text-to-Parameter" pipeline extracts Object-Relation-Object (O-R-O) triples from the narrative. These predicates seed deterministic scripts using Perlin noise and Cellular Automata to render 2D tilemaps that visually reflect the established lore.

= Implementation Strategy
To minimize latency and costs, the system prioritizes local inference of Small Language Models (SLMs) using the GPT-Generated Unified Format (GGUF) and optimized C++ backends (llama.cpp). This bypasses the overhead of standard Open Neural Network Exchange (ONNX) runtimes and ensures the game remains playable offline.

= Work Plan

We have divided our work plan (@tab:workplan) into several phases and anticipate completing the entire project before April 8.

#figure(
  caption: [Project Implementation Phases and Key Deliverables],
  placement: top,
  scope: "parent",
  table(
    columns: (1fr, 1.2fr, 1.2fr, 3fr), 
    align: (left, left, left, left),
    inset: (x: 8pt, y: 6pt),
    stroke: (x, y) => if y <= 1 { (top: 0.5pt) } else if y == 6 { (bottom: 0.5pt) },
    fill: (x, y) => if y > 0 and calc.rem(y, 2) == 0 { rgb("#efefef") },
    table.header(
      [*Phase*], [*Date*], [*Focus Area*], [*Key Deliverables*]
    ),
    [1: Setup], [March 2 - March 6], [Infrastructure], [Engine environment, local LLM backend (GGUF), and Vector DB (ChromaDB) setup.],
    [2: Kernel], [March 9 - March 13], [Orchestration], [Multi-stage Genesis Module prompts and implementation of State Providers (SPs).],
    [3: World Gen], [March 16 - March 20], [PCG Pipeline], [O-R-O predicate extraction and mapping to Cellular Automata tilemap scripts.],
    [4: AI-NPC], [March 23 - March 27], [NPC Cognition], [Generative Agents framework integration and persona Injection.],
    [5: Evaluation], [March 30 - April 3], [QA & Testing], [ProxyWar stability testing and performance profiling (targeting \<1.5s latency).],
  )
) <tab:workplan>

= Evaluation & Risk Mitigation

We mitigate hallucinations by restricting the LLM to intent suggestions, which the engine must validate against physical rules (ProxyWar pattern). Performance is measured by narrative coherence (LLM-as-a-judge), system latency, and agent operational competence.

@article{grafsvw2025,
  author = {Grafsvw},
  title = {Advancements in Agentic Retrieval-Augmented Generation},
  year = {2025}
}

@article{maurya2024,
  author = {Maurya},
  title = {DataStates-LLM: Scalable State Management for Large Language Models},
  year = {2024}
}

@article{wang2026,
  author = {Wang},
  title = {ProxyWar: Engine-Level Constraints for Generative Systems},
  year = {2026}
}

@article{munk2025,
  author = {Munk},
  title = {Narrative-to-Scene PCG Pipelines},
  year = {2025}
}

@article{park2023,
  author = {Park},
  title = {Generative Agents: Interactive Simulacra of Human Behavior},
  year = {2023}
}
