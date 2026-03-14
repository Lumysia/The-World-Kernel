# TDD-4: Semantic PCG Parser Technical Design Document

**Document Status:** Approved  
**Version:** 1.0.0  
**Last Updated:** 2026-03-10  
**Author:** The World Kernel Architecture Team  
**Parent Document:** [TDD-0-Master.md](TDD-0-Master.md)

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Architectural Overview](#2-architectural-overview)
3. [Predicate Extraction Pipeline](#3-predicate-extraction-pipeline)
4. [Terrain Generation Mapping](#4-terrain-generation-mapping)
5. [Affordance-Layer Alignment](#5-affordance-layer-alignment)
6. [Structure Placement](#6-structure-placement)
7. [Engine Output Interface](#7-engine-output-interface)
8. [Security & Robustness](#8-security--robustness)
9. [Audit & Observability](#9-audit--observability)

---

## 1. Executive Summary

### 1.1 Module Purpose

**The Semantic PCG Parser** (`kernel_pcg`) implements the Narrative-to-Scene pattern (Munk '25) to translate narrative descriptions from the Genesis Module into deterministic, engine-ready procedural generation parameters. It bridges the semantic layer of world lore with the physical layer of terrain generation, ensuring that procedurally generated environments faithfully represent the narrative intent extracted from world-building documents.

### 1.2 Key Responsibilities

| Responsibility | Description | Priority |
|----------------|-------------|----------|
| **Predicate Extraction** | Parse narrative text to extract Object-Relation-Object (O-R-O) triplets representing spatial and semantic relationships | Critical |
| **Terrain Parameter Mapping** | Convert semantic predicates into numerical parameters for Perlin noise and Cellular Automata 3D terrain generation | Critical |
| **Affordance Alignment** | Calculate and assign affordance bitmasks to terrain cells for gameplay interaction indicators | Critical |
| **Structure Placement** | Determine valid 3D positions for structures based on O-R-O constraints and terrain compatibility | High |
| **Engine Serialization** | Package all generated data into Godot-compatible JSON format for transmission via WebSocket | High |

### 1.3 Key Interfaces

| Interface | Direction | Purpose |
|-----------|-----------|---------|
| **Narrative Input API** | Genesis → PCG | Receive narrative text and world lore documents |
| **LLM Extraction API** | PCG → Genesis | Request LLM-based O-R-O triplet extraction |
| **Vector Query API** | PCG → Genesis | Query semantic_objects collection for existing triples |
| **Generation Output API** | PCG → Bridge | Submit generated terrain and structure data |
| **WebSocket Transmission** | Bridge → Engine | Transmit serialized generation payload to Godot |

### 1.4 Design Constraints

| Constraint | Specification | Rationale |
|------------|---------------|-----------|
| **Extraction Latency** | <2s per narrative segment | Maintain responsive world generation |
| **Terrain Resolution** | 256x256 heightmap | Sufficient detail for 3D world generation |
| **Affordance Bit Depth** | 16-bit | Support 16 distinct affordance types |
| **Output Format** | JSON only | Godot serialization compatibility |
| **Deterministic Seeding** | Required | Reproducible generation from same narrative |

### 1.5 Gap Resolution

| Gap ID | Description | Resolution |
|--------|-------------|------------|
| **G-009** | O-R-O Triple extraction format and validation rules undefined | Section 3.1 defines complete triple schema; Section 3.5 defines validation rules |
| **G-010** | Parameter mapping from O-R-O to Perlin/CA not defined | Section 4.3 provides complete mapping table; Section 4.4 defines generation flow |
| **G-011** | Affordance Layer bitmasking algorithm for visual blending not specified | Section 5.2 defines 16-bit bitmask specification; Section 5.3 defines blending rules |

---

## 2. Architectural Overview

### 2.1 PCG Component Architecture

```mermaid
graph TB
    subgraph Genesis[kernel_genesis - Genesis Engine]
        LLM[LiteLLM Inference]
        VDB[ChromaDB Vector Store]
        NARR[Narrative Documents]
    end
    
    subgraph PCG[kernel_pcg - Semantic PCG]
        direction TB
        
        subgraph Extraction[Predicate Extraction Pipeline]
            PREP[Narrative Preprocessor]
            PROMPT[Extraction Prompt Builder]
            PARSE[Triple Parser]
            VALID[Triple Validator]
            SCORE[Confidence Scorer]
        end
        
        subgraph Mapping[Terrain Generation Mapping]
            PATTERN[Pattern Matcher]
            PERLIN[Perlin Config Generator]
            CA[CA Config Generator]
            BIOME[Biome Selector]
        end
        
        subgraph Affordance[Affordance-Layer Alignment]
            CALC[Affordance Calculator]
            BITMASK[Bitmask Composer]
            BLEND[Visual Blender]
            INDICATOR[Indicator Generator]
        end
        
        subgraph Placement[Structure Placement]
            SELECT[Structure Selector]
            VALIDATE[Placement Validator]
            TRANSFORM[Transform Generator]
        end
        
        subgraph Output[Engine Output Interface]
            SERIAL[JSON Serializer]
            PACK[Payload Packer]
            TRANS[Transmission Handler]
        end
    end
    
    subgraph Bridge[kernel_api - Bridge]
        WS[WebSocket Handler]
        PV[ProxyWar Validator]
    end
    
    subgraph Engine[Game Engine - Godot]
        TERRAIN[Terrain System]
        GRIDMAP[GridMap System]
        STRUCT[Structure Manager]
    end
    
    NARR --> PREP
    PREP --> PROMPT
    PROMPT --> LLM
    LLM --> PARSE
    PARSE --> VALID
    VALID --> SCORE
    SCORE --> VDB
    
    VDB --> PATTERN
    PATTERN --> PERLIN
    PATTERN --> CA
    PERLIN --> BIOME
    CA --> BIOME
    
    BIOME --> CALC
    CALC --> BITMASK
    BITMASK --> BLEND
    BLEND --> INDICATOR
    
    PATTERN --> SELECT
    SELECT --> VALIDATE
    VALIDATE --> TRANSFORM
    
    BIOME --> SERIAL
    INDICATOR --> SERIAL
    TRANSFORM --> SERIAL
    SERIAL --> PACK
    PACK --> TRANS
    TRANS --> WS
    
    WS --> PV
    PV --> TERRAIN
    PV --> GRIDMAP
    PV --> STRUCT
```

### 2.2 Integration Points

| Integration Point | Module | Protocol | Purpose |
|-------------------|--------|----------|---------|
| **Narrative Retrieval** | kernel_genesis | ChromaDB API | Retrieve world lore documents for extraction |
| **LLM Extraction** | kernel_genesis | Inference API | Request O-R-O triplet extraction from narrative |
| **Triple Storage** | kernel_genesis | ChromaDB API | Persist extracted triples to semantic_objects collection |
| **Output Validation** | kernel_api | ProxyWar API | Validate generated parameters before engine transmission |
| **Engine Transmission** | kernel_api | WebSocket | Send serialized generation payload to Godot |

### 2.3 Narrative-to-Scene Data Flow

```mermaid
sequenceDiagram
    participant GEN as Genesis Engine
    participant PREP as Narrative Preprocessor
    participant LLM as LiteLLM Inference
    participant PARSE as Triple Parser
    participant VDB as ChromaDB
    participant MAP as Terrain Mapper
    participant AFF as Affordance Calculator
    participant STR as Structure Placer
    participant OUT as Output Serializer
    participant ENG as Game Engine
    
    Note over GEN,ENG: Narrative-to-Scene Generation Flow
    
    GEN->>PREP: Narrative Document
    PREP->>PREP: Segment and Clean Text
    PREP->>LLM: Extraction Prompt
    
    LLM->>LLM: Generate O-R-O Triples
    LLM-->>PARSE: Raw Triple Output
    
    PARSE->>PARSE: Parse JSON Structure
    PARSE->>PARSE: Validate Schema
    PARSE->>VDB: Store Valid Triples
    
    VDB-->>MAP: Query Relevant Triples
    
    MAP->>MAP: Pattern Matching
    MAP->>MAP: Generate Perlin Config
    MAP->>MAP: Generate CA Config
    MAP->>MAP: Select Biomes
    
    MAP->>AFF: Terrain Parameters
    AFF->>AFF: Calculate Base Affordances
    AFF->>AFF: Compose Bitmasks
    AFF->>AFF: Generate Visual Blends
    
    MAP->>STR: O-R-O Constraints
    STR->>STR: Select Structures
    STR->>STR: Validate Placements
    STR->>STR: Generate Transforms
    
    AFF->>OUT: Affordance Data
    STR->>OUT: Structure Data
    MAP->>OUT: Terrain Data
    
    OUT->>OUT: Serialize to JSON
    OUT->>ENG: WebSocket Transmission
    
    ENG-->>OUT: Acknowledgment
    OUT->>VDB: Log Generation Metadata
```

### 2.4 Component Responsibilities

| Component | Primary Function | Dependencies |
|-----------|-----------------|--------------|
| **Narrative Preprocessor** | Segment and clean narrative text for extraction | Genesis narrative documents |
| **Extraction Prompt Builder** | Construct LLM prompts for O-R-O extraction | Prompt templates, narrative segments |
| **Triple Parser** | Parse LLM output into structured O-R-O triples | LLM response, JSON schema |
| **Triple Validator** | Validate triple structure and constraints | Triple schema, validation rules |
| **Confidence Scorer** | Calculate extraction confidence scores | Parsed triples, heuristics |
| **Pattern Matcher** | Match O-R-O patterns to terrain generation rules | Triple store, pattern library |
| **Perlin Config Generator** | Generate Perlin noise parameters from predicates | Pattern matches, defaults |
| **CA Config Generator** | Generate Cellular Automata parameters from predicates | Pattern matches, defaults |
| **Biome Selector** | Determine biome types from O-R-O constraints | Pattern matches, biome definitions |
| **Affordance Calculator** | Calculate terrain affordances from biome and features | Terrain data, affordance rules |
| **Bitmask Composer** | Compose 16-bit affordance bitmasks | Calculated affordances |
| **Visual Blender** | Generate visual blending parameters | Bitmasks, tile adjacency |
| **Indicator Generator** | Create affordance visual indicators | Affordance types, UI config |
| **Structure Selector** | Select structures based on O-R-O predicates | Triple store, structure library |
| **Placement Validator** | Validate structure placements against constraints | Terrain data, placement rules |
| **Transform Generator** | Generate position, rotation, scale for structures | Valid placements |
| **JSON Serializer** | Serialize all generation data to JSON | All generated data |
| **Payload Packer** | Package serialized data for transmission | Serialized JSON |
| **Transmission Handler** | Manage WebSocket transmission to engine | Packed payload, Bridge API |

---

## 3. Predicate Extraction Pipeline

### 3.1 O-R-O Triple Schema Table

| Field | Type | Description | Constraints |
|-------|------|-------------|-------------|
| **triple_id** | string | Unique identifier for the triple | UUID format, required |
| **subject** | object | The source entity in the relationship | Required, see Subject Schema |
| **relation** | object | The relationship between subject and object | Required, see Relation Schema |
| **object** | object | The target entity in the relationship | Required, see Object Schema |
| **context** | object | Environmental and situational context | Optional, see Context Schema |
| **confidence** | float | Extraction confidence score | min: 0.0, max: 1.0, required |
| **source_id** | string | Source document identifier | UUID format, required |
| **extraction_timestamp** | string | Time of extraction | ISO 8601 format, required |
| **validation_status** | string | Validation result | enum: valid, invalid, pending, required |

#### 3.1.1 Subject Schema

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| entity_id | string | Yes | UUID format | Unique entity identifier |
| entity_name | string | Yes | max: 128 chars | Display name of the entity |
| entity_type | string | Yes | enum: location, structure, npc, item, faction, event, biome | Classification of the entity |
| properties | object | No | - | Additional entity properties |
| properties.size | string | No | enum: tiny, small, medium, large, huge | Size classification |
| properties.age | string | No | enum: ancient, old, mature, young, new | Age classification |
| properties.condition | string | No | enum: pristine, good, fair, poor, ruined | Condition state |
| properties.material | string | No | max: 64 chars | Primary material composition |

#### 3.1.2 Relation Schema

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| relation_id | string | Yes | UUID format | Unique relation identifier |
| relation_type | string | Yes | See Predicate Categories | Type of relationship |
| action | string | Yes | max: 64 chars | The relationship action verb |
| directionality | string | Yes | enum: unidirectional, bidirectional | Direction of relationship |
| strength | float | No | min: 0.0, max: 1.0 | Relationship strength/intensity |
| negation | boolean | No | default: false | Whether relation is negated |

#### 3.1.3 Object Schema

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| entity_id | string | Yes | UUID format | Unique entity identifier |
| entity_name | string | Yes | max: 128 chars | Display name of the entity |
| entity_type | string | Yes | enum: location, structure, npc, item, faction, event, biome | Classification of the entity |
| properties | object | No | - | Additional entity properties |
| properties.size | string | No | enum: tiny, small, medium, large, huge | Size classification |
| properties.age | string | No | enum: ancient, old, mature, young, new | Age classification |
| properties.condition | string | No | enum: pristine, good, fair, poor, ruined | Condition state |
| properties.material | string | No | max: 64 chars | Primary material composition |

#### 3.1.4 Context Schema

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| location_id | string | No | UUID format | Associated location identifier |
| location_name | string | No | max: 128 chars | Location name reference |
| time_period | string | No | max: 64 chars | Temporal context |
| conditions | array | No | max: 10 items | Environmental conditions |
| conditions[].type | string | Yes | enum: weather, time, season, event | Condition type |
| conditions[].value | string | Yes | max: 64 chars | Condition value |
| spatial_reference | object | No | - | Spatial positioning data |
| spatial_reference.distance | string | No | enum: adjacent, near, far, distant | Relative distance |
| spatial_reference.direction | string | No | enum: north, south, east, west, above, below | Directional reference |

### 3.2 Predicate Categories Table

| Category | Example Predicates | Engine Mapping | Description |
|----------|-------------------|----------------|-------------|
| **Spatial** | near, far, inside, outside, adjacent, surrounds, contains, borders | Position offsets, containment flags, adjacency rules | Physical positioning relationships |
| **Temporal** | before, after, during, precedes, follows, simultaneous | Event sequencing, generation order, timeline constraints | Time-based relationships |
| **Causal** | causes, prevents, enables, requires, blocks, triggers | Dependency chains, prerequisite checks, unlock conditions | Cause-and-effect relationships |
| **Descriptive** | large, small, ancient, ruined, dense, sparse, dark, bright | Size multipliers, age modifiers, density parameters, lighting values | Property descriptors |
| **Relational** | owns, contains, blocks, connects, separates, guards | Ownership flags, containment hierarchies, path blocking | Entity-to-entity relationships |
| **Attributive** | dangerous, safe, hidden, visible, accessible, locked | Affordance flags, visibility states, interaction permissions | Attribute assignments |
| **Comparative** | larger_than, older_than, denser_than, higher_than | Relative value calculations, comparison operators | Comparative relationships |
| **Compositional** | made_of, consists_of, composed_of, part_of | Material assignments, component hierarchies | Composition relationships |

### 3.3 Extraction Pipeline Flow

```mermaid
flowchart TB
    subgraph Input[Narrative Input]
        DOC[Narrative Document]
        META[Document Metadata]
    end
    
    subgraph Preprocessing[Preprocessing Stage]
        SEGMENT[Text Segmentation]
        CLEAN[Text Cleaning]
        CHUNK[Chunk Sizing]
    end
    
    subgraph Extraction[Extraction Stage]
        BUILD[Prompt Builder]
        LLM[LLM Inference]
        RAW[Raw Output]
    end
    
    subgraph Parsing[Parsing Stage]
        JSON[JSON Parser]
        SCHEMA[Schema Validator]
        STRUCT[Structure Validator]
    end
    
    subgraph Scoring[Scoring Stage]
        CONF[Confidence Calculator]
        HEUR[Heuristic Checks]
        SCORE[Score Assignment]
    end
    
    subgraph Storage[Storage Stage]
        STORE[ChromaDB Store]
        INDEX[Index Update]
        CACHE[Cache Update]
    end
    
    subgraph Output[Output Stage]
        TRIPLES[Valid Triples]
        ERRORS[Error Report]
        STATS[Extraction Stats]
    end
    
    DOC --> SEGMENT
    META --> SEGMENT
    SEGMENT --> CLEAN
    CLEAN --> CHUNK
    CHUNK --> BUILD
    
    BUILD --> LLM
    LLM --> RAW
    RAW --> JSON
    
    JSON -->|Valid JSON| SCHEMA
    JSON -->|Invalid JSON| ERRORS
    SCHEMA -->|Valid Schema| STRUCT
    SCHEMA -->|Invalid Schema| ERRORS
    STRUCT -->|Valid Structure| CONF
    STRUCT -->|Invalid Structure| ERRORS
    
    CONF --> HEUR
    HEUR --> SCORE
    SCORE --> STORE
    
    STORE --> INDEX
    INDEX --> CACHE
    CACHE --> TRIPLES
    
    TRIPLES --> STATS
    ERRORS --> STATS
```

### 3.4 Extraction Prompt Template

```
SYSTEM PROMPT:
You are a semantic extraction engine specialized in parsing narrative text into structured Object-Relation-Object (O-R-O) triplets. Extract all meaningful spatial, temporal, causal, and descriptive relationships from the provided narrative.

OUTPUT FORMAT:
Return a JSON array of triplets with the following structure:
{
  "triples": [
    {
      "subject": {
        "entity_name": "<entity name>",
        "entity_type": "<location|structure|npc|item|faction|event|biome>",
        "properties": {
          "size": "<tiny|small|medium|large|huge>",
          "age": "<ancient|old|mature|young|new>",
          "condition": "<pristine|good|fair|poor|ruined>"
        }
      },
      "relation": {
        "action": "<relationship verb>",
        "relation_type": "<spatial|temporal|causal|descriptive|relational|attributive|comparative|compositional>",
        "directionality": "<unidirectional|bidirectional>",
        "strength": <0.0-1.0>
      },
      "object": {
        "entity_name": "<entity name>",
        "entity_type": "<location|structure|npc|item|faction|event|biome>",
        "properties": {...}
      },
      "context": {
        "location_name": "<location reference>",
        "conditions": [
          {"type": "<weather|time|season|event>", "value": "<condition value>"}
        ],
        "spatial_reference": {
          "distance": "<adjacent|near|far|distant>",
          "direction": "<north|south|east|west|above|below>"
        }
      }
    }
  ]
}

EXTRACTION RULES:
1. Extract only explicit relationships stated in the text
2. Infer entity types from context when not explicitly stated
3. Assign confidence levels based on extraction certainty
4. Preserve all descriptive properties mentioned
5. Include spatial context when available
6. Mark inferred information with lower confidence scores

NARRATIVE TEXT:
{narrative_text}

RESPONSE:
```

### 3.5 Triple Validation Rules Table

| Rule ID | Validation | Error Action | Priority |
|---------|------------|--------------|----------|
| **TV-001** | triple_id is valid UUID format | Reject triple, log error | Critical |
| **TV-002** | subject.entity_name is non-empty | Reject triple, log error | Critical |
| **TV-003** | object.entity_name is non-empty | Reject triple, log error | Critical |
| **TV-004** | relation.action is non-empty | Reject triple, log error | Critical |
| **TV-005** | relation.relation_type is valid enum | Reject triple, log error | Critical |
| **TV-006** | subject.entity_type is valid enum | Reject triple, log error | Critical |
| **TV-007** | object.entity_type is valid enum | Reject triple, log error | Critical |
| **TV-008** | confidence is within 0.0-1.0 range | Clamp to valid range, log warning | High |
| **TV-009** | source_id matches existing document | Accept with warning if not found | Medium |
| **TV-010** | No duplicate triple with same subject/relation/object | Skip duplicate, log info | Medium |
| **TV-011** | context.conditions array does not exceed max | Truncate to max 10, log warning | Low |
| **TV-012** | properties.size is valid enum if present | Reject property if invalid, continue | Low |
| **TV-013** | properties.age is valid enum if present | Reject property if invalid, continue | Low |
| **TV-014** | properties.condition is valid enum if present | Reject property if invalid, continue | Low |
| **TV-015** | relation.directionality is valid enum | Default to unidirectional if invalid | Medium |
| **TV-016** | relation.strength is within 0.0-1.0 range | Clamp to valid range, log warning | Medium |
| **TV-017** | spatial_reference.distance is valid enum | Reject spatial reference if invalid | Low |
| **TV-018** | spatial_reference.direction is valid enum | Reject spatial reference if invalid | Low |
| **TV-019** | extraction_timestamp is valid ISO 8601 | Generate current timestamp if invalid | Medium |
| **TV-020** | validation_status is valid enum | Set to pending if missing | Medium |

### 3.6 Triple Storage Schema

#### 3.6.1 ChromaDB Collection: semantic_objects

| Field | Type | Required | Index | Description |
|-------|------|----------|-------|-------------|
| id | string | Yes | Primary | Triple identifier (triple_id) |
| document | string | Yes | - | Human-readable triple text |
| embedding | array | Yes | Vector | 1024-dimensional embedding |
| subject_name | string | Yes | Index | Subject entity name |
| subject_type | string | Yes | Index | Subject entity type |
| relation_action | string | Yes | Index | Relation action verb |
| relation_type | string | Yes | Index | Relation category |
| object_name | string | Yes | Index | Object entity name |
| object_type | string | Yes | Index | Object entity type |
| confidence | float | Yes | Index | Extraction confidence score |
| source_id | string | Yes | Index | Source document identifier |
| extraction_timestamp | datetime | Yes | Index | Time of extraction |
| validation_status | string | Yes | Index | Validation state |
| context_location | string | No | Index | Context location name |
| context_conditions | string | No | - | JSON-serialized conditions |
| spatial_distance | string | No | Index | Spatial distance enum |
| spatial_direction | string | No | Index | Spatial direction enum |

#### 3.6.2 Triple Document Format

| Format | Example | Purpose |
|--------|---------|---------|
| **Natural Language** | "Elven Ruins are contained within the Poisoned Marsh" | Human-readable display |
| **Structured Text** | "[Elven Ruins] -> [contained_within] -> [Poisoned Marsh]" | Quick parsing |
| **JSON** | `{"subject": "Elven Ruins", "relation": "contained_within", "object": "Poisoned Marsh"}` | Programmatic access |

---

## 4. Terrain Generation Mapping

### 4.1 Perlin Noise Configuration Table

| Parameter | Range | Default | Effect |
|-----------|-------|---------|--------|
| **seed** | 0 to 2147483647 | Derived from narrative hash | Determines noise pattern; same seed = same terrain |
| **octaves** | 1 to 8 | 4 | Number of noise layers; higher = more detail |
| **persistence** | 0.0 to 1.0 | 0.5 | Amplitude multiplier per octave; higher = rougher terrain |
| **lacunarity** | 1.0 to 4.0 | 2.0 | Frequency multiplier per octave; higher = more features |
| **scale** | 0.001 to 1.0 | 0.01 | Zoom level; lower = smoother, larger features |
| **offset_x** | 0 to 1000000 | 0 | X-axis offset for noise sampling |
| **offset_y** | 0 to 1000000 | 0 | Y-axis offset for noise sampling |
| **height_multiplier** | 0.0 to 100.0 | 1.0 | Final height scaling factor |
| **height_offset** | -50.0 to 50.0 | 0.0 | Base height offset |
| **normalization** | boolean | true | Normalize output to 0.0-1.0 range |

### 4.2 Cellular Automata Configuration Table

| Parameter | Range | Default | Effect |
|-----------|-------|---------|--------|
| **grid_width** | 16 to 1024 | 256 | Width of the CA grid |
| **grid_height** | 16 to 1024 | 256 | Height of the CA grid |
| **iterations** | 1 to 20 | 5 | Number of simulation steps; higher = smoother result |
| **birth_threshold** | 1 to 8 | 3 | Neighbor count to birth a cell |
| **death_threshold** | 1 to 8 | 2 | Neighbor count below which cell dies |
| **initial_density** | 0.0 to 1.0 | 0.45 | Initial alive cell probability |
| **neighborhood_type** | enum | moore | moore (8 neighbors) or von_neumann (4 neighbors) |
| **boundary_condition** | enum | wrap | wrap, fixed, or reflect edge handling |
| **seed** | 0 to 2147483647 | Derived from narrative hash | Random seed for initial state |
| **smoothing_passes** | 0 to 5 | 1 | Post-processing smoothing iterations |

### 4.3 O-R-O to Terrain Mapping Table

| O-R-O Pattern | Terrain Type | Generation Method | Parameters |
|---------------|--------------|-------------------|------------|
| `[Location] -> [near] -> [Water]` | Coastal/Riverside | Perlin height modification | height_offset: -0.2, scale: 0.02 |
| `[Forest] -> [surrounds] -> [Structure]` | Forest clearing | CA with exclusion zone | initial_density: 0.7, exclusion_radius: 10 |
| `[Mountain] -> [contains] -> [Cave]` | Mountain with cave | Perlin + CA overlay | height_multiplier: 3.0, cave_density: 0.3 |
| `[Ruins] -> [located_in] -> [Swamp]` | Swamp ruins | Perlin moisture + structure overlay | moisture: 0.8, structure_decay: 0.5 |
| `[Village] -> [near] -> [River]` | Riverside village | Perlin river path + flat area | river_width: 5, flat_radius: 20 |
| `[Desert] -> [borders] -> [Forest]` | Desert-forest transition | Gradient biome blend | transition_width: 50 |
| `[Ancient Structure] -> [hidden_in] -> [Dense Forest]` | Hidden structure | High-density forest + clearing | forest_density: 0.9, clearing_size: 15 |
| `[Town] -> [contains] -> [Market]` | Town with district | Grid-based layout | grid_size: 32, district_count: 4 |
| `[Cliffs] -> [above] -> [Beach]` | Coastal cliffs | Height step function | cliff_height: 0.6, beach_width: 20 |
| `[Lake] -> [inside] -> [Crater]` | Crater lake | Radial height depression | crater_radius: 50, depth: 0.4 |
| `[Bridge] -> [crosses] -> [River]` | Bridge placement | River detection + structure | bridge_width: 3, support_spacing: 10 |
| `[Road] -> [connects] -> [Location A, Location B]` | Road network | A* pathfinding on terrain | road_width: 2, smoothness: 0.7 |
| `[Dense Vegetation] -> [covers] -> [Area]` | Dense vegetation | CA vegetation overlay | vegetation_density: 0.8, cluster_size: 5 |
| `[Sparse Trees] -> [scattered_across] -> [Plains]` | Scattered trees | Poisson disk sampling | tree_density: 0.1, min_distance: 10 |
| `[Dangerous Area] -> [surrounds] -> [Location]` | Hazard zone | Radial hazard gradient | hazard_radius: 30, intensity: 0.8 |

### 4.4 Terrain Generation Flow

```mermaid
flowchart TB
    subgraph Input[Triple Input]
        TRIPLES[O-R-O Triples]
        PARAMS[Global Parameters]
    end
    
    subgraph PatternMatching[Pattern Matching]
        MATCH[Pattern Matcher]
        RESOLVE[Conflict Resolver]
        MERGE[Parameter Merger]
    end
    
    subgraph BaseGeneration[Base Terrain Generation]
        SEED[Seed Generation]
        PERLIN[Perlin Noise Generation]
        CA[Cellular Automata Generation]
        COMBINE[Layer Combination]
    end
    
    subgraph FeatureOverlay[Feature Overlay]
        WATER[Water Features]
        VEGETATION[Vegetation Layer]
        STRUCTURES[Structure Zones]
        ROADS[Road Network]
    end
    
    subgraph AffordanceCalc[Affordance Calculation]
        BASE[Affordance Base]
        OVERLAY[Affordance Overlay]
        COMPOSE[Final Composition]
    end
    
    subgraph Output[Output]
        HEIGHTMAP[3D Heightmap]
        BIOMES[Biome Map]
        AFFORD[Affordance Map]
        META[Generation Metadata]
    end
    
    TRIPLES --> MATCH
    PARAMS --> MATCH
    MATCH --> RESOLVE
    RESOLVE --> MERGE
    MERGE --> SEED
    
    SEED --> PERLIN
    SEED --> CA
    PERLIN --> COMBINE
    CA --> COMBINE
    
    COMBINE --> WATER
    COMBINE --> VEGETATION
    COMBINE --> STRUCTURES
    COMBINE --> ROADS
    
    WATER --> BASE
    VEGETATION --> BASE
    STRUCTURES --> BASE
    ROADS --> BASE
    
    BASE --> OVERLAY
    OVERLAY --> COMPOSE
    
    COMBINE --> HEIGHTMAP
    COMBINE --> BIOMES
    COMPOSE --> AFFORD
    MERGE --> META
```

### 4.5 Biome Definition Table

| Biome | Height Range | Moisture | Vegetation | Features | Affordance Base |
|-------|--------------|----------|------------|----------|-----------------|
| **Ocean** | -1.0 to -0.3 | 1.0 | None | Waves, depths | SWIMMABLE, DEEP_WATER |
| **Beach** | -0.3 to -0.1 | 0.6 | Sparse | Sand dunes | WALKABLE, SWIMMABLE_EDGE |
| **Plains** | -0.1 to 0.2 | 0.4 | Grass | Rolling hills | WALKABLE, FARMABLE |
| **Forest** | 0.0 to 0.3 | 0.6 | Dense | Trees, undergrowth | WALKABLE, FORAGEABLE, HUNTABLE |
| **Dense Forest** | 0.0 to 0.3 | 0.7 | Very Dense | Thick trees, limited visibility | WALKABLE_SLOW, HIDEABLE, DANGEROUS |
| **Swamp** | -0.1 to 0.1 | 0.9 | Marsh plants | Mud, standing water | WALKABLE_SLOW, SWIMMABLE_PARTIAL, DANGEROUS |
| **Desert** | 0.0 to 0.3 | 0.1 | Sparse | Sand dunes, cacti | WALKABLE, DANGEROUS_HEAT |
| **Mountain** | 0.3 to 0.7 | 0.3 | Sparse | Cliffs, rocks | CLIMBABLE, DANGEROUS_FALL |
| **High Mountain** | 0.7 to 1.0 | 0.2 | None | Snow, ice | CLIMBABLE_HARD, DANGEROUS_COLD, BLOCKED |
| **Tundra** | 0.1 to 0.3 | 0.3 | Lichen | Permafrost, ice | WALKABLE, DANGEROUS_COLD |
| **Jungle** | 0.0 to 0.4 | 0.9 | Very Dense | Vines, thick canopy | WALKABLE_SLOW, FORAGEABLE, DANGEROUS |
| **Volcanic** | 0.2 to 0.5 | 0.0 | None | Lava, ash | DANGEROUS_FIRE, BLOCKED |
| **Crystal Caves** | -0.5 to 0.0 | 0.5 | None | Crystals, underground | WALKABLE, MINEABLE, DARK |
| **Ruins** | 0.0 to 0.2 | 0.5 | Overgrown | Collapsed structures | WALKABLE, EXPLOREABLE, LOOTABLE |
| **Settlement** | 0.0 to 0.1 | 0.5 | Cultivated | Buildings, roads | WALKABLE, INTERACTABLE, SAFE |

---

## 5. Affordance-Layer Alignment

### 5.1 Affordance Definition Table

| Affordance | Description | Visual Indicator | Interaction |
|------------|-------------|------------------|-------------|
| **WALKABLE** | Terrain can be traversed on foot | Solid ground texture | Normal movement speed |
| **WALKABLE_SLOW** | Terrain can be traversed but with reduced speed | Mud/deep sand texture | 50% movement speed |
| **CLIMBABLE** | Terrain can be climbed with appropriate skills | Rocky texture with handholds | Climbing animation, skill check |
| **CLIMBABLE_HARD** | Difficult climbing requiring high skill | Sheer cliff texture | 25% success rate without equipment |
| **SWIMMABLE** | Water deep enough for swimming | Water surface animation | Swimming mode activated |
| **SWIMMABLE_PARTIAL** | Shallow water, wading possible | Rippled water texture | 75% movement speed |
| **SWIMMABLE_EDGE** | Shallow water at edge | Gradual water depth gradient | Transition zone |
| **DEEP_WATER** | Water too deep to stand | Dark water texture | Swimming required, drowning risk |
| **INTERACTABLE** | Object can be interacted with | Highlight on hover | Interaction menu appears |
| **COLLECTIBLE** | Item can be picked up | Sparkle/glow effect | Add to inventory |
| **MINEABLE** | Resource can be extracted | Ore vein texture | Mining animation, resource gained |
| **FORAGEABLE** | Plants can be gathered | Plant cluster texture | Gathering animation |
| **HUNTABLE** | Animals can be hunted | Animal presence | Combat/hunting mechanics |
| **LOOTABLE** | Container holds items | Container texture | Loot menu opens |
| **EXPLOREABLE** | Area contains secrets | Mysterious texture | Discovery mechanics |
| **READABLE** | Text can be read | Book/sign texture | Text display |
| **USABLE** | Object has functional use | Gear/lever texture | Activation mechanics |
| **CONSUMABLE** | Item can be consumed | Food/potion texture | Consumption effect |
| **HIDEABLE** | Player can hide in this area | Dense foliage/shadow texture | Stealth mode bonus |
| **FARMABLE** | Land can be cultivated | Fertile soil texture | Farming mechanics |
| **DANGEROUS** | Terrain causes damage | Hazard texture, warning icon | Damage over time |
| **DANGEROUS_FIRE** | Fire damage hazard | Flame/lava texture | Fire damage, burning effect |
| **DANGEROUS_COLD** | Cold damage hazard | Ice/snow texture | Cold damage, slow effect |
| **DANGEROUS_HEAT** | Heat damage hazard | Heat shimmer texture | Heat damage, exhaustion |
| **DANGEROUS_FALL** | Fall damage risk | Cliff edge warning | Fall damage on drop |
| **DANGEROUS_POISON** | Poison hazard | Toxic texture, skull icon | Poison damage over time |
| **SAFE** | Safe zone, no hazards | Peaceful texture | No damage, rest possible |
| **BLOCKED** | Impassable terrain | Barrier texture | Movement blocked |
| **DARK** | Requires light source | Shadow texture | Visibility reduced |
| **QUEST_LOCATION** | Quest-related area | Quest marker | Quest trigger zone |

### 5.2 Affordance Bitmask Specification

#### 5.2.1 16-Bit Affordance Mask Structure

| Bit Position | Affordance | Hex Value | Binary | Description |
|--------------|------------|-----------|--------|-------------|
| 0 | WALKABLE | 0x0001 | 0000000000000001 | Basic traversal |
| 1 | CLIMBABLE | 0x0002 | 0000000000000010 | Vertical movement |
| 2 | SWIMMABLE | 0x0004 | 0000000000000100 | Water traversal |
| 3 | INTERACTABLE | 0x0008 | 0000000000001000 | Object interaction |
| 4 | COLLECTIBLE | 0x0010 | 0000000000010000 | Item collection |
| 5 | DANGEROUS | 0x0020 | 0000000000100000 | Hazard warning |
| 6 | BLOCKED | 0x0040 | 0000000001000000 | Movement blocked |
| 7 | HIDEABLE | 0x0080 | 00000000010000000 | Stealth possible |
| 8 | FORAGEABLE | 0x0100 | 0000000100000000 | Resource gathering |
| 9 | MINEABLE | 0x0200 | 0000001000000000 | Mining possible |
| 10 | DARK | 0x0400 | 0000010000000000 | Light required |
| 11 | QUEST_LOCATION | 0x0800 | 0000100000000000 | Quest marker |
| 12 | SAFE | 0x1000 | 0001000000000000 | Safe zone |
| 13 | EXPLOREABLE | 0x2000 | 0010000000000000 | Discovery zone |
| 14 | LOOTABLE | 0x4000 | 0100000000000000 | Loot container |
| 15 | SPECIAL | 0x8000 | 1000000000000000 | Special interaction |

#### 5.2.2 Extended Affordance Mask (32-bit)

| Bit Position | Affordance | Hex Value | Description |
|--------------|------------|-----------|-------------|
| 16 | WALKABLE_SLOW | 0x10000 | Slow movement terrain |
| 17 | CLIMBABLE_HARD | 0x20000 | Difficult climbing |
| 18 | SWIMMABLE_PARTIAL | 0x40000 | Wading depth |
| 19 | SWIMMABLE_EDGE | 0x80000 | Shallow edge |
| 20 | DEEP_WATER | 0x100000 | Deep water zone |
| 21 | DANGEROUS_FIRE | 0x200000 | Fire hazard |
| 22 | DANGEROUS_COLD | 0x400000 | Cold hazard |
| 23 | DANGEROUS_HEAT | 0x800000 | Heat hazard |
| 24 | DANGEROUS_FALL | 0x1000000 | Fall hazard |
| 25 | DANGEROUS_POISON | 0x2000000 | Poison hazard |
| 26 | FARMABLE | 0x4000000 | Farming zone |
| 27 | HUNTABLE | 0x8000000 | Hunting zone |
| 28 | READABLE | 0x10000000 | Text readable |
| 29 | USABLE | 0x20000000 | Functional object |
| 30 | CONSUMABLE | 0x40000000 | Consumable item |
| 31 | RESERVED | 0x80000000 | Future use |

### 5.3 Affordance Blending Rules Table

| Layer 1 | Layer 2 | Blend Mode | Result | Description |
|---------|---------|------------|--------|-------------|
| WALKABLE | WALKABLE_SLOW | MIN | WALKABLE_SLOW | Slower speed dominates |
| WALKABLE | DANGEROUS | ADD | WALKABLE + DANGEROUS | Can walk but takes damage |
| WALKABLE | BLOCKED | OVERRIDE | BLOCKED | Blocking takes priority |
| SWIMMABLE | DEEP_WATER | MAX | DEEP_WATER | Deeper water dominates |
| CLIMBABLE | DANGEROUS_FALL | ADD | CLIMBABLE + DANGEROUS_FALL | Climbing with fall risk |
| INTERACTABLE | COLLECTIBLE | ADD | INTERACTABLE + COLLECTIBLE | Both affordances available |
| HIDEABLE | DANGEROUS | ADD | HIDEABLE + DANGEROUS | Can hide but risky |
| SAFE | DANGEROUS | OVERRIDE | SAFE | Safe zones remove danger |
| FORAGEABLE | MINEABLE | ADD | FORAGEABLE + MINEABLE | Multiple resource types |
| DARK | SAFE | ADD | DARK + SAFE | Safe but dark |
| QUEST_LOCATION | ANY | ADD | QUEST_LOCATION + ANY | Quest marker preserved |
| WALKABLE | WATER | REPLACE | SWIMMABLE | Water converts walkable |
| CLIMBABLE | BLOCKED | OVERRIDE | BLOCKED | Cannot climb if blocked |
| INTERACTABLE | BLOCKED | OVERRIDE | BLOCKED | Cannot interact if blocked |
| DANGEROUS_FIRE | DANGEROUS_COLD | XOR | NEUTRAL | Opposing dangers cancel |

### 5.4 Affordance Calculation Flow

```mermaid
flowchart TB
    subgraph Input[Terrain Input]
        HEIGHT[Heightmap]
        BIOME[Biome Map]
        WATER[Water Map]
        STRUCT[Structure Map]
    end
    
    subgraph BaseCalc[Base Affordance Calculation]
        BIOME_AFF[Biome Affordances]
        HEIGHT_AFF[Height Affordances]
        WATER_AFF[Water Affordances]
        MERGE_AFF[Affordance Merge]
    end
    
    subgraph ObjectOverlay[Object Affordance Overlay]
        STRUCT_AFF[Structure Affordances]
        ITEM_AFF[Item Affordances]
        NPC_AFF[NPC Affordances]
        OVERLAY_AFF[Affordance Overlay]
    end
    
    subgraph ContextMod[Contextual Modifiers]
        WEATHER[Weather Modifiers]
        TIME[Time Modifiers]
        QUEST[Quest Modifiers]
        APPLY_MOD[Apply Modifiers]
    end
    
    subgraph BitmaskComp[Bitmask Composition]
        CALC_BIT[Calculate Bitmask]
        BLEND_BIT[Blend Adjacent]
        FINAL_BIT[Final Bitmask]
    end
    
    subgraph VisualOutput[Visual Output]
        ICON[Icon Generation]
        COLOR[Color Mapping]
        ANIM[Animation Assignment]
        BLEND_VIS[Visual Blend]
    end
    
    HEIGHT --> HEIGHT_AFF
    BIOME --> BIOME_AFF
    WATER --> WATER_AFF
    STRUCT --> STRUCT_AFF
    
    BIOME_AFF --> MERGE_AFF
    HEIGHT_AFF --> MERGE_AFF
    WATER_AFF --> MERGE_AFF
    
    MERGE_AFF --> OVERLAY_AFF
    STRUCT_AFF --> OVERLAY_AFF
    ITEM_AFF --> OVERLAY_AFF
    NPC_AFF --> OVERLAY_AFF
    
    OVERLAY_AFF --> APPLY_MOD
    WEATHER --> APPLY_MOD
    TIME --> APPLY_MOD
    QUEST --> APPLY_MOD
    
    APPLY_MOD --> CALC_BIT
    CALC_BIT --> BLEND_BIT
    BLEND_BIT --> FINAL_BIT
    
    FINAL_BIT --> ICON
    FINAL_BIT --> COLOR
    FINAL_BIT --> ANIM
    
    ICON --> BLEND_VIS
    COLOR --> BLEND_VIS
    ANIM --> BLEND_VIS
```

### 5.5 Visual Affordance Indicators Table

| Affordance | Icon | Color | Animation | UI Priority |
|------------|------|-------|-----------|-------------|
| WALKABLE | None | Default terrain | None | 0 |
| WALKABLE_SLOW | Footprint icon | Yellow tint | None | 1 |
| CLIMBABLE | Handhold icon | Orange | None | 3 |
| SWIMMABLE | Wave icon | Blue | Water ripple | 2 |
| INTERACTABLE | Hand icon | Cyan | Pulse highlight | 5 |
| COLLECTIBLE | Sparkle | Gold | Glow pulse | 6 |
| DANGEROUS | Warning triangle | Red | Danger pulse | 8 |
| BLOCKED | X mark | Dark gray | None | 4 |
| HIDEABLE | Eye icon | Purple | None | 3 |
| FORAGEABLE | Leaf icon | Green | None | 4 |
| MINEABLE | Pickaxe icon | Brown | None | 4 |
| DARK | Moon icon | Dark blue | Flicker | 2 |
| QUEST_LOCATION | Quest marker | Yellow | Star pulse | 10 |
| SAFE | Shield icon | Green | Soft glow | 1 |
| EXPLOREABLE | Magnifier icon | Teal | None | 5 |
| LOOTABLE | Chest icon | Gold | Shimmer | 7 |
| DANGEROUS_FIRE | Flame icon | Orange-red | Flame flicker | 9 |
| DANGEROUS_COLD | Snowflake icon | Ice blue | Frost shimmer | 9 |
| DANGEROUS_HEAT | Sun icon | Bright orange | Heat shimmer | 9 |
| DANGEROUS_FALL | Falling icon | Red | None | 8 |

---

## 6. Structure Placement

### 6.1 Structure Schema Table

| Field | Type | Description | Constraints |
|-------|------|-------------|-------------|
| **structure_id** | string | Unique structure identifier | UUID format, required |
| **structure_type** | string | Type classification | enum: building, ruin, natural, monument, infrastructure, required |
| **structure_name** | string | Display name | max: 128 chars, required |
| **position** | object | World position | required |
| **position.x** | float | X coordinate | required |
| **position.y** | float | Y coordinate | required |
| **position.z** | float | Z coordinate | required |
| **rotation** | object | Rotation in degrees | required |
| **rotation.x** | float | X rotation | default: 0 |
| **rotation.y** | float | Y rotation | default: 0 |
| **rotation.z** | float | Z rotation | default: 0 |
| **scale** | object | Scale multipliers | required |
| **scale.x** | float | X scale | min: 0.1, max: 10.0, default: 1.0 |
| **scale.y** | float | Y scale | min: 0.1, max: 10.0, default: 1.0 |
| **scale.z** | float | Z scale | min: 0.1, max: 10.0, default: 1.0 |
| **affordances** | integer | Affordance bitmask | 32-bit integer, required |
| **metadata** | object | Additional properties | optional |
| **metadata.age** | string | Structure age | enum: ancient, old, mature, young, new |
| **metadata.condition** | string | Physical condition | enum: pristine, good, fair, poor, ruined |
| **metadata.faction_id** | string | Owning faction | UUID format |
| **metadata.quest_id** | string | Associated quest | UUID format |
| **metadata.interior** | boolean | Has interior space | default: false |
| **metadata.enterable** | boolean | Can be entered | default: false |
| **children** | array | Child structures/objects | max: 100 items |
| **parent_id** | string | Parent structure reference | UUID format |

### 6.2 Placement Rules Table

| Rule ID | Condition | Constraint | Priority |
|---------|-----------|------------|----------|
| **SP-001** | Structure requires flat ground | Max slope angle: 15 degrees | Critical |
| **SP-002** | Structure requires specific biome | Must match biome whitelist | Critical |
| **SP-003** | Structure has minimum clearance | No other structures within radius | High |
| **SP-004** | Structure requires water access | Must be within distance of water | High |
| **SP-005** | Structure has maximum elevation | Height above sea level limit | Medium |
| **SP-006** | Structure requires road access | Must connect to road network | Medium |
| **SP-007** | Structure has orientation preference | Face specific direction | Low |
| **SP-008** | Structure requires specific terrain | Terrain type must match | Critical |
| **SP-009** | Structure has cluster behavior | Spawn near similar structures | Medium |
| **SP-010** | Structure avoids hazards | No DANGEROUS terrain within radius | High |
| **SP-011** | Structure requires resources | Must be near resource nodes | Medium |
| **SP-012** | Structure has population limit | Max count per area | Medium |
| **SP-013** | Structure respects quest zones | Quest locations have priority | High |
| **SP-014** | Structure has line-of-sight needs | Must have clear view to target | Low |
| **SP-015** | Structure requires NPC presence | Must have NPC spawn points | Medium |

### 6.3 Structure Generation Flow

```mermaid
flowchart TB
    subgraph Input[Triple Extraction]
        TRIPLE[O-R-O Triple]
        PARSE[Triple Parser]
        ENTITY[Entity Extraction]
    end
    
    subgraph Selection[Structure Selection]
        TYPE[Type Determination]
        LIBRARY[Library Lookup]
        VARIANT[Variant Selection]
        CONFIG[Configuration]
    end
    
    subgraph Placement[Placement Validation]
        BIOME[Biome Check]
        TERRAIN[Terrain Check]
        CLEARANCE[Clearance Check]
        CONSTRAINTS[Constraint Check]
    end
    
    subgraph Transform[Transform Generation]
        POSITION[Position Calculation]
        ROTATION[Rotation Calculation]
        SCALE[Scale Calculation]
        FINAL[Final Transform]
    end
    
    subgraph Affordance[Affordance Assignment]
        BASE[Base Affordances]
        CONTEXT[Context Modifiers]
        BITMASK[Bitmask Generation]
    end
    
    subgraph Output[Engine Output]
        SERIAL[Serialization]
        QUEUE[Output Queue]
        TRANS[Transmission]
    end
    
    TRIPLE --> PARSE
    PARSE --> ENTITY
    ENTITY --> TYPE
    
    TYPE --> LIBRARY
    LIBRARY --> VARIANT
    VARIANT --> CONFIG
    
    CONFIG --> BIOME
    BIOME -->|Valid| TERRAIN
    BIOME -->|Invalid| REJECT[Reject Placement]
    TERRAIN -->|Valid| CLEARANCE
    TERRAIN -->|Invalid| REJECT
    CLEARANCE -->|Valid| CONSTRAINTS
    CLEARANCE -->|Invalid| REJECT
    CONSTRAINTS -->|Valid| POSITION
    CONSTRAINTS -->|Invalid| REJECT
    
    POSITION --> ROTATION
    ROTATION --> SCALE
    SCALE --> FINAL
    
    FINAL --> BASE
    BASE --> CONTEXT
    CONTEXT --> BITMASK
    
    BITMASK --> SERIAL
    SERIAL --> QUEUE
    QUEUE --> TRANS
    
    REJECT --> LOG[Log Rejection]
```

---

## 7. Engine Output Interface

### 7.1 Output Schema Table

| Field | Type | Description | Constraints |
|-------|------|-------------|-------------|
| **generation_id** | string | Unique generation identifier | UUID format, required |
| **timestamp** | string | Generation timestamp | ISO 8601 format, required |
| **narrative_source** | string | Source narrative document ID | UUID format, required |
| **confidence_score** | float | Overall generation confidence | min: 0.0, max: 1.0, required |

#### 7.1.1 Terrain Data Schema

| Field | Type | Description | Constraints |
|-------|------|-------------|-------------|
| terrain.width | integer | Terrain width in units | min: 64, max: 1024, required |
| terrain.height | integer | Terrain height in units | min: 64, max: 1024, required |
| terrain.heightmap | array | 2D array of height values (3D terrain) | float values 0.0-1.0, required |
| terrain.biome_map | array | 2D array of biome indices | integer indices, required |
| terrain.moisture_map | array | 2D array of moisture values | float values 0.0-1.0, optional |
| terrain.temperature_map | array | 2D array of temperature values | float values 0.0-1.0, optional |
| terrain.seed | integer | Generation seed used | required |
| terrain.perlin_config | object | Perlin noise configuration | required |
| terrain.ca_config | object | Cellular automata configuration | optional |

#### 7.1.2 Object Placements Schema

| Field | Type | Description | Constraints |
|-------|------|-------------|-------------|
| objects.structures | array | List of structure placements | max: 1000 items |
| objects.structures[].structure_id | string | Structure identifier | UUID format |
| objects.structures[].type | string | Structure type | required |
| objects.structures[].position | object | World position | required |
| objects.structures[].rotation | object | Rotation in degrees | required |
| objects.structures[].scale | object | Scale multipliers | required |
| objects.structures[].affordances | integer | Affordance bitmask | required |
| objects.vegetation | array | List of vegetation placements | max: 10000 items |
| objects.vegetation[].type | string | Vegetation type | required |
| objects.vegetation[].position | object | World position | required |
| objects.vegetation[].scale | float | Uniform scale | min: 0.5, max: 2.0 |
| objects.items | array | List of item placements | max: 500 items |
| objects.items[].item_id | string | Item identifier | UUID format |
| objects.items[].type | string | Item type | required |
| objects.items[].position | object | World position | required |
| objects.items[].affordances | integer | Affordance bitmask | required |

#### 7.1.3 Affordance Layers Schema

| Field | Type | Description | Constraints |
|-------|------|-------------|-------------|
| affordances.map | array | 2D array of affordance bitmasks | 32-bit integers, required |
| affordances.legend | object | Affordance type to bit mapping | required |
| affordances.blend_rules | array | Applied blending rules | optional |
| affordances.visual_indicators | array | Visual indicator configurations | optional |

#### 7.1.4 Metadata Schema

| Field | Type | Description | Constraints |
|-------|------|-------------|-------------|
| metadata.triples_used | array | O-R-O triples that influenced generation | max: 100 items |
| metadata.triples_used[].triple_id | string | Triple identifier | UUID format |
| metadata.triples_used[].confidence | float | Triple confidence score | required |
| metadata.generation_time_ms | integer | Total generation time | required |
| metadata.llm_calls | integer | Number of LLM calls made | required |
| metadata.fallback_used | boolean | Whether fallback was triggered | required |
| metadata.warnings | array | Generation warnings | optional |
| metadata.warnings[].code | string | Warning code | required |
| metadata.warnings[].message | string | Warning message | required |

### 7.2 Godot Integration Table

| Data Type | Godot Node | Format | Transmission |
|-----------|------------|--------|--------------|
| **Heightmap** | HeightMapShape3D | Float array | JSON via WebSocket |
| **Biome Map** | GridMap/TileMap | Integer array | JSON via WebSocket |
| **Structure Placements** | Node3D children | Position/Rotation/Scale | JSON via WebSocket |
| **Vegetation** | MultiMesh | Transform array | Binary via WebSocket |
| **Affordance Map** | Custom GridMap/3D Grid | Integer array | JSON via WebSocket |
| **Visual Indicators** | Sprite2D/3D | Configuration objects | JSON via WebSocket |
| **Item Placements** | Area3D | Position/Type pairs | JSON via WebSocket |
| **Navigation Mesh** | NavigationRegion3D | Pre-baked navmesh | Binary via WebSocket |
| **Lighting Data** | DirectionalLight3D | Configuration | JSON via WebSocket |
| **Environment** | WorldEnvironment | Configuration | JSON via WebSocket |

### 7.3 Output Serialization Flow

```mermaid
sequenceDiagram
    participant PCG as PCG Module
    participant VAL as Validator
    participant SER as Serializer
    participant PACK as Packer
    participant WS as WebSocket
    participant ENG as Game Engine
    
    Note over PCG,ENG: Output Serialization Flow
    
    PCG->>VAL: Generation Complete
    VAL->>VAL: Validate Terrain Data
    VAL->>VAL: Validate Object Placements
    VAL->>VAL: Validate Affordance Layers
    
    alt Validation Failed
        VAL-->>PCG: Validation Error
        PCG->>PCG: Apply Fallback
        PCG->>VAL: Retry Validation
    end
    
    VAL-->>SER: Validation Passed
    
    SER->>SER: Serialize Terrain to JSON
    SER->>SER: Serialize Objects to JSON
    SER->>SER: Serialize Affordances to JSON
    SER->>SER: Serialize Metadata
    
    SER->>PACK: Serialized Data
    PACK->>PACK: Calculate Payload Size
    PACK->>PACK: Compress if Needed
    PACK->>PACK: Add Checksum
    
    PACK->>WS: Transmit Payload
    
    WS->>ENG: WebSocket Message
    ENG->>ENG: Parse JSON
    ENG->>ENG: Validate Checksum
    ENG->>ENG: Deserialize Data
    ENG->>ENG: Instantiate Objects
    
    ENG-->>WS: Acknowledgment
    WS-->>PCG: Transmission Complete
    
    PCG->>PCG: Log Generation Metadata
```

---

## 8. Security & Robustness

### 8.1 Extraction Error Handling Table

| Error Type | Cause | Fallback Action | Log Level |
|------------|-------|-----------------|-----------|
| **EE-001** | LLM response timeout | Use cached extraction or default triples | Error |
| **EE-002** | LLM response malformed JSON | Attempt repair parsing, else use defaults | Warning |
| **EE-003** | Triple schema validation failed | Reject invalid triples, continue with valid | Warning |
| **EE-004** | Empty extraction result | Use fallback triple set from template | Warning |
| **EE-005** | Confidence score below threshold | Flag for manual review, use with warning | Info |
| **EE-006** | Duplicate triple detected | Skip duplicate, log occurrence | Info |
| **EE-007** | Entity type inference failed | Default to generic entity type | Warning |
| **EE-008** | Relation type unknown | Map to closest known type | Warning |
| **EE-009** | Context extraction failed | Proceed without context | Info |
| **EE-010** | ChromaDB storage failure | Retry with exponential backoff, then local cache | Error |

### 8.2 Generation Error Handling Table

| Error Type | Cause | Fallback Action | Log Level |
|------------|-------|-----------------|-----------|
| **GE-001** | No matching terrain pattern | Use default terrain parameters | Warning |
| **GE-002** | Perlin noise generation failed | Use flat terrain with seed variation | Error |
| **GE-003** | Cellular automata failed | Skip CA layer, use Perlin only | Warning |
| **GE-004** | Biome selection conflict | Use priority-based resolution | Info |
| **GE-005** | Structure placement failed | Skip structure, continue generation | Warning |
| **GE-006** | Affordance calculation error | Use base affordances only | Warning |
| **GE-007** | Bitmask overflow | Truncate to 32-bit, log warning | Warning |
| **GE-008** | Serialization failed | Retry with simplified output | Error |
| **GE-009** | Payload size exceeded | Split into multiple transmissions | Warning |
| **GE-010** | WebSocket transmission failed | Queue for retry, use local cache | Error |

### 8.3 Validation Constraints Table

| Constraint | Value | Enforcement | Description |
|------------|-------|-------------|-------------|
| **Max Narrative Length** | 100,000 characters | Truncate with warning | Prevent memory overflow |
| **Max Triples per Extraction** | 500 | Stop extraction, log | Prevent triple explosion |
| **Min Confidence Threshold** | 0.3 | Filter low-confidence triples | Quality assurance |
| **Max Terrain Resolution** | 1024x1024 | Reject larger requests | Performance limit |
| **Max Structures per Generation** | 1,000 | Truncate with warning | Engine limit |
| **Max Vegetation per Generation** | 10,000 | Truncate with warning | Performance limit |
| **Max Items per Generation** | 500 | Truncate with warning | Balance limit |
| **Max Payload Size** | 50 MB | Split transmission | Network limit |
| **Max Generation Time** | 30 seconds | Use fallback generation | Responsiveness |
| **Max LLM Retries** | 3 | Use cached/default | Prevent hanging |

---

## 9. Audit & Observability

### 9.1 Extraction Metrics Table

| Metric | Type | Target | Alert Threshold | Description |
|--------|------|--------|-----------------|-------------|
| **extraction_latency_ms** | Histogram | <2000 | >5000 | Time to extract triples from narrative |
| **triples_extracted_count** | Counter | Variable | <1 or >500 | Number of triples per extraction |
| **extraction_success_rate** | Gauge | >0.95 | <0.85 | Ratio of successful extractions |
| **llm_call_count** | Counter | Variable | >10 per extraction | LLM API calls per extraction |
| **validation_pass_rate** | Gauge | >0.90 | <0.80 | Ratio of triples passing validation |
| **average_confidence_score** | Gauge | >0.7 | <0.5 | Mean confidence of extracted triples |
| **duplicate_triple_rate** | Gauge | <0.05 | >0.15 | Ratio of duplicate triples detected |
| **fallback_usage_rate** | Gauge | <0.10 | >0.25 | Ratio of fallback triple usage |
| **storage_latency_ms** | Histogram | <100 | >500 | Time to store triples in ChromaDB |
| **extraction_queue_depth** | Gauge | <10 | >50 | Pending extraction requests |

### 9.2 Generation Metrics Table

| Metric | Type | Target | Alert Threshold | Description |
|--------|------|--------|-----------------|-------------|
| **generation_latency_ms** | Histogram | <10000 | >30000 | Total terrain generation time |
| **perlin_generation_ms** | Histogram | <500 | >2000 | Perlin noise generation time |
| **ca_generation_ms** | Histogram | <1000 | >5000 | Cellular automata generation time |
| **structure_placement_ms** | Histogram | <2000 | >10000 | Structure placement time |
| **affordance_calculation_ms** | Histogram | <500 | >2000 | Affordance calculation time |
| **serialization_ms** | Histogram | <200 | >1000 | JSON serialization time |
| **transmission_ms** | Histogram | <100 | >500 | WebSocket transmission time |
| **terrain_resolution** | Gauge | 256x256 | >1024x1024 | Generated terrain dimensions |
| **structure_count** | Counter | Variable | >1000 | Structures placed per generation |
| **vegetation_count** | Counter | Variable | >10000 | Vegetation instances per generation |

### 9.3 Quality Metrics Table

| Metric | Type | Target | Alert Threshold | Description |
|--------|------|--------|-----------------|-------------|
| **narrative_grounding_score** | Gauge | >0.85 | <0.70 | How well terrain matches narrative |
| **affordance_accuracy** | Gauge | >0.90 | <0.80 | Correct affordance assignments |
| **biome_distribution_variance** | Gauge | <0.3 | >0.6 | Biome distribution evenness |
| **structure_placement_validity** | Gauge | >0.95 | <0.85 | Valid structure placements ratio |
| **triple_coverage_ratio** | Gauge | >0.80 | <0.60 | Triples reflected in generation |
| **visual_blend_quality** | Gauge | >0.85 | <0.70 | Tile blending smoothness |
| **generation_reproducibility** | Gauge | 1.0 | <0.99 | Same seed = same output |
| **player_accessibility_ratio** | Gauge | >0.90 | <0.75 | Reachable area percentage |
| **hazard_distribution_score** | Gauge | 0.10-0.20 | <0.05 or >0.40 | Dangerous terrain ratio |
| **quest_location_coverage** | Gauge | 1.0 | <0.95 | Quest locations properly placed |

---

## Appendix A: O-R-O Triple Examples

### A.1 Spatial Relationship Examples

```json
{
  "triple_id": "550e8400-e29b-41d4-a716-446655440001",
  "subject": {
    "entity_name": "Elven Ruins",
    "entity_type": "structure",
    "properties": {
      "size": "large",
      "age": "ancient",
      "condition": "ruined"
    }
  },
  "relation": {
    "action": "contained_within",
    "relation_type": "spatial",
    "directionality": "unidirectional",
    "strength": 0.95
  },
  "object": {
    "entity_name": "Poisoned Marsh",
    "entity_type": "biome",
    "properties": {
      "size": "large",
      "condition": "dangerous"
    }
  },
  "context": {
    "location_name": "Eastern Wetlands",
    "spatial_reference": {
      "distance": "inside",
      "direction": null
    }
  },
  "confidence": 0.92,
  "source_id": "550e8400-e29b-41d4-a716-446655440000",
  "extraction_timestamp": "2026-03-10T15:30:00Z",
  "validation_status": "valid"
}
```

### A.2 Descriptive Relationship Example

```json
{
  "triple_id": "550e8400-e29b-41d4-a716-446655440002",
  "subject": {
    "entity_name": "Dark Forest",
    "entity_type": "biome",
    "properties": {
      "size": "huge",
      "age": "ancient"
    }
  },
  "relation": {
    "action": "has_property",
    "relation_type": "descriptive",
    "directionality": "unidirectional",
    "strength": 0.85
  },
  "object": {
    "entity_name": "Dense Vegetation",
    "entity_type": "feature",
    "properties": {
      "size": "large"
    }
  },
  "context": {
    "conditions": [
      {"type": "weather", "value": "foggy"},
      {"type": "time", "value": "eternal_twilight"}
    ]
  },
  "confidence": 0.88,
  "source_id": "550e8400-e29b-41d4-a716-446655440000",
  "extraction_timestamp": "2026-03-10T15:30:05Z",
  "validation_status": "valid"
}
```

---

## Appendix B: Generation Configuration Templates

### B.1 Forest Village Template

```json
{
  "template_id": "forest_village",
  "terrain": {
    "perlin": {
      "octaves": 4,
      "persistence": 0.5,
      "lacunarity": 2.0,
      "scale": 0.02
    },
    "biomes": ["forest", "clearing"],
    "features": ["stream", "paths"]
  },
  "structures": [
    {
      "type": "village_center",
      "count": 1,
      "placement": "clearing_center"
    },
    {
      "type": "house",
      "count": {"min": 5, "max": 15},
      "placement": "near_center"
    },
    {
      "type": "well",
      "count": 1,
      "placement": "village_center"
    }
  ],
  "affordances": {
    "base": ["WALKABLE", "SAFE"],
    "forest": ["HIDEABLE", "FORAGEABLE", "HUNTABLE"],
    "village": ["INTERACTABLE", "SAFE"]
  }
}
```

### B.2 Mountain Pass Template

```json
{
  "template_id": "mountain_pass",
  "terrain": {
    "perlin": {
      "octaves": 6,
      "persistence": 0.6,
      "lacunarity": 2.5,
      "scale": 0.015,
      "height_multiplier": 3.0
    },
    "biomes": ["mountain", "high_mountain", "path"],
    "features": ["cliffs", "caves"]
  },
  "structures": [
    {
      "type": "watchtower",
      "count": {"min": 1, "max": 3},
      "placement": "elevated_positions"
    },
    {
      "type": "bridge",
      "count": {"min": 1, "max": 2},
      "placement": "chasm_crossings"
    }
  ],
  "affordances": {
    "base": ["WALKABLE"],
    "cliffs": ["CLIMBABLE", "DANGEROUS_FALL"],
    "caves": ["EXPLOREABLE", "DARK"],
    "path": ["WALKABLE", "SAFE"]
  }
}
```

---

## Appendix C: Affordance Bitmask Calculation Examples

### C.1 Simple Terrain Affordance

| Terrain | Calculation | Result |
|---------|-------------|--------|
| Grass Plains | WALKABLE | 0x0001 |
| Shallow Water | WALKABLE + SWIMMABLE_PARTIAL | 0x0001 + 0x40000 = 0x40001 |
| Dense Forest | WALKABLE + HIDEABLE + FORAGEABLE | 0x0001 + 0x0080 + 0x0100 = 0x0181 |
| Cliff Face | CLIMBABLE + DANGEROUS_FALL | 0x0002 + 0x1000000 = 0x1000002 |
| Lava | DANGEROUS + DANGEROUS_FIRE + BLOCKED | 0x0020 + 0x200000 + 0x0040 = 0x200060 |

### C.2 Complex Affordance Blending

| Layer 1 | Layer 2 | Operation | Result |
|---------|---------|-----------|--------|
| Forest: 0x0181 | Path: 0x0001 | BLEND_PATH | Path overrides: 0x0001 |
| Water: 0x0004 | Bridge: 0x0001 | BRIDGE_OVERRIDE | Bridge allows walking: 0x0001 |
| Ruins: 0x4008 | Vegetation: 0x0180 | ADD | Combined: 0x4188 |
| Safe Zone: 0x1000 | Danger: 0x0020 | SAFE_OVERRIDE | Safe removes danger: 0x1000 |

---

**Document End**
