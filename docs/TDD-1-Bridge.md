# TDD-1: The Bridge - API & State Management Technical Design Document

**Document Status:** Approved  
**Version:** 1.0.0  
**Last Updated:** 2026-03-10  
**Author:** The World Kernel Architecture Team  
**Parent Document:** [TDD-0-Master.md](TDD-0-Master.md)

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Architectural Overview](#2-architectural-overview)
3. [Data & Interface Specifications](#3-data--interface-specifications)
4. [Behavior & Execution Logic](#4-behavior--execution-logic)
5. [Security & Robustness](#5-security--robustness)
6. [Audit & Observability](#6-audit--observability)

---

## 1. Executive Summary

### 1.1 Module Purpose

**The Bridge** (`kernel_api`) is the communication backbone of The World Kernel, serving as the critical intermediary between the game engine (Godot) and the semantic intelligence layer. It implements the ProxyWar orchestration pattern, ensuring that LLM-generated actions are validated against physical game rules before execution.

### 1.2 Key Responsibilities

| Responsibility | Description | Priority |
|----------------|-------------|----------|
| **Communication Gateway** | REST API and WebSocket server for bidirectional game engine communication | Critical |
| **State Serialization** | Transform engine state into structured JSON via modular State Providers | Critical |
| **Action Validation** | ProxyWar middleware validates LLM intents against physical constraints | Critical |
| **Async Checkpointing** | Non-blocking state persistence using DataStates-LLM patterns | High |
| **Error Resilience** | Graceful fallback handling for malformed LLM outputs | High |

### 1.3 Key Interfaces

| Interface | Direction | Purpose |
|-----------|-----------|---------|
| **REST API** | Game Engine ↔ Bridge | Synchronous state queries and action submissions |
| **WebSocket** | Game Engine ↔ Bridge | Real-time state updates and streaming responses |
| **State Providers** | Bridge → Internal | Serialized game state for LLM consumption |
| **ProxyWar Validator** | Bridge ↔ Game Engine | Action validation against physical rules |
| **Checkpoint Engine** | Bridge → Storage | Async state persistence |

### 1.4 Design Constraints

| Constraint | Specification | Rationale |
|------------|---------------|-----------|
| **Latency Target** | <1.5s dialogue response | Real-time gameplay requirement |
| **Non-Blocking I/O** | asyncio-based operations | Prevent frame rate degradation |
| **Offline Operation** | Zero external dependencies | Local-first architecture |
| **Type Safety** | Pydantic v2 validation | Schema enforcement and serialization |

---

## 2. Architectural Overview

### 2.1 Bridge Component Architecture

```mermaid
graph TB
    subgraph GameEngine[Game Engine - Godot]
        GE[Physical Truth Authority]
        GE --> Physics[Physics Engine]
        GE --> Rendering[Rendering Engine]
        GE --> GameState[Game State]
    end

    subgraph Bridge[kernel_api - The Bridge]
        direction TB
        
        subgraph APILayer[API Layer]
            REST[REST Endpoints]
            WS[WebSocket Handler]
            MW[Middleware Stack]
        end
        
        subgraph StateLayer[State Layer]
            SP[State Providers]
            PS[Pydantic Schemas]
            SS[State Serializer]
        end
        
        subgraph ValidationLayer[Validation Layer]
            PV[ProxyWar Validator]
            VR[Validation Rules]
            FB[Fallback Handler]
        end
        
        subgraph PersistenceLayer[Persistence Layer]
            CP[Async Checkpointing]
            IO[Async I/O Engine]
            CS[Checkpoint Storage]
        end
    end

    subgraph InternalServices[Internal Services]
        GEN[kernel_genesis]
        AGT[kernel_agents]
        VDB[Vector Store]
    end

    GE <-->|HTTP/WS| REST
    GE <-->|WebSocket| WS
    REST --> MW
    WS --> MW
    MW --> SP
    SP --> PS
    PS --> SS
    SS --> GEN
    
    MW --> PV
    PV --> VR
    PV <-->|Validation API| GE
    PV --> FB
    
    SP --> CP
    CP --> IO
    IO --> CS
    CP --> VDB
    
    GEN --> AGT
    AGT --> PV
```

### 2.2 Data Flow Architecture

```mermaid
sequenceDiagram
    participant GE as Game Engine
    participant REST as REST API
    participant SP as State Providers
    participant PV as ProxyWar Validator
    participant GEN as Genesis Engine
    participant CP as Checkpoint Engine
    participant VDB as Vector Store

    Note over GE,VDB: State Query Flow
    
    GE->>REST: GET /api/v1/state/entity_id
    REST->>SP: Serialize State Request
    SP->>GE: Request Current State
    GE-->>SP: Raw State Data
    SP->>SP: Pydantic Serialization
    SP-->>REST: JSON Response
    REST-->>GE: HTTP 200 + State JSON

    Note over GE,VDB: Action Submission Flow
    
    GE->>REST: POST /api/v1/action
    REST->>PV: Validate Intent
    PV->>GE: Physical Validation Request
    GE-->>PV: Validation Result
    alt Action Valid
        PV-->>REST: Approved
        REST->>GEN: Process Action
        GEN-->>REST: Action Result
        REST-->>GE: HTTP 200 + Result
    else Action Invalid
        PV-->>REST: Rejected
        REST-->>GE: HTTP 400 + Fallback
    end

    Note over GE,VDB: Checkpoint Flow
    
    GE->>REST: POST /api/v1/checkpoint
    REST->>CP: Initiate Async Checkpoint
    CP->>SP: Collect State Shards
    SP-->>CP: State Fragments
    CP->>IO: Background Write Task
    IO->>VDB: Async Vector Persist
    IO->>CS: Async State Persist
    CP-->>REST: Checkpoint ID
    REST-->>GE: HTTP 202 Accepted
```

### 2.3 Component Responsibilities

| Component | Primary Function | Dependencies |
|-----------|-----------------|--------------|
| **REST Endpoints** | Handle synchronous HTTP requests | State Providers, ProxyWar Validator |
| **WebSocket Handler** | Manage real-time bidirectional communication | State Providers, Event Dispatcher |
| **Middleware Stack** | Request preprocessing and error handling | All downstream components |
| **State Providers** | Serialize engine state to structured JSON | Pydantic Schemas |
| **ProxyWar Validator** | Validate LLM intents against physical rules | Validation Rules, Game Engine API |
| **Async Checkpointing** | Non-blocking state persistence | Async I/O Engine, Vector Store |

---

## 3. Data & Interface Specifications

### 3.1 REST API Endpoints

| Endpoint | Method | Purpose | Request Schema | Response Schema |
|----------|--------|---------|----------------|-----------------|
| `POST /api/v1/dialogue` | POST | Generate NPC dialogue response | DialogueRequest | DialogueResponse |
| `POST /api/v1/action` | POST | Submit action intent for validation | ActionRequest | ActionResponse |
| `GET /api/v1/state/{entity_id}` | GET | Retrieve current entity state | None | EntityStateResponse |
| `POST /api/v1/checkpoint` | POST | Trigger manual checkpoint | CheckpointRequest | CheckpointResponse |
| `GET /api/v1/health` | GET | Health check endpoint | None | HealthResponse |

#### 3.1.1 Endpoint Detail: POST /api/v1/dialogue

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| **Request Body** | | | |
| npc_id | string | Yes | Unique NPC identifier |
| player_input | string | Yes | Player dialogue input |
| context | WorldContext | No | Additional world context |
| **Response Body** | | | |
| dialogue | string | - | Generated dialogue text |
| tokens_generated | integer | - | Number of tokens generated |
| latency_ms | integer | - | Generation latency in milliseconds |
| fallback_used | boolean | - | Whether fallback was triggered |

#### 3.1.2 Endpoint Detail: POST /api/v1/action

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| **Request Body** | | | |
| intent | LLMIntent | Yes | Action intent from LLM |
| entity_id | string | Yes | Acting entity identifier |
| timestamp | string | Yes | ISO 8601 timestamp |
| **Response Body** | | | |
| status | string | - | success, failure, or rejection |
| validation_result | ValidationResult | - | Detailed validation outcome |
| fallback_action | FallbackAction | conditional | Fallback if rejected |
| execution_id | string | - | Unique execution identifier |

#### 3.1.3 Endpoint Detail: GET /api/v1/state/{entity_id}

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| **Path Parameters** | | | |
| entity_id | string | Yes | Entity identifier |
| **Query Parameters** | | | |
| include_inventory | boolean | No | Include inventory state - default true |
| include_visible | boolean | No | Include visible entities - default true |
| **Response Body** | | | |
| entity_id | string | - | Entity identifier |
| position | PlayerPosition | - | Current position data |
| inventory | InventoryState | conditional | Inventory if requested |
| visible_entities | VisibleEntities | conditional | Visible entities if requested |
| timestamp | string | - | State timestamp ISO 8601 |

#### 3.1.4 Endpoint Detail: POST /api/v1/checkpoint

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| **Request Body** | | | |
| checkpoint_type | string | Yes | full, incremental, or state_only |
| entities | array | No | Specific entities to checkpoint |
| metadata | object | No | Additional checkpoint metadata |
| **Response Body** | | | |
| checkpoint_id | string | - | Unique checkpoint identifier |
| status | string | - | pending, completed, or failed |
| estimated_size_bytes | integer | - | Estimated checkpoint size |
| created_at | string | - | Creation timestamp ISO 8601 |

#### 3.1.5 Endpoint Detail: GET /api/v1/health

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| **Response Body** | | | |
| status | string | - | healthy, degraded, or unhealthy |
| version | string | - | API version string |
| uptime_seconds | integer | - | Server uptime in seconds |
| components | object | - | Component health status map |
| latency_ms | integer | - | Response latency in milliseconds |

---

### 3.2 WebSocket Events

| Event | Direction | Payload Schema | Purpose |
|-------|-----------|----------------|---------|
| `state_update` | Server → Client | StateUpdatePayload | Real-time state synchronization |
| `dialogue_stream` | Server → Client | DialogueStreamPayload | Streaming dialogue tokens |
| `action_validated` | Server → Client | ActionValidatedPayload | ProxyWar validation result |
| `checkpoint_complete` | Server → Client | CheckpointCompletePayload | Checkpoint completion notification |
| `error` | Server → Client | ErrorPayload | Error notification |
| `ping` | Client → Server | PingPayload | Connection keepalive |
| `pong` | Server → Client | PongPayload | Keepalive response |

#### 3.2.1 Event Detail: state_update

| Field | Type | Description |
|-------|------|-------------|
| event | string | Event name - state_update |
| entity_id | string | Updated entity identifier |
| state_type | string | Type of state change |
| delta | object | State change delta |
| timestamp | string | ISO 8601 timestamp |
| sequence | integer | Sequence number for ordering |

#### 3.2.2 Event Detail: dialogue_stream

| Field | Type | Description |
|-------|------|-------------|
| event | string | Event name - dialogue_stream |
| npc_id | string | NPC identifier |
| token | string | Single dialogue token |
| is_final | boolean | Final token flag |
| token_index | integer | Token position in stream |
| dialogue_id | string | Dialogue session identifier |

#### 3.2.3 Event Detail: action_validated

| Field | Type | Description |
|-------|------|-------------|
| event | string | Event name - action_validated |
| execution_id | string | Execution identifier |
| status | string | approved, rejected, or failed |
| validation_result | ValidationResult | Detailed validation outcome |
| fallback_applied | boolean | Whether fallback was applied |
| timestamp | string | ISO 8601 timestamp |

---

### 3.3 State Provider Pydantic Models

#### 3.3.1 PlayerPosition Model

| Field | Type | Required | Constraints | Description |
|-------|------|----------|--------------|-------------|
| x | float | Yes | min: -1000000, max: 1000000 | World X coordinate |
| y | float | Yes | min: -1000000, max: 1000000 | World Y coordinate |
| z | float | Yes | min: -1000000, max: 1000000 | World Z coordinate |
| rotation | float | Yes | min: 0, max: 360 | Heading in degrees |
| zone_id | string | Yes | max_length: 64 | Zone/region identifier |
| timestamp | string | Yes | ISO 8601 format | Position capture time |
| velocity_x | float | No | min: -1000, max: 1000 | X velocity component |
| velocity_y | float | No | min: -1000, max: 1000 | Y velocity component |
| velocity_z | float | No | min: -1000, max: 1000 | Z velocity component |
| is_grounded | boolean | No | - | Ground contact flag |

```python
# Pydantic Model Specification
class PlayerPosition(BaseModel):
    x: float = Field(..., ge=-1000000, le=1000000)
    y: float = Field(..., ge=-1000000, le=1000000)
    z: float = Field(..., ge=-1000000, le=1000000)
    rotation: float = Field(..., ge=0, le=360)
    zone_id: str = Field(..., max_length=64)
    timestamp: datetime
    velocity_x: float | None = Field(None, ge=-1000, le=1000)
    velocity_y: float | None = Field(None, ge=-1000, le=1000)
    velocity_z: float | None = Field(None, ge=-1000, le=1000)
    is_grounded: bool | None = None
```

#### 3.3.2 VisibleEntities Model

| Field | Type | Required | Constraints | Description |
|-------|------|----------|--------------|-------------|
| entities | List[EntitySnapshot] | Yes | min_length: 0 | List of visible entities |
| visibility_mask | integer | Yes | - | Bitmask for visibility flags |
| max_range | float | No | min: 0, max: 1000 | Maximum visibility range |
| timestamp | string | Yes | ISO 8601 format | Snapshot capture time |

**EntitySnapshot Submodel:**

| Field | Type | Required | Constraints | Description |
|-------|------|----------|--------------|-------------|
| entity_id | string | Yes | max_length: 64 | Entity identifier |
| entity_type | string | Yes | enum: npc, item, obstacle, player | Entity classification |
| position | Position3D | Yes | - | Entity position |
| distance | float | Yes | min: 0 | Distance from player |
| is_interactable | boolean | Yes | - | Interaction availability |
| metadata | dict | No | - | Additional entity data |

#### 3.3.3 InventoryState Model

| Field | Type | Required | Constraints | Description |
|-------|------|----------|--------------|-------------|
| items | List[Item] | Yes | - | List of inventory items |
| capacity | integer | Yes | min: 0, max: 1000 | Maximum item slots |
| weight | float | Yes | min: 0 | Current weight |
| max_weight | float | Yes | min: 0 | Maximum carry weight |
| gold | integer | No | min: 0 | Currency amount |
| timestamp | string | Yes | ISO 8601 format | State capture time |

**Item Submodel:**

| Field | Type | Required | Constraints | Description |
|-------|------|----------|--------------|-------------|
| item_id | string | Yes | max_length: 64 | Item identifier |
| name | string | Yes | max_length: 128 | Display name |
| quantity | integer | Yes | min: 1 | Stack count |
| weight | float | Yes | min: 0 | Item weight |
| rarity | string | No | enum: common, uncommon, rare, legendary | Item rarity |
| slot | integer | No | min: 0 | Inventory slot index |
| metadata | dict | No | - | Additional item properties |

#### 3.3.4 WorldContext Model

| Field | Type | Required | Constraints | Description |
|-------|------|----------|--------------|-------------|
| time_of_day | float | Yes | min: 0, max: 24 | Game time in hours |
| weather | string | Yes | enum: clear, cloudy, rain, storm, snow | Weather state |
| season | string | No | enum: spring, summer, autumn, winter | Current season |
| active_quests | List[QuestRef] | Yes | - | Active quest references |
| faction_standings | dict | No | - | Faction reputation map |
| recent_events | List[EventRef] | No | max_length: 10 | Recent game events |
| timestamp | string | Yes | ISO 8601 format | Context capture time |

**QuestRef Submodel:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| quest_id | string | Yes | Quest identifier |
| stage | integer | Yes | Current quest stage |
| name | string | Yes | Quest display name |

#### 3.3.5 LLMIntent Model

| Field | Type | Required | Constraints | Description |
|-------|------|----------|--------------|-------------|
| action_type | string | Yes | enum: move, interact, speak, attack, use_item, craft | Action classification |
| target | string | No | max_length: 64 | Target entity or location |
| parameters | dict | No | - | Action-specific parameters |
| confidence | float | Yes | min: 0, max: 1 | LLM confidence score |
| reasoning | string | No | max_length: 500 | LLM reasoning trace |
| priority | integer | No | min: 1, max: 10 | Action priority |
| timestamp | string | Yes | ISO 8601 format | Intent generation time |

**Action-Specific Parameters:**

| Action Type | Parameter | Type | Description |
|-------------|-----------|------|-------------|
| move | destination | Position3D | Target position |
| move | path_preference | string | preferred path type |
| interact | interaction_type | string | Type of interaction |
| speak | dialogue | string | Dialogue content |
| attack | attack_type | string | Type of attack |
| use_item | item_id | string | Item to use |
| craft | recipe_id | string | Crafting recipe |

---

### 3.4 Constants & Enumerations

#### 3.4.1 HTTP Status Codes

| Constant | Value | Purpose |
|----------|-------|---------|
| HTTP_200_OK | 200 | Successful request |
| HTTP_201_CREATED | 201 | Resource created successfully |
| HTTP_202_ACCEPTED | 202 | Request accepted for processing |
| HTTP_400_BAD_REQUEST | 400 | Invalid request format |
| HTTP_401_UNAUTHORIZED | 401 | Authentication required |
| HTTP_403_FORBIDDEN | 403 | Action not permitted |
| HTTP_404_NOT_FOUND | 404 | Resource not found |
| HTTP_409_CONFLICT | 409 | State conflict |
| HTTP_422_UNPROCESSABLE | 422 | Validation failure |
| HTTP_429_TOO_MANY_REQUESTS | 429 | Rate limit exceeded |
| HTTP_500_INTERNAL_ERROR | 500 | Internal server error |
| HTTP_503_SERVICE_UNAVAILABLE | 503 | Service temporarily unavailable |

#### 3.4.2 WebSocket Message Types

| Constant | Value | Purpose |
|----------|-------|---------|
| WS_STATE_UPDATE | state_update | State synchronization message |
| WS_DIALOGUE_STREAM | dialogue_stream | Streaming dialogue token |
| WS_ACTION_VALIDATED | action_validated | Validation result message |
| WS_CHECKPOINT_COMPLETE | checkpoint_complete | Checkpoint notification |
| WS_ERROR | error | Error notification |
| WS_PING | ping | Connection keepalive ping |
| WS_PONG | pong | Keepalive response |

#### 3.4.3 Validation Result Codes

| Constant | Value | Purpose |
|----------|-------|---------|
| VALIDATION_SUCCESS | success | Action validated successfully |
| VALIDATION_FAILURE | failure | Action failed validation |
| VALIDATION_REJECTION | rejection | Action rejected by engine |
| VALIDATION_TIMEOUT | timeout | Validation request timed out |
| VALIDATION_ERROR | error | Validation system error |
| VALIDATION_FALLBACK | fallback | Fallback action applied |

#### 3.4.4 Error Codes

| Constant | Value | Purpose |
|----------|-------|---------|
| ERR_JSON_DECODE | E001 | JSON parsing failure |
| ERR_SCHEMA_VALIDATION | E002 | Pydantic schema validation failure |
| ERR_ENGINE_CONNECTION | E003 | Game engine connection failure |
| ERR_ENGINE_TIMEOUT | E004 | Engine request timeout |
| ERR_LLM_INFERENCE | E005 | LLM inference failure |
| ERR_CHECKPOINT_FAILED | E006 | Checkpoint operation failure |
| ERR_RATE_LIMIT | E007 | Rate limit exceeded |
| ERR_INVALID_ENTITY | E008 | Entity not found |
| ERR_INVALID_ACTION | E009 | Action type not recognized |
| ERR_STATE_MISMATCH | E010 | State version conflict |

#### 3.4.5 Checkpoint Types

| Constant | Value | Purpose |
|----------|-------|---------|
| CHECKPOINT_FULL | full | Complete state checkpoint |
| CHECKPOINT_INCREMENTAL | incremental | Delta checkpoint |
| CHECKPOINT_STATE_ONLY | state_only | Game state only |
| CHECKPOINT_VECTOR_ONLY | vector_only | Vector store only |

---

## 4. Behavior & Execution Logic

### 4.1 ProxyWar Validation Flow

```mermaid
sequenceDiagram
    participant LLM as LLM Agent
    participant PV as ProxyWar Validator
    participant VR as Validation Rules
    participant GE as Game Engine
    participant FB as Fallback Handler
    participant LOG as Audit Log

    Note over LLM,LOG: ProxyWar Validation Sequence
    
    LLM->>PV: Generate Intent
    PV->>PV: Parse LLMIntent
    PV->>VR: Load Constraint Rules
    
    loop For Each Constraint Rule
        PV->>VR: Get Rule Definition
        VR-->>PV: Rule Logic
        PV->>GE: Validation Request
        GE->>GE: Check Physical State
        GE-->>PV: Rule Result
    end
    
    alt All Rules Pass
        PV->>LOG: Log Validation Success
        PV-->>LLM: Return Success
        PV->>GE: Execute Action
        GE-->>PV: Execution Result
        PV-->>LLM: Return Result
    else Rules Fail
        PV->>LOG: Log Validation Failure
        PV->>FB: Request Fallback
        FB->>FB: Select Fallback Action
        FB-->>PV: Return Fallback
        PV-->>LLM: Return Failure + Fallback
    else Engine Rejection
        PV->>LOG: Log Engine Rejection
        PV->>FB: Request Fallback
        FB-->>PV: Return Fallback
        PV-->>LLM: Return Rejection + Fallback
    else Timeout
        PV->>LOG: Log Timeout
        PV->>FB: Request Fallback
        FB-->>PV: Return Fallback
        PV-->>LLM: Return Timeout + Fallback
    end
```

### 4.2 ProxyWar Constraint Rules

| Rule ID | Constraint | Validation Logic | Failure Action |
|---------|------------|------------------|----------------|
| RULE-001 | Spatial Bounds | Check if target position is within world boundaries | Return rejection with boundary coordinates |
| RULE-002 | Collision Detection | Verify path is not blocked by obstacles | Return failure with obstacle position |
| RULE-003 | Resource Availability | Confirm required items/resources exist in inventory | Return failure with missing items list |
| RULE-004 | Action Cooldown | Check if action is on cooldown for entity | Return failure with remaining cooldown time |
| RULE-005 | Permission Check | Verify entity has permission for action in zone | Return rejection with permission requirements |
| RULE-006 | Line of Sight | Confirm target is visible from entity position | Return failure with visibility data |
| RULE-007 | Distance Constraint | Verify target is within action range | Return failure with distance calculation |
| RULE-008 | State Prerequisite | Check required state conditions are met | Return failure with unmet conditions |
| RULE-009 | Faction Standing | Verify faction allows interaction | Return rejection with faction requirements |
| RULE-010 | Inventory Capacity | Confirm inventory has space for items | Return failure with capacity data |

#### 4.2.1 Rule Validation Request Schema

| Field | Type | Description |
|-------|------|-------------|
| rule_id | string | Rule identifier |
| entity_id | string | Acting entity |
| action_type | string | Action being validated |
| parameters | dict | Action parameters |
| context | dict | Current game context |

#### 4.2.2 Rule Validation Response Schema

| Field | Type | Description |
|-------|------|-------------|
| rule_id | string | Rule identifier |
| result | string | pass, fail, or rejection |
| reason | string | Failure reason if applicable |
| data | dict | Additional validation data |
| fallback_hint | string | Suggested fallback action |

### 4.3 Async Checkpointing Flow

```mermaid
flowchart TB
    subgraph Trigger[Checkpoint Trigger]
        REQ[Checkpoint Request]
        TIMER[Auto-Save Timer]
        EVENT[Game Event]
    end

    subgraph Coordinator[Checkpoint Coordinator]
        AGG[State Aggregator]
        QUEUE[Task Queue]
        PRIOR[Priority Manager]
    end

    subgraph Collection[State Collection]
        SP1[Player State]
        SP2[World State]
        SP3[Vector State]
        SP4[Dialogue State]
    end

    subgraph AsyncIO[Async I/O Engine]
        BG[Background Task]
        THREAD[asyncio.to_thread]
        AIO[aiofiles Write]
    end

    subgraph Storage[Storage Layer]
        VDB[Vector DB Persist]
        FS[File System Write]
        META[Metadata Index]
    end

    subgraph Completion[Completion Handler]
        CB[Callback Queue]
        NOTIFY[WebSocket Notify]
        LOG[Audit Log]
    end

    REQ --> AGG
    TIMER --> AGG
    EVENT --> AGG
    
    AGG --> QUEUE
    QUEUE --> PRIOR
    
    PRIOR --> SP1
    PRIOR --> SP2
    PRIOR --> SP3
    PRIOR --> SP4
    
    SP1 --> BG
    SP2 --> BG
    SP3 --> BG
    SP4 --> BG
    
    BG --> THREAD
    THREAD --> AIO
    
    AIO --> VDB
    AIO --> FS
    AIO --> META
    
    VDB --> CB
    FS --> CB
    META --> CB
    
    CB --> NOTIFY
    CB --> LOG
```

### 4.4 Checkpoint Data Structure

| Field | Type | Description |
|-------|------|-------------|
| checkpoint_id | string | Unique checkpoint identifier UUID v4 |
| checkpoint_type | string | full, incremental, or state_only |
| created_at | string | ISO 8601 creation timestamp |
| game_state | GameState | Serialized game state |
| vector_state | VectorState | Vector store state reference |
| metadata | CheckpointMetadata | Checkpoint metadata |
| checksum | string | SHA-256 checksum for integrity |
| size_bytes | integer | Total checkpoint size |
| version | string | Checkpoint format version |

**GameState Substructure:**

| Field | Type | Description |
|-------|------|-------------|
| entities | dict | Entity ID to state mapping |
| world | WorldContext | World context snapshot |
| quests | dict | Quest state mapping |
| timestamp | string | State capture timestamp |

**CheckpointMetadata Substructure:**

| Field | Type | Description |
|-------|------|-------------|
| trigger | string | manual, auto, or event |
| game_version | string | Game version string |
| kernel_version | string | Kernel version string |
| duration_ms | integer | Checkpoint duration |
| compression | string | Compression algorithm used |

### 4.5 asyncio Checkpointing Strategy

#### 4.5.1 io_uring Pattern Simulation

The Bridge simulates kernel-accelerated I/O patterns using Python 3.13 asyncio capabilities:

| io_uring Feature | Python asyncio Equivalent | Implementation |
|------------------|---------------------------|----------------|
| Submission Queue | asyncio.Queue | Task queue for I/O operations |
| Completion Queue | asyncio.Future | Future-based completion notification |
| Non-blocking I/O | asyncio.to_thread | Offload blocking operations |
| Batched Submission | asyncio.gather | Concurrent operation batching |
| Event-driven Completion | Callback/Future | Completion callbacks |

#### 4.5.2 Async I/O Implementation Strategy

| Strategy | Purpose | Implementation |
|----------|---------|----------------|
| `asyncio.to_thread()` | Offload blocking file I/O | Wrap synchronous writes in thread pool |
| `aiofiles` | Async file operations | Non-blocking file reads/writes |
| `asyncio.create_task()` | Background checkpoint | Fire-and-forget checkpoint initiation |
| `asyncio.Queue` | Operation batching | Queue multiple state fragments |
| `asyncio.gather()` | Concurrent writes | Parallel persistence operations |

#### 4.5.3 Checkpoint Performance Targets

| Metric | Target | Measurement |
|--------|--------|-------------|
| Checkpoint Initiation | <50ms | Time to return checkpoint ID |
| State Serialization | <10ms | Python object to JSON |
| Background Write | <500ms | Total write completion |
| Frame Impact | <5% | FPS degradation during checkpoint |
| Memory Overhead | <100MB | Additional memory during checkpoint |

---

## 5. Security & Robustness

### 5.1 Exception Fallback Matrix

| Exception Type | Context | Fallback Action | User Message |
|----------------|---------|-----------------|--------------|
| JSONDecodeError | LLM output parsing | Use pre-scripted dialogue | The NPC seems lost in thought. |
| ValidationError | Pydantic schema | Use default values | The action could not be understood. |
| TimeoutError | Engine validation | Use cached state | The world seems unresponsive. |
| ConnectionError | Engine connection | Queue for retry | Connection lost, retrying... |
| InferenceError | LLM inference | Use fallback response | The NPC has nothing to say. |
| CheckpointError | State persistence | Retry with backoff | Save failed, retrying... |
| RateLimitError | API rate limit | Queue request | Too many requests, please wait. |
| EntityNotFoundError | Entity lookup | Return null state | Entity not found. |
| StateConflictError | State version | Force refresh | State conflict, refreshing... |
| PermissionError | Action permission | Log and reject | You cannot do that here. |

#### 5.1.1 Fallback Response Templates

| Fallback Type | Template | Variables |
|---------------|----------|-----------|
| Dialogue | {npc_name} pauses, considering your words. | npc_name |
| Action | The action was interrupted. | - |
| Movement | The path seems blocked. | - |
| Interaction | You cannot interact with that right now. | - |
| Combat | The attack misses. | - |
| Crafting | The materials slip from your hands. | - |

### 5.2 Rate Limiting

| Endpoint | Rate Limit | Burst | Strategy |
|----------|------------|-------|----------|
| POST /api/v1/dialogue | 10/second | 20 | Token bucket |
| POST /api/v1/action | 30/second | 50 | Token bucket |
| GET /api/v1/state/{id} | 100/second | 150 | Sliding window |
| POST /api/v1/checkpoint | 1/minute | 3 | Fixed window |
| GET /api/v1/health | Unlimited | - | None |
| WebSocket events | 100/second | 200 | Token bucket |

#### 5.2.1 Rate Limit Headers

| Header | Description |
|--------|-------------|
| X-RateLimit-Limit | Maximum requests per window |
| X-RateLimit-Remaining | Remaining requests in window |
| X-RateLimit-Reset | Unix timestamp when limit resets |
| X-RateLimit-Retry-After | Seconds until retry allowed |

### 5.3 Input Validation Rules

| Field | Validation | Sanitization |
|-------|------------|--------------|
| entity_id | Regex: ^[a-zA-Z0-9_-]{1,64}$ | Trim, lowercase |
| npc_id | Regex: ^[a-zA-Z0-9_-]{1,64}$ | Trim, lowercase |
| player_input | Length: 1-2000, no control chars | Strip HTML, escape JSON |
| action_type | Enum: move, interact, speak, attack, use_item, craft | Trim, lowercase |
| target | Regex: ^[a-zA-Z0-9_-]{1,64}$ or Position3D | Trim |
| parameters | Dict with max 20 keys, max depth 5 | Recursive sanitize |
| confidence | Float range: 0.0-1.0 | Clamp to range |
| timestamp | ISO 8601 format | Parse and validate |

#### 5.3.1 Sanitization Functions

| Function | Input | Output |
|----------|-------|--------|
| sanitize_string | Raw string | HTML-stripped, JSON-safe string |
| sanitize_position | Position dict | Validated Position3D |
| sanitize_dict | Raw dict | Recursively sanitized dict |
| sanitize_id | Raw ID string | Validated entity ID |
| sanitize_json | Raw JSON string | Parsed and validated JSON |

---

## 6. Audit & Observability

### 6.1 Structured Log Templates

#### 6.1.1 Request/Response Logging

| Field | Type | Description |
|-------|------|-------------|
| timestamp | string | ISO 8601 timestamp |
| level | string | DEBUG, INFO, WARNING, ERROR |
| request_id | string | Unique request identifier |
| method | string | HTTP method |
| endpoint | string | Request endpoint |
| status_code | integer | HTTP status code |
| latency_ms | integer | Request latency |
| client_ip | string | Client IP address |
| user_agent | string | Client user agent |

**Log Format:**
```json
{
  "timestamp": "2026-03-10T18:00:00.000Z",
  "level": "INFO",
  "request_id": "req_abc123",
  "method": "POST",
  "endpoint": "/api/v1/action",
  "status_code": 200,
  "latency_ms": 45,
  "client_ip": "127.0.0.1",
  "user_agent": "Godot/4.2"
}
```

#### 6.1.2 Validation Event Logging

| Field | Type | Description |
|-------|------|-------------|
| timestamp | string | ISO 8601 timestamp |
| level | string | INFO, WARNING, ERROR |
| event_type | string | validation_event |
| entity_id | string | Acting entity |
| action_type | string | Action being validated |
| rule_id | string | Rule identifier |
| result | string | success, failure, rejection |
| reason | string | Failure reason if applicable |
| fallback_used | boolean | Whether fallback was applied |

#### 6.1.3 Checkpoint Operation Logging

| Field | Type | Description |
|-------|------|-------------|
| timestamp | string | ISO 8601 timestamp |
| level | string | INFO, WARNING, ERROR |
| event_type | string | checkpoint_event |
| checkpoint_id | string | Checkpoint identifier |
| checkpoint_type | string | full, incremental, state_only |
| status | string | started, completed, failed |
| duration_ms | integer | Operation duration |
| size_bytes | integer | Checkpoint size |
| error | string | Error message if failed |

#### 6.1.4 Error Condition Logging

| Field | Type | Description |
|-------|------|-------------|
| timestamp | string | ISO 8601 timestamp |
| level | string | ERROR, CRITICAL |
| event_type | string | error_event |
| error_code | string | Error code identifier |
| error_message | string | Error description |
| stack_trace | string | Stack trace if available |
| context | dict | Additional error context |
| request_id | string | Associated request ID |

### 6.2 Metric Specifications

| Metric | Type | Labels | Target |
|--------|------|--------|--------|
| request_latency_seconds | Histogram | endpoint, method, status | P95 < 0.5s |
| request_count_total | Counter | endpoint, method, status | - |
| validation_success_rate | Gauge | rule_id, action_type | > 0.95 |
| validation_latency_seconds | Histogram | rule_id, result | P95 < 0.1s |
| checkpoint_duration_seconds | Histogram | checkpoint_type | P95 < 0.5s |
| checkpoint_size_bytes | Histogram | checkpoint_type | - |
| checkpoint_success_rate | Gauge | checkpoint_type | > 0.99 |
| websocket_connections | Gauge | - | - |
| websocket_messages_total | Counter | direction, event_type | - |
| error_rate_total | Counter | error_type, endpoint | < 0.01 |
| llm_inference_latency | Histogram | model, action_type | P95 < 0.8s |
| state_serialization_latency | Histogram | state_type | P95 < 0.01s |

#### 6.2.1 Metric Label Definitions

| Label | Values | Description |
|-------|--------|-------------|
| endpoint | /api/v1/dialogue, /api/v1/action, etc. | API endpoint |
| method | GET, POST, PUT, DELETE | HTTP method |
| status | 2xx, 4xx, 5xx | Status code class |
| rule_id | RULE-001 through RULE-010 | Validation rule |
| action_type | move, interact, speak, attack, use_item, craft | Action classification |
| checkpoint_type | full, incremental, state_only | Checkpoint type |
| direction | inbound, outbound | WebSocket direction |
| event_type | state_update, dialogue_stream, etc. | WebSocket event |
| error_type | ERR_JSON_DECODE, ERR_SCHEMA_VALIDATION, etc. | Error classification |

#### 6.2.2 Alert Thresholds

| Alert | Condition | Severity |
|-------|-----------|----------|
| HighErrorRate | error_rate > 1% over 5m | Warning |
| CriticalErrorRate | error_rate > 5% over 1m | Critical |
| HighLatency | P95 latency > 1s over 5m | Warning |
| CriticalLatency | P95 latency > 2s over 1m | Critical |
| CheckpointFailure | checkpoint_success < 99% over 10m | Warning |
| ValidationFailure | validation_success < 90% over 5m | Warning |
| WebSocketDisconnect | connection count drops > 50% | Warning |

---

## Appendix A: Implementation Notes

### A.1 Dependency Requirements

| Package | Version | Purpose |
|---------|---------|---------|
| fastapi | >=0.115 | API framework |
| pydantic | >=2.0 | Data validation |
| asyncio | native | Async runtime |
| aiofiles | >=23.0 | Async file I/O |
| orjson | >=3.10 | Fast JSON serialization |
| structlog | >=24.0 | Structured logging |
| httpx | >=0.27 | Async HTTP client |

### A.2 Configuration Schema

| Configuration | Type | Default | Description |
|---------------|------|---------|-------------|
| API_HOST | string | 127.0.0.1 | API bind address |
| API_PORT | integer | 8000 | API port |
| WS_MAX_CONNECTIONS | integer | 10 | Max WebSocket connections |
| CHECKPOINT_INTERVAL | integer | 300 | Auto-checkpoint interval seconds |
| CHECKPOINT_DIR | string | ./checkpoints | Checkpoint directory |
| LOG_LEVEL | string | INFO | Logging level |
| RATE_LIMIT_ENABLED | boolean | true | Enable rate limiting |

### A.3 Related Documents

| Document | Description |
|----------|-------------|
| [TDD-0-Master.md](TDD-0-Master.md) | Master Technical Design Document |
| TDD-2-Genesis.md | Genesis Engine specification |
| TDD-3-Agents.md | NPC Architecture specification |
| TDD-6-Integration.md | Engine integration protocols |

---

**Document End**