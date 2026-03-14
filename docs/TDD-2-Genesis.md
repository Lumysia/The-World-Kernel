# TDD-2: Genesis & Context Engine Technical Design Document

**Document Status:** Approved  
**Version:** 1.0.0  
**Last Updated:** 2026-03-10  
**Author:** The World Kernel Architecture Team  
**Parent Document:** [TDD-0-Master.md](TDD-0-Master.md)

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Architectural Overview](#2-architectural-overview)
3. [GGUF Inference Engine](#3-gguf-inference-engine)
4. [ChromaDB Infrastructure](#4-chromadb-infrastructure)
5. [Agentic RAG Routing](#5-agentic-rag-routing)
6. [World Bible Synthesizer](#6-world-bible-synthesizer)
7. [Security & Robustness](#7-security--robustness)
8. [Audit & Observability](#8-audit--observability)

---

## 1. Executive Summary

### 1.1 Module Purpose

**The Genesis Engine** (`kernel_genesis`) is the foundational intelligence layer of The World Kernel, responsible for all LLM inference operations, world knowledge storage, and context retrieval. It implements a local-first architecture that ensures zero API costs and complete offline operation while maintaining sub-1.5-second dialogue response latency.

### 1.2 Key Responsibilities

| Responsibility | Description | Priority |
|----------------|-------------|----------|
| **Local LLM Inference** | Execute quantized GGUF models via llama.cpp bindings for NPC dialogue and world generation | Critical |
| **Vector Knowledge Storage** | Maintain ChromaDB collections for world lore, NPC memories, and semantic objects | Critical |
| **Context Retrieval** | Implement Agentic RAG pipeline for dynamic context assembly based on gameplay state | Critical |
| **World Bible Generation** | Synthesize offline world content including factions, biomes, and history | High |
| **Knowledge Synchronization** | Automated directory watcher for real-time vector database updates | High |

### 1.3 Key Interfaces

| Interface | Direction | Purpose |
|-----------|-----------|---------|
| **LLM Inference API** | Genesis → Internal | Generate text completions and embeddings |
| **Vector Store API** | Genesis → ChromaDB | Query and persist vector embeddings |
| **Context Query API** | Bridge → Genesis | Retrieve assembled context for LLM prompts |
| **World Generation API** | Genesis → Internal | Generate world entities and relationships |
| **Directory Watcher** | File System → Genesis | Monitor knowledge files for changes |

### 1.4 Design Constraints

| Constraint | Specification | Rationale |
|------------|---------------|-----------|
| **Inference Latency** | <800ms token generation | Real-time dialogue requirement |
| **Embedding Latency** | <50ms per query | Context retrieval budget |
| **Memory Footprint** | <16GB total | Consumer hardware constraint |
| **Offline Operation** | 100% local execution | Zero external dependencies |
| **Model Format** | GGUF quantized | Memory efficiency and fast loading |

### 1.5 Gap Resolution

| Gap ID | Description | Resolution |
|--------|-------------|------------|
| **G-004** | No specific SLM model selection defined | Section 3.1 provides model comparison and selection |
| **G-005** | ChromaDB collection structure undefined | Section 4.1 defines complete collection schemas |
| **G-006** | Query formulation algorithm not specified | Section 5.2 defines query classification and routing |

---

## 2. Architectural Overview

### 2.1 Genesis Component Architecture

```mermaid
graph TB
    subgraph Bridge[kernel_api - Bridge]
        API[FastAPI Server]
        SP[State Providers]
    end
    
    subgraph Genesis[kernel_genesis - Genesis Engine]
        direction TB
        
        subgraph Inference[GGUF Inference Engine]
            LLM[llama-cpp-python]
            MODEL[Model Loader]
            TOKEN[Token Manager]
            STREAM[Stream Handler]
        end
        
        subgraph VectorStore[ChromaDB Infrastructure]
            VDB[Vector Database]
            EMBED[bge-large-en-v1.5]
            WATCH[Directory Watcher]
            INGEST[Document Ingester]
        end
        
        subgraph RAG[Agentic RAG Router]
            CLASS[Query Classifier]
            RETRIE[Retrieval Engine]
            RANK[Result Ranker]
            ASSEMBLE[Context Assembler]
        end
        
        subgraph WorldGen[World Bible Synthesizer]
            SEED[Seed Generator]
            FACTION[Faction Generator]
            BIOME[Biome Generator]
            HISTORY[History Generator]
            RELATE[Relationship Mapper]
        end
    end
    
    subgraph Agents[kernel_agents]
        NPC[NPC Engine]
        MEM[Memory Manager]
    end
    
    API --> SP
    SP --> CLASS
    CLASS --> RETRIE
    RETRIE --> VDB
    VDB --> EMBED
    WATCH --> INGEST
    INGEST --> VDB
    
    RANK --> ASSEMBLE
    ASSEMBLE --> LLM
    MODEL --> LLM
    TOKEN --> STREAM
    
    SEED --> FACTION
    SEED --> BIOME
    FACTION --> HISTORY
    BIOME --> HISTORY
    HISTORY --> RELATE
    RELATE --> VDB
    
    LLM --> NPC
    MEM --> VDB
```

### 2.2 Integration Points

| Integration Point | Module | Protocol | Purpose |
|-------------------|--------|----------|---------|
| **State Query** | kernel_api | Internal API | Receive gameplay state for context formulation |
| **Dialogue Request** | kernel_api | Internal API | Process NPC dialogue generation requests |
| **World Generation** | kernel_pcg | Internal API | Provide generated world entities for scene construction |
| **Memory Storage** | kernel_agents | ChromaDB API | Store and retrieve NPC memories |
| **Model Weights** | File System | Local Files | Load GGUF quantized models |

### 2.3 Data Flow Architecture

```mermaid
sequenceDiagram
    participant BR as Bridge
    participant CL as Query Classifier
    participant RET as Retrieval Engine
    participant VDB as ChromaDB
    participant EMB as Embedding Model
    participant ASM as Context Assembler
    participant LLM as GGUF Engine
    participant AGT as Agents
    
    Note over BR,AGT: Dialogue Generation Flow
    
    BR->>CL: Query with WorldContext
    CL->>CL: Classify Query Type
    CL->>RET: Target Collections + Filters
    
    par Parallel Retrieval
        RET->>VDB: Query world_lore
        RET->>VDB: Query npc_memories
        RET->>VDB: Query dialogue_history
    end
    
    VDB-->>RET: Vector Results
    RET->>EMB: Embed Query Text
    EMB-->>RET: Query Vector
    RET->>RET: Rank Results
    RET->>ASM: Top-K Documents
    
    ASM->>ASM: Assemble Context Window
    ASM->>LLM: Prompt + Context
    
    LLM->>LLM: Token Generation
    LLM-->>BR: Streaming Response
    
    BR->>VDB: Store Dialogue Turn
    BR->>AGT: Update NPC Memory
```

### 2.4 Component Responsibilities

| Component | Primary Function | Dependencies |
|-----------|-----------------|--------------|
| **GGUF Inference Engine** | Execute local LLM inference with streaming support | Model weights, Token manager |
| **Model Loader** | Load and manage quantized GGUF models | File system, GPU/Metal backend |
| **Token Manager** | Handle tokenization and context window limits | llama-cpp-python |
| **Stream Handler** | Manage streaming token delivery | FastAPI WebSocket |
| **Vector Database** | Persist and query vector embeddings | ChromaDB, SQLite |
| **Embedding Model** | Generate semantic embeddings | Qwen3-Embedding-0.6B |
| **Directory Watcher** | Monitor knowledge files for changes | watchdog |
| **Document Ingester** | Process and chunk documents for embedding | File system |
| **Query Classifier** | Classify incoming queries by type | World context |
| **Retrieval Engine** | Execute multi-collection vector queries | ChromaDB |
| **Result Ranker** | Rank and filter retrieved documents | Relevance scores |
| **Context Assembler** | Build final context window for LLM | Token limits |
| **World Bible Synthesizer** | Generate offline world content | LLM, Templates |

---

## 3. GGUF Inference Engine

### 3.1 Model Selection Table

| Criterion | Qwen3.5-4B | Phi-4-mini | Qwen2.5-3B | Selected |
|-----------|------------|------------|------------|----------|
| **Parameter Count** | 4B | 3.8B | 3.09B | Qwen3.5-4B |
| **Context Length** | 32K | 128K | 32K | Qwen3.5-4B |
| **Quantization Support** | Q4_K_M to Q8_0 | Q4_K_M to Q8_0 | Q4_K_M to Q8_0 | All equivalent |
| **Apple Silicon Optimization** | Good Metal | Good Metal | Good Metal | Qwen3.5-4B |
| **Dialogue Quality** | High | High | Medium | Qwen3.5-4B |
| **Reasoning Capability** | Strong | Strong | Medium | Qwen3.5-4B |
| **Instruction Following** | Excellent | Excellent | Good | Qwen3.5-4B |
| **Model Size Q4_K_M** | ~2.5GB | ~2.4GB | ~1.9GB | Qwen3.5-4B |
| **Inference Speed** | ~28 tok/s | ~30 tok/s | ~28 tok/s | Phi-4-mini faster |
| **License** | Apache 2.0 | MIT | Apache 2.0 | Depends on use case |

**Decision:** Primary model: **Qwen3.5-4B-Uncensored-HauhauCS-Aggressive** for dialogue and reasoning. This model is optimized for creative NPC interactions and uncensored content generation.

### 3.2 Quantization Configuration Table

| Quantization | Model Size | Quality Score | Latency | Recommended Use |
|--------------|------------|---------------|---------|-----------------|
| **Q4_K_M** | ~2.0GB | 0.92 | ~25 tok/s | Primary production use - best balance |
| **Q5_K_M** | ~2.4GB | 0.95 | ~20 tok/s | High-quality dialogue generation |
| **Q6_K** | ~2.8GB | 0.97 | ~15 tok/s | World Bible generation - offline only |
| **Q8_0** | ~3.2GB | 0.99 | ~12 tok/s | Maximum quality - development only |

**Quality Score Methodology:** Perplexity delta from FP16 baseline, normalized to 0-1 scale.

### 3.3 llama-cpp-python Configuration Table

| Parameter | Value | Purpose |
|-----------|-------|---------|
| **n_ctx** | 8192 | Context window size - balances memory and context needs |
| **n_gpu_layers** | -1 | All layers on GPU - maximum hardware acceleration |
| **n_batch** | 512 | Batch size for prompt processing - optimized for Apple Silicon |
| **temperature** | 0.7 | Sampling temperature - balanced creativity and coherence |
| **top_p** | 0.9 | Nucleus sampling threshold - quality filtering |
| **top_k** | 40 | Top-k sampling - limits vocabulary selection |
| **repeat_penalty** | 1.1 | Repetition penalty - prevents loops |
| **mirostat** | 2 | Mirostat mode - adaptive perplexity control |
| **mirostat_eta** | 0.1 | Mirostat learning rate - perplexity target adjustment |
| **mirostat_tau** | 5.0 | Mirostat target - desired perplexity level |
| **n_threads** | 8 | CPU threads for inference - matches M-series performance cores |
| **use_mmap** | True | Memory-mapped loading - faster startup |
| **use_mlock** | False | Memory locking - disabled for consumer hardware |

### 3.4 Inference Request/Response Schema

#### 3.4.1 InferenceRequest Model

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| prompt | string | Yes | max_length: 32000 | Input prompt text |
| max_tokens | integer | Yes | min: 1, max: 2048 | Maximum tokens to generate |
| temperature | float | No | min: 0, max: 2, default: 0.7 | Sampling temperature |
| top_p | float | No | min: 0, max: 1, default: 0.9 | Nucleus sampling |
| top_k | integer | No | min: 1, max: 100, default: 40 | Top-k sampling |
| stop_sequences | array | No | max_length: 10 | Stop generation sequences |
| context_documents | array | No | max_length: 50 | RAG context documents |
| npc_id | string | No | max_length: 64 | NPC identifier for persona |
| stream | boolean | No | default: true | Enable streaming response |
| request_id | string | Yes | UUID format | Unique request identifier |

#### 3.4.2 InferenceResponse Model

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| request_id | string | Yes | Matching request identifier |
| generated_text | string | Yes | Generated text content |
| tokens_generated | integer | Yes | Number of tokens produced |
| prompt_tokens | integer | Yes | Number of prompt tokens |
| total_tokens | integer | Yes | Total tokens processed |
| latency_ms | integer | Yes | Generation latency in milliseconds |
| tokens_per_second | float | Yes | Generation speed metric |
| finish_reason | string | Yes | stop, length, or error |
| model_id | string | Yes | Model identifier used |
| quantization | string | Yes | Quantization level used |
| fallback_used | boolean | Yes | Whether fallback was triggered |

#### 3.4.3 StreamingToken Model

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| request_id | string | Yes | Request identifier |
| token | string | Yes | Single generated token |
| token_index | integer | Yes | Token position in sequence |
| is_final | boolean | Yes | Final token flag |
| logprob | float | No | Token log probability |

### 3.5 Inference Flow Diagram

```mermaid
sequenceDiagram
    participant BR as Bridge
    participant GEN as Genesis API
    participant CLASS as Query Classifier
    participant RET as Retrieval Engine
    participant VDB as ChromaDB
    participant ASM as Context Assembler
    participant LLM as GGUF Engine
    participant TOK as Token Manager
    
    Note over BR,TOK: Inference Request Flow
    
    BR->>GEN: POST /inference/dialogue
    GEN->>GEN: Validate Request Schema
    
    GEN->>CLASS: Classify Query Type
    CLASS->>CLASS: Extract Query Intent
    CLASS-->>GEN: Query Classification
    
    GEN->>RET: Retrieve Context
    par Parallel Retrieval
        RET->>VDB: Query world_lore
        RET->>VDB: Query npc_memories
        RET->>VDB: Query dialogue_history
    end
    VDB-->>RET: Retrieved Documents
    RET-->>GEN: Ranked Context
    
    GEN->>ASM: Assemble Prompt
    ASM->>ASM: Build System Prompt
    ASM->>ASM: Inject Context
    ASM->>ASM: Append User Query
    ASM->>TOK: Count Tokens
    TOK-->>ASM: Token Count
    ASM->>ASM: Truncate if Needed
    ASM-->>GEN: Final Prompt
    
    GEN->>LLM: Generate Tokens
    LLM->>LLM: Load Model if Needed
    LLM->>LLM: Process Prompt
    LLM-->>GEN: Stream Tokens
    
    loop Streaming Response
        GEN-->>BR: WebSocket: Token Chunk
    end
    
    GEN->>VDB: Store Dialogue Turn
    GEN-->>BR: Final Response
```

### 3.6 Model Loading Strategy

| Strategy | Condition | Action | Memory Impact |
|----------|-----------|--------|---------------|
| **Eager Load** | Application startup | Load primary model into memory | High initial, stable runtime |
| **Lazy Load** | First inference request | Load model on demand | Low initial, latency spike on first request |
| **Hot Swap** | Model change request | Unload current, load new | Temporary memory spike |
| **Multi-Model** | Concurrent NPC types | Load multiple models | Linear memory increase |

**Recommended Strategy:** Eager Load primary model at startup with Lazy Load for secondary models.

### 3.7 Context Window Management

| Parameter | Value | Purpose |
|-----------|-------|---------|
| **max_context_tokens** | 8192 | Maximum context window |
| **system_prompt_reserve** | 500 | Reserved for system prompt |
| **context_documents_reserve** | 4000 | Reserved for RAG context |
| **dialogue_history_reserve** | 2000 | Reserved for recent dialogue |
| **generation_reserve** | 1692 | Reserved for generation output |
| **truncation_strategy** | sliding_window | How to handle overflow |

---

## 4. ChromaDB Infrastructure

### 4.1 Collection Schema Table

| Collection | Purpose | Document Type | Metadata Fields |
|------------|---------|---------------|-----------------|
| **world_lore** | World knowledge storage | Markdown, JSON | source_id, entity_type, faction_id, location_id, timestamp, importance_score |
| **npc_memories** | Per-NPC memory storage | JSON | npc_id, memory_type, timestamp, importance, emotional_valence, related_entities |
| **dialogue_history** | Conversation logs | JSON | session_id, npc_id, player_id, turn_number, timestamp, topic_tags |
| **quest_knowledge** | Quest-related information | JSON | quest_id, stage, faction_id, location_id, prerequisite_quests, reward_type |
| **semantic_objects** | O-R-O triplets for PCG | JSON | subject, relation, object, confidence, source_id, spatial_context |

#### 4.1.1 world_lore Collection Schema

| Field | Type | Required | Index | Description |
|-------|------|----------|-------|-------------|
| id | string | Yes | Primary | Unique document identifier |
| document | string | Yes | - | Text content |
| embedding | array | Yes | Vector | 1024-dimensional vector |
| source_id | string | Yes | Index | Source file identifier |
| entity_type | string | Yes | Index | Faction, Location, Event, Item |
| faction_id | string | No | Index | Associated faction |
| location_id | string | No | Index | Associated location |
| timestamp | datetime | Yes | Index | Creation timestamp |
| importance_score | float | Yes | Index | Relevance weight 0-1 |
| chunk_index | integer | No | - | Chunk position in source |

#### 4.1.2 npc_memories Collection Schema

| Field | Type | Required | Index | Description |
|-------|------|----------|-------|-------------|
| id | string | Yes | Primary | Memory identifier |
| document | string | Yes | - | Memory text content |
| embedding | array | Yes | Vector | 1024-dimensional vector |
| npc_id | string | Yes | Index | NPC identifier |
| memory_type | string | Yes | Index | working, short_term, long_term |
| timestamp | datetime | Yes | Index | Memory creation time |
| importance | float | Yes | Index | Memory importance 0-1 |
| emotional_valence | float | No | Index | Emotional weight -1 to 1 |
| related_entities | array | No | - | Related entity IDs |
| access_count | integer | No | - | Number of retrievals |
| last_accessed | datetime | No | Index | Last retrieval time |

#### 4.1.3 dialogue_history Collection Schema

| Field | Type | Required | Index | Description |
|-------|------|----------|-------|-------------|
| id | string | Yes | Primary | Turn identifier |
| document | string | Yes | - | Dialogue text |
| embedding | array | Yes | Vector | 1024-dimensional vector |
| session_id | string | Yes | Index | Dialogue session identifier |
| npc_id | string | Yes | Index | NPC identifier |
| player_id | string | Yes | Index | Player identifier |
| turn_number | integer | Yes | Index | Turn position in session |
| timestamp | datetime | Yes | Index | Turn timestamp |
| topic_tags | array | No | Index | Topic classification tags |
| sentiment | float | No | - | Sentiment score -1 to 1 |

#### 4.1.4 quest_knowledge Collection Schema

| Field | Type | Required | Index | Description |
|-------|------|----------|-------|-------------|
| id | string | Yes | Primary | Quest knowledge ID |
| document | string | Yes | - | Quest information text |
| embedding | array | Yes | Vector | 1024-dimensional vector |
| quest_id | string | Yes | Index | Quest identifier |
| stage | integer | Yes | Index | Quest stage number |
| faction_id | string | No | Index | Associated faction |
| location_id | string | No | Index | Quest location |
| prerequisite_quests | array | No | - | Required quest IDs |
| reward_type | string | No | Index | Reward classification |

#### 4.1.5 semantic_objects Collection Schema

| Field | Type | Required | Index | Description |
|-------|------|----------|-------|-------------|
| id | string | Yes | Primary | Triplet identifier |
| document | string | Yes | - | Triplet text representation |
| embedding | array | Yes | Vector | 1024-dimensional vector |
| subject | string | Yes | Index | Subject entity |
| relation | string | Yes | Index | Relationship type |
| object | string | Yes | Index | Object entity |
| confidence | float | Yes | Index | Extraction confidence 0-1 |
| source_id | string | Yes | Index | Source document ID |
| spatial_context | string | No | Index | Location context |

### 4.2 Embedding Configuration Table

| Parameter | Value | Purpose |
|-----------|-------|---------|
| **model_name** | Qwen/Qwen3-Embedding-0.6B | Embedding model identifier |
| **dimensions** | 1024 | Embedding vector dimension |
| **batch_size** | 32 | Documents per embedding batch |
| **normalize** | True | L2 normalize embeddings |
| **max_length** | 512 | Maximum input token length |
| **instruction_prefix** | "Represent this document for retrieval: " | Query instruction prefix |
| **device** | cuda/mps/cpu | Execution device |
| **precision** | float32 | Embedding precision |
| **cache_embeddings** | True | Cache frequently used embeddings |
| **cache_size** | 10000 | Maximum cache entries |

### 4.3 Vector Index Configuration Table

| Parameter | Value | Purpose |
|-----------|-------|---------|
| **distance_function** | cosine | Similarity metric |
| **hnsw_space** | hnsw | Index algorithm |
| **hnsw_m** | 16 | HNSW M parameter - connections per node |
| **hnsw_ef_construction** | 200 | HNSW ef construction - build quality |
| **hnsw_ef_search** | 100 | HNSW ef search - query quality |
| **n_results** | 10 | Default number of results |
| **where_filters** | enabled | Metadata filtering support |
| **metadata_index** | enabled | Metadata field indexing |

### 4.4 Directory Watcher Specification

| Watch Path | File Pattern | Action | Collection Target |
|------------|--------------|--------|-------------------|
| `knowledge/lore/` | `*.md`, `*.json` | Create, Modify | world_lore |
| `knowledge/npcs/` | `*.json` | Create, Modify | npc_memories |
| `knowledge/dialogue/` | `*.json` | Create, Modify | dialogue_history |
| `knowledge/quests/` | `*.json` | Create, Modify | quest_knowledge |
| `knowledge/semantic/` | `*.json` | Create, Modify | semantic_objects |
| `knowledge/world_bible/` | `*.md`, `*.json` | Create, Modify | world_lore |

#### 4.4.1 Watcher Event Handling

| Event | Trigger | Processing | Error Handling |
|-------|---------|------------|----------------|
| **on_created** | New file detected | Parse, chunk, embed, upsert | Log error, retry 3x |
| **on_modified** | File content changed | Re-parse, re-chunk, re-embed, upsert | Log error, keep previous |
| **on_deleted** | File removed | Query by source_id, delete | Log warning |
| **on_moved** | File renamed | Update source_id metadata | Log error, re-process |

### 4.5 Document Ingestion Flow

```mermaid
flowchart TB
    subgraph FileSystem[File System]
        WATCH[Directory Watcher]
        FILES[Knowledge Files]
    end
    
    subgraph Ingestion[Document Ingestion Pipeline]
        DETECT[Change Detection]
        EXTRACT[Content Extraction]
        CHUNK[Chunking Strategy]
        META[Metadata Extraction]
        EMBED[Embedding Generation]
        UPSERT[ChromaDB Upsert]
    end
    
    subgraph ChromaDB[Vector Database]
        VDB[Vector Store]
        INDEX[Index Update]
    end
    
    FILES --> WATCH
    WATCH --> DETECT
    DETECT --> EXTRACT
    EXTRACT --> CHUNK
    
    CHUNK --> |Markdown| SENT[Semantic Chunking]
    CHUNK --> |JSON| FIELD[Field Extraction]
    
    SENT --> META
    FIELD --> META
    
    META --> EMBED
    EMBED --> UPSERT
    UPSERT --> VDB
    VDB --> INDEX
    
    WATCH -.->|Error| LOG[Error Logger]
    LOG -.-> RETRY[Retry Queue]
    RETRY -.-> DETECT
```

### 4.6 Chunking Strategy

| Document Type | Chunking Method | Chunk Size | Overlap | Metadata Extraction |
|---------------|-----------------|------------|---------|---------------------|
| **Markdown** | Semantic paragraphs | 500 tokens | 50 tokens | Headers, frontmatter |
| **JSON - Entity** | Field extraction | Per field | None | All fields as metadata |
| **JSON - Dialogue** | Turn-based | Per turn | None | Speaker, timestamp |
| **JSON - Quest** | Stage-based | Per stage | None | Quest ID, stage number |

---

## 5. Agentic RAG Routing

### 5.1 Query Router Architecture

```mermaid
flowchart TB
    subgraph Input[Query Input]
        QIN[Query + WorldContext]
    end
    
    subgraph Classification[Query Classification]
        PARSE[Intent Parser]
        CLASS[Query Classifier]
        CONF[Confidence Score]
    end
    
    subgraph Routing[Collection Routing]
        ROUTE[Route Selector]
        FILTER[Filter Builder]
        PRIOR[Priority Assigner]
    end
    
    subgraph Retrieval[Multi-Collection Retrieval]
        PAR[Parallel Query Engine]
        LORE[world_lore]
        MEM[npc_memories]
        DIAL[dialogue_history]
        QUEST[quest_knowledge]
        SEM[semantic_objects]
    end
    
    subgraph Ranking[Result Processing]
        MERGE[Result Merger]
        RANK[Relevance Ranker]
        DEDUP[Deduplication]
        LIMIT[Top-K Selection]
    end
    
    subgraph Assembly[Context Assembly]
        WINDOW[Context Window Manager]
        TRUNC[Smart Truncation]
        FORMAT[Context Formatter]
    end
    
    QIN --> PARSE
    PARSE --> CLASS
    CLASS --> CONF
    CONF --> ROUTE
    
    ROUTE --> FILTER
    FILTER --> PRIOR
    PRIOR --> PAR
    
    PAR --> LORE
    PAR --> MEM
    PAR --> DIAL
    PAR --> QUEST
    PAR --> SEM
    
    LORE --> MERGE
    MEM --> MERGE
    DIAL --> MERGE
    QUEST --> MERGE
    SEM --> MERGE
    
    MERGE --> RANK
    RANK --> DEDUP
    DEDUP --> LIMIT
    LIMIT --> WINDOW
    
    WINDOW --> TRUNC
    TRUNC --> FORMAT
    FORMAT --> OUT[Assembled Context]
```

### 5.2 Query Classification Table

| Query Type | Indicators | Target Collections | Priority | Example |
|------------|------------|-------------------|----------|---------|
| **lore_query** | World knowledge, factions, locations, history | world_lore, semantic_objects | High | "Tell me about the Iron Kingdom" |
| **memory_query** | NPC-specific memories, past interactions | npc_memories, dialogue_history | Critical | "What did the blacksmith say earlier?" |
| **dialogue_query** | Conversation context, recent dialogue | dialogue_history, npc_memories | Critical | "Continue our conversation about..." |
| **quest_query** | Quest information, objectives, progress | quest_knowledge, world_lore | High | "What is my current quest objective?" |
| **spatial_query** | Location-based, nearby entities | semantic_objects, world_lore | Medium | "What is near the ancient ruins?" |
| **action_query** | Action validation, affordances | semantic_objects, world_lore | Medium | "Can I interact with this object?" |

### 5.3 Retrieval Strategy Table

| Strategy | When Used | Parameters | Expected Results |
|----------|-----------|------------|------------------|
| **semantic_search** | Default retrieval | n_results=10, where=None | Top-K similar documents |
| **keyword_search** | Exact match needed | n_results=5, keyword_match | Documents containing keywords |
| **hybrid_search** | High precision needed | semantic_weight=0.7, keyword_weight=0.3 | Combined relevance ranking |
| **temporal_search** | Time-sensitive queries | time_decay=0.1, recency_boost=1.5 | Time-weighted results |
| **importance_search** | Critical information | importance_threshold=0.7 | High-importance documents |
| **filtered_search** | Specific entity queries | where={entity_type: faction} | Filtered subset |

### 5.4 Context Assembly Rules Table

| Rule ID | Condition | Action | Priority |
|---------|-----------|--------|----------|
| **CA-001** | Total tokens > context_limit | Apply smart truncation | Critical |
| **CA-002** | Multiple collections retrieved | Merge by relevance score | High |
| **CA-003** | Duplicate documents found | Keep highest scoring version | High |
| **CA-004** | NPC-specific query | Include full NPC memory context | Critical |
| **CA-005** | Quest-related query | Include quest prerequisites | High |
| **CA-006** | Spatial query detected | Include location metadata | Medium |
| **CA-007** | Low confidence classification | Include broader context | Medium |
| **CA-008** | Dialogue history exists | Include last N turns | High |
| **CA-009** | Important entities mentioned | Boost entity-related documents | High |
| **CA-010** | Emotional context detected | Include emotional valence | Medium |

### 5.5 RAG Query Flow

```mermaid
sequenceDiagram
    participant BR as Bridge
    participant GEN as Genesis
    participant CL as Classifier
    participant RT as Router
    participant RET as Retrieval
    participant VDB as ChromaDB
    participant RNK as Ranker
    participant ASM as Assembler
    
    Note over BR,ASM: RAG Query Processing
    
    BR->>GEN: Query Request with WorldContext
    GEN->>CL: Classify Query
    
    CL->>CL: Extract Keywords
    CL->>CL: Identify Entity Types
    CL->>CL: Determine Query Type
    CL-->>GEN: Classification Result
    
    GEN->>RT: Route to Collections
    RT->>RT: Select Target Collections
    RT->>RT: Build Metadata Filters
    RT-->>GEN: Routing Plan
    
    GEN->>RET: Execute Retrieval
    
    par Parallel Collection Queries
        RET->>VDB: Query world_lore
        RET->>VDB: Query npc_memories
        RET->>VDB: Query dialogue_history
    end
    
    VDB-->>RET: Raw Results
    RET-->>GEN: Retrieved Documents
    
    GEN->>RNK: Rank Results
    RNK->>RNK: Calculate Relevance Scores
    RNK->>RNK: Apply Temporal Decay
    RNK->>RNK: Deduplicate
    RNK-->>GEN: Ranked Documents
    
    GEN->>ASM: Assemble Context
    ASM->>ASM: Calculate Token Budget
    ASM->>ASM: Select Top Documents
    ASM->>ASM: Format Context Window
    ASM-->>GEN: Final Context
    
    GEN-->>BR: Assembled Context + Metadata
```

### 5.6 Query Formulation Algorithm

| Step | Input | Process | Output |
|------|-------|---------|--------|
| **1. Parse** | Raw query + WorldContext | Extract entities, keywords, intent | ParsedQuery |
| **2. Classify** | ParsedQuery | Apply classification rules | QueryType + Confidence |
| **3. Route** | QueryType | Select collections, build filters | RetrievalPlan |
| **4. Retrieve** | RetrievalPlan | Execute parallel vector queries | RawResults |
| **5. Rank** | RawResults | Score, sort, deduplicate | RankedResults |
| **6. Assemble** | RankedResults + TokenBudget | Build context window | AssembledContext |
| **7. Validate** | AssembledContext | Check token limits, quality | FinalContext |

### 5.7 Relevance Scoring Formula

| Component | Formula | Weight | Description |
|-----------|---------|--------|-------------|
| **Semantic Score** | cosine_similarity(query_vec, doc_vec) | 0.5 | Vector similarity |
| **Importance Score** | importance_score * 0.3 | 0.3 | Metadata importance |
| **Recency Score** | exp(-time_decay * age_hours) | 0.1 | Temporal relevance |
| **Access Score** | min(1.0, access_count / 10) | 0.1 | Popularity boost |
| **Final Score** | weighted_sum(components) | 1.0 | Combined relevance |

---

## 6. World Bible Synthesizer

### 6.1 World Generation Pipeline

```mermaid
flowchart TB
    subgraph Input[Seed Input]
        SEED[World Seed Parameters]
        CONFIG[Generation Config]
    end
    
    subgraph Generation[Entity Generation]
        FACTION[Faction Generator]
        BIOME[Biome Generator]
        NPC[NPC Generator]
        ITEM[Item Generator]
    end
    
    subgraph History[History Generation]
        TIMELINE[Timeline Generator]
        EVENTS[Event Generator]
        RELATIONS[Relationship Mapper]
    end
    
    subgraph Validation[Validation Layer]
        SCHEMA[Schema Validator]
        COHERENCE[Coherence Check]
        CONFLICT[Conflict Resolver]
    end
    
    subgraph Storage[Persistence]
        JSON[JSON Documents]
        MARKDOWN[Markdown Files]
        VDB[ChromaDB Upsert]
    end
    
    SEED --> FACTION
    SEED --> BIOME
    CONFIG --> FACTION
    CONFIG --> BIOME
    
    FACTION --> NPC
    BIOME --> NPC
    FACTION --> ITEM
    BIOME --> ITEM
    
    FACTION --> TIMELINE
    BIOME --> TIMELINE
    NPC --> TIMELINE
    
    TIMELINE --> EVENTS
    EVENTS --> RELATIONS
    
    FACTION --> SCHEMA
    BIOME --> SCHEMA
    NPC --> SCHEMA
    ITEM --> SCHEMA
    EVENTS --> SCHEMA
    RELATIONS --> SCHEMA
    
    SCHEMA --> COHERENCE
    COHERENCE --> CONFLICT
    CONFLICT --> JSON
    CONFLICT --> MARKDOWN
    
    JSON --> VDB
    MARKDOWN --> VDB
```

### 6.2 Generated Entity Schemas

#### 6.2.1 Faction Entity Schema

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| faction_id | string | Yes | UUID format | Unique faction identifier |
| name | string | Yes | max_length: 128 | Faction display name |
| description | string | Yes | max_length: 2000 | Faction description |
| ideology | string | Yes | max_length: 500 | Core beliefs |
| leader_id | string | No | UUID format | Leader NPC identifier |
| member_count | integer | Yes | min: 1 | Number of members |
| territory_ids | array | No | - | Controlled locations |
| relationships | object | No | - | Faction relationship map |
| history | array | No | max_length: 50 | Historical events |
| color_hex | string | No | hex format | Faction color |
| emblem_url | string | No | URL format | Faction emblem |

#### 6.2.2 Location Entity Schema

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| location_id | string | Yes | UUID format | Unique location identifier |
| name | string | Yes | max_length: 128 | Location display name |
| description | string | Yes | max_length: 2000 | Location description |
| biome_type | string | Yes | enum: forest, desert, mountain, plains, swamp, tundra, ocean | Biome classification |
| parent_location | string | No | UUID format | Parent location ID |
| child_locations | array | No | - | Child location IDs |
| faction_control | string | No | UUID format | Controlling faction |
| points_of_interest | array | No | - | Notable locations |
| connections | array | No | - | Connected locations |
| coordinates | object | No | - | World coordinates |

#### 6.2.3 NPC Entity Schema

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| npc_id | string | Yes | UUID format | Unique NPC identifier |
| name | string | Yes | max_length: 64 | NPC display name |
| description | string | Yes | max_length: 1000 | NPC description |
| faction_id | string | No | UUID format | Faction membership |
| location_id | string | Yes | UUID format | Current location |
| role | string | Yes | max_length: 64 | NPC role/class |
| personality | object | Yes | - | Personality traits |
| motivations | array | Yes | max_length: 5 | Core motivations |
| relationships | object | No | - | NPC relationship map |
| dialogue_style | string | Yes | max_length: 256 | Dialogue personality |
| memory_capacity | integer | No | default: 100 | Memory limit |

#### 6.2.4 Event Entity Schema

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| event_id | string | Yes | UUID format | Unique event identifier |
| name | string | Yes | max_length: 128 | Event display name |
| description | string | Yes | max_length: 2000 | Event description |
| event_type | string | Yes | enum: war, treaty, discovery, disaster, founding, death, birth | Event classification |
| timestamp | object | Yes | - | In-game timestamp |
| participants | array | Yes | - | Involved entities |
| locations | array | Yes | - | Event locations |
| consequences | array | No | - | Resulting changes |
| importance | float | Yes | min: 0, max: 1 | Historical importance |

#### 6.2.5 Item Entity Schema

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| item_id | string | Yes | UUID format | Unique item identifier |
| name | string | Yes | max_length: 64 | Item display name |
| description | string | Yes | max_length: 500 | Item description |
| item_type | string | Yes | enum: weapon, armor, consumable, quest, material, artifact | Item classification |
| rarity | string | Yes | enum: common, uncommon, rare, legendary | Item rarity |
| stats | object | No | - | Item statistics |
| lore | string | No | max_length: 1000 | Item backstory |
| location_id | string | No | UUID format | Found location |
| faction_id | string | No | UUID format | Associated faction |

### 6.3 Generation Parameters Table

| Parameter | Range | Default | Purpose |
|-----------|-------|---------|---------|
| **world_seed** | integer | random | Random seed for reproducibility |
| **faction_count** | 2-10 | 5 | Number of factions to generate |
| **biome_count** | 4-12 | 8 | Number of distinct biomes |
| **npc_density** | 0.1-1.0 | 0.5 | NPCs per location |
| **history_depth** | 10-100 | 50 | Years of history to generate |
| **event_frequency** | 0.1-1.0 | 0.3 | Events per year |
| **relationship_complexity** | 0.1-1.0 | 0.5 | Interconnection density |
| **generation_temperature** | 0.5-1.0 | 0.7 | LLM creativity level |
| **max_generation_tokens** | 500-4000 | 2000 | Tokens per entity |
| **validation_strictness** | 0.5-1.0 | 0.8 | Schema validation level |

### 6.4 History Generation Algorithm

| Phase | Input | Process | Output |
|-------|-------|---------|--------|
| **1. Foundation** | Seed, Config | Generate founding factions and locations | Initial entities |
| **2. Expansion** | Initial entities | Generate expansion events | Territory changes |
| **3. Conflict** | Territory map | Generate conflict events | Wars, disputes |
| **4. Resolution** | Conflicts | Generate resolution events | Treaties, outcomes |
| **5. Integration** | All events | Build relationship graph | Connected history |
| **6. Validation** | Generated history | Check coherence and conflicts | Validated history |

---

## 7. Security & Robustness

### 7.1 Inference Error Handling Table

| Error Type | Cause | Fallback Action | Recovery Strategy |
|------------|-------|-----------------|-------------------|
| **ModelLoadError** | Corrupted/missing model file | Load backup model | Re-download model |
| **OutOfMemoryError** | Insufficient VRAM/RAM | Reduce n_batch, use CPU fallback | Clear cache, retry |
| **TokenizationError** | Invalid input characters | Sanitize input, retry | Log, use fallback prompt |
| **GenerationTimeout** | Inference exceeds time limit | Return cached response | Reduce max_tokens |
| **ContextOverflow** | Prompt exceeds context window | Truncate context | Smart context selection |
| **InvalidStopSequence** | Stop sequence never matched | Force stop at max_tokens | Adjust stop sequences |
| **GPUError** | Metal/CUDA failure | Fallback to CPU inference | Restart GPU context |
| **StreamingError** | WebSocket disconnection | Buffer response, retry | Reconnect, resume stream |

### 7.2 Vector Store Error Handling Table

| Error Type | Cause | Fallback Action | Recovery Strategy |
|------------|-------|-----------------|-------------------|
| **ConnectionError** | ChromaDB not responding | Use in-memory cache | Restart ChromaDB |
| **CollectionNotFoundError** | Collection does not exist | Create collection | Initialize schema |
| **EmbeddingError** | Embedding generation failed | Use cached embedding | Retry with smaller batch |
| **QueryTimeout** | Query exceeds time limit | Return partial results | Add query timeout |
| **IndexCorruption** | HNSW index corrupted | Rebuild index | Backup before rebuild |
| **DiskFullError** | Storage limit reached | Delete old documents | Increase storage |
| **MetadataError** | Invalid metadata field | Sanitize metadata | Validate before insert |
| **DuplicateError** | Document ID conflict | Update existing document | Use upsert operation |

### 7.3 Content Safety Table

| Check | Method | Action on Failure | Logging |
|-------|--------|-------------------|---------|
| **Input Sanitization** | Regex validation | Reject with error | Log attempt |
| **Prompt Injection** | Pattern detection | Escape or reject | Log attempt |
| **Output Validation** | JSON schema validation | Use fallback response | Log failure |
| **Content Filter** | Keyword blocklist | Mask or reject | Log content |
| **Rate Limiting** | Token bucket algorithm | Throttle requests | Log threshold |
| **Context Poisoning** | Anomaly detection | Reset context | Log anomaly |
| **Memory Overflow** | Size limit check | Prune old memories | Log pruning |
| **Entity Validation** | UUID format check | Reject invalid IDs | Log attempt |

### 7.4 Fallback Response Table

| Scenario | Fallback Type | Response Template | User Impact |
|----------|---------------|-------------------|-------------|
| **Model Failure** | Static response | "I need a moment to collect my thoughts." | Minimal |
| **Context Empty** | Generic response | "I do not have enough information." | Low |
| **Query Unclear** | Clarification | "Could you rephrase that?" | Low |
| **Timeout** | Cached response | Previous similar response | Medium |
| **Validation Fail** | Safe default | Pre-scripted safe response | Minimal |
| **Memory Full** | Prune + respond | "I cannot recall that detail." | Medium |

---

## 8. Audit & Observability

### 8.1 Inference Metrics Table

| Metric | Type | Target | Alert Threshold | Description |
|--------|------|--------|-----------------|-------------|
| **inference_latency_p50** | Gauge | <500ms | >700ms | 50th percentile latency |
| **inference_latency_p95** | Gauge | <800ms | >1200ms | 95th percentile latency |
| **inference_latency_p99** | Gauge | <1500ms | >2000ms | 99th percentile latency |
| **tokens_per_second** | Gauge | >20 tok/s | <15 tok/s | Generation speed |
| **prompt_tokens_total** | Counter | - | - | Total prompt tokens processed |
| **generation_tokens_total** | Counter | - | - | Total tokens generated |
| **inference_requests_total** | Counter | - | - | Total inference requests |
| **inference_errors_total** | Counter | 0 | >10/min | Total inference errors |
| **model_load_time** | Gauge | <5s | >15s | Model loading duration |
| **memory_usage_vram** | Gauge | <12GB | >14GB | GPU memory usage |
| **memory_usage_ram** | Gauge | <8GB | >12GB | System memory usage |
| **context_window_utilization** | Gauge | <80% | >95% | Context window fill rate |
| **fallback_rate** | Gauge | <5% | >15% | Fallback response rate |

### 8.2 RAG Metrics Table

| Metric | Type | Target | Alert Threshold | Description |
|--------|------|--------|-----------------|-------------|
| **embedding_latency** | Gauge | <50ms | >100ms | Embedding generation time |
| **query_latency_p50** | Gauge | <30ms | >50ms | 50th percentile query time |
| **query_latency_p95** | Gauge | <80ms | >150ms | 95th percentile query time |
| **retrieval_count** | Counter | - | - | Total retrieval operations |
| **documents_retrieved_total** | Counter | - | - | Total documents retrieved |
| **query_classification_accuracy** | Gauge | >0.9 | <0.8 | Classification correctness |
| **context_assembly_time** | Gauge | <20ms | >50ms | Context assembly duration |
| **collection_size** | Gauge | - | - | Documents per collection |
| **index_size_bytes** | Gauge | - | - | Vector index size |
| **cache_hit_rate** | Gauge | >0.7 | <0.5 | Embedding cache hits |
| **ingestion_queue_size** | Gauge | <100 | >500 | Pending ingestion tasks |
| **ingestion_latency** | Gauge | <200ms | >500ms | Document ingestion time |

### 8.3 World Generation Metrics Table

| Metric | Type | Target | Alert Threshold | Description |
|--------|------|--------|-----------------|-------------|
| **generation_time_total** | Gauge | <60s | >120s | Total world generation time |
| **entities_generated** | Counter | - | - | Total entities created |
| **generation_errors_total** | Counter | 0 | >0 | Generation failures |
| **validation_failures** | Counter | <5% | >15% | Schema validation failures |
| **coherence_score** | Gauge | >0.85 | <0.7 | Generated content coherence |
| **relationship_density** | Gauge | 0.3-0.7 | <0.1 or >0.9 | Entity interconnection rate |

### 8.4 Logging Configuration

| Log Level | Events | Format | Retention |
|-----------|--------|--------|-----------|
| **DEBUG** | Detailed inference steps | JSON structured | 1 day |
| **INFO** | Normal operations | JSON structured | 7 days |
| **WARNING** | Fallback usage, performance | JSON structured | 30 days |
| **ERROR** | Errors, exceptions | JSON structured | 90 days |
| **CRITICAL** | System failures | JSON structured | 365 days |

### 8.5 Health Check Endpoints

| Endpoint | Method | Purpose | Response |
|----------|--------|---------|----------|
| `/health/genesis` | GET | Genesis module health | Status, model status, vdb status |
| `/health/inference` | GET | Inference engine health | Model loaded, memory usage, latency |
| `/health/vectordb` | GET | ChromaDB health | Connection, collections, index status |
| `/health/embedding` | GET | Embedding model health | Model loaded, latency, cache status |
| `/metrics` | GET | Prometheus metrics | All metrics in Prometheus format |

### 8.6 Alerting Rules

| Alert Name | Condition | Severity | Action |
|------------|-----------|----------|--------|
| **HighInferenceLatency** | p95 latency > 1.5s for 5m | Warning | Scale resources |
| **ModelLoadFailure** | Model load fails 3x | Critical | Fallback model, alert ops |
| **MemoryExhaustion** | RAM usage > 90% | Critical | Clear cache, alert ops |
| **VectorDBDown** | ChromaDB unreachable | Critical | Use cache, alert ops |
| **HighFallbackRate** | Fallback rate > 20% | Warning | Investigate model |
| **LowCacheHitRate** | Cache hit < 50% | Info | Increase cache size |
| **GenerationTimeout** | Generation > 30s | Warning | Reduce max_tokens |

---

## Appendix A: Configuration Reference

### A.1 Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `GENESIS_MODEL_PATH` | `./models/` | Path to GGUF model files |
| `GENESIS_PRIMARY_MODEL` | `llama-3.2-3b-instruct.Q4_K_M.gguf` | Primary model filename |
| `GENESIS_FALLBACK_MODEL` | `phi-4-mini.Q4_K_M.gguf` | Fallback model filename |
| `GENESIS_CHROMA_PATH` | `./chromadb/` | ChromaDB persistence path |
| `GENESIS_KNOWLEDGE_PATH` | `./knowledge/` | Knowledge files directory |
| `GENESIS_EMBEDDING_MODEL` | `bge-large-en-v1.5` | Embedding model name |
| `GENESIS_MAX_CONTEXT_TOKENS` | `8192` | Maximum context window |
| `GENESIS_N_GPU_LAYERS` | `-1` | GPU layers (-1 = all) |
| `GENESIS_N_THREADS` | `8` | CPU inference threads |
| `GENESIS_LOG_LEVEL` | `INFO` | Logging level |

### A.2 Model Configuration File

```json
{
  "primary_model": {
    "name": "llama-3.2-3b-instruct",
    "quantization": "Q4_K_M",
    "n_ctx": 8192,
    "n_batch": 512,
    "temperature": 0.7,
    "top_p": 0.9,
    "top_k": 40,
    "repeat_penalty": 1.1,
    "mirostat": 2,
    "mirostat_tau": 5.0
  },
  "fallback_model": {
    "name": "phi-4-mini",
    "quantization": "Q4_K_M",
    "n_ctx": 4096,
    "n_batch": 256,
    "temperature": 0.8
  }
}
```

---

## Appendix B: Integration Examples

### B.1 Inference Request Example

```json
{
  "prompt": "Generate a response for the NPC blacksmith about the recent bandit attacks.",
  "max_tokens": 256,
  "temperature": 0.7,
  "context_documents": [
    {
      "content": "The Iron Kingdom has been suffering from bandit raids...",
      "source": "world_lore",
      "relevance": 0.95
    }
  ],
  "npc_id": "npc_blacksmith_001",
  "stream": true,
  "request_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

### B.2 RAG Query Example

```json
{
  "query": "What does the blacksmith know about the bandit leader?",
  "world_context": {
    "player_location": "iron_forge_village",
    "active_quests": ["quest_bandit_threat"],
    "npc_proximity": ["npc_blacksmith_001"]
  },
  "query_type": "memory_query",
  "max_results": 10,
  "include_metadata": true
}
```

---

**Document End**

*This document is part of The World Kernel Technical Design Document suite. Refer to TDD-0-Master.md for architectural decisions and cross-module integration.*