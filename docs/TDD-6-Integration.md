# TDD-6: Integration Specification Technical Design Document

**Document Status:** Approved  
**Version:** 1.0.0  
**Last Updated:** 2026-03-10  
**Author:** The World Kernel Architecture Team  
**Parent Document:** [TDD-0-Master.md](TDD-0-Master.md)

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Architectural Overview](#2-architectural-overview)
3. [REST API Integration](#3-rest-api-integration)
4. [WebSocket Real-Time Events](#4-websocket-real-time-events)
5. [ProxyWar Validation Flow](#5-proxywar-validation-flow)
6. [State Provider Contracts](#6-state-provider-contracts)
7. [Fallback Mechanisms](#7-fallback-mechanisms)
8. [Godot-Specific Integration](#8-godot-specific-integration)
9. [Integration Testing](#9-integration-testing)
10. [Security & Robustness](#10-security--robustness)
11. [Audit & Observability](#11-audit--observability)

---

## 1. Executive Summary

### 1.1 Integration Purpose

The Integration Layer defines the communication protocols, data contracts, and validation flows between The World Kernel (Python backend) and the Godot Game Engine. This cross-cutting concern ensures seamless bidirectional data exchange while maintaining the core architectural principle: **the game engine is the singular source of truth for all physical and spatial data**.

### 1.2 Core Philosophy: Physical Truth Authority

| Layer | Authority | Data Ownership |
|-------|-----------|----------------|
| **Physical Layer** | Game Engine (Godot) | 3D position (x, y, z), velocity, collision, physics, rendering, animation state |
| **Semantic Layer** | World Kernel | Narrative intent, dialogue, memory, world lore, NPC decisions |
| **Orchestration Layer** | ProxyWar Validator | Rule enforcement, action validation, rejection handling |

**Key Principle:** The LLM operates exclusively on semantic state abstractions. All LLM-generated actions must be validated against physical rules by the game engine before execution.

### 1.3 Communication Patterns Overview

| Pattern | Protocol | Use Case | Latency Target |
|---------|----------|----------|----------------|
| **Synchronous Query** | REST API | State retrieval, action submission | <100ms |
| **Streaming Response** | WebSocket | Dialogue generation, real-time updates | <50ms per token |
| **Event Broadcasting** | WebSocket | State changes, notifications | <20ms |
| **Validation Round-trip** | REST + WebSocket | ProxyWar action validation | <200ms |

### 1.4 Key Integration Principles

| Principle | Description | Enforcement |
|-----------|-------------|-------------|
| **Engine Authority** | Game engine owns all physical/spatial truth | All 3D position/physics data sourced from engine (coordinates: x, y, z where y = height) |
| **Semantic Abstraction** | LLM receives only semantic state summaries | State Providers filter and transform data |
| **Validation Gate** | All LLM actions pass through ProxyWar | Mandatory validation before execution |
| **Graceful Degradation** | Fallback behaviors for all failure modes | Pre-scripted responses, cached states |
| **Offline Operation** | Zero external API dependencies | Localhost-only communication |

### 1.5 Coordinate System

The World Kernel uses a **3D coordinate system** throughout all modules for spatial representation:

| Coordinate | Description | Typical Usage |
|------------|-------------|---------------|
| **x** | Horizontal axis (east-west) | World position, movement |
| **y** | Vertical axis (height) | Elevation, flying, jumping |
| **z** | Horizontal axis (north-south) | World position, movement |

**Coordinate Representation:**
- Positions are represented as `tuple[float, float, float]` in Python code
- The [`Position3D`](../kernel_api/schemas.py) schema defines the coordinate structure
- NPC positions use `npc_position: tuple[float, float, float]` in [`planner.py`](../kernel_agents/planner.py)
- Location entities include x, y, z coordinates in [`synthesizer.py`](../kernel_genesis/synthesizer.py)

**Engine Compatibility:**
- The system is engine-agnostic and supports both 2D and 3D game engines
- For 2D engines, the y-coordinate can be ignored or used for layering
- Godot 4.x uses a right-handed coordinate system where y-axis points up

### 1.6 Document Dependencies

| Document | Integration Points |
|----------|-------------------|
| [TDD-0-Master.md](TDD-0-Master.md) | Global architecture, technology stack |
| [TDD-1-Bridge.md](TDD-1-Bridge.md) | REST endpoints, WebSocket events, State Providers, ProxyWar |
| [TDD-2-Genesis.md](TDD-2-Genesis.md) | LLM inference, context retrieval, ChromaDB |
| [TDD-3-Agents.md](TDD-3-Agents.md) | NPC decision flow, memory queries |
| [TDD-4-PCG.md](TDD-4-PCG.md) | Procedural generation triggers, terrain data |

---

## 2. Architectural Overview

### 2.1 Godot ↔ World Kernel Integration Architecture

```mermaid
graph TB
    subgraph GodotEngine[Game Engine - Godot 4.x]
        direction TB
        
        subgraph Physics[Physics Layer]
            PHY[Physics Server]
            COLL[Collision System]
            NAV[Navigation Server]
        end
        
        subgraph World[World Layer]
            TERRAIN[Terrain System]
            TILEMAP[Tilemap System]
            STRUCT[Structure Manager]
            ENT[Entity Manager]
        end
        
        subgraph Interface[Interface Layer]
            HTTP[HTTP Client]
            WS[WebSocket Client]
            SIGNAL[Signal Bus]
            RESOURCE[Resource Loader]
        end
    end
    
    subgraph WorldKernel[The World Kernel - Python Backend]
        direction TB
        
        subgraph Bridge[kernel_api - Bridge]
            REST[FastAPI Server]
            WSS[WebSocket Handler]
            SP[State Providers]
            PV[ProxyWar Validator]
            CP[Checkpoint Engine]
        end
        
        subgraph Genesis[kernel_genesis - Genesis]
            LLM[LiteLLM Inference]
            VDB[ChromaDB]
            RAG[Context Engine]
        end
        
        subgraph Agents[kernel_agents - Agents]
            NPC[NPC Engine]
            MEM[Memory Manager]
            PLAN[AP Planner]
        end
        
        subgraph PCG[kernel_pcg - PCG]
            PRED[Predicate Extractor]
            TERR[Terrain Mapper]
            AFF[Affordance Calculator]
        end
    end
    
    HTTP <-->|REST| REST
    WS <-->|WebSocket| WSS
    
    PHY --> ENT
    COLL --> ENT
    NAV --> ENT
    
    ENT --> SP
    SP --> REST
    SP --> WSS
    
    REST --> PV
    PV <-->|Validation| HTTP
    PV --> REST
    
    REST --> LLM
    LLM --> RAG
    RAG --> VDB
    
    REST --> NPC
    NPC --> MEM
    MEM --> VDB
    NPC --> PLAN
    PLAN --> PV
    
    REST --> PRED
    PRED --> TERR
    TERR --> AFF
    AFF --> WSS
    
    SIGNAL --> HTTP
    SIGNAL --> WS
    RESOURCE --> TERRAIN
```

### 2.2 Component Responsibilities Table

| Component | System | Primary Responsibility | Communication |
|-----------|--------|----------------------|---------------|
| **HTTP Client** | Godot | REST API requests to World Kernel | Outbound HTTP |
| **WebSocket Client** | Godot | Real-time bidirectional events | Bidirectional WS |
| **Signal Bus** | Godot | Internal event dispatching | Internal signals |
| **Physics Server** | Godot | Physical truth authority | Internal queries |
| **Entity Manager** | Godot | Entity state management | State Provider source |
| **FastAPI Server** | Kernel | REST endpoint handling | Inbound HTTP |
| **WebSocket Handler** | Kernel | Real-time event streaming | Bidirectional WS |
| **State Providers** | Kernel | Engine state serialization | Pull from engine |
| **ProxyWar Validator** | Kernel | Action validation orchestration | Push to engine |
| **Checkpoint Engine** | Kernel | Async state persistence | Internal I/O |

### 2.3 Data Flow Directions

| Flow | Direction | Protocol | Purpose |
|------|-----------|----------|---------|
| **State Query** | Engine → Kernel | REST GET | Retrieve entity/world state |
| **Action Submission** | Engine → Kernel | REST POST | Submit player/NPC action |
| **Dialogue Request** | Engine → Kernel | REST POST | Request NPC dialogue generation |
| **State Update** | Kernel → Engine | WebSocket | Push state changes |
| **Dialogue Stream** | Kernel → Engine | WebSocket | Stream generated dialogue |
| **Validation Request** | Kernel → Engine | REST POST | Validate action against physics |
| **Validation Response** | Engine → Kernel | REST Response | Return validation result |
| **Generation Trigger** | Engine → Kernel | REST POST | Trigger PCG generation |
| **Terrain Data** | Kernel → Engine | WebSocket | Push generated terrain |

---

## 3. REST API Integration

### 3.1 Endpoint Summary Table

| Endpoint | Method | Purpose | Direction | TDD Reference |
|----------|--------|---------|-----------|---------------|
| `POST /api/v1/dialogue/async` | POST | Submit async dialogue task | Engine → Kernel | TDD-1 §3.1.1 |
| `GET /api/v1/tasks/{task_id}` | GET | Query task status/result | Engine → Kernel | TDD-1 §3.1.2 |
| `GET /api/v1/tasks/{task_id}/stream` | GET | SSE streaming for task | Engine → Kernel | TDD-1 §3.1.3 |
| `POST /api/v1/action` | POST | Submit action intent for validation | Engine → Kernel | TDD-1 §3.1.4, TDD-1 §4.1 |
| `GET /api/v1/state/{entity_id}` | GET | Retrieve current entity state | Engine → Kernel | TDD-1 §3.1.5 |
| `POST /api/v1/checkpoint` | POST | Trigger manual checkpoint | Engine → Kernel | TDD-1 §3.1.6, TDD-1 §4.4 |
| `GET /api/v1/health` | GET | Health check endpoint | Engine → Kernel | TDD-1 §3.1.7 |
| `POST /api/v1/validation` | POST | Validate action against physics | Kernel → Engine | TDD-1 §4.2 |
| `POST /api/v1/generate/terrain` | POST | Trigger terrain generation | Engine → Kernel | TDD-4 §4 |
| `POST /api/v1/npc/instantiate` | POST | Instantiate NPC from profile | Engine → Kernel | TDD-3 §3 |
| `GET /api/v1/context/{npc_id}` | GET | Retrieve NPC context | Engine → Kernel | TDD-2 §5, TDD-3 §4 |

### 3.2 Request/Response Schemas

#### 3.2.1 Dialogue Request Schema

| Field | Type | Required | Validation | Description |
|-------|------|----------|------------|-------------|
| npc_id | string | Yes | Regex: ^[a-zA-Z0-9_-]{1,64}$ | NPC identifier |
| player_input | string | Yes | Length: 1-2000, no control chars | Player dialogue input |
| context | WorldContext | No | Valid WorldContext object | Additional world context |
| stream | boolean | No | Default: true | Enable streaming response |

| Field | Type | Description |
|-------|------|-------------|
| dialogue | string | Generated dialogue text |
| tokens_generated | integer | Number of tokens generated |
| latency_ms | integer | Generation latency in milliseconds |
| fallback_used | boolean | Whether fallback was triggered |
| dialogue_id | string | Unique dialogue session identifier |

#### 3.2.2 Action Request Schema

| Field | Type | Required | Validation | Description |
|-------|------|----------|------------|-------------|
| intent | LLMIntent | Yes | Valid LLMIntent object | Action intent from LLM |
| entity_id | string | Yes | Regex: ^[a-zA-Z0-9_-]{1,64}$ | Acting entity identifier |
| timestamp | string | Yes | ISO 8601 format | Request timestamp |

| Field | Type | Description |
|-------|------|-------------|
| status | string | success, failure, or rejection |
| validation_result | ValidationResult | Detailed validation outcome |
| fallback_action | FallbackAction | Fallback if rejected |
| execution_id | string | Unique execution identifier |

#### 3.2.3 State Query Schema

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| entity_id | string | Yes | Path parameter - entity identifier |
| include_inventory | boolean | No | Query parameter - default true |
| include_visible | boolean | No | Query parameter - default true |

| Field | Type | Description |
|-------|------|-------------|
| entity_id | string | Entity identifier |
| position | PlayerPosition | Current position data |
| inventory | InventoryState | Inventory if requested |
| visible_entities | VisibleEntities | Visible entities if requested |
| timestamp | string | State timestamp ISO 8601 |

#### 3.2.4 Validation Request Schema (Kernel → Engine)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| rule_id | string | Yes | Rule identifier from TDD-1 §4.2 |
| entity_id | string | Yes | Acting entity |
| action_type | string | Yes | Action being validated |
| parameters | dict | Yes | Action parameters |
| context | dict | No | Current game context |

| Field | Type | Description |
|-------|------|-------------|
| rule_id | string | Rule identifier |
| result | string | pass, fail, or rejection |
| reason | string | Failure reason if applicable |
| data | dict | Additional validation data |
| fallback_hint | string | Suggested fallback action |

### 3.3 Error Handling Matrix

| HTTP Code | Error Type | Cause | Recovery Action | User Message |
|-----------|------------|-------|-----------------|--------------|
| 200 | Success | Request processed successfully | None | N/A |
| 202 | Accepted | Async operation initiated | Poll for completion | Operation in progress |
| 400 | Bad Request | Invalid request format | Fix request schema | Invalid request format |
| 401 | Unauthorized | Authentication required | Provide credentials | Authentication required |
| 403 | Forbidden | Action not permitted | Check permissions | You cannot do that here |
| 404 | Not Found | Resource not found | Verify resource ID | Entity not found |
| 409 | Conflict | State version conflict | Refresh and retry | State conflict, refreshing |
| 422 | Unprocessable | Validation failure | Fix validation errors | Validation failed |
| 429 | Too Many Requests | Rate limit exceeded | Wait and retry | Too many requests, please wait |
| 500 | Internal Error | Server error | Retry with backoff | Internal error occurred |
| 503 | Service Unavailable | Service temporarily down | Retry after delay | Service temporarily unavailable |

#### 3.3.1 Error Response Schema

| Field | Type | Description |
|-------|------|-------------|
| error_code | string | Error code identifier (E001-E010) |
| error_message | string | Human-readable error description |
| details | dict | Additional error context |
| request_id | string | Associated request ID |
| timestamp | string | ISO 8601 error timestamp |
| retry_after | integer | Seconds until retry allowed (optional) |

---

## 4. WebSocket Real-Time Events

### 4.1 Event Types Table

| Event | Direction | Payload Schema | Trigger | TDD Reference |
|-------|-----------|----------------|---------|---------------|
| `state_update` | Kernel → Engine | StateUpdatePayload | Entity state change | TDD-1 §3.2.1 |
| `dialogue_stream` | Kernel → Engine | DialogueStreamPayload | Token generation | TDD-1 §3.2.2 |
| `action_validated` | Kernel → Engine | ActionValidatedPayload | Validation complete | TDD-1 §3.2.3 |
| `checkpoint_complete` | Kernel → Engine | CheckpointCompletePayload | Checkpoint finished | TDD-1 §3.2 |
| `subscribe` | Engine → Kernel | TaskSubscribePayload | Task subscription request | TDD-1 §3.2.4 |
| `subscribed` | Kernel → Engine | TaskSubscribedPayload | Subscription confirmation | TDD-1 §3.2.5 |
| `unsubscribe` | Engine → Kernel | TaskUnsubscribePayload | Task unsubscription | TDD-1 §3.2.8 |
| `task_token` | Kernel → Engine | TaskTokenPayload | Async task streaming token | TDD-1 §3.2.6 |
| `task_complete` | Kernel → Engine | TaskCompletePayload | Task completion | TDD-1 §3.2.7 |
| `terrain_generated` | Kernel → Engine | TerrainGeneratedPayload | PCG complete | TDD-4 §7 |
| `npc_state_change` | Kernel → Engine | NPCStatePayload | NPC state update | TDD-3 §4 |
| `error` | Kernel → Engine | ErrorPayload | Error condition | TDD-1 §3.2 |
| `ping` | Engine → Kernel | PingPayload | Keepalive | TDD-1 §3.2 |
| `pong` | Kernel → Engine | PongPayload | Keepalive response | TDD-1 §3.2 |

#### 4.1.1 State Update Payload

| Field | Type | Description |
|-------|------|-------------|
| event | string | Event name: state_update |
| entity_id | string | Updated entity identifier |
| state_type | string | Type of state change |
| delta | object | State change delta |
| timestamp | string | ISO 8601 timestamp |
| sequence | integer | Sequence number for ordering |

#### 4.1.2 Dialogue Stream Payload

| Field | Type | Description |
|-------|------|-------------|
| event | string | Event name: dialogue_stream |
| npc_id | string | NPC identifier |
| token | string | Single dialogue token |
| is_final | boolean | Final token flag |
| token_index | integer | Token position in stream |
| dialogue_id | string | Dialogue session identifier |

#### 4.1.3 Terrain Generated Payload

| Field | Type | Description |
|-------|------|-------------|
| event | string | Event name: terrain_generated |
| generation_id | string | Unique generation identifier |
| terrain_data | TerrainData | Serialized terrain data |
| affordance_map | AffordanceMap | Affordance bitmask data |
| structures | StructureList | Generated structure placements |
| seed | integer | Generation seed used |
| timestamp | string | ISO 8601 timestamp |

### 4.2 Connection Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Disconnected
    
    Disconnected --> Connecting: WebSocket Connect
    
    Connecting --> Authenticating: Connection Established
    Connecting --> Disconnected: Connection Failed
    
    Authenticating --> Authenticated: Auth Success
    Authenticating --> Disconnected: Auth Failed
    
    Authenticated --> Active: Session Initialized
    
    Active --> Active: Ping/Pong Heartbeat
    Active --> Streaming: Event Exchange
    Active --> Reconnecting: Connection Lost
    Active --> Disconnecting: Close Request
    
    Streaming --> Active: Event Complete
    Streaming --> Reconnecting: Connection Lost
    
    Reconnecting --> Connecting: Retry
    Reconnecting --> Disconnected: Max Retries Exceeded
    
    Disconnecting --> Disconnected: Close Complete
    
    Disconnected --> [*]
```

#### 4.2.1 Connection Establishment Sequence

```mermaid
sequenceDiagram
    participant GE as Game Engine
    participant WS as WebSocket Handler
    participant AUTH as Auth Module
    participant SESSION as Session Manager
    
    Note over GE,SESSION: Connection Establishment
    
    GE->>WS: WebSocket Connect ws://localhost:8000/ws
    WS->>WS: Accept Connection
    WS-->>GE: Connection Acknowledged
    
    GE->>WS: Auth Request with session_token
    WS->>AUTH: Validate Token
    AUTH-->>WS: Token Valid
    
    WS->>SESSION: Create Session
    SESSION-->>WS: Session ID
    
    WS-->>GE: Auth Success + Session ID
    
    Note over GE,SESSION: Heartbeat Loop
    
    loop Every 30 seconds
        GE->>WS: Ping
        WS-->>GE: Pong
    end
    
    Note over GE,SESSION: Event Streaming
    
    WS->>GE: state_update Event
    GE->>WS: Acknowledge
    
    WS->>GE: dialogue_stream Event
    GE->>WS: Acknowledge
```

#### 4.2.2 Reconnection Handling

| Scenario | Detection | Retry Strategy | Max Retries |
|----------|-----------|----------------|-------------|
| Connection Drop | WebSocket close event | Exponential backoff: 1s, 2s, 4s, 8s, 16s | 5 |
| Auth Failure | 401/403 response | Re-authenticate with fresh token | 3 |
| Heartbeat Timeout | No pong within 10s | Immediate reconnect | 3 |
| Network Error | Exception on send/receive | Exponential backoff | 5 |

### 4.3 Event Flow Diagrams

#### 4.3.1 State Update Flow

```mermaid
sequenceDiagram
    participant GE as Game Engine
    participant SP as State Provider
    participant WS as WebSocket Handler
    participant VDB as Vector Store
    
    Note over GE,VDB: State Update Flow
    
    GE->>SP: State Change Signal
    SP->>SP: Serialize State Delta
    SP->>WS: Push State Update
    
    WS->>GE: state_update Event
    GE->>GE: Apply State Change
    GE-->>WS: Acknowledge
    
    WS->>VDB: Log State Change
    VDB-->>WS: Confirm
```

#### 4.3.2 Dialogue Stream Flow

```mermaid
sequenceDiagram
    participant GE as Game Engine
    participant REST as REST API
    participant TM as TaskManager
    participant LLM as LiteLLM Engine
    participant WS as WebSocket Handler
    
    Note over GE,WS: Async Dialogue Stream Flow
    
    GE->>REST: POST /api/v1/dialogue/async
    REST->>TM: create_task
    TM-->>REST: task_id
    REST-->>GE: 202 Accepted + task_id
    
    GE->>WS: subscribe task_id
    WS-->>GE: subscribed
    
    TM->>LLM: generate_stream (async)
    
    loop Token Generation
        LLM-->>TM: token
        TM->>WS: task_token event
        WS->>GE: Display Token
    end
    
    TM->>WS: task_complete event
    WS-->>GE: Finalize dialogue
```

#### 4.3.3 Action Validation Flow

```mermaid
sequenceDiagram
    participant GE as Game Engine
    participant REST as REST API
    participant PV as ProxyWar Validator
    participant PHYS as Physics Server
    participant WS as WebSocket Handler
    
    Note over GE,WS: Action Validation Flow
    
    GE->>REST: POST /api/v1/action
    REST->>PV: Validate Intent
    
    PV->>PHYS: Validation Request
    PHYS->>PHYS: Check Physics
    PHYS-->>PV: Validation Result
    
    alt Action Valid
        PV-->>REST: Approved
        REST->>GE: Execute Action
        GE-->>REST: Execution Result
    else Action Invalid
        PV-->>REST: Rejected + Fallback
    end
    
    REST-->>GE: Action Response
    
    WS->>GE: action_validated Event
```

### 4.4 Async Task Delegation Patterns

The async task delegation pattern enables non-blocking dialogue generation by returning a task_id immediately and processing in the background. This section describes integration patterns for game engines.

#### 4.4.1 Pattern Overview

| Pattern | Protocol | Use Case | Latency Target |
|---------|----------|----------|----------------|
| **Fire-and-Forget** | REST POST | Submit task, get ID | <10ms |
| **Polling** | REST GET | Query task status | <10ms |
| **WebSocket Streaming** | WebSocket | Real-time token delivery | <50ms/token |
| **SSE Streaming** | REST GET | Optional HTTP streaming | <50ms/token |

#### 4.4.2 REST Polling Integration

```mermaid
sequenceDiagram
    participant GE as Game Engine
    participant REST as REST API
    participant TM as TaskManager
    participant DS as DialogueService
    participant LLM as LLMEngine
    
    Note over GE,LLM: Task Submission
    GE->>REST: POST /dialogue/async
    REST->>TM: create_task
    TM->>TM: Generate task_id (UUID4)
    TM->>TM: Store PENDING record
    TM->>TM: Queue background task
    TM-->>REST: task_id
    REST-->>GE: 202 Accepted + task_id
    
    Note over GE,LLM: Background Execution
    TM->>DS: _execute_task (async)
    DS->>LLM: generate with stream=True
    LLM-->>DS: tokens...
    DS->>TM: Store COMPLETED + result
    
    Note over GE,LLM: Status Polling Loop
    loop Until COMPLETED
        GE->>REST: GET /tasks/task_id
        REST->>TM: get_status
        TM-->>REST: TaskRecord
        REST-->>GE: 200 OK + status
        GE->>GE: Display progress
    end
```

**Godot Implementation Example:**
```gdscript
# Async dialogue request with polling
func request_async_dialogue(npc_id: String, player_input: String) -> void:
    var response = await _http_post("/api/v1/dialogue/async", {
        "npc_id": npc_id,
        "player_input": player_input
    })
    var task_id = response["task_id"]
    _poll_task_status(task_id)

func _poll_task_status(task_id: String) -> void:
    while true:
        var response = await _http_get("/api/v1/tasks/%s" % task_id)
        match response["status"]:
            "COMPLETED":
                _display_dialogue(response["result"])
                return
            "FAILED":
                _display_error(response["error"])
                return
            "RUNNING", "PENDING":
                await get_tree().create_timer(0.1).timeout
```

**Note:** All dialogue generation uses async delegation. The synchronous `/api/v1/dialogue` endpoint has been removed in favor of the async pattern with WebSocket streaming or REST polling.

#### 4.4.3 WebSocket Streaming Integration

```mermaid
sequenceDiagram
    participant GE as Game Engine
    participant WS as WebSocket
    participant TM as TaskManager
    participant SUB as SubscriptionManager
    participant DS as DialogueService
    participant LLM as LLMEngine
    
    Note over GE,LLM: WebSocket Connection
    GE->>WS: Connect ws://localhost:8000/ws
    WS-->>GE: Connection Accepted
    
    Note over GE,LLM: Task Submission
    GE->>REST: POST /dialogue/async
    REST->>TM: create_task
    TM-->>REST: task_id
    REST-->>GE: 202 Accepted + task_id
    
    Note over GE,LLM: WebSocket Subscription
    GE->>WS: {"event": "subscribe", "task_id": "..."}
    WS->>SUB: subscribe
    SUB-->>WS: subscribed
    WS-->>GE: {"event": "subscribed", "task_id": "..."}
    
    Note over GE,LLM: Real-time Streaming
    TM->>DS: _execute_task
    DS->>LLM: generate with stream=True
    loop Token Generation
        LLM-->>DS: token
        DS->>TM: _broadcast_token
        TM->>SUB: broadcast_token
        SUB-->>GE: task_token event
        GE->>GE: Display token immediately
    end
    DS->>TM: Store COMPLETED
    TM->>SUB: broadcast_complete
    SUB-->>GE: task_complete event
```

**Godot Implementation Example:**
```gdscript
# WebSocket streaming for async dialogue
var _websocket: WebSocketPeer

func connect_websocket() -> void:
    _websocket = WebSocketPeer.new()
    _websocket.connect_to_url("ws://localhost:8000/ws")

func subscribe_to_task(task_id: String) -> void:
    var message = JSON.stringify({
        "event": "subscribe",
        "task_id": task_id
    })
    _websocket.send(message)

func _process(delta: float) -> void:
    _websocket.poll()
    while _websocket.get_available_packet_count() > 0:
        var packet = _websocket.get_packet().get_string_from_utf8()
        var event = JSON.parse_string(packet)
        _handle_websocket_event(event)

func _handle_websocket_event(event: Dictionary) -> void:
    match event["event"]:
        "task_token":
            _display_token(event["token"])
        "task_complete":
            _finalize_dialogue(event["result"])
        "subscribed":
            print("Subscribed to task: ", event["task_id"])
```

#### 4.4.4 Dual Mode Operation

The system supports simultaneous REST polling and WebSocket streaming for the same task, allowing engines to use both channels for redundancy or different purposes:

```mermaid
sequenceDiagram
    participant GE as Game Engine
    participant REST as REST API
    participant WS as WebSocket
    participant TM as TaskManager
    participant SUB as SubscriptionManager
    
    Note over GE,SUB: Engine can use both channels
    
    GE->>REST: POST /dialogue/async
    REST->>TM: create_task
    TM-->>REST: task_id
    REST-->>GE: 202 + task_id
    
    par WebSocket Streaming (Display)
        GE->>WS: subscribe task_id
        WS->>SUB: subscribe
        WS-->>GE: subscribed
        SUB-->>GE: task_token events (display)
        SUB-->>GE: task_complete event
    and REST Polling (State Sync)
        GE->>REST: GET /tasks/task_id
        REST-->>GE: status: RUNNING
        GE->>REST: GET /tasks/task_id
        REST-->>GE: status: COMPLETED + result
    end
```

**Use Cases for Dual Mode:**
- **Display + State Sync**: WebSocket for real-time display, REST for reliable state verification
- **Fallback Strategy**: Primary WebSocket with REST fallback if connection drops
- **Progress + Result**: WebSocket for streaming progress, REST for final result retrieval

#### 4.4.5 Task Lifecycle States

| State | Description | Engine Action |
|-------|-------------|---------------|
| PENDING | Task created, waiting for execution | Display loading indicator |
| RUNNING | Task currently executing | Display streaming tokens or progress |
| COMPLETED | Task finished successfully | Display final result, clear loading |
| FAILED | Task execution failed | Display error message, offer retry |
| CANCELLED | Task was cancelled | Display cancellation notice |

#### 4.4.6 Error Handling for Async Tasks

| Error Code | HTTP Status | Condition | Engine Recovery |
|------------|-------------|-----------|-----------------|
| E101 | 404 | Task not found | Submit new task |
| E102 | 410 | Task expired | Submit new task |
| E103 | 409 | Task already completed | Use cached result |
| E104 | 503 | Queue full | Retry after delay |
| E105 | 500 | Task execution failed | Check error details, retry |
| E106 | 400 | Invalid subscription | Check task_id format |

---

## 5. ProxyWar Validation Flow

### 5.1 Validation Architecture

```mermaid
flowchart TB
    subgraph LLM[LLM Agent Layer]
        GEN[Intent Generation]
        CONF[Confidence Score]
    end
    
    subgraph Kernel[Kernel Layer]
        PARSE[Intent Parser]
        SERIAL[Intent Serializer]
        PV[ProxyWar Validator]
        RULES[Rule Engine]
        FB[Fallback Handler]
    end
    
    subgraph Engine[Engine Layer]
        API[Validation API]
        PHYS[Physics Check]
        COLL[Collision Check]
        STATE[State Check]
    end
    
    subgraph Response[Response Layer]
        SUCCESS[Success Response]
        FAILURE[Failure Response]
        REJECT[Rejection Response]
        TIMEOUT[Timeout Response]
    end
    
    GEN --> PARSE
    CONF --> PARSE
    PARSE --> SERIAL
    SERIAL --> PV
    
    PV --> RULES
    RULES --> API
    
    API --> PHYS
    API --> COLL
    API --> STATE
    
    PHYS -->|Valid| SUCCESS
    PHYS -->|Invalid| FAILURE
    COLL -->|Blocked| FAILURE
    STATE -->|Unmet| REJECT
    API -->|No Response| TIMEOUT
    
    SUCCESS -->|Execute| GEN
    FAILURE --> FB
    REJECT --> FB
    TIMEOUT --> FB
    
    FB -->|Fallback| GEN
```

### 5.2 Validation Rules Table

| Rule ID | Category | Validation | Engine Check | Failure Action |
|---------|----------|------------|--------------|----------------|
| RULE-001 | Spatial | Target position within world boundaries | Boundary check | Return boundary coordinates |
| RULE-002 | Collision | Path not blocked by obstacles | Raycast/collision check | Return obstacle position |
| RULE-003 | Resource | Required items in inventory | Inventory lookup | Return missing items |
| RULE-004 | Cooldown | Action not on cooldown | Timer check | Return remaining cooldown |
| RULE-005 | Permission | Entity has zone permission | Permission lookup | Return permission requirements |
| RULE-006 | LineOfSight | Target visible from position | Raycast visibility | Return visibility data |
| RULE-007 | Distance | Target within action range | Distance calculation | Return distance data |
| RULE-008 | State | Required state conditions met | State machine check | Return unmet conditions |
| RULE-009 | Faction | Faction allows interaction | Faction standing check | Return faction requirements |
| RULE-010 | Capacity | Inventory has space | Capacity check | Return capacity data |

### 5.3 Failure/Rejection Handling

| Response | Cause | Kernel Action | Engine Action |
|----------|-------|---------------|---------------|
| **Success** | All rules pass | Return success, log event | Execute action immediately |
| **Failure** | Physical constraint violation | Apply fallback, log failure | Display failure message |
| **Rejection** | Permission/state violation | Apply fallback, log rejection | Display rejection reason |
| **Timeout** | Engine unresponsive | Apply cached fallback, log timeout | Queue retry or display error |

#### 5.3.1 Fallback Action Selection

| Action Type | Fallback Priority | Fallback Action |
|-------------|-------------------|-----------------|
| move | 1 | Idle animation |
| move | 2 | Alternative path request |
| interact | 1 | Idle animation |
| interact | 2 | Generic interaction message |
| speak | 1 | Pre-scripted generic response |
| speak | 2 | Silent acknowledgment |
| attack | 1 | Miss animation |
| attack | 2 | Dodge/block response |
| use_item | 1 | Item fumble animation |
| use_item | 2 | Cannot use message |
| craft | 1 | Crafting failure animation |
| craft | 2 | Missing materials message |

### 5.4 Validation Sequence Diagram

```mermaid
sequenceDiagram
    participant NPC as NPC Agent
    participant LLM as LLM Engine
    participant PV as ProxyWar Validator
    participant RULE as Rule Engine
    participant API as Engine API
    participant PHYS as Physics Server
    participant FB as Fallback Handler
    participant LOG as Audit Log
    
    Note over NPC,LOG: Complete Validation Flow
    
    NPC->>LLM: Request Action Decision
    LLM->>LLM: Generate Intent
    LLM->>PV: Submit LLMIntent
    
    PV->>PV: Parse and Serialize Intent
    PV->>RULE: Load Applicable Rules
    
    loop For Each Rule
        RULE->>RULE: Get Rule Definition
        RULE->>API: Validation Request
        API->>PHYS: Execute Physics Check
        PHYS-->>API: Check Result
        API-->>RULE: Validation Response
        
        alt Rule Passes
            RULE->>PV: Continue to Next Rule
        else Rule Fails
            RULE->>PV: Return Failure
        end
    end
    
    alt All Rules Pass
        PV->>LOG: Log Validation Success
        PV-->>NPC: Return Success
        PV->>API: Execute Action
        API-->>PV: Execution Result
        PV-->>NPC: Return Result
    else Rules Fail
        PV->>LOG: Log Validation Failure
        PV->>FB: Request Fallback
        FB->>FB: Select Fallback Action
        FB-->>PV: Return Fallback
        PV-->>NPC: Return Failure + Fallback
    else Engine Rejection
        PV->>LOG: Log Engine Rejection
        PV->>FB: Request Fallback
        FB-->>PV: Return Fallback
        PV-->>NPC: Return Rejection + Fallback
    else Timeout
        PV->>LOG: Log Timeout
        PV->>FB: Request Cached Fallback
        FB-->>PV: Return Fallback
        PV-->>NPC: Return Timeout + Fallback
    end
```

---

## 6. State Provider Contracts

### 6.1 Input State Providers (Engine → Kernel)

| Provider | Fields | Update Frequency | Purpose | TDD Reference |
|----------|--------|------------------|---------|---------------|
| PlayerPosition | x, y, z, rotation, zone_id, velocity, is_grounded | 60 Hz | Player spatial state | TDD-1 §3.3.1 |
| VisibleEntities | entities[], visibility_mask, max_range | 30 Hz | Entities in view frustum | TDD-1 §3.3.2 |
| InventoryState | items[], capacity, weight, gold | Event-driven | Player inventory | TDD-1 §3.3.3 |
| WorldContext | time_of_day, weather, season, quests, factions | 1 Hz | World state summary | TDD-1 §3.3.4 |
| DialogueContext | npc_id, player_id, history[], topic_tags | Event-driven | Dialogue session state | TDD-2 §3.4 |

#### 6.1.1 PlayerPosition Provider

| Field | Type | Source | Update Trigger |
|-------|------|--------|----------------|
| x | float | Physics Server | Every frame |
| y | float | Physics Server | Every frame |
| z | float | Physics Server | Every frame |
| rotation | float | Entity Transform | Every frame |
| zone_id | string | Zone Manager | Zone change |
| velocity_x | float | Physics Server | Every frame |
| velocity_y | float | Physics Server | Every frame |
| velocity_z | float | Physics Server | Every frame |
| is_grounded | boolean | Collision System | Ground contact change |
| timestamp | string | System Clock | Every update |

#### 6.1.2 VisibleEntities Provider

| Field | Type | Source | Update Trigger |
|-------|------|--------|----------------|
| entities | List[EntitySnapshot] | Entity Manager | View frustum change |
| visibility_mask | integer | Rendering System | Visibility change |
| max_range | float | Camera System | Camera change |
| timestamp | string | System Clock | Every update |

**EntitySnapshot Structure:**

| Field | Type | Description |
|-------|------|-------------|
| entity_id | string | Entity identifier |
| entity_type | string | npc, item, obstacle, player |
| position | Position3D | Entity position |
| distance | float | Distance from player |
| is_interactable | boolean | Interaction availability |
| metadata | dict | Additional entity data |

#### 6.1.3 InventoryState Provider

| Field | Type | Source | Update Trigger |
|-------|------|--------|----------------|
| items | List[Item] | Inventory System | Item change |
| capacity | integer | Inventory System | Capacity upgrade |
| weight | float | Inventory System | Item change |
| max_weight | float | Player Stats | Stat change |
| gold | integer | Currency System | Gold change |
| timestamp | string | System Clock | Every update |

#### 6.1.4 WorldContext Provider

| Field | Type | Source | Update Trigger |
|-------|------|--------|----------------|
| time_of_day | float | Time System | Every second |
| weather | string | Weather System | Weather change |
| season | string | Time System | Season change |
| active_quests | List[QuestRef] | Quest System | Quest change |
| faction_standings | dict | Faction System | Standing change |
| recent_events | List[EventRef] | Event System | Event occurrence |
| timestamp | string | System Clock | Every update |

#### 6.1.5 DialogueContext Provider

| Field | Type | Source | Update Trigger |
|-------|------|--------|----------------|
| npc_id | string | Dialogue System | Dialogue start |
| player_id | string | Player Manager | Dialogue start |
| history | List[DialogueTurn] | Dialogue System | Each turn |
| topic_tags | List[string] | NLP Analysis | Topic change |
| timestamp | string | System Clock | Every update |

### 6.2 Output State Providers (Kernel → Engine)

| Provider | Fields | Trigger | Purpose | TDD Reference |
|----------|--------|---------|---------|---------------|
| NPCDialogue | npc_id, dialogue, emotion, gesture | LLM generation | NPC dialogue output | TDD-2 §3.4 |
| NPCAction | npc_id, action_type, parameters, priority | Planning output | NPC action execution | TDD-3 §5 |
| TerrainData | heightmap, biomes, structures, seed | PCG generation | Terrain generation | TDD-4 §4 |
| QuestUpdate | quest_id, stage, objectives, rewards | Quest progression | Quest state sync | TDD-1 §3.3.4 |

#### 6.2.1 NPCDialogue Provider

| Field | Type | Target | Description |
|-------|------|--------|-------------|
| npc_id | string | Entity Manager | Target NPC identifier |
| dialogue | string | Dialogue Display | Generated dialogue text |
| emotion | string | Animation System | Emotional state for animation |
| gesture | string | Animation System | Gesture trigger |
| audio_cue | string | Audio System | Voice/audio cue |
| duration_ms | integer | Timing System | Expected display duration |

#### 6.2.2 NPCAction Provider

| Field | Type | Target | Description |
|-------|------|--------|-------------|
| npc_id | string | Entity Manager | Acting NPC identifier |
| action_type | string | Action System | Action classification |
| parameters | dict | Action Executor | Action-specific parameters |
| priority | integer | Scheduler | Execution priority |
| timestamp | string | Timing System | Execution timestamp |
| timeout_ms | integer | Action System | Maximum execution time |

#### 6.2.3 TerrainData Provider

| Field | Type | Target | Description |
|-------|------|--------|-------------|
| generation_id | string | Terrain System | Unique generation ID |
| heightmap | float[][] | Terrain Mesh | Elevation data |
| biomes | string[][] | Tilemap System | Biome type grid |
| structures | List[Structure] | Structure Manager | Structure placements |
| affordances | int[][] | Affordance System | Affordance bitmasks |
| seed | integer | Generation System | Reproducible seed |
| bounds | Bounds | Spatial System | Generation bounds |

#### 6.2.4 QuestUpdate Provider

| Field | Type | Target | Description |
|-------|------|--------|-------------|
| quest_id | string | Quest System | Quest identifier |
| stage | integer | Quest System | Current stage |
| objectives | List[Objective] | UI System | Active objectives |
| rewards | List[Reward] | Inventory System | Pending rewards |
| status | string | Quest System | active, completed, failed |

### 6.3 State Serialization Rules

| Rule ID | Description | Enforcement | Example |
|---------|-------------|-------------|---------|
| SER-001 | All positions must use float precision | Pydantic validation | x: 123.456 |
| SER-002 | All timestamps must be ISO 8601 UTC | Schema validation | 2026-03-10T18:00:00.000Z |
| SER-003 | All IDs must be alphanumeric with underscores | Regex validation | npc_blacksmith_01 |
| SER-004 | All enums must use lowercase snake_case | Enum validation | action_type: use_item |
| SER-005 | All optional fields must have null default | Schema default | velocity_x: null |
| SER-006 | All arrays must have max length limit | Pydantic constraint | items: max 100 |
| SER-007 | All nested objects must be validated recursively | Nested schema | WorldContext.quests[] |
| SER-008 | All numeric fields must have range bounds | Field constraints | confidence: 0.0-1.0 |
| SER-009 | All string fields must have max length | Field constraints | name: max 128 chars |
| SER-010 | All delta updates must include sequence number | Required field | sequence: 42 |

---

## 7. Fallback Mechanisms

### 7.1 LLM Output Malformation

| Error | Detection | Fallback | User Impact |
|-------|-----------|----------|-------------|
| JSON Parse Error | JSONDecodeError exception | Pre-scripted generic response | NPC pauses thoughtfully |
| Schema Validation Error | Pydantic ValidationError | Default values + generic response | Action not understood |
| Missing Required Field | Field validation | Computed default | Partial action execution |
| Invalid Enum Value | Enum validation | Default enum value | Default behavior |
| Confidence Below Threshold | Confidence score check | Fallback action | Conservative behavior |
| Empty Response | Length check | Cached previous response | Repetitive but functional |
| Hallucinated Entity | Entity lookup failure | Generic entity reference | Vague reference |

#### 7.1.1 Fallback Response Templates

| Context | Template | Variables |
|---------|----------|-----------|
| Dialogue - Confusion | {npc_name} looks at you with a puzzled expression. | npc_name |
| Dialogue - Thinking | {npc_name} pauses, considering your words carefully. | npc_name |
| Dialogue - Error | {npc_name} seems lost in thought. | npc_name |
| Action - Blocked | The action was interrupted. | - |
| Action - Invalid | That does not seem possible right now. | - |
| Movement - Blocked | The path seems blocked. | - |
| Interaction - Failed | You cannot interact with that right now. | - |
| Combat - Miss | The attack misses. | - |
| Crafting - Failed | The materials slip from your hands. | - |

### 7.2 Engine Communication Failure

| Error | Detection | Fallback | Recovery |
|-------|-----------|----------|----------|
| Connection Refused | ConnectionError | Queue request, retry | Exponential backoff reconnect |
| Connection Timeout | TimeoutError | Use cached state | Retry with increased timeout |
| Validation Timeout | TimeoutError | Apply cached fallback | Queue for retry |
| Invalid Response | Response validation | Use last known good state | Request state refresh |
| Rate Limited | 429 Response | Queue request | Wait for retry-after |
| Server Error | 5xx Response | Use cached fallback | Retry with backoff |
| WebSocket Disconnect | Close event | Reconnect with backoff | Resume from last sequence |

#### 7.2.1 Connection Recovery Strategy

| Attempt | Delay | Action |
|---------|-------|--------|
| 1 | 1s | Immediate reconnect |
| 2 | 2s | Reconnect with fresh session |
| 3 | 4s | Reconnect with state refresh |
| 4 | 8s | Reconnect with full sync |
| 5 | 16s | Fallback to degraded mode |

### 7.3 Timeout Handling

| Operation | Timeout | Fallback | Retry Strategy |
|-----------|---------|----------|----------------|
| REST Request | 5s | Cached response | 3 retries with backoff |
| WebSocket Event | 10s | Skip event | Continue with next event |
| LLM Inference | 1.5s | Pre-scripted response | No retry, log error |
| Validation Request | 200ms | Cached validation | Retry once |
| Context Retrieval | 100ms | Empty context | No retry |
| State Serialization | 10ms | Partial state | No retry |
| Checkpoint Write | 500ms | Background retry | Queue for retry |

### 7.4 Graceful Degradation

| Scenario | Degraded Mode | Functionality | Recovery |
|----------|---------------|---------------|----------|
| LLM Unavailable | Scripted Mode | Pre-scripted dialogue only | Auto-recover on LLM ready |
| Vector DB Down | Memoryless Mode | No context retrieval | Auto-recover on DB ready |
| Engine Disconnected | Simulation Mode | Kernel simulation only | Full sync on reconnect |
| High Latency | Cached Mode | Cached responses | Auto-recover on latency drop |
| Memory Pressure | Minimal Mode | Essential features only | Auto-recover on memory free |
| Disk Full | Memory Mode | In-memory only | Auto-recover on space |

#### 7.4.1 Degradation Mode Matrix

| Mode | Dialogue | Actions | PCG | Checkpoints | Memory |
|------|----------|---------|-----|-------------|--------|
| Full | LLM | Validated | Full | Async | Complete |
| Scripted | Pre-scripted | Validated | Cached | Sync | Limited |
| Cached | Cached | Cached | Disabled | Disabled | Minimal |
| Minimal | Essential | Essential | Disabled | Disabled | None |

---

## 8. Godot-Specific Integration

### 8.1 Godot Node Mapping

| Kernel Data | Godot Node | Signal/Method | Update Frequency |
|-------------|------------|---------------|------------------|
| PlayerPosition | Player/CharacterBody3D | _physics_process | 60 Hz |
| VisibleEntities | World/EntityManager | _process | 30 Hz |
| InventoryState | UI/Inventory | inventory_changed signal | Event-driven |
| WorldContext | World/WorldState | world_tick signal | 1 Hz |
| NPCDialogue | NPC/DialogueComponent | dialogue_received signal | Event-driven |
| NPCAction | NPC/ActionComponent | action_execute method | Event-driven |
| TerrainData | World/Terrain | terrain_generated signal | Event-driven |
| QuestUpdate | UI/QuestLog | quest_updated signal | Event-driven |

#### 8.1.1 Node Hierarchy

```
World (Node3D)
├── WorldState (Node)
│   └── signals: world_tick, context_update
├── EntityManager (Node)
│   ├── Player (CharacterBody3D)
│   │   └── signals: position_update, state_change
│   └── NPCs (Node)
│       └── NPC_{id} (CharacterBody3D)
│           ├── DialogueComponent (Node)
│           │   └── signals: dialogue_received, dialogue_complete
│           └── ActionComponent (Node)
│               └── signals: action_execute, action_complete
├── Terrain (Node3D)
│   └── signals: terrain_generated, terrain_updated
└── UI (CanvasLayer)
    ├── DialogueUI (Control)
    │   └── signals: dialogue_display, dialogue_close
    ├── Inventory (Control)
    │   └── signals: inventory_changed, item_used
    └── QuestLog (Control)
        └── signals: quest_updated, objective_complete
```

### 8.2 GDScript Interface Specification

| Function | Parameters | Return | Description |
|----------|------------|--------|-------------|
| `connect_to_kernel` | host: String, port: int | Error | Initialize WebSocket connection |
| `disconnect_from_kernel` | None | void | Close WebSocket connection |
| `request_dialogue` | npc_id: String, player_input: String | void | Request NPC dialogue generation |
| `submit_action` | intent: Dictionary | void | Submit action for validation |
| `get_entity_state` | entity_id: String | Dictionary | Request entity state |
| `trigger_checkpoint` | checkpoint_type: String | void | Request state checkpoint |
| `on_state_update` | payload: Dictionary | void | Handle state update event |
| `on_dialogue_stream` | payload: Dictionary | void | Handle dialogue token |
| `on_action_validated` | payload: Dictionary | void | Handle validation result |
| `on_terrain_generated` | payload: Dictionary | void | Handle terrain data |

#### 8.2.1 Connection Functions

```gdscript
# WorldKernelInterface.gd
class_name WorldKernelInterface

signal connected
signal disconnected
signal state_update(payload)
signal dialogue_stream(payload)
signal action_validated(payload)
signal terrain_generated(payload)
signal error_occurred(error_code, error_message)

var _websocket: WebSocketPeer
var _host: String
var _port: int
var _session_id: String
var _is_connected: bool = false

func connect_to_kernel(host: String, port: int) -> Error:
    # Implementation per specification

func disconnect_from_kernel() -> void:
    # Implementation per specification

func _process(delta: float) -> void:
    # WebSocket poll and event dispatch
```

#### 8.2.2 Request Functions

```gdscript
func request_dialogue(npc_id: String, player_input: String, context: Dictionary = {}) -> void:
    var request = {
        "npc_id": npc_id,
        "player_input": player_input,
        "context": context,
        "stream": true
    }
    _send_request("/api/v1/dialogue", HTTPClient.METHOD_POST, request)

func submit_action(intent: Dictionary, entity_id: String) -> void:
    var request = {
        "intent": intent,
        "entity_id": entity_id,
        "timestamp": Time.get_datetime_string_from_system()
    }
    _send_request("/api/v1/action", HTTPClient.METHOD_POST, request)

func get_entity_state(entity_id: String, include_inventory: bool = true, include_visible: bool = true) -> void:
    var endpoint = "/api/v1/state/%s?include_inventory=%s&include_visible=%s" % [entity_id, str(include_inventory).to_lower(), str(include_visible).to_lower()]
    _send_request(endpoint, HTTPClient.METHOD_GET, {})
```

#### 8.2.3 Event Handlers

```gdscript
func _on_websocket_message(message: String) -> void:
    var payload = JSON.parse_string(message)
    match payload.get("event"):
        "state_update":
            emit_signal("state_update", payload)
        "dialogue_stream":
            emit_signal("dialogue_stream", payload)
        "action_validated":
            emit_signal("action_validated", payload)
        "terrain_generated":
            emit_signal("terrain_generated", payload)
        "error":
            emit_signal("error_occurred", payload.error_code, payload.error_message)
```

### 8.3 Resource Loading

| Resource | Format | Loading Strategy | Cache Policy |
|----------|--------|------------------|--------------|
| Terrain Heightmap | Image (EXR/PNG) | Async load, background thread | LRU cache, 10 items |
| Biome Tileset | Resource (tres) | Preload on zone enter | Keep in memory |
| Structure Scene | PackedScene (tscn) | Lazy load on demand | LRU cache, 50 items |
| NPC Profile | JSON | Load on NPC instantiate | Per-NPC cache |
| Dialogue History | JSON | Load on dialogue start | Session cache |
| Affordance Map | Image (PNG) | Load with terrain | Terrain-bound |

#### 8.3.1 Resource Loading Flow

```mermaid
flowchart LR
    subgraph Request[Resource Request]
        TYPE[Resource Type]
        ID[Resource ID]
        PRIORITY[Priority]
    end
    
    subgraph Cache[Cache Layer]
        CHECK{Cache Hit?}
        LRU[LRU Cache]
        STORE[Store in Cache]
    end
    
    subgraph Loader[Loading Layer]
        QUEUE[Load Queue]
        ASYNC[Async Loader]
        DECODE[Resource Decoder]
    end
    
    subgraph Storage[Storage Layer]
        DISK[Disk]
        MEMORY[Memory]
    end
    
    TYPE --> CHECK
    ID --> CHECK
    
    CHECK -->|Yes| LRU
    CHECK -->|No| QUEUE
    
    QUEUE --> ASYNC
    ASYNC --> DECODE
    DECODE --> STORE
    STORE --> LRU
    
    ASYNC --> DISK
    STORE --> MEMORY
    
    LRU --> TYPE
```

---

## 9. Integration Testing

### 9.1 Integration Test Categories

| Category | Scope | Tools | Coverage Target |
|----------|-------|-------|-----------------|
| **API Contract Tests** | REST endpoint schemas | pytest, FastAPI TestClient | 100% endpoints |
| **WebSocket Event Tests** | Event flow and ordering | pytest, websockets | 100% events |
| **Validation Flow Tests** | ProxyWar end-to-end | pytest, Mock Engine | 100% rules |
| **State Provider Tests** | Serialization/deserialization | pytest, Pydantic | 100% providers |
| **Fallback Tests** | Error handling and recovery | pytest, Error injection | 100% fallbacks |
| **Performance Tests** | Latency and throughput | pytest, locust | All targets |
| **Godot Integration Tests** | Engine communication | GDUnit4, Mock Kernel | Critical paths |

### 9.2 Mock Engine Specification

| Component | Behavior | Configuration |
|-----------|----------|---------------|
| **MockHTTPServer** | Responds to REST requests with configurable responses | Response templates, latency injection |
| **MockWebSocket** | Simulates WebSocket event streams | Event sequences, timing control |
| **MockPhysicsServer** | Returns validation results based on rules | Rule configuration, failure injection |
| **MockEntityManager** | Provides entity state on request | Entity fixtures, state transitions |
| **MockLLMEngine** | Returns pre-configured inference results | Response templates, latency simulation |

#### 9.2.1 Mock Engine Configuration

| Configuration | Type | Default | Description |
|---------------|------|---------|-------------|
| `mock_latency_ms` | integer | 50 | Simulated response latency |
| `mock_failure_rate` | float | 0.0 | Probability of random failures |
| `mock_timeout_rate` | float | 0.0 | Probability of timeouts |
| `mock_validation_delay_ms` | integer | 10 | Validation response delay |
| `mock_stream_chunk_ms` | integer | 20 | Token streaming interval |

### 9.3 Test Scenarios

| Scenario | Steps | Expected Result |
|----------|-------|-----------------|
| **Happy Path Dialogue** | 1. Connect WebSocket 2. Request dialogue 3. Receive stream 4. Complete | Dialogue displayed correctly |
| **Validation Success** | 1. Submit action 2. Validate all rules pass 3. Execute | Action executed |
| **Validation Failure** | 1. Submit action 2. Rule fails 3. Fallback applied | Fallback action executed |
| **Engine Timeout** | 1. Submit action 2. Engine times out 3. Fallback applied | Cached fallback used |
| **WebSocket Reconnect** | 1. Connection drops 2. Reconnect 3. Resume | State synchronized |
| **LLM Malformation** | 1. LLM returns invalid JSON 2. Parse fails 3. Fallback used | Pre-scripted response |
| **Rate Limit** | 1. Exceed rate limit 2. Receive 429 3. Retry after delay | Request succeeds after wait |
| **Checkpoint During Action** | 1. Start action 2. Trigger checkpoint 3. Complete both | No state corruption |
| **Terrain Generation** | 1. Request terrain 2. Receive payload 3. Apply to engine | Terrain rendered correctly |
| **NPC Instantiation** | 1. Load profile 2. Validate 3. Initialize state | NPC functional |

#### 9.3.1 Test Data Fixtures

| Fixture | Type | Purpose |
|---------|------|---------|
| `sample_npc_profile` | JSON | Valid NPC profile for instantiation tests |
| `sample_dialogue_context` | Dictionary | Dialogue context for generation tests |
| `sample_action_intents` | List[LLMIntent] | Various action types for validation tests |
| `sample_terrain_params` | Dictionary | Terrain generation parameters |
| `sample_state_snapshots` | Dictionary | Entity states for serialization tests |
| `error_scenarios` | List[Dict] | Error conditions for fallback tests |

---

## 10. Security & Robustness

### 10.1 Communication Security

| Layer | Mechanism | Purpose | Implementation |
|-------|-----------|---------|----------------|
| **Transport** | Localhost binding | Prevent external access | Bind to 127.0.0.1 only |
| **Authentication** | Session tokens | Verify client identity | JWT with short expiry |
| **Authorization** | Role-based access | Limit action scope | Permission checks per endpoint |
| **Input Validation** | Schema validation | Prevent injection | Pydantic strict validation |
| **Output Encoding** | JSON serialization | Prevent XSS | orjson with escaping |
| **Rate Limiting** | Token bucket | Prevent DoS | Per-endpoint limits |

#### 10.1.1 Localhost Security Model

```mermaid
flowchart TB
    subgraph Trusted[Trusted Zone - Local Machine]
        GE[Game Engine]
        WK[World Kernel]
        VDB[Vector Store]
        MODELS[Model Weights]
    end
    
    subgraph Network[Network Layer]
        LOCAL[Localhost Binding]
        AUTH[Session Auth]
        RATE[Rate Limiter]
    end
    
    GE <-->|127.0.0.1| LOCAL
    LOCAL --> AUTH
    AUTH --> RATE
    RATE --> WK
    
    WK <--> VDB
    WK <--> MODELS
    
    style Trusted fill:#d4edda
    style Network fill:#fff3cd
```

### 10.2 Input Validation

| Input | Validation | Rejection | Error Code |
|-------|------------|-----------|------------|
| entity_id | Regex: ^[a-zA-Z0-9_-]{1,64}$ | 400 Bad Request | E008 |
| npc_id | Regex: ^[a-zA-Z0-9_-]{1,64}$ | 400 Bad Request | E008 |
| player_input | Length: 1-2000, no control chars | 400 Bad Request | E002 |
| action_type | Enum: move, interact, speak, attack, use_item, craft | 400 Bad Request | E009 |
| target | Regex: ^[a-zA-Z0-9_-]{1,64}$ or Position3D | 400 Bad Request | E002 |
| parameters | Dict with max 20 keys, max depth 5 | 400 Bad Request | E002 |
| confidence | Float range: 0.0-1.0 | 400 Bad Request | E002 |
| timestamp | ISO 8601 format | 400 Bad Request | E002 |
| JSON payload | Valid JSON structure | 400 Bad Request | E001 |

#### 10.2.1 Sanitization Functions

| Function | Input | Output | Purpose |
|----------|-------|--------|---------|
| `sanitize_string` | Raw string | HTML-stripped, JSON-safe | Prevent injection |
| `sanitize_position` | Position dict | Validated Position3D | Ensure valid coordinates |
| `sanitize_dict` | Raw dict | Recursively sanitized dict | Nested validation |
| `sanitize_id` | Raw ID string | Validated entity ID | ID format enforcement |
| `sanitize_json` | Raw JSON string | Parsed and validated JSON | JSON safety |

### 10.3 Rate Limiting

| Endpoint | Limit | Burst | Window | Enforcement |
|----------|-------|-------|--------|-------------|
| POST /api/v1/dialogue/async | 10/s | 20 | 1s | Token bucket |
| POST /api/v1/action | 30/s | 50 | 1s | Token bucket |
| GET /api/v1/state/{id} | 100/s | 150 | 1s | Sliding window |
| POST /api/v1/checkpoint | 1/min | 3 | 60s | Fixed window |
| GET /api/v1/health | Unlimited | - | - | None |
| WebSocket events | 100/s | 200 | 1s | Token bucket |

#### 10.3.1 Rate Limit Headers

| Header | Description | Example |
|--------|-------------|---------|
| X-RateLimit-Limit | Maximum requests per window | 10 |
| X-RateLimit-Remaining | Remaining requests in window | 7 |
| X-RateLimit-Reset | Unix timestamp when limit resets | 1710100000 |
| X-RateLimit-Retry-After | Seconds until retry allowed | 5 |

---

## 11. Audit & Observability

### 11.1 Integration Metrics

| Metric | Type | Labels | Purpose |
|--------|------|--------|---------|
| `integration_request_latency_seconds` | Histogram | endpoint, method, status | Request performance |
| `integration_request_count_total` | Counter | endpoint, method, status | Request volume |
| `integration_websocket_connections` | Gauge | status | Connection health |
| `integration_websocket_messages_total` | Counter | direction, event_type | Message volume |
| `integration_validation_latency_seconds` | Histogram | rule_id, result | Validation performance |
| `integration_validation_success_rate` | Gauge | rule_id, action_type | Validation health |
| `integration_fallback_count_total` | Counter | fallback_type, trigger | Fallback frequency |
| `integration_error_count_total` | Counter | error_type, endpoint | Error tracking |
| `integration_state_serialization_latency_seconds` | Histogram | state_type | Serialization performance |
| `integration_terrain_generation_latency_seconds` | Histogram | biome_type | PCG performance |

#### 11.1.1 Metric Label Definitions

| Label | Values | Description |
|-------|--------|-------------|
| endpoint | /api/v1/dialogue, /api/v1/action, etc. | API endpoint |
| method | GET, POST, PUT, DELETE | HTTP method |
| status | 2xx, 4xx, 5xx | Status code class |
| direction | inbound, outbound | WebSocket direction |
| event_type | state_update, dialogue_stream, etc. | WebSocket event |
| rule_id | RULE-001 through RULE-010 | Validation rule |
| action_type | move, interact, speak, attack, use_item, craft | Action classification |
| fallback_type | dialogue, action, movement, etc. | Fallback category |
| trigger | timeout, validation_failure, error | Fallback trigger |
| error_type | E001-E010 | Error classification |
| state_type | PlayerPosition, VisibleEntities, etc. | State provider type |
| biome_type | forest, desert, mountain, etc. | Terrain biome |

### 11.2 Logging Specifications

| Log Type | Fields | Level | Purpose |
|----------|--------|-------|---------|
| **Request Log** | timestamp, request_id, method, endpoint, status_code, latency_ms, client_ip | INFO | Request tracking |
| **Validation Log** | timestamp, event_type, entity_id, action_type, rule_id, result, reason | INFO | Validation audit |
| **Checkpoint Log** | timestamp, event_type, checkpoint_id, checkpoint_type, status, duration_ms, size_bytes | INFO | Checkpoint audit |
| **Error Log** | timestamp, level, event_type, error_code, error_message, stack_trace, context, request_id | ERROR | Error tracking |
| **WebSocket Log** | timestamp, event_type, connection_id, event, direction, sequence | DEBUG | WebSocket debug |
| **Fallback Log** | timestamp, event_type, trigger, fallback_type, original_action, fallback_action | WARNING | Fallback tracking |

#### 11.2.1 Log Field Specifications

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| timestamp | string | Yes | ISO 8601 UTC timestamp |
| level | string | Yes | DEBUG, INFO, WARNING, ERROR, CRITICAL |
| event_type | string | Yes | Event category identifier |
| request_id | string | Conditional | Unique request identifier |
| session_id | string | Conditional | WebSocket session identifier |
| entity_id | string | Conditional | Related entity identifier |
| error_code | string | Conditional | Error code if applicable |
| error_message | string | Conditional | Human-readable error |
| stack_trace | string | Conditional | Stack trace for errors |
| context | dict | No | Additional context data |
| duration_ms | integer | Conditional | Operation duration |
| latency_ms | integer | Conditional | Request latency |

#### 11.2.2 Alert Thresholds

| Alert | Condition | Severity | Response |
|-------|-----------|----------|----------|
| HighErrorRate | error_rate > 1% over 5m | Warning | Investigate logs |
| CriticalErrorRate | error_rate > 5% over 1m | Critical | Page on-call |
| HighLatency | P95 latency > 1s over 5m | Warning | Scale resources |
| CriticalLatency | P95 latency > 2s over 1m | Critical | Page on-call |
| ValidationFailure | validation_success < 90% over 5m | Warning | Check engine health |
| FallbackSpike | fallback_rate > 10% over 5m | Warning | Check LLM/engine |
| WebSocketDisconnect | connection count drops > 50% | Warning | Check network |
| CheckpointFailure | checkpoint_success < 99% over 10m | Warning | Check storage |

---

## Appendix A: Integration Checklist

### A.1 Engine Integration Checklist

| Item | Description | Status |
|------|-------------|--------|
| WebSocket client implementation | Godot WebSocket connection to kernel | [ ] |
| REST client implementation | Godot HTTP requests to kernel | [ ] |
| State provider integration | Engine state serialization | [ ] |
| Validation endpoint | Engine validation API | [ ] |
| Event handlers | WebSocket event dispatch | [ ] |
| Error handling | Fallback behavior | [ ] |
| Reconnection logic | Connection recovery | [ ] |

### A.2 Kernel Integration Checklist

| Item | Description | Status |
|------|-------------|--------|
| REST endpoints | All endpoints implemented | [ ] |
| WebSocket handler | Event streaming | [ ] |
| State providers | All providers implemented | [ ] |
| ProxyWar validator | All rules implemented | [ ] |
| Fallback handlers | All fallbacks implemented | [ ] |
| Error handling | All error codes handled | [ ] |
| Logging | All events logged | [ ] |
| Metrics | All metrics collected | [ ] |

---

## Appendix B: Related Documents

| Document | Description |
|----------|-------------|
| [TDD-0-Master.md](TDD-0-Master.md) | Master Technical Design Document |
| [TDD-1-Bridge.md](TDD-1-Bridge.md) | API & State Management specification |
| [TDD-2-Genesis.md](TDD-2-Genesis.md) | Genesis & Knowledge Base specification |
| [TDD-3-Agents.md](TDD-3-Agents.md) | NPC Cognitive Architecture specification |
| [TDD-4-PCG.md](TDD-4-PCG.md) | Semantic PCG Parser specification |
| [TDD-5-Eval.md](TDD-5-Eval.md) | Evaluation Framework specification |

---

**Document End**
