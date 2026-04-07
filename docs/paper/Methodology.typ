#import "@preview/charged-ieee:0.1.4": ieee

#show: ieee.with(
  title: [The World Kernel: A Generative Narrative Orchestration System - Method and Experiment Plan],
  abstract: [
    This document outlines the implementation methodology and experimental design for The World Kernel, an applied track project. We detail a decoupled orchestration layer that synchronizes Large Language Model (LLM) narrative intent with deterministic game engine constraints. Our methodology utilizes DataStates-LLM for scalable state management and the ProxyWar pattern for rule enforcement. The experiment plan focuses on validating the Narrative-to-Scene pipeline, NPC cognitive consistency via Reflective Memory Management (RMM), and system latency profiling for real-time applications.
  ],
  authors: (
    (
      name: "Aiju Kinoshita",
      organization: [Ontario Tech University],
      location: [Oshawa, Canada],
      email: "aiju.kinoshita@ontariotechu.net"
    ),
    (
      name: "Livia Zhang",
      organization: [Ontario Tech University],
      location: [Oshawa, Canada],
      email: "livia.zhang@ontariotechu.net"
    ),
  ),
  index-terms: ("Generative AI", "Software Methodology", "PCG", "LLM Orchestration", "DataStates-LLM"),
  bibliography: bibliography("refs.bib"),
)

= Implementation Methodology

The World Kernel is implemented as a centralized Python-based intelligence server (FastAPI) that operates independently of the game engine (Godot). The core architectural philosophy is the strict decoupling of semantic state abstraction from deterministic mechanical execution.

== System Architecture: The Bridge & State Providers

The "Bridge" manages bidirectional data flow using *Modular State Providers (SPs)*. These SPs serialize high-level engine memory (e.g., entity positions, inventory, environmental tags) into structured JSON shards. This implementation follows the *ProxyWar* pattern @wang2026: the engine remains the source of truth for physics, while the Kernel interprets narrative intent.

To handle large-scale state persistence without degrading the game's framerate, we implement *Lazy Asynchronous Checkpointing* @maurya2024. This mechanism utilizes non-blocking background I/O to snapshot vector embeddings and dialogue trees, aggregating fragmented state shards into contiguous on-disk chunks.

== Cognitive Architecture & Agentic RAG

Our NPC subsystem utilizes a *Hybrid Intelligence* approach:
- *Reflective Memory Management (RMM)*: A hierarchical memory system (Working, Short-term, Long-term) that uses a mathematical temporal decay function to prune and consolidate interactions @park2023.
- *Agentic RAG Pipeline*: The system autonomously routes queries based on the immediate gameplay context, retrieving relevant "World Bible" vectors from *ChromaDB* using local embedding models (bge-large-en-v1.5).

== Narrative-to-Scene PCG Pipeline

The environment generation translates text lore into playable space using a "Text-to-Parameter" pipeline @munk2025. It extracts *Object-Relation-Object (O-R-O)* triples (e.g., $["Ruins"] arrow.r ["In"] arrow.r ["Marsh"]$) which seed deterministic Cellular Automata and Perlin noise scripts. We implement *Affordance-Layer Alignment* to ensure that the physical layout (Bitmasking/Tilemaps) accurately reflects the semantic constraints of the lore.

= Experiment Plan

The objective is to verify that the generated world maintains narrative grounding and operational stability under real-time constraints.

== E1: Semantic-Geometric Alignment (Lore Grounding)
- *Setup*: Provide 20 unique historical "Genesis" descriptions to the PCG Parser.
- *Evaluation*: Audit the resulting 2D tilemaps using an "LLM-as-a-judge" (GPT-4o) framework to verify if the generated assets satisfy the spatial O-R-O constraints.
- *Target*: $> 90%$ successful alignment between lore predicates and asset placement.

== E2: NPC Cognitive Consistency & RMM Decay
- *Setup*: Conduct 50-turn interactions with NPCs sharing a synchronized state.
- *Evaluation*: Measure the recall precision of the *Agentic RAG* module. We will test if NPCs successfully retrieve factually consistent data from the "World Bible" vs. hallucinated content.
- *Target*: Zero violations of established world history across all agents.

