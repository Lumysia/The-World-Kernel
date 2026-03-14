# TDD-0: Master Technical Design Document

**Document Status:** Approved  
**Version:** 1.0.0  
**Last Updated:** 2026-03-10  
**Author:** The World Kernel Architecture Team

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Global Architectural Decisions](#2-global-architectural-decisions)
3. [Module Architecture Overview](#3-module-architecture-overview)
4. [Technology Stack](#4-technology-stack)
5. [TDD Suite Index](#5-tdd-suite-index)
6. [Evaluation Framework Overview](#6-evaluation-framework-overview)
7. [Security & Compliance](#7-security--compliance)

---

## 1. Executive Summary

### 1.1 Project Overview

**The World Kernel** is a Python 3.13 backend system that serves as the central intelligence server for narrative-driven game environments. It implements a decoupled architecture where semantic state (LLM-generated content) is strictly separated from physical truth (game engine state), enabling deterministic game mechanics while maintaining rich, dynamic narrative generation.

### 1.2 Core Philosophy: Semantic/Physical Decoupling

The architecture enforces a fundamental principle: **the game engine is the singular source of absolute truth for physical and spatial data**. The World Kernel operates as a semantic intelligence layer that:

| Layer | Responsibility | Authority |
|-------|-----------------|-----------|
| **Physical Layer** | Game Engine (Godot) | Absolute truth for 3D position (x, y, z), physics, collision, rendering |
| **Semantic Layer** | The World Kernel | Narrative intent, dialogue, memory, world lore |
| **Orchestration Layer** | ProxyWar Validator | Rule enforcement, action validation, rejection handling |

This decoupling ensures:
- **Deterministic Gameplay:** Physics and mechanics remain predictable and testable
- **Narrative Richness:** LLM generates contextually appropriate content without breaking game rules
- **Fail-Safe Operation:** Malformed LLM outputs default to pre-scripted fallback behaviors

### 1.3 Key Constraints

| Constraint Category | Specification | Rationale |
|---------------------|---------------|-----------|
| **Python Version** | 3.13 | Latest stable with performance improvements and GIL enhancements |
| **Deployment Model** | Local-First / Cloud-Optional | Supports local models and cloud API providers |
| **Communication Protocol** | REST + WebSocket | REST for state queries; WebSocket for real-time events |
| **Hardware Target** | Flexible | Local models on GPU or cloud API calls |
| **Model Configuration** | LiteLLM unified interface | Support for OpenAI, Anthropic, Ollama, and local models |
| **Latency Target** | <1.5s dialogue response | Real-time gameplay requirement |
| **Coordinate System** | 3D (x, y, z) | Support for 3D worlds and spatial reasoning (y = height) |
| **Operational Cost** | $0 API costs | Complete offline operation |

### 1.4 Research Foundations

| Research Paper | Year | Integration Point |
|----------------|------|-------------------|
| **DataStates-LLM** (Maurya) | 2024 | Lazy Async Checkpointing for state persistence |
| **ProxyWar** (Wang) | 2026 | Rule enforcement and action validation middleware |
| **Narrative-to-Scene** (Munk) | 2025 | O-R-O Predicate Parsing for PCG |
| **Generative Agents** (Park) | 2023 | Memory Streams and Consolidation for NPCs |

---

## 2. Global Architectural Decisions

### ADR-001: Inference Backend Selection

| Criterion | LiteLLM | llama.cpp Direct | LangChain | Selected | Rationale |
|-----------|---------|------------------|-----------|----------|-----------|
| **Multi-Provider Support** | Native | Single provider | Multiple | ✓ LiteLLM | Unified API for OpenAI, Anthropic, Ollama, local models |
| **Local Model Support** | Via Ollama/base | Native | Via wrappers | ✓ LiteLLM | Supports local via Ollama integration |
| **Cloud API Support** | Native | None | Native | ✓ LiteLLM | Direct support for OpenAI, Anthropic, Azure, etc. |
| **API Key Management** | Unified env vars | N/A | Per-provider | ✓ LiteLLM | Standardized environment variable pattern |
| **Streaming Support** | Native | Native | Native | ✓ LiteLLM | Consistent streaming across all providers |
| **Cost Tracking** | Built-in | N/A | Manual | ✓ LiteLLM | Automatic cost estimation for cloud APIs |
| **Fallback Support** | Built-in | Manual | Manual | ✓ LiteLLM | Automatic fallback between models/providers |
| **Python API** | Simple | Complex | Complex | ✓ LiteLLM | Clean `litellm.completion()` interface |

**Decision:** `LiteLLM` for unified model interface supporting both local and cloud providers

---

### ADR-002: Vector Database Selection

| Criterion | ChromaDB | FAISS | Qdrant | Selected | Rationale |
|-----------|----------|-------|--------|----------|-----------|
| **Local-First** | ✓ Native | ✓ Native | ✓ Native | ✓ ChromaDB | All support local operation |
| **Python Integration** | Excellent | Good | Excellent | ✓ ChromaDB | Native Python, no compilation |
| **Metadata Filtering** | Native | Manual | Native | ✓ ChromaDB | Built-in metadata queries for context retrieval |
| **Persistence Model** | SQLite/duckDB | Manual | RocksDB | ✓ ChromaDB | Simple file-based persistence |
| **Embedding Integration** | Built-in | Manual | Built-in | ✓ ChromaDB | Native embedding function support |
| **Memory Footprint** | Moderate | Low | Moderate | ✓ ChromaDB | Acceptable for consumer hardware |
| **Query Performance** | Good | Excellent | Good | ✓ ChromaDB | Sufficient for real-time retrieval |
| **Setup Complexity** | Low | Moderate | Moderate | ✓ ChromaDB | Zero-configuration local deployment |

**Decision:** `ChromaDB` for primary vector storage with optional FAISS for high-performance similarity search

---

### ADR-003: Embedding Model Selection

| Criterion | bge-large-en-v1.5 | e5-large-v2 | all-MiniLM-L6-v2 | Selected | Rationale |
|-----------|-------------------|-------------|------------------|----------|-----------|
| **Embedding Dimension** | 1024 | 1024 | 384 | ✓ bge-large | Higher dimension for semantic precision |
| **Model Size** | 1.34GB | 1.34GB | 90MB | ✓ bge-large | Acceptable for local deployment |
| **MTEB Benchmark Score** | 64.23 | 56.98 | 42.15 | ✓ bge-large | Superior retrieval quality |
| **Instruction Tuning** | ✓ Yes | ✓ Yes | ✗ No | ✓ bge-large | Query-specific embeddings |
| **Multilingual Support** | Limited | Limited | Limited | ✓ bge-large | English-focused for game narrative |
| **Inference Speed** | ~50ms | ~50ms | ~10ms | ✓ bge-large | Acceptable latency for batch embedding |
| **Local Execution** | ✓ CPU/GPU | ✓ CPU/GPU | ✓ CPU/GPU | ✓ bge-large | Full offline support |

**Decision:** `bge-large-en-v1.5` for semantic embeddings with instruction prefixes for queries

---

### ADR-004: API Framework Selection

| Criterion | FastAPI | Flask | Starlette | Selected | Rationale |
|-----------|---------|-------|-----------|----------|-----------|
| **Async Support** | Native | Requires extension | Native | ✓ FastAPI | Native async/await for concurrent operations |
| **WebSocket Support** | Native | Requires extension | Native | ✓ FastAPI | Built-in WebSocket with dependency injection |
| **Type Safety** | Pydantic native | Manual | Manual | ✓ FastAPI | Automatic validation and serialization |
| **OpenAPI Generation** | Automatic | Manual | Manual | ✓ FastAPI | Self-documenting API for engine integration |
| **Performance** | Excellent | Good | Excellent | ✓ FastAPI | Comparable to Starlette with more features |
| **Dependency Injection** | Native | Manual | Manual | ✓ FastAPI | Clean state provider architecture |
| **Testing Support** | TestClient | TestClient | TestClient | ✓ FastAPI | Async test support built-in |

**Decision:** `FastAPI` as the primary API framework

---

### ADR-005: Checkpointing Strategy Selection

| Criterion | io_uring | asyncio | thread-pool | Selected | Rationale |
|-----------|----------|---------|-------------|----------|-----------|
| **Linux Support** | Excellent | Excellent | Excellent | ✓ asyncio | Cross-platform compatibility |
| **macOS Support** | Limited | Excellent | Excellent | ✓ asyncio | Primary development on Apple Silicon |
| **Windows Support** | None | Excellent | Excellent | ✓ asyncio | Broad platform support |
| **Implementation Complexity** | High | Low | Moderate | ✓ asyncio | Native Python async/await |
| **Non-Blocking Guarantee** | Kernel-level | Event loop | Thread-based | ✓ asyncio | Cooperative multitasking sufficient |
| **Memory Safety** | Kernel-managed | Managed | Managed | ✓ asyncio | No FFI complexity |
| **Python Integration** | liburing | Native | Native | ✓ asyncio | Zero external dependencies |
| **Latency Profile** | Lowest | Low | Variable | ✓ asyncio | Acceptable for game checkpoint intervals |

**Decision:** `asyncio` with lazy async checkpointing pattern from DataStates-LLM research

---

## 3. Module Architecture Overview

### 3.1 System Architecture Diagram

```mermaid
graph TB
    subgraph GameEngine[Game Engine - Godot]
        GE[Physical Truth Authority]
        GE --> Physics[Physics Engine]
        GE --> Rendering[Rendering Engine]
        GE --> GameState[Game State]
    end

    subgraph WorldKernel[The World Kernel - Python Backend]
        direction TB
        
        subgraph kernel_api[kernel_api - The Bridge]
            API[FastAPI Server]
            WS[WebSocket Handler]
            SP[State Providers]
            PV[ProxyWar Validator]
            CP[Async Checkpointing]
        end
        
        subgraph kernel_genesis[kernel_genesis - Genesis Engine]
            GB[World Bible Synthesizer]
            LLM[LiteLLM Inference]
            VDB[ChromaDB Vector Store]
            DW[Directory Watcher]
            CE[Context Engine RAG]
        end
        
        subgraph kernel_agents[kernel_agents - NPC Architecture]
            PI[Persona Injection]
            RMM[Reflective Memory Mgmt]
            AP[Hybrid AP Router]
            CS[Cloud Sync Hooks]
        end
        
        subgraph kernel_pcg[kernel_pcg - Semantic PCG]
            PE[Predicate Extraction]
            PM[Parameter Mapping]
            AL[Affordance Alignment]
        end
        
        subgraph kernel_eval[kernel_eval - Evaluation]
            NC[Narrative Coherence]
            LP[Latency Profiling]
            OC[Operational Competence]
        end
    end

    GE <-->|REST/WS| API
    API --> SP
    SP --> PV
    PV <-->|Validation| GE
    
    API --> CP
    CP -->|Async Snapshot| VDB
    
    LLM --> VDB
    DW --> VDB
    GB --> DW
    CE --> VDB
    
    PI --> RMM
    RMM --> CE
    AP --> PV
    
    PE --> GB
    PM --> PE
    AL --> PM
    
    NC --> LLM
    LP --> CP
    OC --> AP
```

### 3.2 Module Responsibilities

| Module | Primary Responsibility | Key Components |
|--------|----------------------|----------------|
| **kernel_api** | Communication layer and state orchestration | FastAPI Server, State Providers, ProxyWar Validator, Async Checkpointing, TaskManager, TaskSubscription |
| **kernel_genesis** | World lore and knowledge infrastructure | LiteLLM Inference, Vector Store, World Bible, Context Engine |
| **kernel_agents** | NPC cognitive architecture | Persona Injection, Memory Management, Hybrid Planning |
| **kernel_pcg** | Narrative-to-scene translation | Predicate Extraction, Parameter Mapping, Affordance Alignment |
| **kernel_eval** | System evaluation and validation | Coherence Validation, Latency Profiling, Competence Testing |

### 3.3 Data Flow Architecture

#### 3.3.1 Async Task Delegation Flow

```mermaid
sequenceDiagram
    participant GE as Game Engine
    participant API as kernel_api
    participant TM as TaskManager
    participant WS as WebSocket
    participant GEN as kernel_genesis
    participant LLM as LLMEngine

    Note over GE,LLM: Async Dialogue Generation
    
    GE->>API: POST /dialogue/async
    API->>TM: create_task
    TM->>TM: Generate task_id
    TM->>TM: Queue background task
    TM-->>API: task_id
    API-->>GE: 202 Accepted + task_id
    
    par WebSocket Streaming
        GE->>WS: subscribe task_id
        WS-->>GE: subscribed
        TM->>GEN: _execute_task (async)
        GEN->>LLM: generate with stream=True
        loop Token Generation
            LLM-->>TM: token
            TM->>WS: task_token event
            WS-->>GE: Display token
        end
        TM->>WS: task_complete event
        WS-->>GE: Finalize dialogue
    and REST Polling (optional)
        GE->>API: GET /tasks/task_id
        API-->>GE: status: RUNNING
        GE->>API: GET /tasks/task_id
        API-->>GE: status: COMPLETED + result
    end
```

---

## 4. Technology Stack

### 4.1 Core Technology Stack

| Layer | Technology | Version | Purpose |
|-------|------------|---------|---------|
| **Runtime** | Python | 3.13 | Primary language with GIL improvements |
| **API Framework** | FastAPI | 0.115+ | Async REST/WebSocket server |
| **Inference Backend** | LiteLLM | 1.0+ | Unified interface for LLM providers |
| **Vector Database** | ChromaDB | 0.5+ | Local vector storage and retrieval |
| **Embedding Model** | bge-large-en-v1.5 | - | Semantic text embeddings |
| **Data Validation** | Pydantic | 2.0+ | Schema validation and serialization |
| **Async Runtime** | asyncio | Native | Non-blocking I/O operations |

### 4.2 Supporting Libraries

| Category | Library | Version | Purpose |
|----------|---------|---------|---------|
| **HTTP Client** | httpx | 0.27+ | Async HTTP for engine communication |
| **WebSocket** | websockets | 12+ | Low-level WebSocket support |
| **Serialization** | orjson | 3.10+ | High-performance JSON serialization |
| **File Watching** | watchdog | 5+ | Directory monitoring for knowledge updates |
| **Testing** | pytest | 8+ | Unit and integration testing |
| **Profiling** | cProfile | Native | Latency and performance profiling |
| **Logging** | structlog | 24+ | Structured logging with async support |

### 4.3 Hardware Requirements

| Component | Minimum | Recommended | Notes |
|-----------|---------|-------------|-------|
| **CPU** | 4 cores | 8+ cores | Async operations benefit from multiple cores |
| **RAM** | 8GB | 16GB+ | Vector store and runtime (less if using cloud APIs) |
| **GPU** | Optional | 8GB+ VRAM | Required only for local models via Ollama |
| **Storage** | 10GB SSD | 50GB SSD | Vector persistence (model storage optional) |
| **Platform** | x86_64/ARM64 | Any | LiteLLM supports all platforms via cloud APIs |

---

## 5. TDD Suite Index

### 5.1 Document Hierarchy

| Document ID | Title | Description |
|-------------|-------|-------------|
| **TDD-0** | Master Technical Design Document | Executive summary and index |
| **TDD-1** | API & State Management | kernel_api module specification |
| **TDD-2** | Genesis & Knowledge Base | kernel_genesis module specification |
| **TDD-3** | NPC Cognitive Architecture | kernel_agents module specification |
| **TDD-4** | Semantic PCG Parser | kernel_pcg module specification |
| **TDD-5** | Evaluation Framework | kernel_eval module specification |
| **TDD-6** | Integration Specification | Engine integration protocols |
| **TDD-7** | Deployment & Operations | Production deployment guide |

### 5.2 Document Dependencies

```mermaid
graph TD
    TDD0[TDD-0: Master] --> TDD1[TDD-1: API & State]
    TDD0 --> TDD2[TDD-2: Genesis]
    TDD0 --> TDD3[TDD-3: Agents]
    TDD0 --> TDD4[TDD-4: PCG]
    TDD0 --> TDD5[TDD-5: Evaluation]
    
    TDD1 --> TDD6[TDD-6: Integration]
    TDD2 --> TDD6
    TDD3 --> TDD6
    TDD4 --> TDD6
    
    TDD1 --> TDD7[TDD-7: Deployment]
    TDD6 --> TDD7
    TDD5 --> TDD7
```

### 5.3 Document Versioning

| Version | Format | Description |
|---------|--------|-------------|
| **Draft** | x.x.0-draft | Initial specification, subject to major changes |
| **Review** | x.x.0-review | Ready for stakeholder review |
| **Approved** | x.x.0 | Approved for implementation |
| **Revision** | x.x.y | Minor updates and clarifications |

---

## 6. Evaluation Framework Overview

### 6.1 Evaluation Dimensions

| Dimension | Metric | Target | Measurement Method |
|-----------|--------|--------|-------------------|
| **Narrative Coherence** | LLM-as-Judge Score | >0.85 | Semantic similarity to ground truth |
| **Dialogue Latency** | P95 Response Time | <1.5s | End-to-end timing from action to response |
| **Checkpoint Overhead** | Frame Time Impact | <5% | Profiler measurement during save |
| **Agent Competence** | Task Success Rate | >90% | Automated test scenarios |
| **Memory Efficiency** | Peak RAM Usage | <24GB | System monitoring during operation |

### 6.2 Narrative Coherence Validation

```mermaid
flowchart LR
    subgraph Input
        N[Narrative Input]
        C[Context Query]
    end
    
    subgraph Generation
        LLM[LLM Generation]
        V[Vector Embedding]
    end
    
    subgraph Validation
        JJ[Judge LLM]
        SC[Semantic Comparison]
        GT[Ground Truth DB]
    end
    
    subgraph Output
        P[Pass]
        F[Fail + Rerun]
    end
    
    N --> LLM
    C --> LLM
    LLM --> V
    V --> JJ
    JJ --> SC
    GT --> SC
    SC -->|Score > 0.85| P
    SC -->|Score <= 0.85| F
```

### 6.3 Latency & Checkpoint Profiling Targets

| Operation | Target Latency | Measurement Point | Acceptable Range |
|-----------|---------------|-------------------|------------------|
| **LLM Inference** | <800ms | Token generation start to end | 500-1000ms |
| **Embedding Query** | <50ms | Query text to vector retrieval | 30-80ms |
| **Context Retrieval** | <100ms | Vector search to result | 50-150ms |
| **State Serialization** | <10ms | Python object to JSON | 5-20ms |
| **Async Checkpoint** | <50ms | Non-blocking save initiation | 20-100ms |
| **WebSocket Round-trip** | <20ms | Message send to acknowledgment | 10-50ms |

### 6.4 Agent Operational Competence Metrics

| Test Category | Scenario | Success Criteria | Weight |
|---------------|----------|------------------|--------|
| **Navigation** | Pathfinding to goal | Reach destination without invalid moves | 30% |
| **Inventory** | Item management | Correct item usage and storage | 20% |
| **Dialogue** | Contextual response | Coherent, persona-aligned dialogue | 25% |
| **Memory** | Long-term recall | Reference past events correctly | 15% |
| **Rules** | Constraint adherence | No rule violations | 10% |

---

## 7. Security & Compliance

### 7.1 Local-First Data Handling

| Principle | Implementation | Rationale |
|-----------|----------------|-----------|
| **No External APIs** | All inference local | Zero data egress |
| **No Telemetry** | Disabled by default | Privacy preservation |
| **No Cloud Sync** | Optional feature only | User control over data |
| **Offline Operation** | Complete functionality | No internet dependency |

### 7.2 Data Flow Security

```mermaid
flowchart TB
    subgraph Trusted[Trusted Zone - Local Machine]
        GE[Game Engine]
        WK[World Kernel]
        VDB[Vector Store]
        MODELS[Model Weights]
    end
    
    subgraph Optional[Optional External]
        CS[Cloud Sync]
        API[External API]
    end
    
    GE <-->|Localhost Only| WK
    WK <-->|File System| VDB
    WK <-->|Memory| MODELS
    
    WK -.->|User Opt-In| CS
    WK -.->|Development Only| API
    
    style Trusted fill:#d4edda
    style Optional fill:#fff3cd
```

### 7.3 Checkpoint Security Considerations

| Concern | Mitigation | Priority |
|---------|------------|----------|
| **State Tampering** | Checksum validation on load | Medium |
| **Memory Inspection** | Process isolation | Low |
| **Save File Corruption** | Atomic write operations | High |
| **Vector DB Injection** | Input sanitization on queries | Medium |

### 7.4 Runtime Security

| Layer | Protection | Implementation |
|-------|------------|----------------|
| **API Layer** | Input validation | Pydantic schema enforcement |
| **Validation Layer** | Action sanitization | ProxyWar rule checking |
| **Inference Layer** | Output filtering | JSON schema validation |
| **Storage Layer** | Data integrity | Atomic file operations |

### 7.5 Compliance Checklist

| Requirement | Status | Notes |
|-------------|--------|-------|
| **GDPR Compliance** | ✓ Pass | No personal data leaves device |
| **CCPA Compliance** | ✓ Pass | No data sale or sharing |
| **COPPA Compliance** | ✓ Pass | No data collection from minors |
| **API Key Security** | ✓ Pass | API keys via environment variables |
| **Model Licensing** | ⚠ Review | Verify model licenses per provider |

---

## Appendix A: Glossary

| Term | Definition |
|------|------------|
| **DataStates-LLM** | Research framework for lazy async checkpointing of LLM state |
| **LiteLLM** | Unified interface for multiple LLM providers (OpenAI, Anthropic, Ollama, etc.) |
| **O-R-O Predicate** | Object-Relation-Object triple for semantic scene description |
| **ProxyWar** | Orchestration pattern for rule enforcement between LLM and engine |
| **RAG** | Retrieval-Augmented Generation for context-aware inference |
| **RMM** | Reflective Memory Management with temporal decay |
| **State Provider** | Module that serializes engine state for LLM consumption |

---

## Appendix B: References

1. Maurya, A. (2024). "DataStates-LLM: Lazy Async Checkpointing for Large Language Models"
2. Wang, X. (2026). "ProxyWar: Rule Enforcement for LLM-Game Integration"
3. Munk, L. (2025). "Narrative-to-Scene: O-R-O Predicate Parsing for Procedural Generation"
4. Park, J.S. et al. (2023). "Generative Agents: Interactive Simulacra of Human Behavior"
5. LiteLLM Documentation: https://docs.litellm.ai
6. ChromaDB Documentation: https://docs.trychroma.com
7. FastAPI Documentation: https://fastapi.tiangolo.com

---

**Document End**
