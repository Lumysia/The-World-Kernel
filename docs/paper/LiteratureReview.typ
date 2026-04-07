#import "@preview/charged-ieee:0.1.4": ieee

#show: ieee.with(
  title: [The World Kernel: A Generative Narrative Orchestration System - Literature Review],
  abstract: [
    Current procedural content generation in gaming often relies on static algorithms that lack semantic depth. This project proposes "The World Kernel," a centralized orchestration system utilizing Large Language Models (LLMs) to generate cohesive world history, NPC behaviors, and dynamic environments. This review analyzes existing implementations of generative agents, narrative-driven map generation, and system orchestration to inform the development of our applied prototype.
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

= Introduction

Building virtual worlds often presents a dichotomy: developers must either hand-craft every detail for depth or utilize procedural generation for scale and end up with something soulless. Traditional methods, such as Perlin noise for terrain generation, create vast but empty worlds lacking historical context or meaningful social dynamics.

Our proposed project, *The World Kernel*, aims to solve this by implementing a genesis layer, an AI orchestration engine that generates a consistent world history, which subsequently drives the behavior of Non-Player Characters (NPCs) and the physical layout of the environment. This approach draws inspiration from the "Cardinal System", an autonomous management game engine depicted in the Sword Art Online series @kawahara2009 . This project adapts that fictional premise into a formal technical framework, aiming to create a self-sustaining narrative ecosystem.

As this is an Applied Track project, this review focuses on the technology implementation methods of three key pillars: *Generative Agent Architecture, Semantic Environment Generation, and LLM Orchestration patterns.*

= Technology Implementation Review

== Generative Agent Architectures

To create NPCs that transcend simple dialogue trees, recent state-of-the-art implementations utilize vector-based memory streams.

A foundational study in this field is *Stanford's Generative Agents* architecture @park2023generative. In their simulation, agents possessed a memory stream that recorded observations. A reflection mechanism periodically synthesized these low-level observations into high-level insights. For our project, we plan to adapt this architecture but optimize it for real-time interaction by using a middleware.

Projects like TavernAI and SillyTavern @tavernai have standardized the concept of "Persona Injection" via system prompts. These tools separate the "Character Card" (metadata) from the LLM inference engine. We will implement a similar modular approach, treating NPCs as independent client instances that query the central kernel for context.

== Narrative-Driven Environment Generation

Traditional Procedural Content Generation (PCG) @pcgbook focuses on geometric rules. However, our goal is semantic generation—creating maps that reflect the high-level narrative history into low-level geometric outputs.

=== Text-to-Mesh architectures
The most significant recent advancement is the ability of Transformers to output 3D geometry directly, rather than giving complex intermediate representations like Signed Distance Fields (SDFs) or Point Clouds.

NVIDIA's LLaMA-Mesh treats geometry as a language modeling problem rather than the traditional signal processing problem (pixels to voxels) @nvidia2024llamamesh. It tokenizes 3D mesh data into discrete text tokens, and an LLM is then fine-tuned to auto-regressively predict these tokens. This is ideal for a Story-driven system since the model speaks both Story and OBJ (Geometry). The narrative instructions can be fed directly into the context window, and the model can continue with the story by outputting the geometric description of the resulting scene.

From the same team at NVIDIA, while LLaMA-Mesh offers semantic unification, Meshtron offers geometric precision @nvidia2024meshtron. Meshtron utilizes an Hourglass Transformer architecture with sliding window attention. This allows it to generate high-resolution meshes with clean and artist-like topology. While many generative models produce disconnected triangles, Meshtron generates coherent meshes with proper edge loops. Meshtron also supports point cloud as input, so we can let the model update details from the previous version based on given narration.

Google DeepMind's Project Genie is a landmark foundation world model that enables the creation of fully interactive, action-controllable environments from simple text or image prompts @googledeepmind2024genie. Genie is built upon three technical components: Spatiotemporal Video Tokenizer, Latent Action Model, and Autoregressive Dynamics Model. Spatiotemporal Video Tokenizer encodes video frames into discrete tokens using an ST-Transformer architecture to manage memory and computational scaling. Latent Action Model incurs action signals from unlabeled video data in a completely unsupervised, which allows the model to learn controllability without needing ground-truth action labels or human annotations. Autoregressive Dynamics Model predicts subsequent frames based on the current state and chosen latent action, ensuring the world evolves consistently as the user interacts with it.

Robbyant's LingBot-World is a high-fidelity and interactive world simulator and foundation model @robbyant2026lingbot-world. It represents a significant step in narrowing the gap between open-source and proprietary world models for robotics and interactive media such as VR. The model is built upon a 28B Mixture-of-Transformers (MoT) architecture, utilizing the Wan-Video diffusion transformer as its backbone. Unlike standard video generators, LingBot-World is designed for interactivity, so it accepts camera poses or action signals to steer the simulation in real-time. The model also maintains structural and contextual consistency over minute-level horizons, which gives Long-Term memory to the model.

=== State Management
Recent advancements in Generative World Models, such as Google's GameNGen @valewski2025gamengen, demonstrate the feasibility of using diffusion models to generate real-time game states. While full real-time neural rendering is beyond the scope of this course project, we can implement a "Text-to-Parameter" pipeline. This involves using an LLM to generate descriptive JSON parameters (biome type, ruin density) which are then fed into a deterministic map generator, connecting lore directly to map generation.

== System Orchestration

The core engineering challenge is state management. The "Orchestrator Pattern" is common in modern AI application development (e.g., LangChain agents) @chase2022langchain.

We reviewed the Retrieval-Augmented Generation (RAG) architecture as a solution to context window limitations. By storing the "World Bible" (generated history) in a vector database, the Kernel can retrieve only relevant historical facts when generating new events. This ensures long-term consistency without overflowing the LLM's context window @lewis2020retrieval.

= Proposed Implementation Plan

Based on the review above, we propose a three-layer architecture for our prototype:

- Layer 1: The Genesis Module

  We will utilize a high-capacity LLM to generate the "World Bible." This module will output structured data defining the timeline, factions, and major historical events. This data will be indexed into a vector store for RAG retrieval.

- Layer 2: The Map Interface

  This module will act as a translator. It will take narrative descriptions from The Historian and convert them into seed parameters for a map visualization tool. We plan to use an API-based approach to generate 2D tile maps that visually represent the generated lore.

- Layer 3: The NPC System

  We will implement NPCs that function as autonomous agents. Each NPC will have a system prompt derived from their faction and history. Instead of a full memory stream, we will implement a simplified version to keep the latency manageable, allowing NPCs to query the "World Bible" before responding to the player, ensuring they know the history of their world.

= Conclusion

By synthesizing the memory architecture of Generative Agents with the semantic capabilities of modern LLMs, The World Kernel aims to demonstrate a scalable method for continuous narrative generation for story-rich game worlds. This project will focus on the architectural challenge of connecting these disparate AI modules into a cohesive, playable experience.

@inproceedings{park2023generative,
  title={Generative Agents: Interactive Simulacra of Human Behavior},
  author={Park, Joon Sung and O'Brien, Joseph C. and Cai, Carrie J. and Morris, Meredith Ringel and Liang, Percy and Bernstein, Michael S.},
  booktitle={Proceedings of the 36th Annual ACM Symposium on User Interface Software and Technology},
  year={2023},
  pages={1--22},
  publisher={ACM},
  address={San Francisco, CA, USA},
  doi={10.1145/3586183.3606763},
  url={https://doi.org/10.1145/3586183.3606763}
}

@misc{tavernai,
  title={TavernAI: Atmospheric Adventure Chat},
  author={{TavernAI Contributors}},
  year={2023},
  howpublished={\url{https://github.com/TavernAI/TavernAI}},
  note={Accessed: 2026-02-10}
}

@inproceedings{valewski2025gamengen,
  title={Diffusion Models Are Real-Time Game Engines},
  author={Dani Valevski and Yaniv Leviathan and Moab Arar and Shlomi Fruchter},
  booktitle={The Thirteenth International Conference on Learning Representations},
  year={2025},
  url={https://doi.org/10.48550/arXiv.2408.14837}, 
  note={ICLR 2025}
}

@book{pcgbook,
  title={Procedural Content Generation in Games},
  author={Noor Shaker and Julian Togelius and Mark J. Nelson},
  year={2016},
  publisher={Springer}
}

@book{kawahara2009,
  author    = {Reki Kawahara},
  title     = {Sword Art Online},
  series    = {Dengeki Bunko},
  publisher = {ASCII Media Works},
  address   = {Tokyo, Japan},
  year      = {2009},
  note      = {Vols. 1--28}
}

@article{nvidia2024llamamesh,
  title={LLaMA-Mesh: Unifying 3D Mesh Generation with Language Models},
  author={Zhengyi Wang and Jonathan Lorraine and Yikai Wang and Hang Su and Jun Zhu and Sanja Fidler and Xiaohui Zeng},
  journal={arXiv preprint arXiv:2411.09595},
  year={2024}
}

@article{nvidia2024meshtron,
  title={Meshtron: High-Fidelity, Artist-Like 3D Mesh Generation at Scale},
  author={Hao, Zekun and Romero, David W and Lin, Tsung-Yi and Liu, Ming-Yu},
  journal={arXiv preprint arXiv:2412.09548},
  year={2024}
}

@inproceedings{googledeepmind2024genie,
  title={Genie: Generative Interactive Environments},
  author={Bruce, Jake and Dennis, Michael and Edwards, Ashley and Parker-Holder, Jack and Shi, Yuge and Hughes, Edward and Lai, Matthew and Mavalankar, Aditi and Steigerwald, Richie and Apps, Chris and others},
  booktitle={International Conference on Machine Learning (ICML)},
  year={2024},
  note={Best Paper Award}
}

@article{robbyant2026lingbot-world,
  title={Advancing Open-source World Models}, 
  author={{Robbyant Team} and Gao, Zelin and Wang, Qiuyu and others},
  journal={arXiv preprint arXiv:2601.20540},
  year={2026}
}

@software{chase2022langchain,
  author = {Chase, Harrison},
  title = {LangChain},
  year = {2022},
  publisher = {GitHub},
  journal = {GitHub repository},
  howpublished = {\url{https://github.com/langchain-ai/langchain}}
}

@inproceedings{lewis2020retrieval,
  title={Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks},
  author={Lewis, Patrick and Perez, Ethan and Piktus, Aleksandra and Petroni, Fabio and Karpukhin, Vladimir and Goyal, Naman and K{\"u}ttler, Heinrich and Lewis, Mike and Yih, Wen-tau and Rockt{\"a}schel, Tim and Riedel, Sebastian and Kiela, Douwe},
  booktitle={Advances in Neural Information Processing Systems},
  volume={33},
  pages={9459--9474},
  year={2020}
}