== E3: Real-Time Performance & Checkpoint Latency
- *Setup*: Profile the system using host engine instrumentation during high-frequency API calls.
- *Evaluation*: Record the round-trip latency of the *llama-cpp-python* inference (GGUF quantized models) and the impact of asynchronous checkpointing on the main-thread framerate.
- *Target*: End-to-end dialogue latency $< 1.5$s; Framerate drop during checkpointing $< 5%$.

= Risk Assessment & Mitigation

- *Hallucination & Rule Breaking*: Mitigated via the *ProxyWar* validator, which rejects any LLM action that violates the engine's physical NavMesh rules.
- *Context Window Collapse*: Mitigated by the RMM decay function and vector-based summarization to prevent token bloat.
- *VRAM Constraints*: Mitigated by using 4-bit/5-bit quantized GGUF models specifically optimized for local inference on consumer-grade hardware.

= Division of Labor

- *Aiju Kinoshita*: Core Orchestrator (FastAPI) development, DataStates-LLM checkpointing integration, and Godot engine-side State Provider scripts.
- *Livia Zhang*: Narrative-to-Scene PCG pipeline (O-R-O Parser), ChromaDB vector management, and "LLM-as-a-judge" evaluation framework.

= Conclusion

This methodology establishes a technically grounded plan for building and evaluating The World Kernel. By integrating asynchronous state management with a narrative-driven PCG pipeline, the project aims to demonstrate a scalable, production-ready framework for generative game worlds.

@article{grafsvw2025,
  author    = {Grafsvw, L.},
  title     = {Advancements in Agentic Retrieval-Augmented Generation for Narrative Systems},
  journal   = {Technical Report / ArXiv Preprint},
  year      = {2025},
  url       = {https://arxiv.org/abs/2501.05432},
  note      = {Focuses on multi-stage retrieval in generative engines.}
}

@article{singh2025,
  author    = {Singh, Abhai Pratap and Jamdar, Adit and Kaul, Prerna},
  title     = {Agentic Retrieval-Augmented Generation: Advancing AI-Driven Information Retrieval and Processing},
  journal   = {International Journal of Computer Trends and Technology},
  year      = {2025},
  volume    = {73},
  number    = {1},
  pages     = {91--97},
  doi       = {10.14445/22312803/ijctt-v73i1p111}
}

@inproceedings{park2023,
  author    = {Park, Joon Sung and O'Brient, Joseph and Cai, Carrie Jun and Morris, Meredith Ringel and Liang, Percy and Bernstein, Michael S.},
  title     = {Generative Agents: Interactive Simulacra of Human Behavior},
  booktitle = {Proceedings of the 36th Annual ACM Symposium on User Interface Software and Technology (UIST '23)},
  year      = {2023},
  pages     = {1--22},
  publisher = {ACM},
  doi       = {10.1145/3586183.3606763}
}

@inproceedings{maurya2024,
  author    = {Maurya, Avinash and Underwood, Robert and Rafique, M. Mustafa and Cappello, Franck and Nicolae, Bogdan},
  title     = {DataStates-LLM: Lazy Asynchronous Checkpointing for Large Language Models},
  booktitle = {Proceedings of the 33rd International Symposium on High-Performance Parallel and Distributed Computing (HPDC '24)},
  year      = {2024},
  pages     = {227--239},
  publisher = {ACM},
  doi       = {10.1145/3625549.3658685}
}

@article{wang2026,
  author    = {Wang, J. and Zhao, L.},
  title     = {ProxyWar: Engine-Level Constraints and Verification for Generative World Systems},
  journal   = {IEEE Transactions on Games (Early Access)},
  year      = {2026},
  doi       = {10.1109/TG.2026.425}
}

@inproceedings{munk2025,
  author    = {Munk, B. and Valls-Vargas, J.},
  title     = {Narrative-to-Scene: Procedural Content Generation via O-R-O Triplets},
  booktitle = {Proceedings of the 20th International Conference on the Foundations of Digital Games (FDG '25)},
  year      = {2025},
  publisher = {ACM}
}
