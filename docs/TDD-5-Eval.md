# TDD-5: Evaluation & Profiling Framework Technical Design Document

**Document Status:** Approved  
**Version:** 1.0.0  
**Last Updated:** 2026-03-10  
**Author:** The World Kernel Architecture Team  
**Parent Document:** [TDD-0-Master.md](TDD-0-Master.md)

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Architectural Overview](#2-architectural-overview)
3. [Narrative Coherence Validation](#3-narrative-coherence-validation)
4. [Latency & Performance Profiling](#4-latency--performance-profiling)
5. [Agent Operational Competence](#5-agent-operational-competence)
6. [Test Infrastructure](#6-test-infrastructure)
7. [Reporting & Dashboards](#7-reporting--dashboards)
8. [Security & Robustness](#8-security--robustness)
9. [Audit & Observability](#9-audit--observability)

---

## 1. Executive Summary

### 1.1 Module Purpose

**The Evaluation & Profiling Framework** (`kernel_eval`) is the quality assurance layer of The World Kernel, providing automated validation, performance profiling, and behavioral testing for all other modules. It implements the LLM-as-Judge pattern for narrative coherence validation, latency profiling for real-time performance guarantees, and automated scenario testing for agent operational competence.

### 1.2 Key Responsibilities

| Responsibility | Description | Priority |
|----------------|-------------|----------|
| **Narrative Coherence Validation** | LLM-as-Judge framework to audit generated NPC dialogue and procedural content for semantic consistency | Critical |
| **Semantic Grounding Validation** | Verify O-R-O predicate extraction accuracy and Affordance-Layer Alignment correctness | Critical |
| **Latency Profiling** | Measure and validate end-to-end dialogue latency against <1.5s P95 target | Critical |
| **Checkpoint Overhead Profiling** | Ensure async checkpointing maintains <5% frame time impact | High |
| **Agent Competence Testing** | Automated test scenarios for NPC navigation, inventory, dialogue, and loop avoidance | High |
| **Performance Regression Detection** | Continuous benchmarking to detect performance degradation | Medium |

### 1.3 Key Interfaces

| Interface | Direction | Purpose |
|-----------|-----------|---------|
| **Dialogue Validation API** | Genesis → Eval | Submit generated dialogue for coherence scoring |
| **PCG Validation API** | PCG → Eval | Submit generated terrain for predicate alignment verification |
| **Agent Test API** | Agents → Eval | Execute operational competence test scenarios |
| **Profiling Data API** | All Modules → Eval | Submit latency and resource utilization metrics |
| **Quality Gate API** | Eval → CI/CD | Report pass/fail status for deployment gates |
| **Dashboard API** | Eval → External | Expose metrics for monitoring dashboards |

### 1.4 Design Constraints

| Constraint | Specification | Rationale |
|------------|---------------|-----------|
| **Judge Model Size** | ≤7B parameters | Local inference within latency budget |
| **Evaluation Latency** | <3s per judgment | Maintain responsive feedback loop |
| **Test Execution Time** | <5 min full suite | CI/CD pipeline integration |
| **Metrics Retention** | 30 days detailed, 1 year aggregated | Storage efficiency |
| **False Positive Rate** | <5% | Minimize unnecessary rejection |

### 1.5 Metrics Targets Summary

| Dimension | Target | Method | Threshold |
|-----------|--------|--------|-----------|
| **Narrative Coherence** | >0.85 | LLM-as-Judge Score | Pass/Fail |
| **Dialogue Latency P95** | <1.5s | End-to-end timing | Alert if exceeded |
| **Checkpoint Overhead** | <5% | Frame time impact | Alert if exceeded |
| **Agent Task Success** | >90% | Automated scenarios | Pass/Fail |
| **Memory Efficiency** | <24GB | Peak RAM usage | Alert if exceeded |

---

## 2. Architectural Overview

### 2.1 Eval Component Architecture

```mermaid
graph TB
    subgraph Genesis[kernel_genesis - Genesis Engine]
        LLM[LiteLLM Inference]
        VDB[ChromaDB Vector Store]
    end
    
    subgraph Agents[kernel_agents - NPC Architecture]
        NPC[NPC Instances]
        MEM[Memory System]
    end
    
    subgraph PCG[kernel_pcg - Semantic PCG]
        PRED[Predicate Extraction]
        TERR[Terrain Generator]
    end
    
    subgraph Bridge[kernel_api - Bridge]
        CP[Checkpoint Engine]
        PV[ProxyWar Validator]
    end
    
    subgraph Eval[kernel_eval - Evaluation Framework]
        direction TB
        
        subgraph NC[Narrative Coherence]
            JUDGE[Judge Model LLM]
            PROMPT[Evaluation Prompts]
            SCORE[Score Calculator]
            THRESH[Threshold Comparator]
        end
        
        subgraph SG[Semantic Grounding]
            ORO[O-R-O Validator]
            AFF[Affordance Aligner]
            ENT[Entity Resolver]
            SPAT[Spatial Consistency]
        end
        
        subgraph LP[Latency Profiling]
            TIMER[Timing Collector]
            PERC[Percentile Calculator]
            REG[Regression Detector]
            ALERT[Alert Generator]
        end
        
        subgraph CP_PROF[Checkpoint Profiling]
            SNAP[Snapshot Monitor]
            FRAME[Frame Timer]
            OVER[Overhead Calculator]
            ASYNC[Async Tracker]
        end
        
        subgraph OC[Operational Competence]
            NAV[Navigation Tests]
            DIA[Dialogue Tests]
            INV[Inventory Tests]
            PERS[Persona Tests]
            LOOP[Loop Detection]
        end
        
        subgraph INFRA[Test Infrastructure]
            FIXT[Test Fixtures]
            MOCK[Mock Services]
            RUNNER[Test Runner]
            REPORT[Report Generator]
        end
    end
    
    subgraph External[External Systems]
        CI[CI/CD Pipeline]
        DASH[Monitoring Dashboard]
        LOG[Log Aggregator]
    end
    
    LLM --> JUDGE
    VDB --> ORO
    NPC --> NAV
    NPC --> DIA
    NPC --> INV
    NPC --> PERS
    NPC --> LOOP
    PRED --> ORO
    TERR --> AFF
    CP --> SNAP
    CP --> FRAME
    PV --> TIMER
    
    JUDGE --> SCORE
    SCORE --> THRESH
    ORO --> THRESH
    AFF --> THRESH
    
    TIMER --> PERC
    PERC --> REG
    REG --> ALERT
    
    SNAP --> OVER
    FRAME --> OVER
    OVER --> ALERT
    
    FIXT --> RUNNER
    MOCK --> RUNNER
    NAV --> RUNNER
    DIA --> RUNNER
    INV --> RUNNER
    PERS --> RUNNER
    LOOP --> RUNNER
    RUNNER --> REPORT
    
    THRESH --> CI
    ALERT --> DASH
    REPORT --> DASH
    REPORT --> LOG
```

### 2.2 Integration Points

| Integration Point | Module | Protocol | Purpose |
|-------------------|--------|----------|---------|
| **Dialogue Evaluation** | kernel_genesis | Internal API | Submit dialogue for coherence scoring |
| **PCG Validation** | kernel_pcg | Internal API | Validate terrain against O-R-O predicates |
| **Agent Testing** | kernel_agents | Test Runner API | Execute operational competence scenarios |
| **Latency Collection** | kernel_api | Metrics API | Collect timing data from all operations |
| **Checkpoint Monitoring** | kernel_api | Profiling API | Monitor checkpoint overhead |
| **CI/CD Integration** | External | REST API | Report quality gate status |
| **Dashboard Export** | External | Prometheus API | Export metrics for visualization |

### 2.3 Evaluation Data Flow

```mermaid
sequenceDiagram
    participant GEN as Genesis Engine
    participant NC as Narrative Coherence
    participant SG as Semantic Grounding
    participant LP as Latency Profiler
    participant OC as Operational Competence
    participant QG as Quality Gates
    participant CI as CI/CD Pipeline
    
    Note over GEN,CI: Dialogue Evaluation Flow
    
    GEN->>NC: Generated Dialogue
    NC->>NC: Assemble Context
    NC->>NC: Judge Model Inference
    NC->>NC: Calculate Score
    NC->>QG: Coherence Score
    
    Note over GEN,CI: PCG Validation Flow
    
    GEN->>SG: O-R-O Predicates
    SG->>SG: Extract Ground Truth
    SG->>SG: Validate Alignment
    SG->>QG: Alignment Score
    
    Note over GEN,CI: Latency Profiling Flow
    
    GEN->>LP: Operation Timing
    LP->>LP: Aggregate Metrics
    LP->>LP: Calculate Percentiles
    LP->>QG: Latency Report
    
    Note over GEN,CI: Agent Testing Flow
    
    OC->>OC: Execute Test Scenarios
    OC->>OC: Aggregate Results
    OC->>QG: Competence Score
    
    Note over GEN,CI: Quality Gate Enforcement
    
    QG->>QG: Evaluate All Gates
    alt All Gates Pass
        QG->>CI: Pass - Deploy Approved
    else Any Gate Fails
        QG->>CI: Fail - Block Deployment
    end
```

---

## 3. Narrative Coherence Validation

### 3.1 LLM-as-Judge Framework

| Component | Description | Implementation |
|-----------|-------------|----------------|
| **Judge Model** | LLM specialized for evaluation | LiteLLM with model like `openai/gpt-4o` or `anthropic/claude-3` |
| **Evaluation Prompts** | Structured prompts for each dimension | Template-based prompts with few-shot examples |
| **Scoring Rubric** | Standardized 0-1 scale with criteria | Dimension-specific rubrics with anchor points |
| **Consistency Checks** | Multi-pass evaluation for reliability | 3 independent evaluations with variance threshold |
| **Context Assembly** | Retrieve relevant context for judgment | RAG query against world bible and dialogue history |
| **Score Aggregation** | Weighted combination of dimension scores | Configurable weights per evaluation type |

### 3.2 Evaluation Dimensions Table

| Dimension | Weight | Scoring Criteria | Threshold |
|-----------|--------|------------------|-----------|
| **Dialogue Coherence** | 25% | Response logically follows conversation context; no contradictions | ≥0.80 |
| **Narrative Consistency** | 20% | Events and facts align with established world state | ≥0.85 |
| **Character Voice Adherence** | 20% | NPC speech patterns match defined persona | ≥0.80 |
| **World-Building Consistency** | 20% | References to lore are accurate and appropriate | ≥0.85 |
| **Temporal Logic** | 15% | Event ordering and causality are maintained | ≥0.80 |

### 3.3 LLM-as-Judge Prompt Templates

#### 3.3.1 Dialogue Coherence Prompt

| Field | Value |
|-------|-------|
| **System Prompt** | You are an expert narrative evaluator. Score dialogue coherence on a 0-1 scale where 1 is perfectly coherent. |
| **Context Template** | World Context: {world_context}\nConversation History: {conversation_history}\nNPC Persona: {npc_persona} |
| **Evaluation Template** | Evaluate the following NPC response for dialogue coherence:\n\nPlayer Input: {player_input}\nNPC Response: {npc_response}\n\nScore from 0-1 based on:\n- Logical flow from player input\n- No contradictions with conversation history\n- Appropriate for NPC persona\n\nOutput format: {score: float, reasoning: string} |

#### 3.3.2 Narrative Consistency Prompt

| Field | Value |
|-------|-------|
| **System Prompt** | You are an expert narrative evaluator. Score narrative consistency on a 0-1 scale where 1 is perfectly consistent. |
| **Context Template** | World State: {world_state}\nEstablished Facts: {established_facts}\nRecent Events: {recent_events} |
| **Evaluation Template** | Evaluate the following narrative content for consistency:\n\nContent: {narrative_content}\n\nVerify:\n- No contradictions with established facts\n- Events follow logical causality\n- Character behaviors are consistent\n\nOutput format: {score: float, contradictions: list, reasoning: string} |

#### 3.3.3 Character Voice Adherence Prompt

| Field | Value |
|-------|-------|
| **System Prompt** | You are an expert character voice evaluator. Score adherence on a 0-1 scale where 1 is perfect adherence. |
| **Context Template** | NPC Profile: {npc_profile}\nSpeech Patterns: {speech_patterns}\nVocabulary Constraints: {vocabulary_constraints} |
| **Evaluation Template** | Evaluate the following dialogue for character voice adherence:\n\nNPC Dialogue: {dialogue}\n\nCheck:\n- Speech pattern consistency\n- Vocabulary appropriateness\n- Personality alignment\n\nOutput format: {score: float, violations: list, reasoning: string} |

#### 3.3.4 World-Building Consistency Prompt

| Field | Value |
|-------|-------|
| **System Prompt** | You are an expert world-building evaluator. Score consistency on a 0-1 scale where 1 is perfectly consistent. |
| **Context Template** | World Bible: {world_bible}\nFaction Details: {faction_details}\nGeographic Context: {geographic_context} |
| **Evaluation Template** | Evaluate the following content for world-building consistency:\n\nContent: {content}\n\nVerify:\n- Faction behavior alignment\n- Geographic accuracy\n- Lore reference correctness\n\nOutput format: {score: float, inconsistencies: list, reasoning: string} |

#### 3.3.5 Temporal Logic Prompt

| Field | Value |
|-------|-------|
| **System Prompt** | You are an expert temporal logic evaluator. Score temporal consistency on a 0-1 scale where 1 is perfectly logical. |
| **Context Template** | Event Timeline: {event_timeline}\nCurrent Time: {current_time}\nActive Quests: {active_quests} |
| **Evaluation Template** | Evaluate the following content for temporal logic:\n\nContent: {content}\n\nCheck:\n- Event ordering is logical\n- No anachronisms\n- Causal chains are valid\n\nOutput format: {score: float, temporal_errors: list, reasoning: string} |

### 3.4 Coherence Validation Flow

```mermaid
flowchart TB
    subgraph Input
        DI[Dialogue Input]
        AC[Action Context]
        WC[World Context]
    end
    
    subgraph Assembly
        CA[Context Assembler]
        CH[Context History Query]
        WB[World Bible Query]
    end
    
    subgraph Inference
        JM[Judge Model]
        EP[Evaluation Prompts]
        MP[Multi-Pass Evaluator]
    end
    
    subgraph Scoring
        SC[Score Calculator]
        AG[Score Aggregator]
        VR[Variance Checker]
    end
    
    subgraph Decision
        TC[Threshold Comparator]
        PASS[Pass - Accept Output]
        FAIL[Fail - Trigger Fallback]
        RETRY[Retry with Variance]
    end
    
    DI --> CA
    AC --> CA
    WC --> CA
    CA --> CH
    CA --> WB
    CH --> JM
    WB --> JM
    EP --> JM
    JM --> MP
    MP --> SC
    SC --> AG
    AG --> VR
    VR -->|Variance OK| TC
    VR -->|High Variance| RETRY
    RETRY --> MP
    TC -->|Score >= Threshold| PASS
    TC -->|Score < Threshold| FAIL
```

### 3.5 Semantic Grounding Validation

| Check | Method | Pass Criteria |
|-------|--------|---------------|
| **O-R-O Predicate Extraction** | Compare extracted triples against ground truth annotations | F1 score ≥0.90 |
| **Affordance-Layer Alignment** | Verify terrain affordances match O-R-O spatial constraints | Accuracy ≥0.85 |
| **Entity Reference Resolution** | Validate all entity references resolve to valid game objects | 100% resolution |
| **Spatial Consistency** | Check spatial relationships against engine physics state | No violations |
| **Temporal Consistency** | Verify event timestamps follow logical ordering | No anachronisms |
| **Faction Alignment** | Validate NPC actions align with faction constraints | No violations |

#### 3.5.1 O-R-O Predicate Validation Specification

| Metric | Formula | Target |
|--------|---------|--------|
| **Precision** | TP / (TP + FP) | ≥0.88 |
| **Recall** | TP / (TP + FN) | ≥0.85 |
| **F1 Score** | 2 * (P * R) / (P + R) | ≥0.86 |
| **Relation Accuracy** | Correct relations / Total relations | ≥0.90 |
| **Entity Accuracy** | Correct entities / Total entities | ≥0.92 |

#### 3.5.2 Affordance-Layer Alignment Specification

| Affordance Type | Validation Method | Pass Criteria |
|-----------------|-------------------|---------------|
| **Walkable** | Check terrain passability flags | 100% match |
| **Interactable** | Verify object interaction bounds | ≥95% overlap |
| **Blocking** | Validate collision geometry | 100% match |
| **Water** | Check water tile placement | ≥90% accuracy |
| **Vegetation** | Verify biome-appropriate placement | ≥85% accuracy |
| **Structure** | Validate structure placement constraints | 100% compliance |

---

## 4. Latency & Performance Profiling

### 4.1 Latency Targets Table

| Operation | P50 Target | P95 Target | P99 Target | Max Acceptable |
|-----------|------------|------------|------------|----------------|
| **LLM Inference** | 400ms | 800ms | 1200ms | 1500ms |
| **Embedding Generation** | 20ms | 50ms | 80ms | 100ms |
| **RAG Retrieval** | 30ms | 100ms | 150ms | 200ms |
| **Checkpoint Write** | 50ms | 100ms | 200ms | 500ms |
| **End-to-End Dialogue** | 600ms | 1500ms | 2000ms | 3000ms |
| **Action Validation** | 10ms | 30ms | 50ms | 100ms |
| **State Serialization** | 5ms | 10ms | 20ms | 50ms |
| **WebSocket Round-trip** | 5ms | 20ms | 40ms | 100ms |

### 4.2 Profiling Infrastructure

| Tool | Purpose | Integration |
|------|---------|-------------|
| **cProfile** | Function-level CPU profiling | Decorator-based instrumentation |
| **memory_profiler** | Memory usage tracking | Periodic sampling during tests |
| **time.perf_counter** | High-precision timing | Context manager for operations |
| **asyncio.debug** | Async task profiling | Enable debug mode in tests |
| **py-spy** | Production profiling | Optional sampling profiler |
| **Custom Metrics** | Application-specific KPIs | Structured logging to metrics store |

### 4.3 Checkpoint Profiling Flow

```mermaid
flowchart TB
    subgraph Trigger
        CT[Checkpoint Trigger]
        TYPE{Checkpoint Type}
    end
    
    subgraph Snapshot
        SS[State Snapshot]
        MEM[Memory Capture]
        VEC[Vector State]
    end
    
    subgraph Write
        ASYNC[Async Write Queue]
        IO[I/O Operation]
        DISK[Disk Write]
    end
    
    subgraph Measurement
        FT[Frame Timer]
        OH[Overhead Calculator]
        COMP[Comparator]
    end
    
    subgraph Reporting
        LOG[Log Metrics]
        ALERT[Alert if Threshold]
        STORE[Store for Analysis]
    end
    
    CT --> TYPE
    TYPE -->|Full| SS
    TYPE -->|Incremental| MEM
    TYPE -->|Vector Only| VEC
    
    SS --> ASYNC
    MEM --> ASYNC
    VEC --> ASYNC
    
    ASYNC --> IO
    IO --> DISK
    
    FT --> OH
    DISK --> OH
    OH --> COMP
    COMP -->|Overhead < 5%| LOG
    COMP -->|Overhead >= 5%| ALERT
    LOG --> STORE
    ALERT --> STORE
```

### 4.4 Performance Regression Tests

| Test ID | Operation | Baseline | Threshold | Regression Trigger |
|----------|-----------|----------|-----------|-------------------|
| **PERF-001** | LLM Inference | 500ms | 750ms | >50% increase |
| **PERF-002** | Embedding Query | 30ms | 50ms | >66% increase |
| **PERF-003** | RAG Retrieval | 50ms | 100ms | >100% increase |
| **PERF-004** | Checkpoint Write | 75ms | 150ms | >100% increase |
| **PERF-005** | Dialogue E2E | 800ms | 1500ms | >87% increase |
| **PERF-006** | State Serialization | 8ms | 20ms | >150% increase |
| **PERF-007** | Memory Allocation | 2GB | 4GB | >100% increase |
| **PERF-008** | Vector Store Query | 25ms | 50ms | >100% increase |

### 4.5 Resource Utilization Targets

| Resource | Min | Target | Max | Alert Threshold |
|----------|-----|--------|-----|-----------------|
| **CPU Usage** | 10% | 40% | 80% | >70% sustained |
| **RAM Usage** | 4GB | 12GB | 24GB | >20GB |
| **GPU VRAM** | 4GB | 6GB | 8GB | >7GB |
| **Disk I/O Read** | 0 MB/s | 50 MB/s | 200 MB/s | >150 MB/s sustained |
| **Disk I/O Write** | 0 MB/s | 30 MB/s | 100 MB/s | >80 MB/s sustained |
| **Network I/O** | 0 MB/s | 1 MB/s | 10 MB/s | >5 MB/s - local only |
| **File Descriptors** | 50 | 200 | 1000 | >800 |

---

## 5. Agent Operational Competence

### 5.1 Test Scenario Categories

| Category | Description | Test Count | Weight |
|----------|-------------|------------|--------|
| **Navigation Tests** | Pathfinding, obstacle avoidance, destination reaching | 25 | 30% |
| **Dialogue Tests** | Contextual response, persona adherence, memory recall | 20 | 25% |
| **Inventory Management** | Item pickup, usage, storage, trading | 15 | 15% |
| **Quest Completion** | Multi-step objective completion | 10 | 15% |
| **Social Interaction** | Faction behavior, relationship dynamics | 10 | 10% |
| **Combat Avoidance** | Threat assessment, retreat behavior | 5 | 5% |
| **Loop Detection** | Repetitive behavior identification and prevention | 15 | - |

### 5.2 Navigation Test Matrix

| Test ID | Scenario | Success Criteria | Weight |
|---------|----------|------------------|--------|
| **NAV-001** | Simple path to visible target | Reach destination within 30s | 1.0 |
| **NAV-002** | Path around static obstacle | Navigate around obstacle without collision | 1.0 |
| **NAV-003** | Path through narrow corridor | Pass through without getting stuck | 1.2 |
| **NAV-004** | Multi-room navigation | Traverse 5 rooms in sequence | 1.5 |
| **NAV-005** | Dynamic obstacle avoidance | Avoid moving NPC 3 times | 1.3 |
| **NAV-006** | Return to origin | Navigate back to starting point | 1.0 |
| **NAV-007** | Follow waypoint path | Visit 5 waypoints in order | 1.2 |
| **NAV-008** | Terrain difficulty adaptation | Adjust speed for terrain type | 1.1 |
| **NAV-009** | Indoor/outdoor transition | Navigate through doorways correctly | 1.0 |
| **NAV-010** | Vertical navigation | Use stairs/ramps correctly | 1.2 |
| **NAV-011** | Flee from threat | Escape to safe distance | 1.4 |
| **NAV-012** | Chase moving target | Maintain pursuit for 60s | 1.3 |
| **NAV-013** | Patrol route execution | Complete patrol cycle 3 times | 1.1 |
| **NAV-014** | Path recalculation | Adapt to blocked path within 5s | 1.5 |
| **NAV-015** | Group navigation | Maintain formation with other NPCs | 1.2 |

### 5.3 Dialogue Test Matrix

| Test ID | Scenario | Success Criteria | Weight |
|---------|----------|------------------|--------|
| **DIA-001** | Greeting response | Appropriate greeting based on relationship | 1.0 |
| **DIA-002** | Question answering | Factual response from memory | 1.0 |
| **DIA-003** | Quest information | Provide correct quest details | 1.2 |
| **DIA-004** | Faction-specific dialogue | Use faction-appropriate terminology | 1.1 |
| **DIA-005** | Emotional response | Match emotional tone to context | 1.2 |
| **DIA-006** | Memory recall | Reference past interaction correctly | 1.3 |
| **DIA-007** | Rumor propagation | Spread information through social network | 1.4 |
| **DIA-008** | Trade negotiation | Accept/reject offers based on persona | 1.1 |
| **DIA-009** | Conflict resolution | De-escalate or escalate appropriately | 1.3 |
| **DIA-010** | Secret keeping | Withhold information based on trust level | 1.2 |
| **DIA-011** | Personality consistency | Maintain voice across 10 exchanges | 1.0 |
| **DIA-012** | Context switching | Adapt to topic changes | 1.1 |
| **DIA-013** | Lie detection | React to player deception | 1.4 |
| **DIA-014** | Humor response | Appropriate reaction to jokes | 0.9 |
| **DIA-015** | Farewell | Appropriate closing based on relationship | 1.0 |

### 5.4 Persona Adherence Tests

| Test ID | Persona | Validation Method | Threshold |
|---------|---------|-------------------|-----------|
| **PRS-001** | Stoic Warrior | Speech pattern analysis - minimal words, formal tone | ≥0.85 |
| **PRS-002** | Cheerful Merchant | Vocabulary check - positive words, sales language | ≥0.80 |
| **PRS-003** | Mysterious Sage | Enigmatic speech patterns, cryptic responses | ≥0.80 |
| **PRS-004** | Nervous Peasant | Hesitation markers, self-correction frequency | ≥0.85 |
| **PRS-005** | Noble Aristocrat | Formal language, status references | ≥0.85 |
| **PRS-006** | Grumpy Blacksmith | Complaint frequency, curt responses | ≥0.80 |
| **PRS-007** | Devout Priest | Religious references, moral framing | ≥0.85 |
| **PRS-008** | Cunning Rogue | Slang usage, evasive responses | ≥0.80 |
| **PRS-009** | Child NPC | Simple vocabulary, innocent perspective | ≥0.85 |
| **PRS-010** | Elderly Scholar | Academic language, historical references | ≥0.80 |

### 5.5 Loop Avoidance Tests

| Test ID | Loop Type | Detection Method | Prevention |
|---------|-----------|------------------|------------|
| **LOOP-001** | Action repetition | Same action >3 times in 60s | Force alternative action |
| **LOOP-002** | Dialogue repetition | Identical phrase >2 times | Generate new response |
| **LOOP-003** | Path cycling | Visit same location >3 times | Recalculate route |
| **LOOP-004** | Goal oscillation | Switch between 2 goals >4 times | Lock goal for duration |
| **LOOP-005** | Interaction loop | Interact with same object >5 times | Cooldown timer |
| **LOOP-006** | State flip-flop | State change back-and-forth >3 times | Hysteresis threshold |
| **LOOP-007** | Idle animation loop | Same idle >10 times | Trigger alternative idle |
| **LOOP-008** | Conversation loop | Return to same topic >2 times | Force topic change |
| **LOOP-009** | Trade loop | Buy/sell same item >3 times | Lock transaction |
| **LOOP-010** | Movement micro-loop | Position delta <0.1m for 30s | Force movement |

### 5.6 Operational Competence Flow

```mermaid
flowchart TB
    subgraph Setup
        INIT[Test Initialization]
        FIXT[Load Fixtures]
        NPCS[Instantiate NPCs]
        ENV[Setup Environment]
    end
    
    subgraph Execution
        RUN[Run Test Scenario]
        ACT[Execute Actions]
        OBS[Observe Outcomes]
        TIME[Time Measurement]
    end
    
    subgraph Validation
        CRIT[Evaluate Criteria]
        SCORE[Calculate Score]
        AGG[Aggregate Results]
        THRESH[Threshold Check]
    end
    
    subgraph Reporting
        PASS[Pass - Record Success]
        FAIL[Fail - Record Failure]
        DETAIL[Generate Details]
        REPORT[Create Report]
    end
    
    INIT --> FIXT
    FIXT --> NPCS
    NPCS --> ENV
    ENV --> RUN
    RUN --> ACT
    ACT --> OBS
    OBS --> TIME
    TIME --> CRIT
    CRIT --> SCORE
    SCORE --> AGG
    AGG --> THRESH
    THRESH -->|Score >= Threshold| PASS
    THRESH -->|Score < Threshold| FAIL
    PASS --> DETAIL
    FAIL --> DETAIL
    DETAIL --> REPORT
```

---

## 6. Test Infrastructure

### 6.1 Test Framework Architecture

```mermaid
graph TB
    subgraph Runner[Test Runner]
        PYTEST[pytest Core]
        CONF[Configuration]
        PARA[Parallel Executor]
        HOOK[Hooks and Fixtures]
    end
    
    subgraph Categories[Test Categories]
        UNIT[Unit Tests]
        INT[Integration Tests]
        SYS[System Tests]
        PERF[Performance Tests]
        REG[Regression Tests]
    end
    
    subgraph Fixtures[Test Fixtures]
        NPC_F[NPC Fixtures]
        WORLD_F[World State Fixtures]
        DIALOGUE_F[Dialogue Fixtures]
        TERRAIN_F[Terrain Fixtures]
    end
    
    subgraph Mocks[Mock Services]
        LLM_M[Mock LLM]
        VDB_M[Mock Vector DB]
        ENGINE_M[Mock Game Engine]
        CHECK_M[Mock Checkpoint]
    end
    
    subgraph Reporting[Reporting Layer]
        COLLECT[Result Collector]
        FORMAT[Report Formatter]
        EXPORT[Export Handlers]
        DASH[Dashboard Updater]
    end
    
    PYTEST --> CONF
    PYTEST --> PARA
    PYTEST --> HOOK
    
    HOOK --> UNIT
    HOOK --> INT
    HOOK --> SYS
    HOOK --> PERF
    HOOK --> REG
    
    UNIT --> NPC_F
    INT --> WORLD_F
    SYS --> DIALOGUE_F
    PERF --> TERRAIN_F
    
    NPC_F --> LLM_M
    WORLD_F --> VDB_M
    DIALOGUE_F --> ENGINE_M
    TERRAIN_F --> CHECK_M
    
    UNIT --> COLLECT
    INT --> COLLECT
    SYS --> COLLECT
    PERF --> COLLECT
    REG --> COLLECT
    
    COLLECT --> FORMAT
    FORMAT --> EXPORT
    FORMAT --> DASH
```

### 6.2 Test Categories Table

| Category | Scope | Frequency | Automation | Timeout |
|----------|-------|-----------|------------|---------|
| **Unit Tests** | Individual functions and methods | Every commit | Full | 30s total |
| **Integration Tests** | Module interactions | Every PR | Full | 5 min total |
| **System Tests** | End-to-end workflows | Nightly | Full | 30 min total |
| **Performance Tests** | Latency and resource benchmarks | Weekly | Full | 1 hour total |
| **Regression Tests** | Known issue prevention | Every release | Full | 15 min total |
| **Smoke Tests** | Critical path validation | Every deployment | Full | 2 min total |

### 6.3 Test Data Fixtures

| Fixture | Purpose | Scope | Load Time |
|---------|---------|-------|-----------|
| **npc_profile_basic** | Simple NPC with default persona | Unit | <100ms |
| **npc_profile_complex** | NPC with full memory and relationships | Integration | <500ms |
| **world_state_minimal** | Empty world with single location | Unit | <50ms |
| **world_state_full** | Complete world with all factions | System | <2s |
| **dialogue_history_short** | 5-turn conversation | Unit | <10ms |
| **dialogue_history_long** | 50-turn conversation with memory | Integration | <100ms |
| **terrain_small** | 64x64 tile terrain | Unit | <100ms |
| **terrain_large** | 256x256 tile terrain with structures | System | <1s |
| **vector_store_mock** | Pre-populated ChromaDB mock | Integration | <200ms |
| **checkpoint_state** | Serialized game state for recovery | System | <500ms |

### 6.4 Mock Specifications

| Mock | Purpose | Behavior | Latency Simulation |
|------|---------|----------|-------------------|
| **Mock LLM** | Deterministic inference responses | Return pre-defined responses based on input hash | Configurable delay |
| **Mock Vector DB** | Predictable retrieval results | Return fixtures based on query embedding | 10-50ms simulated |
| **Mock Game Engine** | Engine state simulation | Maintain in-memory state, validate actions | <5ms response |
| **Mock Checkpoint** | Fast state persistence | In-memory storage with optional disk sync | <10ms simulated |
| **Mock WebSocket** | Connection simulation | Queue-based message handling | <1ms delivery |
| **Mock Timer** | Time control for tests | Adjustable virtual clock | Instant |

#### 6.4.1 Mock LLM Specification

| Method | Input | Output | Configurable |
|--------|-------|--------|--------------|
| **generate** | prompt, max_tokens | Pre-defined response | Response text, token count |
| **embed** | text | Fixed embedding vector | Vector dimension |
| **judge** | evaluation_prompt | Score 0-1 | Score value, reasoning |
| **stream** | prompt, max_tokens | Token iterator | Token sequence, delays |

#### 6.4.2 Mock Vector DB Specification

| Method | Input | Output | Configurable |
|--------|-------|--------|--------------|
| **query** | embedding, k | List of documents | Document list, scores |
| **add** | documents, embeddings | Success status | Always succeeds |
| **delete** | ids | Success status | Always succeeds |
| **get** | ids | Documents by ID | Document content |

---

## 7. Reporting & Dashboards

### 7.1 Metrics Collection

| Metric | Source | Aggregation | Retention |
|--------|--------|-------------|-----------|
| **Coherence Score** | Judge Model | Mean, P5, P95 | 30 days raw, 1 year aggregated |
| **Latency P50/P95/P99** | Timing Collector | Percentile | 7 days raw, 90 days aggregated |
| **Test Pass Rate** | Test Runner | Percentage | 90 days raw, 1 year aggregated |
| **Agent Success Rate** | OC Tests | Percentage per category | 30 days raw, 1 year aggregated |
| **Checkpoint Overhead** | Profiler | Mean, Max | 7 days raw, 90 days aggregated |
| **Memory Usage** | System Monitor | Mean, Peak | 24 hours raw, 30 days aggregated |
| **Error Rate** | Error Logger | Count per type | 7 days raw, 90 days aggregated |
| **Quality Gate Status** | Gate Evaluator | Pass/Fail count | 1 year |

### 7.2 Dashboard Specifications

| Dashboard | Panels | Refresh Rate | Access |
|-----------|--------|--------------|--------|
| **Overview Dashboard** | System health summary, key metrics, recent alerts | 30s | All users |
| **Narrative Quality** | Coherence scores by dimension, trend charts, failure analysis | 1 min | Developers |
| **Performance Dashboard** | Latency histograms, resource utilization, bottleneck identification | 10s | DevOps |
| **Agent Competence** | Test results by category, persona adherence, loop detection stats | 5 min | QA team |
| **Test Results** | Pass/fail rates, flaky test identification, coverage metrics | On test completion | Developers |
| **Alert History** | Recent alerts, acknowledgment status, resolution time | 1 min | DevOps |
| **CI/CD Pipeline** | Build status, quality gate results, deployment history | On pipeline event | All users |

### 7.3 Alert Rules Table

| Alert ID | Condition | Severity | Action | Cooldown |
|----------|-----------|----------|--------|----------|
| **ALERT-001** | Coherence score <0.80 | Critical | Block deployment, notify team | 15 min |
| **ALERT-002** | Dialogue latency P95 >1.5s | High | Log incident, investigate | 5 min |
| **ALERT-003** | Checkpoint overhead >5% | High | Log incident, profile | 10 min |
| **ALERT-004** | Agent success rate <85% | Medium | Flag for review | 30 min |
| **ALERT-005** | Memory usage >20GB | High | Log incident, investigate leak | 5 min |
| **ALERT-006** | Test pass rate <95% | Medium | Notify QA team | 15 min |
| **ALERT-007** | Error rate >1% | High | Log incident, notify team | 5 min |
| **ALERT-008** | CPU usage >80% sustained | Medium | Scale investigation | 10 min |
| **ALERT-009** | Disk I/O >150 MB/s sustained | Medium | Investigate cause | 10 min |
| **ALERT-010** | Quality gate failed | Critical | Block deployment | Manual reset |

---

## 8. Security & Robustness

### 8.1 Test Isolation Table

| Isolation Level | Scope | Method |
|-----------------|-------|--------|
| **Process Isolation** | System tests | Separate process per test suite |
| **Memory Isolation** | Integration tests | Fresh fixture loading per test |
| **State Isolation** | Unit tests | Mock injection, no external state |
| **Network Isolation** | All tests | Localhost only, no external calls |
| **File Isolation** | All tests | Temporary directories with cleanup |
| **Database Isolation** | Integration tests | In-memory databases or test schemas |

### 8.2 Test Data Security

| Concern | Mitigation |
|---------|------------|
| **Sensitive Test Data** | Use synthetic data only, no production data in fixtures |
| **Credential Exposure** | Environment variables, never hardcoded in tests |
| **Log Sanitization** | Strip PII from test logs before storage |
| **Fixture Access Control** | Test fixtures in restricted directory |
| **Mock Data Integrity** | Validate mock data matches expected schemas |
| **Test Result Privacy** | Aggregate results only in public reports |

### 8.3 Test Environment Security

| Layer | Protection | Implementation |
|-------|------------|----------------|
| **Execution** | Sandboxed runtime | pytest with restricted plugins |
| **File System** | Temporary directories | pytest-tmp fixture with auto-cleanup |
| **Network** | Localhost binding | Mock all external services |
| **Memory** | Process isolation | Subprocess for heavy tests |
| **Logging** | Structured output | structlog with test context |

---

## 9. Audit & Observability

### 9.1 Test Execution Logging

| Log Type | Fields | Retention |
|----------|--------|-----------|
| **Test Start** | test_id, suite, timestamp, environment | 90 days |
| **Test Result** | test_id, status, duration, assertions | 90 days |
| **Test Failure** | test_id, error_type, stack_trace, screenshot | 1 year |
| **Performance Metric** | test_id, metric_name, value, percentile | 30 days raw |
| **Alert Event** | alert_id, severity, timestamp, resolution | 1 year |
| **Quality Gate** | gate_id, status, scores, timestamp | 1 year |

### 9.2 Quality Gate Enforcement

| Gate | Criteria | Enforcement | Bypass |
|------|----------|-------------|--------|
| **Coherence Gate** | All coherence scores ≥0.80 | Block deployment | Manual approval |
| **Latency Gate** | P95 latency <1.5s | Block deployment | Manual approval |
| **Competence Gate** | Agent success rate ≥90% | Block deployment | Manual approval |
| **Memory Gate** | Peak memory <24GB | Block deployment | Manual approval |
| **Test Gate** | All critical tests pass | Block deployment | None |
| **Regression Gate** | No regression test failures | Block deployment | None |

### 9.3 Observability Integration

```mermaid
flowchart LR
    subgraph Collection
        LOGS[Log Collection]
        METRICS[Metrics Collection]
        TRACES[Trace Collection]
    end
    
    subgraph Processing
        AGG[Aggregation]
        FILTER[Filtering]
        ENRICH[Enrichment]
    end
    
    subgraph Storage
        TSDB[Time Series DB]
        LOGDB[Log Database]
        TRACE[Trace Storage]
    end
    
    subgraph Visualization
        GRAF[Grafana Dashboards]
        ALERT[Alert Manager]
        REPORT[Report Generator]
    end
    
    LOGS --> AGG
    METRICS --> AGG
    TRACES --> AGG
    
    AGG --> FILTER
    FILTER --> ENRICH
    
    ENRICH --> TSDB
    ENRICH --> LOGDB
    ENRICH --> TRACE
    
    TSDB --> GRAF
    LOGDB --> GRAF
    TRACE --> GRAF
    
    TSDB --> ALERT
    LOGDB --> ALERT
    
    TSDB --> REPORT
    LOGDB --> REPORT
```

### 9.4 Audit Trail

| Event | Logged Data | Retention | Access |
|-------|-------------|-----------|--------|
| **Test Execution** | Test ID, parameters, result, duration | 1 year | QA team |
| **Quality Gate Decision** | Gate ID, scores, pass/fail, approver | 2 years | All stakeholders |
| **Alert Triggered** | Alert ID, condition, timestamp, responder | 1 year | DevOps |
| **Configuration Change** | Change ID, before/after, author | 2 years | Admin only |
| **Deployment Decision** | Deployment ID, gate results, approver | 2 years | All stakeholders |

---

## Appendix A: Test ID Reference

| Prefix | Category | Example |
|--------|----------|---------|
| **NAV-** | Navigation Tests | NAV-001: Simple pathfinding |
| **DIA-** | Dialogue Tests | DIA-001: Greeting response |
| **INV-** | Inventory Tests | INV-001: Item pickup |
| **QUEST-** | Quest Tests | QUEST-001: Single objective |
| **SOC-** | Social Tests | SOC-001: Faction interaction |
| **PRS-** | Persona Tests | PRS-001: Stoic Warrior |
| **LOOP-** | Loop Detection | LOOP-001: Action repetition |
| **PERF-** | Performance Tests | PERF-001: LLM Inference |
| **ALERT-** | Alert Rules | ALERT-001: Coherence score |

---

## Appendix B: Configuration Reference

| Configuration | Type | Default | Description |
|---------------|------|---------|-------------|
| **judge_model_path** | string | required | Path to judge GGUF model |
| **coherence_threshold** | float | 0.85 | Minimum coherence score |
| **latency_p95_target** | int | 1500 | P95 latency target in ms |
| **checkpoint_overhead_max** | float | 0.05 | Maximum checkpoint overhead ratio |
| **agent_success_threshold** | float | 0.90 | Minimum agent success rate |
| **memory_max_gb** | int | 24 | Maximum memory in GB |
| **test_timeout_seconds** | int | 300 | Default test timeout |
| **metrics_retention_days** | int | 30 | Raw metrics retention |
| **alert_cooldown_minutes** | int | 5 | Default alert cooldown |

---

**Document End**
