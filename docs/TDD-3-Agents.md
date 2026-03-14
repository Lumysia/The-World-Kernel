# TDD-3: NPC Cognitive Architecture Technical Design Document

**Document Status:** Approved  
**Version:** 1.0.0  
**Last Updated:** 2026-03-10  
**Author:** The World Kernel Architecture Team  
**Parent Document:** [TDD-0-Master.md](TDD-0-Master.md)

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Architectural Overview](#2-architectural-overview)
3. [Persona Injection Engine](#3-persona-injection-engine)
4. [RMM Memory System](#4-rmm-memory-system)
5. [Hybrid AP Planning](#5-hybrid-ap-planning)
6. [Cloud Synchronization](#6-cloud-synchronization)
7. [Security & Robustness](#7-security--robustness)
8. [Audit & Observability](#8-audit--observability)

---

## 1. Executive Summary

### 1.1 Module Purpose

**The NPC Cognitive Architecture** (`kernel_agents`) implements the Generative Agents pattern (Park '23) to create autonomous, believable NPCs with hierarchical memory, goal-directed behavior, and cross-platform persistence. It serves as the cognitive intelligence layer that bridges LLM-generated narrative intent with deterministic game engine execution.

### 1.2 Key Responsibilities

| Responsibility | Description | Priority |
|----------------|-------------|----------|
| **Persona Injection** | Instantiate NPCs with structured JSON profiles defining identity, personality, and capabilities | Critical |
| **Memory Management** | Hierarchical memory system with temporal decay, consolidation, and RAG integration | Critical |
| **Goal-Directed Planning** | Hybrid LLM + Automated Planning system for NPC action execution | Critical |
| **Cross-Platform Sync** | Cloud synchronization for persistent NPC state across Discord and game client | High |
| **Behavior Validation** | Integration with ProxyWar validator for rule-abiding NPC actions | High |

### 1.3 Key Interfaces

| Interface | Direction | Purpose |
|-----------|-----------|---------|
| **Persona Loader API** | External → Agents | Load NPC profiles from JSON files |
| **Memory Query API** | Genesis → Agents | Retrieve NPC memories for context |
| **Memory Store API** | Agents → Genesis | Persist memories to ChromaDB |
| **Planning Request API** | Bridge → Agents | Request NPC action planning |
| **Action Execution API** | Agents → Bridge | Submit validated actions |
| **Cloud Sync API** | Agents → External | Synchronize NPC state to cloud |

### 1.4 Design Constraints

| Constraint | Specification | Rationale |
|------------|---------------|-----------|
| **Memory Hierarchy Depth** | 4 levels max | Balance complexity and performance |
| **Memory Consolidation Interval** | 60 seconds | Prevent memory explosion |
| **Planning Horizon** | 10 action steps max | Limit planning complexity |
| **Goal Queue Size** | 5 concurrent goals | Prevent goal overload |
| **Discord Message Rate** | 5 messages/second | Discord API rate limits |

### 1.5 Gap Resolution

| Gap ID | Description | Resolution |
|--------|-------------|------------|
| **G-007** | Mathematical function for temporal decay not defined | Section 4.3 provides complete decay function specification |
| **G-008** | Interface between LLM goals and pathfinding not specified | Section 5.3 defines LLM-to-AP translation layer |
| **G-012** | Discord API integration details not specified | Section 6.3 provides Discord integration specification |
| **G-015** | NPC JSON profile structure not defined | Section 3.1 defines complete NPC profile schema |

---

## 2. Architectural Overview

### 2.1 Agents Component Architecture

```mermaid
graph TB
    subgraph Bridge[kernel_api - Bridge]
        PV[ProxyWar Validator]
        SP[State Providers]
    end
    
    subgraph Genesis[kernel_genesis - Genesis Engine]
        LLM[LiteLLM Inference]
        VDB[ChromaDB Vector Store]
        RAG[Context Engine RAG]
    end
    
    subgraph Agents[kernel_agents - NPC Architecture]
        direction TB
        
        subgraph Persona[Persona Injection Engine]
            LOADER[Profile Loader]
            VALID[Profile Validator]
            ENRICH[Profile Enricher]
            INIT[State Initializer]
        end
        
        subgraph Memory[RMM Memory System]
            WM[Working Memory L1]
            STM[Short-term Memory L2]
            LTM[Long-term Memory L3]
            SEM[Semantic Memory L4]
            DECAY[Decay Engine]
            CONS[Consolidation Engine]
        end
        
        subgraph Planning[Hybrid AP Planning]
            GOAL[Goal Generator LLM]
            DECMP[Goal Decomposer]
            AP[AP Planner A*/GOAP]
            EXEC[Action Executor]
            MON[Plan Monitor]
        end
        
        subgraph Sync[Cloud Sync Layer]
            QUEUE[Sync Queue]
            CONFLICT[Conflict Resolver]
            DISC[Discord Bridge]
            LOCAL[Local State Cache]
        end
    end
    
    subgraph External[External Systems]
        DISCORD[Discord API]
        CLOUD[Cloud Storage]
    end
    
    PV --> GOAL
    SP --> WM
    
    LOADER --> VALID
    VALID --> ENRICH
    ENRICH --> INIT
    INIT --> WM
    
    WM --> STM
    STM --> LTM
    LTM --> SEM
    DECAY --> WM
    DECAY --> STM
    CONS --> STM
    CONS --> LTM
    
    LTM --> VDB
    SEM --> VDB
    RAG --> WM
    
    GOAL --> DECMP
    DECMP --> AP
    AP --> EXEC
    EXEC --> PV
    MON --> AP
    
    QUEUE --> CONFLICT
    CONFLICT --> DISC
    CONFLICT --> LOCAL
    DISC --> DISCORD
    LOCAL --> CLOUD
```

### 2.2 Integration Points

| Integration Point | Module | Protocol | Purpose |
|-------------------|--------|----------|---------|
| **Memory Retrieval** | kernel_genesis | ChromaDB API | Query NPC memories from vector store |
| **Memory Persistence** | kernel_genesis | ChromaDB API | Store consolidated memories |
| **Context Assembly** | kernel_genesis | Internal API | Retrieve RAG context for NPC decisions |
| **Action Validation** | kernel_api | ProxyWar API | Validate NPC actions against rules |
| **State Query** | kernel_api | State Provider API | Get current world state |
| **LLM Inference** | kernel_genesis | Inference API | Generate goals and dialogue |
| **Discord Integration** | External | Discord REST API | Cross-platform NPC presence |

### 2.3 NPC Lifecycle Data Flow

```mermaid
sequenceDiagram
    participant FS as File System
    participant PI as Persona Injection
    participant MEM as Memory System
    participant GEN as Genesis Engine
    participant PLAN as AP Planner
    participant BR as Bridge
    participant GE as Game Engine
    
    Note over FS,GE: NPC Instantiation Flow
    
    FS->>PI: Load NPC Profile JSON
    PI->>PI: Validate Schema
    PI->>PI: Enrich with Defaults
    PI->>MEM: Initialize Memory Hierarchy
    MEM->>GEN: Store Initial Memories
    PI->>BR: Register NPC State
    
    Note over FS,GE: NPC Decision Cycle
    
    BR->>MEM: Query Current Context
    MEM->>GEN: Retrieve Relevant Memories
    GEN-->>MEM: Memory Context
    MEM-->>BR: Assembled Context
    
    BR->>PLAN: Request Action Plan
    PLAN->>GEN: Generate Goals via LLM
    GEN-->>PLAN: High-Level Goals
    PLAN->>PLAN: Decompose to Actions
    PLAN->>BR: Submit Action Sequence
    
    BR->>GE: Validate via ProxyWar
    GE-->>BR: Validation Result
    
    alt Actions Valid
        BR->>GE: Execute Actions
        GE-->>BR: Execution Result
        BR->>MEM: Record Event Memory
    else Actions Invalid
        BR->>PLAN: Trigger Replanning
    end
```

### 2.4 Component Responsibilities

| Component | Primary Function | Dependencies |
|-----------|-----------------|--------------|
| **Profile Loader** | Parse and load NPC JSON profiles | File system, JSON schema |
| **Profile Validator** | Validate profile structure and constraints | Pydantic schemas |
| **Profile Enricher** | Fill missing fields with computed defaults | Validated profile |
| **State Initializer** | Initialize NPC runtime state | Memory system, Bridge |
| **Working Memory** | Store current context and active thoughts | Short-term memory |
| **Short-term Memory** | Store recent events with decay | Long-term memory, Decay engine |
| **Long-term Memory** | Store consolidated important memories | ChromaDB, Consolidation engine |
| **Semantic Memory** | Store facts and knowledge | ChromaDB |
| **Decay Engine** | Apply temporal decay to memories | All memory levels |
| **Consolidation Engine** | Promote/demote memories between levels | All memory levels |
| **Goal Generator** | Generate high-level goals via LLM | Genesis LLM, Memory context |
| **Goal Decomposer** | Break goals into sub-goals and actions | Goal schema |
| **AP Planner** | Generate action plans using A*/GOAP | World state, Action primitives |
| **Action Executor** | Execute planned actions | Bridge, ProxyWar |
| **Plan Monitor** | Monitor execution and trigger replanning | Action executor |
| **Sync Queue** | Queue state changes for synchronization | Local state cache |
| **Conflict Resolver** | Resolve sync conflicts | Sync queue, Cloud state |
| **Discord Bridge** | Interface with Discord API | Discord API credentials |

---

## 3. Persona Injection Engine

### 3.1 NPC Profile Schema Table

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| **profile_id** | string | Yes | UUID format, unique | Unique profile identifier |
| **profile_version** | string | Yes | semver format | Profile schema version |
| **created_at** | string | Yes | ISO 8601 | Profile creation timestamp |
| **updated_at** | string | Yes | ISO 8601 | Last modification timestamp |

#### 3.1.1 Identity Schema

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| identity.name | string | Yes | min: 1, max: 64 | NPC display name |
| identity.full_name | string | No | max: 128 | Full formal name |
| identity.age | integer | Yes | min: 0, max: 1000 | NPC age in years |
| identity.gender | string | No | enum: male, female, other, unspecified | Gender identity |
| identity.species | string | Yes | max: 32 | Species/race identifier |
| identity.appearance | object | Yes | - | Physical appearance description |
| identity.appearance.height | string | No | - | Height description |
| identity.appearance.build | string | No | - | Body type description |
| identity.appearance.hair_color | string | No | - | Hair color |
| identity.appearance.eye_color | string | No | - | Eye color |
| identity.appearance.distinguishing_features | array | No | max: 10 | Notable physical features |
| identity.voice | object | No | - | Voice characteristics |
| identity.voice.tone | string | No | - | Voice tone description |
| identity.voice.accent | string | No | - | Accent description |
| identity.voice.speech_patterns | array | No | max: 10 | Characteristic speech patterns |

#### 3.1.2 Personality Schema

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| personality.traits | array | Yes | min: 3, max: 10 | Core personality traits |
| personality.traits[].name | string | Yes | - | Trait name |
| personality.traits[].intensity | float | Yes | min: 0.0, max: 1.0 | Trait strength |
| personality.traits[].visibility | float | No | min: 0.0, max: 1.0 | How obvious the trait is |
| personality.values | array | Yes | min: 2, max: 5 | Core values/beliefs |
| personality.values[].value | string | Yes | - | Value description |
| personality.values[].priority | integer | Yes | min: 1 | Value priority ranking |
| personality.quirks | array | No | max: 5 | Behavioral quirks |
| personality.fears | array | No | max: 5 | Fears and phobias |
| personality.desires | array | No | max: 5 | Deep desires and motivations |

#### 3.1.3 Background Schema

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| background.origin | object | Yes | - | Place of origin |
| background.origin.location_id | string | Yes | UUID format | Birth location reference |
| background.origin.region | string | No | - | Region name |
| background.occupation | string | Yes | max: 64 | Current occupation |
| background.occupation_history | array | No | max: 10 | Previous occupations |
| background.history | array | Yes | min: 1, max: 20 | Key life events |
| background.history[].event | string | Yes | - | Event description |
| background.history[].year | integer | Yes | - | Year of event |
| background.history[].impact | float | No | min: 0.0, max: 1.0 | Life impact score |
| background.education | string | No | - | Education level/type |
| background.social_class | string | No | enum: lower, middle, upper, noble | Social standing |

#### 3.1.4 Relationships Schema

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| relationships.faction_id | string | No | UUID format | Primary faction affiliation |
| relationships.faction_standing | float | No | min: -1.0, max: 1.0 | Faction reputation |
| relationships.allies | array | No | max: 20 | Allied NPCs/entities |
| relationships.allies[].entity_id | string | Yes | UUID format | Ally entity ID |
| relationships.allies[].relationship_type | string | Yes | - | Relationship description |
| relationships.allies[].trust_level | float | Yes | min: 0.0, max: 1.0 | Trust level |
| relationships.enemies | array | No | max: 20 | Enemy NPCs/entities |
| relationships.enemies[].entity_id | string | Yes | UUID format | Enemy entity ID |
| relationships.enemies[].reason | string | Yes | - | Reason for enmity |
| relationships.enemies[].hostility_level | float | Yes | min: 0.0, max: 1.0 | Hostility intensity |
| relationships.family | array | No | max: 20 | Family members |
| relationships.family[].entity_id | string | Yes | UUID format | Family member ID |
| relationships.family[].relationship | string | Yes | - | Family relationship type |

#### 3.1.5 Capabilities Schema

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| capabilities.skills | array | Yes | min: 1, max: 20 | NPC skills |
| capabilities.skills[].skill_id | string | Yes | - | Skill identifier |
| capabilities.skills[].level | integer | Yes | min: 1, max: 100 | Skill proficiency |
| capabilities.skills[].specializations | array | No | max: 5 | Skill specializations |
| capabilities.knowledge | array | No | max: 50 | Known facts/lore |
| capabilities.knowledge[].topic | string | Yes | - | Knowledge topic |
| capabilities.knowledge[].depth | float | Yes | min: 0.0, max: 1.0 | Knowledge depth |
| capabilities.limitations | array | No | max: 10 | Physical/mental limitations |
| capabilities.limitations[].type | string | Yes | - | Limitation type |
| capabilities.limitations[].severity | float | Yes | min: 0.0, max: 1.0 | Limitation severity |
| capabilities.combat_proficiency | float | No | min: 0.0, max: 1.0 | General combat ability |
| capabilities.magic_affinity | float | No | min: 0.0, max: 1.0 | Magical capability |

#### 3.1.6 Goals Schema

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| goals.short_term | array | Yes | min: 1, max: 5 | Immediate goals |
| goals.short_term[].goal_id | string | Yes | UUID format | Goal identifier |
| goals.short_term[].description | string | Yes | max: 256 | Goal description |
| goals.short_term[].priority | integer | Yes | min: 1, max: 10 | Goal priority |
| goals.short_term[].deadline | string | No | ISO 8601 | Optional deadline |
| goals.short_term[].success_conditions | array | Yes | min: 1 | Success criteria |
| goals.long_term | array | Yes | min: 1, max: 3 | Life goals |
| goals.long_term[].goal_id | string | Yes | UUID format | Goal identifier |
| goals.long_term[].description | string | Yes | max: 512 | Goal description |
| goals.long_term[].progress | float | No | min: 0.0, max: 1.0 | Current progress |
| goals.hidden | array | No | max: 3 | Secret goals |
| goals.hidden[].goal_id | string | Yes | UUID format | Goal identifier |
| goals.hidden[].description | string | Yes | max: 256 | Goal description |
| goals.hidden[].reveal_conditions | array | Yes | min: 1 | Conditions to reveal |

### 3.2 Persona Template Structure Table

| Template Type | Use Case | Required Fields | Optional Fields |
|---------------|----------|-----------------|-----------------|
| **merchant** | Shopkeepers, traders | identity.name, identity.age, identity.species, personality.traits, background.occupation, capabilities.skills, goals.short_term | identity.appearance, relationships.faction_id, capabilities.knowledge |
| **guard** | Town guards, soldiers | identity.name, identity.age, identity.species, personality.traits, relationships.faction_id, capabilities.combat_proficiency, goals.short_term | identity.appearance, background.history, capabilities.limitations |
| **artisan** | Crafters, blacksmiths | identity.name, identity.age, identity.species, personality.traits, background.occupation, capabilities.skills, goals.short_term | identity.appearance, relationships.allies, goals.long_term |
| **scholar** | Mages, researchers | identity.name, identity.age, identity.species, personality.traits, capabilities.knowledge, capabilities.magic_affinity, goals.long_term | identity.appearance, background.education, goals.hidden |
| **noble** | Aristocrats, leaders | identity.name, identity.full_name, identity.age, identity.species, personality.traits, relationships.faction_id, background.social_class, goals.hidden | identity.appearance, relationships.family, goals.long_term |
| **peasant** | Common folk, farmers | identity.name, identity.age, identity.species, personality.traits, background.occupation, goals.short_term | identity.appearance, relationships.family, capabilities.limitations |
| **outcast** | Criminals, exiles | identity.name, identity.age, identity.species, personality.traits, background.history, goals.hidden | relationships.enemies, capabilities.skills, goals.short_term |
| **quest_giver** | Mission providers | identity.name, identity.age, identity.species, personality.traits, goals.short_term, goals.hidden | relationships.faction_id, capabilities.knowledge, background.history |

### 3.3 NPC Instantiation Flow

```mermaid
flowchart TB
    subgraph Input[Profile Input]
        JSON[Profile JSON File]
        TEMPLATE[Template Reference]
    end
    
    subgraph Loading[Profile Loading]
        PARSE[JSON Parser]
        SCHEMA[Schema Validator]
        ERRORS[Error Collector]
    end
    
    subgraph Validation[Profile Validation]
        REQ[Required Fields Check]
        CONST[Constraint Validation]
        REF[Reference Validation]
        CROSS[Cross-Field Validation]
    end
    
    subgraph Enrichment[Profile Enrichment]
        DEFAULT[Default Values]
        COMPUTE[Computed Fields]
        DERIVE[Derived Traits]
        MEMO[Memory Seeds]
    end
    
    subgraph Initialization[State Initialization]
        STATE[Runtime State]
        MEM[Memory Hierarchy]
        GOAL[Goal Queue]
        REG[State Registration]
    end
    
    subgraph Output[Instantiated NPC]
        NPC[NPC Instance]
        READY[Ready for Gameplay]
    end
    
    JSON --> PARSE
    TEMPLATE --> PARSE
    PARSE --> SCHEMA
    SCHEMA -->|Valid| REQ
    SCHEMA -->|Invalid| ERRORS
    
    REQ --> CONST
    CONST --> REF
    REF --> CROSS
    CROSS -->|Pass| DEFAULT
    CROSS -->|Fail| ERRORS
    
    DEFAULT --> COMPUTE
    COMPUTE --> DERIVE
    DERIVE --> MEMO
    
    MEMO --> STATE
    STATE --> MEM
    STATE --> GOAL
    MEM --> REG
    GOAL --> REG
    REG --> NPC
    NPC --> READY
    
    ERRORS -->|Report| FAIL[Instantiation Failed]
```

### 3.4 Persona Injection Rules Table

| Rule ID | Condition | Action | Priority |
|---------|-----------|--------|----------|
| **PI-001** | Required field missing | Reject profile with error message | Critical |
| **PI-002** | Field constraint violated | Reject profile with constraint details | Critical |
| **PI-003** | Reference ID not found in world | Generate warning, use placeholder | High |
| **PI-004** | Skill level exceeds maximum | Clamp to maximum value 100 | Medium |
| **PI-005** | Relationship entity not found | Defer resolution, queue for later | Medium |
| **PI-006** | Goal without success conditions | Generate default conditions from description | Low |
| **PI-007** | Personality traits count below minimum | Add neutral trait placeholders | Low |
| **PI-008** | Age outside species range | Clamp to valid range with warning | Medium |
| **PI-009** | Duplicate profile_id detected | Reject with duplicate error | Critical |
| **PI-010** | Template type mismatch | Apply template defaults, log warning | Low |
| **PI-011** | Hidden goal without reveal conditions | Generate automatic reveal conditions | Low |
| **PI-012** | Faction standing out of range | Clamp to -1.0 to 1.0 range | Medium |

---

## 4. RMM Memory System

### 4.1 Memory Hierarchy Table

| Level | Name | Capacity | Retention | Access Speed | Storage Location |
|-------|------|----------|-----------|--------------|------------------|
| **L1** | Working Memory | 7 ± 2 items | Current session | Instant | RAM |
| **L2** | Short-term Memory | 100 items | 1-24 hours | Fast | RAM + ChromaDB cache |
| **L3** | Long-term Memory | 10,000 items | Permanent | Medium | ChromaDB |
| **L4** | Semantic Memory | Unlimited | Permanent | Slow | ChromaDB |

#### 4.1.1 Memory Level Characteristics

| Level | Decay Rate | Consolidation Threshold | Promotion Criteria | Demotion Criteria |
|-------|------------|------------------------|-------------------|-------------------|
| **L1** | 0.5/hour | N/A - Manual promotion | Importance > 0.3 or access_count > 2 | Time > 1 hour without access |
| **L2** | 0.1/hour | Importance > 0.5 | Importance > 0.7 AND access_count > 5 | Importance < 0.2 after 24 hours |
| **L3** | 0.01/day | Importance > 0.8 | N/A - Terminal level | Importance < 0.1 after 30 days |
| **L4** | None | N/A - Facts only | N/A - Terminal level | Manual removal only |

### 4.2 Memory Entry Schema Table

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| **memory_id** | string | Yes | UUID format | Unique memory identifier |
| **npc_id** | string | Yes | UUID format | Owner NPC identifier |
| **content** | string | Yes | max: 2000 characters | Memory text content |
| **timestamp** | string | Yes | ISO 8601 | Memory creation time |
| **last_accessed** | string | Yes | ISO 8601 | Last retrieval time |
| **importance** | float | Yes | min: 0.0, max: 1.0 | Memory importance score |
| **emotion** | float | No | min: -1.0, max: 1.0 | Emotional valence |
| **memory_type** | string | Yes | enum: event, fact, dialogue, observation, reflection | Memory classification |
| **memory_level** | string | Yes | enum: working, short_term, long_term, semantic | Current hierarchy level |
| **decay_rate** | float | Yes | min: 0.0, max: 1.0 | Per-hour decay rate |
| **current_strength** | float | Yes | min: 0.0, max: 1.0 | Current memory strength |
| **access_count** | integer | Yes | min: 0 | Number of retrievals |
| **entities** | array | No | max: 20 | Related entity IDs |
| **location** | object | No | - | Associated location |
| **location.location_id** | string | No | UUID format | Location identifier |
| **location.position** | object | No | - | Specific position |
| **source_event** | string | No | UUID format | Originating event ID |
| **consolidation_count** | integer | No | min: 0 | Times consolidated |
| **embedding** | array | Yes | 1024 dimensions | Vector embedding |

### 4.3 Temporal Decay Function Specification

#### 4.3.1 Primary Decay Function

The memory strength decay follows an exponential decay model with recency boost:

```
D(t) = I₀ × e^(-λ × t) × (1 + β × A) × R(t)

Where:
  D(t)     = Current memory strength at time t
  I₀       = Initial importance score (0.0 to 1.0)
  λ        = Decay rate constant (per hour)
  t        = Time elapsed since creation (hours)
  β        = Access boost coefficient (default: 0.1)
  A        = Total access count
  R(t)     = Recency boost factor
```

#### 4.3.2 Recency Boost Factor

```
R(t) = 1 + α × e^(-γ × Δt_access)

Where:
  R(t)     = Recency boost factor
  α        = Recency boost amplitude (default: 0.5)
  γ        = Recency decay rate (default: 0.5 per hour)
  Δt_access = Hours since last access
```

#### 4.3.3 Consolidation Threshold Function

```
C = D(t) × F_emotion × F_entity

Where:
  C        = Consolidation score
  D(t)     = Current memory strength
  F_emotion = 1 + |emotion| × 0.5  (emotional events consolidate faster)
  F_entity = 1 + min(entity_count × 0.1, 0.5)  (more entities = more connections)
```

#### 4.3.4 Memory Promotion Decision

```
Promote if: C > T_promote AND access_count >= A_min

Where:
  T_promote = Level-specific threshold (see 4.1.1)
  A_min     = Minimum access count for promotion
```

### 4.4 Decay Parameters Table

| Parameter | Formula Component | Default Value | Range | Description |
|-----------|-------------------|---------------|-------|-------------|
| **λ_working** | Decay rate for L1 | 0.5 | 0.3 - 1.0 | Working memory decay per hour |
| **λ_short** | Decay rate for L2 | 0.1 | 0.05 - 0.2 | Short-term memory decay per hour |
| **λ_long** | Decay rate for L3 | 0.01 | 0.005 - 0.02 | Long-term memory decay per day |
| **β** | Access boost coefficient | 0.1 | 0.05 - 0.2 | Impact of access count on strength |
| **α** | Recency boost amplitude | 0.5 | 0.3 - 0.7 | Maximum recency boost |
| **γ** | Recency decay rate | 0.5 | 0.3 - 1.0 | How fast recency boost fades |
| **T_promote_L1_L2** | L1 to L2 threshold | 0.3 | 0.2 - 0.5 | Minimum strength for promotion |
| **T_promote_L2_L3** | L2 to L3 threshold | 0.5 | 0.4 - 0.7 | Minimum strength for promotion |
| **T_demote_L2** | L2 demotion threshold | 0.2 | 0.1 - 0.3 | Strength below which memory is forgotten |
| **T_demote_L3** | L3 demotion threshold | 0.1 | 0.05 - 0.2 | Strength below which memory is archived |
| **A_min_L1_L2** | Min access for L1→L2 | 2 | 1 - 5 | Minimum accesses for promotion |
| **A_min_L2_L3** | Min access for L2→L3 | 5 | 3 - 10 | Minimum accesses for promotion |

### 4.5 Memory Consolidation Flow

```mermaid
flowchart TB
    subgraph Input[Memory Input]
        EVENT[Event Observation]
        IMPORT[Importance Scorer]
        EMOTE[Emotion Analyzer]
        ENTITY[Entity Extractor]
    end
    
    subgraph WorkingMem[Working Memory L1]
        INSERT[Insert to L1]
        CAPACITY[Capacity Check]
        EVICT[Evict Oldest]
    end
    
    subgraph Consolidation[Consolidation Cycle]
        TIMER[Consolidation Timer - 60s]
        SCAN[Scan All Levels]
        CALC[Calculate D_t for Each]
        PROMOTE[Promote Candidates]
        DEMOTE[Demote Candidates]
        FORGET[Forget Weak Memories]
    end
    
    subgraph Storage[Persistence]
        L2[Short-term Memory L2]
        L3[Long-term Memory L3]
        L4[Semantic Memory L4]
        VDB[ChromaDB Sync]
    end
    
    EVENT --> IMPORT
    EVENT --> EMOTE
    EVENT --> ENTITY
    IMPORT --> INSERT
    EMOTE --> INSERT
    ENTITY --> INSERT
    
    INSERT --> CAPACITY
    CAPACITY -->|Full| EVICT
    CAPACITY -->|Available| TIMER
    EVICT --> TIMER
    
    TIMER --> SCAN
    SCAN --> CALC
    CALC --> PROMOTE
    CALC --> DEMOTE
    
    PROMOTE -->|L1→L2| L2
    PROMOTE -->|L2→L3| L3
    PROMOTE -->|Facts| L4
    
    DEMOTE -->|L2→Forgotten| FORGET
    DEMOTE -->|L3→L2| L2
    
    L2 --> VDB
    L3 --> VDB
    L4 --> VDB
```

### 4.6 Memory Retrieval Strategy Table

| Query Type | Retrieval Method | Ranking Algorithm | Limit | Cache Strategy |
|------------|------------------|-------------------|-------|----------------|
| **current_context** | L1 full scan + L2 top-K | Recency + Importance | 7 items | Always cache |
| **entity_memories** | Vector similarity on entities | Cosine similarity + D(t) | 10 items | Cache if accessed > 2x |
| **location_memories** | Location filter + vector search | Location relevance + D(t) | 15 items | Cache for session |
| **emotional_memories** | Emotion filter + importance | |emotion| × importance | 5 items | No cache |
| **temporal_range** | Timestamp filter + scan | Reverse chronological | 20 items | No cache |
| **dialogue_history** | Type filter + vector search | Recency + relevance | 10 items | Always cache |
| **fact_lookup** | L4 semantic search | Pure vector similarity | 5 items | Permanent cache |
| **reflection** | L3 importance scan | Importance × access_count | 3 items | No cache |

#### 4.6.1 Retrieval Scoring Formula

```
Score = w₁ × D(t) + w₂ × S_vec + w₃ × R_recency + w₄ × E_emotion

Where:
  w₁ = 0.3  (memory strength weight)
  w₂ = 0.4  (vector similarity weight)
  w₃ = 0.2  (recency weight)
  w₄ = 0.1  (emotional relevance weight)
  D(t) = Current memory strength
  S_vec = Vector cosine similarity
  R_recency = Recency score (normalized)
  E_emotion = Emotional relevance to query
```

---

## 5. Hybrid AP Planning

### 5.1 Planning Architecture

```mermaid
flowchart TB
    subgraph Input[Planning Input]
        CONTEXT[World Context]
        MEMORY[NPC Memory]
        STATE[Current State]
    end
    
    subgraph LLM[LLM Goal Generation]
        PROMPT[Prompt Assembler]
        GEN[Genesis LLM]
        PARSE[Goal Parser]
        VALID[Goal Validator]
    end
    
    subgraph Decomp[Goal Decomposition]
        ANALYZE[Goal Analyzer]
        SUB[Sub-goal Generator]
        DEP[Dependency Resolver]
        SEQ[Sequence Builder]
    end
    
    subgraph AP[AP Planner]
        WORLD[World State Model]
        PRIMS[Action Primitives]
        HEUR[Heuristic Engine]
        SEARCH[A*/GOAP Search]
        PLAN[Plan Generator]
    end
    
    subgraph Execution[Execution Layer]
        EXEC[Action Executor]
        MON[Plan Monitor]
        PV[ProxyWar Validator]
        FEED[Feedback Handler]
    end
    
    subgraph Output[Plan Output]
        ACTIONS[Action Sequence]
        STATUS[Execution Status]
    end
    
    CONTEXT --> PROMPT
    MEMORY --> PROMPT
    STATE --> PROMPT
    PROMPT --> GEN
    GEN --> PARSE
    PARSE --> VALID
    VALID --> ANALYZE
    
    ANALYZE --> SUB
    SUB --> DEP
    DEP --> SEQ
    SEQ --> WORLD
    
    WORLD --> PRIMS
    PRIMS --> HEUR
    HEUR --> SEARCH
    SEARCH --> PLAN
    PLAN --> EXEC
    
    EXEC --> PV
    PV -->|Valid| MON
    PV -->|Invalid| FEED
    MON -->|Success| ACTIONS
    MON -->|Failure| FEED
    FEED --> SEARCH
    
    ACTIONS --> STATUS
```

### 5.2 Goal Schema Table

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| **goal_id** | string | Yes | UUID format | Unique goal identifier |
| **npc_id** | string | Yes | UUID format | Owner NPC identifier |
| **description** | string | Yes | max: 512 characters | Natural language goal description |
| **goal_type** | string | Yes | enum: achieve, maintain, avoid, explore | Goal classification |
| **priority** | integer | Yes | min: 1, max: 10 | Goal priority (1 = highest) |
| **status** | string | Yes | enum: pending, active, completed, failed, suspended | Current status |
| **created_at** | string | Yes | ISO 8601 | Goal creation timestamp |
| **deadline** | string | No | ISO 8601 | Optional deadline |
| **parent_goal** | string | No | UUID format | Parent goal for sub-goals |
| **sub_goals** | array | No | max: 10 | Child goal IDs |
| **success_conditions** | array | Yes | min: 1 | Success criteria |
| **success_conditions[].type** | string | Yes | enum: state, location, inventory, relationship, dialogue | Condition type |
| **success_conditions[].target** | string | Yes | - | Target entity or state |
| **success_conditions[].value** | string | Yes | - | Expected value |
| **success_conditions[].comparator** | string | Yes | enum: equals, greater_than, less_than, contains | Comparison operator |
| **failure_conditions** | array | No | - | Failure criteria |
| **progress** | float | Yes | min: 0.0, max: 1.0 | Current progress |
| **attempts** | integer | Yes | min: 0 | Number of planning attempts |
| **max_attempts** | integer | No | default: 3 | Maximum replanning attempts |
| **source** | string | Yes | enum: injected, generated, derived, triggered | Goal origin |
| **llm_confidence** | float | No | min: 0.0, max: 1.0 | LLM generation confidence |

### 5.3 LLM-to-AP Interface Table

| LLM Output | AP Translation | Parameters | Validation |
|------------|----------------|------------|------------|
| **move_to location** | MOVE_TO | target: location_id or coordinates | Location must be reachable |
| **go to entity** | MOVE_TO + INTERACT | target: entity_id, approach_distance | Entity must exist |
| **talk to entity** | TALK | target: entity_id, dialogue_intent | Entity must be interactable |
| **attack target** | ATTACK | target: entity_id, combat_style | Target must be hostile or valid |
| **flee from** | FLEE | threat: entity_id, min_distance | Must have valid escape route |
| **pick up item** | PICK_UP | item: item_id | Item must be in range, inventory space |
| **drop item** | DROP | item: item_id, location | Item must be in inventory |
| **use item on** | USE_ITEM | item: item_id, target: entity_id | Item must be usable on target |
| **wait duration** | WAIT | duration: seconds | Duration must be reasonable |
| **observe area** | OBSERVE | radius: meters, focus: optional | Must be valid location |
| **interact with** | INTERACT | target: entity_id, interaction_type | Interaction must be valid |
| **craft item** | CRAFT | recipe: recipe_id | Must have materials and skill |
| **trade with** | TRADE | target: entity_id, items: array | Target must be merchant |
| **rest at** | REST | location: location_id, duration | Location must allow rest |
| **hide from** | HIDE | threat: entity_id | Must have hiding spot nearby |
| **search for** | SEARCH | target: entity_or_item, area | Area must be searchable |

### 5.4 Action Primitive Definitions Table

| Action ID | Name | Parameters | Preconditions | Effects | Cost |
|-----------|------|------------|---------------|---------|------|
| **MOVE_TO** | Move to location | target: Position or entity_id, speed: walk/run/sneak | Can move, path exists | position = target | 1.0 per meter |
| **INTERACT** | Interact with entity | target: entity_id, type: interaction_type | In range, can interact | World state change | 2.0 |
| **TALK** | Talk to NPC | target: npc_id, intent: dialogue_intent | In range, NPC available | Dialogue initiated | 1.0 |
| **PICK_UP** | Pick up item | item: item_id | In range, inventory space | inventory += item | 1.0 |
| **DROP** | Drop item | item: item_id, location: position | Has item | inventory -= item | 0.5 |
| **USE_ITEM** | Use item | item: item_id, target: entity_id | Has item, valid target | Effect depends on item | 2.0 |
| **ATTACK** | Attack target | target: entity_id, style: melee/ranged/magic | Target in range, can attack | Target damaged | 3.0 |
| **FLEE** | Flee from threat | threat: entity_id, min_distance: float | Can move | position = safe_location | 2.0 |
| **WAIT** | Wait in place | duration: seconds | None | time += duration | 0.1 per second |
| **OBSERVE** | Observe surroundings | radius: float, focus: entity_id optional | None | Knowledge gained | 1.0 |
| **CRAFT** | Craft item | recipe: recipe_id | Has materials, has skill | inventory += crafted_item | 5.0 |
| **TRADE** | Trade items | target: npc_id, offer: array, request: array | NPC is merchant, has items | Inventory change | 1.0 |
| **REST** | Rest and recover | location: location_id, duration: seconds | Location safe | Health/energy restored | 0.5 |
| **HIDE** | Hide from detection | threat: entity_id | Hiding spot nearby | Hidden status | 2.0 |
| **SEARCH** | Search area | area: location_id, target: search_target | Area searchable | Discovery chance | 3.0 |

### 5.5 GOAP Planning Configuration Table

| Parameter | Value | Purpose |
|-----------|-------|---------|
| **max_plan_depth** | 10 | Maximum action steps in a plan |
| **max_search_nodes** | 1000 | Maximum nodes to explore in A* |
| **heuristic_weight** | 1.2 | A* heuristic weight ( > 1 for faster, suboptimal) |
| **action_cost_multiplier** | 1.0 | Base cost multiplier for all actions |
| **replan_threshold** | 0.3 | Progress drop to trigger replanning |
| **parallel_goal_limit** | 3 | Maximum concurrent goals to plan for |
| **temporal_resolution** | 1.0 | Time step in seconds for planning |
| **world_state_cache_ttl** | 5.0 | Seconds to cache world state |
| **failed_action_penalty** | 2.0 | Cost multiplier for previously failed actions |
| **success_bonus** | 0.8 | Cost multiplier for previously successful actions |

### 5.6 Planning Flow Diagram

```mermaid
sequenceDiagram
    participant BR as Bridge
    participant AGT as Agents
    participant LLM as Genesis LLM
    participant PLAN as AP Planner
    participant PV as ProxyWar
    participant GE as Game Engine
    
    Note over BR,GE: Goal Generation Phase
    
    BR->>AGT: Request NPC Action
    AGT->>AGT: Assemble Context from Memory
    AGT->>LLM: Generate Goal Request
    LLM-->>AGT: High-Level Goal JSON
    
    AGT->>AGT: Validate Goal Schema
    AGT->>AGT: Decompose into Sub-Goals
    
    Note over BR,GE: Planning Phase
    
    AGT->>PLAN: Request Action Plan
    PLAN->>PLAN: Build World State Model
    PLAN->>PLAN: Select Action Primitives
    PLAN->>PLAN: Run A*/GOAP Search
    PLAN-->>AGT: Action Sequence
    
    Note over BR,GE: Execution Phase
    
    loop For each action
        AGT->>PV: Validate Action
        PV->>GE: Check Physical Rules
        GE-->>PV: Validation Result
        
        alt Action Valid
            PV-->>AGT: Approved
            AGT->>GE: Execute Action
            GE-->>AGT: Execution Result
            AGT->>AGT: Update Progress
        else Action Invalid
            PV-->>AGT: Rejected + Reason
            AGT->>PLAN: Trigger Replanning
            PLAN-->>AGT: New Action Sequence
        end
    end
    
    AGT-->>BR: Action Complete
```

### 5.7 Replanning Triggers Table

| Trigger | Condition | Action | Priority |
|---------|-----------|--------|----------|
| **RP-001** | Action validation failed | Replan from failed action | Critical |
| **RP-002** | Action execution failed | Replan from current state | Critical |
| **RP-003** | Goal progress < replan_threshold | Evaluate goal, replan if needed | High |
| **RP-004** | New higher priority goal received | Suspend current, plan new goal | High |
| **RP-005** | World state changed significantly | Replan affected actions | Medium |
| **RP-006** | Deadline approaching | Accelerate plan, skip optional actions | Medium |
| **RP-007** | Resource shortage detected | Replan with available resources | Medium |
| **RP-008** | Path blocked or changed | Replan movement actions | Medium |
| **RP-009** | Target entity moved | Update plan with new position | Low |
| **RP-010** | NPC state changed | Replan if state affects actions | Low |
| **RP-011** | Max attempts reached | Mark goal failed, notify system | Critical |
| **RP-012** | Success condition already met | Mark goal complete, skip remaining | Low |

---

## 6. Cloud Synchronization

### 6.1 Sync Architecture

```mermaid
flowchart TB
    subgraph Local[Local State Management]
        STATE[NPC Runtime State]
        MEM[Memory State]
        GOAL[Goal State]
        CACHE[Local Cache]
    end
    
    subgraph SyncEngine[Sync Engine]
        DETECT[Change Detector]
        QUEUE[Sync Queue]
        BATCH[Batch Aggregator]
        PRIOR[Priority Manager]
    end
    
    subgraph Conflict[Conflict Resolution]
        DETECT_C[Conflict Detector]
        RESOLVE[Resolution Engine]
        MERGE[State Merger]
        LOG[Audit Log]
    end
    
    subgraph Discord[Discord Integration]
        AUTH[Discord Auth]
        BRIDGE[Message Bridge]
        AVATAR[Avatar Manager]
        PRESENCE[Presence Sync]
    end
    
    subgraph Cloud[Cloud Storage]
        API[Cloud API]
        STORE[State Store]
        VERSION[Version Manager]
    end
    
    STATE --> DETECT
    MEM --> DETECT
    GOAL --> DETECT
    
    DETECT --> QUEUE
    QUEUE --> BATCH
    BATCH --> PRIOR
    
    PRIOR -->|Local Change| API
    PRIOR -->|Remote Change| DETECT_C
    
    API --> STORE
    STORE --> VERSION
    
    DETECT_C --> RESOLVE
    RESOLVE --> MERGE
    MERGE --> CACHE
    RESOLVE --> LOG
    
    PRIOR -->|Discord Event| BRIDGE
    BRIDGE --> AUTH
    AUTH --> AVATAR
    AUTH --> PRESENCE
```

### 6.2 Sync Data Schema Table

| Data Type | Sync Frequency | Conflict Strategy | Priority | Batch Size |
|-----------|----------------|-------------------|----------|------------|
| **NPC Position** | Real-time | Last-write-wins | High | 1 |
| **NPC State** | On change | Merge with timestamps | High | 10 |
| **Memory Updates** | 60 seconds | Merge with deduplication | Medium | 50 |
| **Goal Progress** | On milestone | Merge with validation | Medium | 20 |
| **Dialogue History** | On dialogue end | Append-only | Low | 100 |
| **Inventory State** | On change | Last-write-wins | High | 1 |
| **Relationship Changes** | On change | Merge with timestamps | Medium | 10 |
| **Profile Updates** | On change | Manual resolution | Low | 1 |
| **Full State Snapshot** | On checkpoint | Full merge | Low | N/A |

### 6.3 Discord Integration Specification

| Feature | Discord API | Implementation | Rate Limit |
|---------|-------------|----------------|------------|
| **NPC Avatar** | Bot user with custom avatar | Discord Bot API, avatar_url field | 2 updates/hour |
| **NPC Presence** | Custom status, activity | Gateway presence update | 5/minute |
| **Message Bridge** | Channel messages | REST POST /channels/{id}/messages | 5/second |
| **Direct Messages** | DM channel | REST POST /channels/{id}/messages | 5/second |
| **Reactions** | Message reactions | REST PUT /reactions | 1/second |
| **Embeds** | Rich embeds for NPC dialogue | Embed object in message | N/A |
| **Slash Commands** | Player interactions | Interactions endpoint | 200 requests/minute |
| **Voice Presence** | Voice channel join | Gateway voice state update | 2/minute |

#### 6.3.1 Discord Message Format

| Field | Type | Description |
|-------|------|-------------|
| **content** | string | NPC dialogue text (max 2000 chars) |
| **username** | string | NPC display name (overrides bot name) |
| **avatar_url** | string | NPC avatar image URL |
| **embeds** | array | Rich embed objects for structured content |
| **embeds[].title** | string | Embed title |
| **embeds[].description** | string | Embed body text |
| **embeds[].color** | integer | Embed color (hex as integer) |
| **embeds[].fields** | array | Additional structured fields |
| **components** | array | Interactive buttons/menus |

#### 6.3.2 Discord Event Handling

| Event | Discord Gateway Event | NPC Action |
|-------|----------------------|------------|
| **Message Received** | MESSAGE_CREATE | Parse for NPC mention, generate response |
| **Direct Message** | MESSAGE_CREATE (DM) | Generate private NPC response |
| **Reaction Added** | MESSAGE_REACTION_ADD | Acknowledge or respond to reaction |
| **Slash Command** | INTERACTION_CREATE | Execute command, respond |
| **Voice Join** | VOICE_STATE_UPDATE | NPC can join voice channel |
| **Presence Update** | PRESENCE_UPDATE | Track player availability |

### 6.4 Conflict Resolution Rules Table

| Conflict Type | Resolution Strategy | Priority Rule | Fallback |
|---------------|---------------------|---------------|----------|
| **Position Conflict** | Last-write-wins with timestamp | Latest timestamp wins | Server state |
| **State Field Conflict** | Field-level merge | Non-null over null | Keep both if compatible |
| **Memory Duplicate** | Deduplication by content hash | Keep higher importance | Keep earlier timestamp |
| **Goal Conflict** | Priority-based merge | Higher priority wins | Keep both as alternatives |
| **Inventory Conflict** | Aggregate merge | Sum quantities | Manual resolution |
| **Relationship Conflict** | Timestamp merge | Latest change wins | Keep positive relationship |
| **Profile Conflict** | Manual resolution required | Alert for review | Keep local version |
| **Dialogue History Conflict** | Append-only merge | Order by timestamp | Keep all entries |
| **Full Snapshot Conflict** | Three-way merge | Field-by-field resolution | Use server snapshot |

---

## 7. Security & Robustness

### 7.1 Memory System Error Handling Table

| Error Type | Cause | Fallback Action | Recovery Strategy |
|------------|-------|-----------------|-------------------|
| **MemoryOverflowError** | Memory capacity exceeded | Prune lowest importance memories | Increase capacity, optimize storage |
| **DecayCalculationError** | Invalid decay parameters | Use default decay rate | Reset parameters to defaults |
| **ConsolidationFailure** | ChromaDB write failure | Retry with exponential backoff | Queue for later consolidation |
| **RetrievalTimeout** | Vector search timeout | Return cached results | Optimize index, reduce query complexity |
| **MemoryCorruption** | Invalid memory state detected | Rebuild from last checkpoint | Restore from backup |
| **EmbeddingFailure** | Embedding generation failed | Use placeholder embedding | Retry with smaller batch |
| **HierarchyViolation** | Memory level inconsistency | Force correct level | Rebuild hierarchy from scratch |
| **AccessCountCorruption** | Invalid access count | Reset to 0 | Recalculate from access logs |

### 7.2 Planning System Error Handling Table

| Error Type | Cause | Fallback Action | Recovery Strategy |
|------------|-------|-----------------|-------------------|
| **GoalGenerationFailure** | LLM failed to generate goal | Use default goal from profile | Retry with simplified prompt |
| **GoalSchemaViolation** | Generated goal invalid | Apply schema defaults | Re-request with stricter prompt |
| **PlanningTimeout** | A* search exceeded time limit | Return partial plan | Reduce search depth |
| **NoValidPlan** | No path to goal exists | Mark goal unreachable, suggest alternative | Relax constraints |
| **ActionValidationFailure** | ProxyWar rejected action | Trigger replanning | Modify action parameters |
| **ExecutionFailure** | Action execution failed | Retry with backoff | Skip action, continue plan |
| **WorldStateStale** | Cached state outdated | Force state refresh | Reduce cache TTL |
| **GoalConflict** | Goals have conflicting conditions | Prioritize by goal priority | Suspend lower priority goal |
| **ResourceExhaustion** | Insufficient resources for plan | Wait for resources | Find alternative resource source |
| **InfiniteLoop** | Plan contains cycle | Detect and break cycle | Add loop detection to planner |

### 7.3 NPC Behavior Constraints Table

| Constraint | Enforcement | Violation Response | Priority |
|------------|-------------|-------------------|----------|
| **Max Actions Per Minute** | Rate limiter | Queue excess actions | High |
| **No Self-Harm** | Action filter | Block action, log warning | Critical |
| **Faction Loyalty** | Goal validator | Reduce goal priority | Medium |
| **Personality Consistency** | LLM prompt enforcement | Regenerate response | Medium |
| **Memory Privacy** | Access control | Deny access, log attempt | High |
| **Location Bounds** | Movement validator | Clamp to valid area | High |
| **Inventory Limits** | Inventory manager | Drop excess items | Medium |
| **Relationship Bounds** | Relationship manager | Clamp to -1.0 to 1.0 | Low |
| **Dialogue Cooldown** | Timer enforcement | Queue dialogue request | Medium |
| **Goal Deadline** | Deadline monitor | Escalate or fail goal | High |

---

## 8. Audit & Observability

### 8.1 Memory System Metrics Table

| Metric | Type | Target | Alert Threshold | Description |
|--------|------|--------|-----------------|-------------|
| **memory_count_total** | Gauge | - | - | Total memories across all levels |
| **memory_count_L1** | Gauge | < 10 | > 12 | Working memory count |
| **memory_count_L2** | Gauge | < 150 | > 200 | Short-term memory count |
| **memory_count_L3** | Gauge | < 15000 | > 20000 | Long-term memory count |
| **memory_consolidation_rate** | Gauge | 1-10/min | > 20/min | Memories consolidated per minute |
| **memory_forget_rate** | Gauge | 0.5-5/min | > 10/min | Memories forgotten per minute |
| **memory_retrieval_latency_p50** | Gauge | < 20ms | > 50ms | 50th percentile retrieval time |
| **memory_retrieval_latency_p95** | Gauge | < 100ms | > 200ms | 95th percentile retrieval time |
| **memory_storage_size_bytes** | Gauge | - | - | Total memory storage size |
| **memory_embedding_cache_hit_rate** | Gauge | > 0.7 | < 0.5 | Embedding cache efficiency |
| **memory_decay_operations** | Counter | - | - | Total decay calculations |
| **memory_promotion_count** | Counter | - | - | Memories promoted to higher level |
| **memory_demotion_count** | Counter | - | - | Memories demoted to lower level |

### 8.2 Planning System Metrics Table

| Metric | Type | Target | Alert Threshold | Description |
|--------|------|--------|-----------------|-------------|
| **goal_generation_latency** | Gauge | < 500ms | > 1000ms | LLM goal generation time |
| **planning_latency_p50** | Gauge | < 100ms | > 200ms | 50th percentile planning time |
| **planning_latency_p95** | Gauge | < 500ms | > 1000ms | 95th percentile planning time |
| **plan_depth_average** | Gauge | 3-7 | > 10 | Average plan action count |
| **plan_success_rate** | Gauge | > 0.85 | < 0.7 | Plans completed successfully |
| **replan_rate** | Gauge | < 0.2 | > 0.4 | Plans requiring replanning |
| **action_validation_rate** | Gauge | > 0.95 | < 0.85 | Actions passing validation |
| **action_execution_rate** | Gauge | > 0.98 | < 0.9 | Actions executed successfully |
| **goal_completion_rate** | Gauge | > 0.8 | < 0.6 | Goals completed successfully |
| **goal_queue_size** | Gauge | < 5 | > 10 | Pending goals per NPC |
| **planning_search_nodes** | Gauge | < 500 | > 1000 | Nodes explored in A* search |
| **llm_goal_confidence_avg** | Gauge | > 0.7 | < 0.5 | Average LLM goal confidence |

### 8.3 NPC Behavior Logging

#### 8.3.1 Memory Operation Log Format

| Field | Type | Description |
|-------|------|-------------|
| timestamp | string | ISO 8601 timestamp |
| level | string | INFO, WARNING, ERROR |
| event_type | string | memory_operation |
| npc_id | string | NPC identifier |
| operation | string | create, retrieve, update, delete, consolidate, decay |
| memory_id | string | Memory identifier |
| memory_level | string | L1, L2, L3, L4 |
| importance | float | Memory importance score |
| strength | float | Current memory strength |
| duration_ms | integer | Operation duration |

**Log Format:**
```json
{
  "timestamp": "2026-03-10T18:00:00.000Z",
  "level": "INFO",
  "event_type": "memory_operation",
  "npc_id": "npc_blacksmith_001",
  "operation": "consolidate",
  "memory_id": "mem_abc123",
  "memory_level": "L2",
  "importance": 0.75,
  "strength": 0.82,
  "duration_ms": 15
}
```

#### 8.3.2 Goal Change Log Format

| Field | Type | Description |
|-------|------|-------------|
| timestamp | string | ISO 8601 timestamp |
| level | string | INFO, WARNING, ERROR |
| event_type | string | goal_change |
| npc_id | string | NPC identifier |
| goal_id | string | Goal identifier |
| change_type | string | created, activated, completed, failed, suspended |
| previous_status | string | Previous goal status |
| new_status | string | New goal status |
| progress | float | Current progress |
| source | string | Goal source (injected, generated, derived) |
| llm_confidence | float | LLM confidence if generated |

#### 8.3.3 Action Execution Log Format

| Field | Type | Description |
|-------|------|-------------|
| timestamp | string | ISO 8601 timestamp |
| level | string | INFO, WARNING, ERROR |
| event_type | string | action_execution |
| npc_id | string | NPC identifier |
| action_id | string | Action identifier |
| action_type | string | MOVE_TO, TALK, ATTACK, etc. |
| parameters | object | Action parameters |
| validation_result | string | approved, rejected |
| execution_result | string | success, failure, timeout |
| duration_ms | integer | Execution duration |
| plan_id | string | Associated plan identifier |
| step_number | integer | Step in plan sequence |

#### 8.3.4 Planning Event Log Format

| Field | Type | Description |
|-------|------|-------------|
| timestamp | string | ISO 8601 timestamp |
| level | string | INFO, WARNING, ERROR |
| event_type | string | planning_event |
| npc_id | string | NPC identifier |
| plan_id | string | Plan identifier |
| event | string | plan_started, plan_completed, plan_failed, replan_triggered |
| goal_id | string | Associated goal identifier |
| plan_depth | integer | Number of actions in plan |
| search_nodes | integer | Nodes explored in planning |
| duration_ms | integer | Planning duration |
| trigger_reason | string | Reason for replan if applicable |

### 8.4 Health Check Endpoints

| Endpoint | Method | Purpose | Response |
|----------|--------|---------|----------|
| `/health/agents` | GET | Agents module health | Status, NPC count, memory stats |
| `/health/agents/{npc_id}` | GET | Individual NPC health | NPC state, goal status, memory levels |
| `/health/memory` | GET | Memory system health | Level counts, consolidation status |
| `/health/planning` | GET | Planning system health | Active plans, queue sizes |
| `/health/sync` | GET | Cloud sync health | Sync status, Discord connection |
| `/metrics` | GET | Prometheus metrics | All metrics in Prometheus format |

### 8.5 Alerting Rules

| Alert Name | Condition | Severity | Action |
|------------|-----------|----------|--------|
| **MemoryOverflow** | L1 count > 12 for 5m | Warning | Trigger aggressive pruning |
| **MemoryRetrievalSlow** | p95 latency > 200ms for 5m | Warning | Optimize index, clear cache |
| **PlanningTimeout** | Planning latency > 1s for 5m | Warning | Reduce search depth |
| **HighReplanRate** | Replan rate > 40% for 10m | Warning | Investigate world state changes |
| **GoalGenerationFailure** | 3 consecutive failures | Critical | Fallback to default goals |
| **LowGoalCompletion** | Completion rate < 60% for 30m | Warning | Review goal difficulty |
| **DiscordDisconnected** | Discord connection lost | Warning | Queue messages, attempt reconnect |
| **SyncConflictSpike** | > 10 conflicts in 1m | Warning | Review sync strategy |
| **NPCBehaviorAnomaly** | Constraint violations > 5/min | Warning | Review NPC state |
| **MemoryCorruption** | Invalid memory detected | Critical | Restore from checkpoint |

---

## Appendix A: Configuration Reference

### A.1 Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `AGENTS_MEMORY_L1_CAPACITY` | `9` | Working memory capacity |
| `AGENTS_MEMORY_L2_CAPACITY` | `100` | Short-term memory capacity |
| `AGENTS_MEMORY_L3_CAPACITY` | `10000` | Long-term memory capacity |
| `AGENTS_CONSOLIDATION_INTERVAL` | `60` | Consolidation cycle seconds |
| `AGENTS_DECAY_INTERVAL` | `300` | Decay calculation interval seconds |
| `AGENTS_MAX_PLAN_DEPTH` | `10` | Maximum plan action steps |
| `AGENTS_MAX_SEARCH_NODES` | `1000` | Maximum A* search nodes |
| `AGENTS_GOAL_QUEUE_SIZE` | `5` | Maximum concurrent goals |
| `AGENTS_DISCORD_BOT_TOKEN` | - | Discord bot token |
| `AGENTS_DISCORD_GUILD_ID` | - | Discord server ID |
| `AGENTS_SYNC_INTERVAL` | `60` | Cloud sync interval seconds |
| `AGENTS_LOG_LEVEL` | `INFO` | Logging level |

### A.2 Memory Configuration File

```json
{
  "memory_hierarchy": {
    "L1": {
      "name": "working",
      "capacity": 9,
      "decay_rate": 0.5,
      "retention_hours": 1
    },
    "L2": {
      "name": "short_term",
      "capacity": 100,
      "decay_rate": 0.1,
      "retention_hours": 24
    },
    "L3": {
      "name": "long_term",
      "capacity": 10000,
      "decay_rate": 0.01,
      "retention_days": 30
    },
    "L4": {
      "name": "semantic",
      "capacity": null,
      "decay_rate": 0,
      "retention": "permanent"
    }
  },
  "decay_parameters": {
    "access_boost_coefficient": 0.1,
    "recency_boost_amplitude": 0.5,
    "recency_decay_rate": 0.5
  },
  "consolidation": {
    "interval_seconds": 60,
    "promotion_threshold_L1_L2": 0.3,
    "promotion_threshold_L2_L3": 0.5,
    "min_access_L1_L2": 2,
    "min_access_L2_L3": 5
  }
}
```

### A.3 Planning Configuration File

```json
{
  "planning": {
    "max_plan_depth": 10,
    "max_search_nodes": 1000,
    "heuristic_weight": 1.2,
    "action_cost_multiplier": 1.0,
    "replan_threshold": 0.3,
    "parallel_goal_limit": 3,
    "temporal_resolution": 1.0,
    "world_state_cache_ttl": 5.0,
    "failed_action_penalty": 2.0,
    "success_bonus": 0.8
  },
  "goal_generation": {
    "max_goals_per_request": 3,
    "confidence_threshold": 0.5,
    "max_attempts": 3,
    "timeout_ms": 1000
  }
}
```

---

## Appendix B: Integration Examples

### B.1 NPC Profile Example

```json
{
  "profile_id": "npc_blacksmith_001",
  "profile_version": "1.0.0",
  "created_at": "2026-03-10T10:00:00Z",
  "updated_at": "2026-03-10T10:00:00Z",
  "identity": {
    "name": "Gareth",
    "full_name": "Gareth Ironforge",
    "age": 45,
    "gender": "male",
    "species": "human",
    "appearance": {
      "height": "tall",
      "build": "muscular",
      "hair_color": "gray",
      "eye_color": "brown",
      "distinguishing_features": ["burn scar on left arm", "braided beard"]
    },
    "voice": {
      "tone": "gruff",
      "accent": "dwarvish-influenced",
      "speech_patterns": ["uses 'aye' frequently", "speaks slowly and deliberately"]
    }
  },
  "personality": {
    "traits": [
      {"name": "hardworking", "intensity": 0.9, "visibility": 0.8},
      {"name": "stubborn", "intensity": 0.7, "visibility": 0.6},
      {"name": "loyal", "intensity": 0.8, "visibility": 0.5},
      {"name": "secretive", "intensity": 0.5, "visibility": 0.3}
    ],
    "values": [
      {"value": "craftsmanship above all", "priority": 1},
      {"value": "protect the village", "priority": 2},
      {"value": "honor debts", "priority": 3}
    ],
    "quirks": ["hums while working", "inspects every weapon thoroughly"],
    "fears": ["fire getting out of control", "failing to protect loved ones"],
    "desires": ["create a masterwork weapon", "train an apprentice"]
  },
  "background": {
    "origin": {
      "location_id": "loc_mountain_village_001",
      "region": "Iron Peaks"
    },
    "occupation": "Blacksmith",
    "history": [
      {"event": "Apprenticed to master smith at age 12", "year": -33, "impact": 0.8},
      {"event": "Forge fire killed mentor, left burn scar", "year": -15, "impact": 0.9},
      {"event": "Opened own forge in current village", "year": -10, "impact": 0.6}
    ],
    "education": "Traditional apprenticeship",
    "social_class": "middle"
  },
  "relationships": {
    "faction_id": "fac_village_council",
    "faction_standing": 0.6,
    "allies": [
      {"entity_id": "npc_innkeeper_001", "relationship_type": "old friend", "trust_level": 0.8}
    ],
    "enemies": [
      {"entity_id": "npc_rival_smith_001", "reason": "business competition", "hostility_level": 0.3}
    ],
    "family": [
      {"entity_id": "npc_daughter_001", "relationship": "daughter"}
    ]
  },
  "capabilities": {
    "skills": [
      {"skill_id": "blacksmithing", "level": 95, "specializations": ["weapons", "armor"]},
      {"skill_id": "metallurgy", "level": 80},
      {"skill_id": "appraisal", "level": 70}
    ],
    "knowledge": [
      {"topic": "ore deposits in Iron Peaks", "depth": 0.9},
      {"topic": "weapon crafting techniques", "depth": 0.95}
    ],
    "limitations": [
      {"type": "physical", "severity": 0.3}
    ],
    "combat_proficiency": 0.5,
    "magic_affinity": 0.0
  },
  "goals": {
    "short_term": [
      {
        "goal_id": "goal_short_001",
        "description": "Complete the village guard's sword order",
        "priority": 1,
        "deadline": "2026-03-12T18:00:00Z",
        "success_conditions": [
          {"type": "inventory", "target": "player", "value": "iron_sword_guard_001", "comparator": "contains"}
        ]
      }
    ],
    "long_term": [
      {
        "goal_id": "goal_long_001",
        "description": "Train a worthy apprentice to carry on the forge",
        "progress": 0.2
      }
    ],
    "hidden": [
      {
        "goal_id": "goal_hidden_001",
        "description": "Discover the truth about the fire that killed his mentor",
        "reveal_conditions": [
          {"type": "dialogue", "target": "player", "value": "ask_about_past", "comparator": "equals"}
        ]
      }
    ]
  }
}
```

### B.2 Memory Entry Example

```json
{
  "memory_id": "mem_abc123def456",
  "npc_id": "npc_blacksmith_001",
  "content": "Player asked about the ancient forge techniques. I mentioned the legendary Skyforge and how its secrets were lost. They seemed genuinely interested in learning.",
  "timestamp": "2026-03-10T14:30:00Z",
  "last_accessed": "2026-03-10T15:45:00Z",
  "importance": 0.7,
  "emotion": 0.3,
  "memory_type": "dialogue",
  "memory_level": "short_term",
  "decay_rate": 0.1,
  "current_strength": 0.75,
  "access_count": 3,
  "entities": ["player_001", "skyforge_legend"],
  "location": {
    "location_id": "loc_forge_001",
    "position": {"x": 100, "y": 50, "z": 0}
  },
  "source_event": "evt_dialogue_001",
  "consolidation_count": 1,
  "embedding": [0.123, -0.456, 0.789, "..."]
}
```

### B.3 Goal Generation Request Example

```json
{
  "npc_id": "npc_blacksmith_001",
  "world_context": {
    "player_location": "loc_forge_001",
    "time_of_day": "afternoon",
    "recent_events": ["player_entered_forge", "player_asked_about_crafting"],
    "active_quests": ["quest_craft_weapon"]
  },
  "memory_context": [
    {"content": "Player is interested in learning smithing", "relevance": 0.9},
    {"content": "I have an apprentice position available", "relevance": 0.7}
  ],
  "current_goals": [
    {"goal_id": "goal_short_001", "status": "active", "progress": 0.6}
  ],
  "request_id": "req_goal_gen_001"
}
```

---

**Document End**

*This document is part of The World Kernel Technical Design Document suite. Refer to [TDD-0-Master.md](TDD-0-Master.md) for architectural decisions and cross-module integration. Refer to [TDD-2-Genesis.md](TDD-2-Genesis.md) for LLM inference and RAG integration details.*
