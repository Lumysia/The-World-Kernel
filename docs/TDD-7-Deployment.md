# TDD-7: Deployment & Operations Technical Design Document

**Document Status:** Approved  
**Version:** 1.0.0  
**Last Updated:** 2026-03-10  
**Author:** The World Kernel Architecture Team  
**Parent Document:** [TDD-0-Master.md](TDD-0-Master.md)

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Hardware Requirements](#2-hardware-requirements)
3. [Software Requirements](#3-software-requirements)
4. [Model Deployment](#4-model-deployment)
5. [Local-First Architecture](#5-local-first-architecture)
6. [Deployment Procedures](#6-deployment-procedures)
7. [Operations & Maintenance](#7-operations--maintenance)
8. [Security Considerations](#8-security-considerations)
9. [Compliance & Licensing](#9-compliance--licensing)
10. [Troubleshooting](#10-troubleshooting)
11. [Audit & Observability](#11-audit--observability)

---

## 1. Executive Summary

### 1.1 Deployment Philosophy

The World Kernel implements a **flexible deployment model** supporting both local and cloud-based LLM providers through LiteLLM. This architecture allows users to choose between local models (via Ollama) for privacy and cost savings, or cloud APIs (OpenAI, Anthropic) for quality and convenience.

| Principle | Implementation | Benefit |
|-----------|----------------|---------|
| **Provider Flexibility** | LiteLLM unified interface | Choose between local or cloud providers |
| **Local Option** | Ollama integration for local models | Zero API costs, complete privacy |
| **Cloud Option** | OpenAI, Anthropic, Azure support | Best quality, no hardware requirements |
| **No Telemetry** | Disabled by default, no data egress | User privacy preserved |

### 1.2 Key Deployment Principles

| Principle | Description | Enforcement |
|-----------|-------------|-------------|
| **Flexible Costs** | Choose local (free) or cloud (pay-per-use) | Configure provider via environment variables |
| **Privacy Options** | Local models keep data on machine | Use Ollama for complete privacy |
| **Minimal Hardware** | Cloud APIs need no GPU | Local models run on consumer hardware |
| **Deterministic Deployment** | Reproducible installation | Pinned dependencies, version locking |

### 1.3 Target Platforms

| Platform | Primary Target | Secondary Target | Notes |
|----------|----------------|------------------|-------|
| **macOS** | Apple Silicon M2+ | M1 baseline | Metal backend for GPU acceleration |
| **Windows** | NVIDIA RTX 3080+ | RTX 3060 12GB | CUDA backend for GPU acceleration |
| **Linux** | NVIDIA RTX 3080+ | AMD ROCm | CUDA primary, ROCm experimental |

### 1.4 Document Dependencies

| Document | Integration Points |
|----------|-------------------|
| [TDD-0-Master.md](TDD-0-Master.md) | Global architecture, technology stack, hardware requirements |
| [TDD-1-Bridge.md](TDD-1-Bridge.md) | API server deployment, checkpoint storage, configuration |
| [TDD-2-Genesis.md](TDD-2-Genesis.md) | Model loading, vector store deployment, inference configuration |
| [TDD-5-Eval.md](TDD-5-Eval.md) | Evaluation metrics, performance targets, monitoring |
| [TDD-6-Integration.md](TDD-6-Integration.md) | Engine integration, network configuration, fallback mechanisms |

---

## 2. Hardware Requirements

### 2.1 Minimum Requirements (Cloud API Mode)

| Component | Requirement | Purpose |
|-----------|------------|---------|
| **CPU** | 2 cores, 2.0GHz+ | Async I/O, state serialization |
| **RAM** | 4GB DDR4 | Vector store, runtime overhead |
| **GPU** | Not required | Cloud APIs handle inference |
| **Storage** | 10GB SSD | Vector database, checkpoints |
| **Network** | Required | API calls to cloud providers |

### 2.2 Minimum Requirements (Local Model Mode)

| Component | Requirement | Purpose |
|-----------|------------|---------|
| **CPU** | 4 cores, 2.5GHz+ | Async I/O, state serialization, inference |
| **RAM** | 16GB DDR4 | Model loading, vector store, runtime |
| **GPU VRAM** | 8GB (optional) | Accelerated local inference via Ollama |
| **Storage** | 50GB SSD | Local models, vector database, checkpoints |
| **Network** | Not required | Offline operation with local models |

### 2.3 Recommended Requirements (Local Model Mode)

| Component | Requirement | Purpose |
|-----------|------------|---------|
| **CPU** | 8+ cores, 3.0GHz+ | Parallel inference, reduced latency |
| **RAM** | 32GB DDR4/DDR5 | Larger models, multiple collections |
| **GPU VRAM** | 16GB+ | Larger local models via Ollama |
| **Storage** | 100GB NVMe SSD | Multiple local models, fast loading |
| **Platform** | Apple Silicon M2+ or NVIDIA RTX | Hardware acceleration for local models |

### 2.4 Provider Selection Guide

| Provider | Model Examples | Cost | Privacy | Quality | Use Case |
|----------|----------------|------|---------|---------|----------|
| **OpenAI** | gpt-4o, gpt-4-turbo, gpt-3.5-turbo | Per-token | Cloud | Excellent | Production, best quality |
| **Anthropic** | claude-3-opus, claude-3-sonnet | Per-token | Cloud | Excellent | Production, long context |
| **Azure OpenAI** | Same as OpenAI | Per-token | Cloud | Excellent | Enterprise, compliance |
| **Ollama (local)** | llama3, qwen2.5, mistral | Free | Local | Good | Privacy, offline, cost savings |
| **vLLM (local)** | Various open models | Free | Local | Good | High-throughput local inference |

### 2.5 Storage Requirements

| Data Type | Size | Growth Rate | Location |
|-----------|------|-------------|----------|
| **Local Models (Ollama)** | 4-20GB per model | Static | `~/.ollama/models/` |
| **Embedding Model** | 1.34GB | Static | `./models/embeddings/` |
| **ChromaDB Vector Store** | 1-5GB initial | 10-50MB per session | `./data/chroma/` |
| **Checkpoint Files** | 10-100MB each | 1-5MB per save | `./data/checkpoints/` |
| **World Bible Cache** | 50-200MB | Static | `./data/world_bible/` |
| **Log Files** | 10-100MB | 5-20MB per day | `./logs/` |
| **Configuration** | <1MB | Static | `./config/` |

### 2.6 Memory Allocation Guidelines

| Component | Cloud Mode | Local Mode (7B) | Local Mode (13B) |
|-----------|------------|-----------------|------------------|
| **LLM Model** | 0 (cloud) | 4-6GB | 8-10GB |
| **Embedding Model** | 1.5GB | 1.5GB | 1.5GB |
| **ChromaDB** | 500MB | 500MB-2GB | 500MB-2GB |
| **Python Runtime** | 500MB | 500MB-1GB | 500MB-1GB |
| **FastAPI Server** | 200MB | 200-500MB | 200-500MB |
| **System Overhead** | 1GB | 2GB | 2GB |
| **Total** | ~4GB | ~10GB | ~16GB |

---

## 3. Software Requirements

### 3.1 Operating System Support

| OS | Version | Architecture | Notes |
|----|---------|--------------|-------|
| **macOS** | 13.0+ (Ventura) | ARM64 (Apple Silicon) | Primary development platform |
| **macOS** | 12.0+ (Monterey) | x86_64 (Intel) | Legacy support, no GPU acceleration |
| **Windows** | 10/11 | x86_64 | CUDA 12.x required for GPU |
| **Ubuntu** | 22.04 LTS | x86_64 | CUDA 12.x or ROCm 5.x |
| **Fedora** | 38+ | x86_64 | Community supported |
| **Arch Linux** | Rolling | x86_64 | Community supported |

### 3.2 Python Environment

| Requirement | Version | Purpose |
|-------------|---------|---------|
| **Python** | 3.13+ | Runtime with GIL improvements |
| **pip** | 24.0+ | Package management |
| **venv** | Built-in | Virtual environment isolation |
| **uv** | 0.1+ (optional) | Fast dependency resolution |

### 3.3 Dependency Matrix

| Package | Version | Purpose | Install Command |
|---------|---------|---------|-----------------|
| **fastapi** | 0.115+ | Async REST/WebSocket framework | `pip install fastapi` |
| **uvicorn** | 0.30+ | ASGI server | `pip install uvicorn[standard]` |
| **litellm** | 1.0+ | Unified LLM interface | `pip install litellm` |
| **chromadb** | 0.5+ | Vector database | `pip install chromadb` |
| **pydantic** | 2.0+ | Data validation | `pip install pydantic` |
| **httpx** | 0.27+ | Async HTTP client | `pip install httpx` |
| **websockets** | 12+ | WebSocket support | `pip install websockets` |
| **orjson** | 3.10+ | Fast JSON serialization | `pip install orjson` |
| **watchdog** | 5+ | File system monitoring | `pip install watchdog` |
| **structlog** | 24+ | Structured logging | `pip install structlog` |
| **pytest** | 8+ | Testing framework | `pip install pytest pytest-asyncio` |

### 3.4 Local Model Setup (Optional - for Ollama)

For local model support, install Ollama separately:

| Platform | Installation | Notes |
|----------|--------------|-------|
| **macOS** | Download from ollama.ai | Native Apple Silicon support |
| **Windows** | Download from ollama.ai | Native Windows support |
| **Linux** | `curl -fsSL https://ollama.ai/install.sh \| sh` | Native Linux support |

After installing Ollama, pull models:
```bash
ollama pull llama3
ollama pull qwen2.5
```

### 3.5 API Key Configuration

| Provider | Environment Variable | How to Obtain |
|----------|---------------------|---------------|
| **Universal** | `LITELLM_API_KEY` | Optional override for any provider |
| **OpenAI** | `OPENAI_API_KEY` | https://platform.openai.com/api-keys |
| **Anthropic** | `ANTHROPIC_API_KEY` | https://console.anthropic.com/settings/keys |
| **Azure OpenAI** | `AZURE_API_KEY`, `AZURE_API_BASE` | Azure Portal |
| **Other** | Provider-specific | See LiteLLM documentation |

LiteLLM automatically reads provider-specific environment variables when making API calls. The `LITELLM_API_KEY` is an optional universal override for explicit key passing.

---

## 4. Model Deployment

### 4.1 LiteLLM Model Selection

| Model | LiteLLM Identifier | Provider | Use Case | Cost |
|-------|-------------------|----------|----------|------|
| **GPT-4o** | `openai/gpt-4o` | OpenAI | Primary dialogue, best quality | Per-token |
| **GPT-4 Turbo** | `openai/gpt-4-turbo` | OpenAI | Complex reasoning | Per-token |
| **GPT-3.5 Turbo** | `openai/gpt-3.5-turbo` | OpenAI | Cost-effective dialogue | Per-token |
| **Claude 3 Opus** | `anthropic/claude-3-opus` | Anthropic | Premium quality | Per-token |
| **Claude 3 Sonnet** | `anthropic/claude-3-sonnet` | Anthropic | Balanced quality/cost | Per-token |
| **Llama 3** | `ollama/llama3` | Ollama (local) | Free, private | Free |
| **Qwen 2.5** | `ollama/qwen2.5` | Ollama (local) | Free, multilingual | Free |
| **Mistral** | `ollama/mistral` | Ollama (local) | Free, fast | Free |

### 4.2 Model Configuration

| Step | Action | Configuration |
|------|--------|---------------|
| 1 | Set environment variables | `export OPENAI_API_KEY=sk-...` (provider-specific) or `export LITELLM_API_KEY=...` (universal) |
| 2 | Configure primary model | `LITELLM_MODEL=openai/gpt-4o` |
| 3 | Configure fallbacks | `LITELLM_FALLBACKS=["openai/gpt-3.5-turbo", "ollama/llama3"]` |
| 4 | Test connection | `python -c "import litellm; print(litellm.completion('openai/gpt-4o', messages=[{'role': 'user', 'content': 'test'}]))"` |

### 4.3 Local Model Setup (Ollama)

| Step | Action | Command |
|------|--------|---------|
| 1 | Install Ollama | Download from ollama.ai |
| 2 | Pull model | `ollama pull llama3` |
| 3 | Verify model | `ollama list` |
| 4 | Test inference | `ollama run llama3 "Hello"` |
| 5 | Configure in app | `LITELLM_MODEL=ollama/llama3` |

### 4.4 LiteLLM Configuration Parameters

| Parameter | Value | Purpose |
|-----------|-------|---------|
| **model** | Provider/model string | Model identifier (e.g., `openai/gpt-4o`) |
| **temperature** | 0.7 | Sampling temperature |
| **max_tokens** | 1024 | Maximum tokens to generate |
| **top_p** | 0.9 | Nucleus sampling |
| **stream** | True | Enable streaming responses |
| **timeout** | 30 | Request timeout in seconds |
| **max_retries** | 3 | Retry attempts on failure |

### 4.5 Embedding Model Setup

LiteLLM provides a unified interface for embeddings from multiple providers. No local model download is required when using cloud providers.

| Step | Action | Configuration |
|------|--------|---------------|
| 1 | Set embedding model | `LITELLM_EMBEDDING_MODEL=openai/text-embedding-3-small` |
| 2 | Configure API key | `OPENAI_API_KEY=sk-...` (or provider-specific key) |
| 3 | Set embedding dimension | `EMBEDDING_DIM=1536` (model-specific) |
| 4 | Configure batch size | `EMBEDDING_BATCH_SIZE=32` |
| 5 | Test embedding generation | `python scripts/test_embeddings.py` |

#### 4.5.1 Embedding Provider Options

| Provider | Model String | Dimensions | Cost | Use Case |
|----------|--------------|------------|------|----------|
| **OpenAI** | `openai/text-embedding-3-small` | 1536 | Low | Default, cost-effective |
| **OpenAI** | `openai/text-embedding-3-large` | 3072 | Medium | Higher quality |
| **Azure** | `azure/<deployment-name>` | Varies | Varies | Enterprise compliance |
| **Cohere** | `cohere/embed-english-v3.0` | 1024 | Low | Alternative provider |
| **Ollama** | `ollama/nomic-embed-text` | 768 | Free | Local, offline |

#### 4.5.2 Local Embedding with Ollama

For offline embedding generation, use Ollama with embedding-capable models:

```bash
# Pull an embedding model
ollama pull nomic-embed-text

# Configure environment
export LITELLM_EMBEDDING_MODEL=ollama/nomic-embed-text
export OLLAMA_API_BASE=http://localhost:11434
```

### 4.6 Model Hot-Swap Strategy

| Scenario | Procedure | Downtime | Data Loss Risk |
|----------|-----------|----------|----------------|
| **Planned Model Upgrade** | 1. Drain active requests, 2. Unload current model, 3. Load new model, 4. Resume | 5-15s | None |
| **Emergency Model Swap** | 1. Immediate unload, 2. Load fallback model, 3. Replay pending requests | 2-5s | Pending requests may timeout |
| **Memory Pressure** | 1. Unload secondary model, 2. Compact memory, 3. Reload if needed | 1-3s | None |
| **Model Corruption** | 1. Detect corruption, 2. Download fresh copy, 3. Verify and load | 1-5 min | None (auto-recovery) |

---

## 5. Deployment Architecture

### 5.1 Deployment Mode Comparison

| Feature | Cloud Mode | Local Mode (Ollama) | Hybrid Mode |
|---------|------------|---------------------|-------------|
| **LLM Inference** | Cloud API | Local models | Primary + fallback |
| **Embedding Generation** | Local | Local | Local |
| **Vector Search** | Local | Local | Local |
| **Network Required** | Yes | No | Optional |
| **Hardware Requirements** | Minimal | GPU recommended | Moderate |
| **Cost** | Per-token | Free | Mixed |
| **Privacy** | Cloud processing | Complete | Configurable |
| **Quality** | Best | Good | Best of both |

### 5.2 Offline Operation (Local Mode)

| Feature | Offline Support | Implementation |
|---------|-----------------|----------------|
| **LLM Inference** | ✓ Full | Ollama local models |
| **Embedding Generation** | ✓ Full | LiteLLM (cloud or Ollama local) |
| **Vector Search** | ✓ Full | Local ChromaDB |
| **World Generation** | ✓ Full | Local inference |
| **NPC Dialogue** | ✓ Full | Local inference |
| **Checkpoint Save/Load** | ✓ Full | Local file system |
| **Configuration** | ✓ Full | Local YAML/JSON |

### 5.2 Data Locality

| Data Type | Location | Access Pattern | Persistence |
|-----------|----------|----------------|-------------|
| **Model Weights** | `./models/` | Read-only at startup | File system |
| **Vector Embeddings** | `./data/chroma/` | Read/write during gameplay | SQLite/DuckDB |
| **Game Checkpoints** | `./data/checkpoints/` | Write on save, read on load | JSON files |
| **World Bible** | `./data/world_bible/` | Read-heavy, occasional writes | JSON/YAML files |
| **NPC Memories** | `./data/chroma/memories/` | Read/write per NPC action | ChromaDB collection |
| **Configuration** | `./config/` | Read at startup | YAML files |
| **Logs** | `./logs/` | Append-only | Rotating files |
| **Cache** | `./cache/` | Read/write temporary | Ephemeral |

### 5.3 Zero External Dependencies

| Check | Verification | Enforcement |
|-------|--------------|-------------|
| **No External API Calls** | Network monitoring in tests | Firewall rules, code review |
| **No Telemetry** | Static analysis for tracking code | Disabled by default, audit logs |
| **No Cloud Storage** | File path validation | Local-only storage configuration |
| **No External Model Downloads** | Offline installation test | Pre-download all models |
| **No DNS Lookups** | Network trace during operation | Localhost-only configuration |

### 5.4 Network Isolation Architecture

```mermaid
flowchart TB
    subgraph TrustedZone[Trusted Zone - Local Machine]
        subgraph GameEngine[Game Engine - Godot]
            GE[Game Engine Process]
        end
        
        subgraph WorldKernel[World Kernel - Python]
            API[FastAPI Server]
            LLM[LiteLLM Inference]
            VDB[ChromaDB]
            CP[Checkpoint Engine]
        end
        
        subgraph Storage[Local Storage]
            MODELS[Model Weights]
            VECTORS[Vector Store]
            CHECKPOINTS[Checkpoint Files]
            CONFIG[Configuration]
        end
    end
    
    subgraph OptionalExternal[Optional External - User Opt-In]
        DISCORD[Discord Cloud Sync]
    end
    
    GE <-->|localhost:8000| API
    API --> LLM
    API --> VDB
    API --> CP
    
    LLM <-->|Memory Mapped| MODELS
    VDB <-->|File System| VECTORS
    CP <-->|JSON Files| CHECKPOINTS
    API <-->|YAML/JSON| CONFIG
    
    API -.->|Optional Sync| DISCORD
    
    style TrustedZone fill:#d4edda,stroke:#28a745
    style OptionalExternal fill:#fff3cd,stroke:#ffc107
    style Storage fill:#e2e3e5,stroke:#6c757d
```

### 5.5 Data Flow Boundaries

| Boundary | Direction | Data Type | Validation |
|----------|-----------|-----------|------------|
| **Engine → Kernel** | Ingress | Game state, player actions | Pydantic schema validation |
| **Kernel → Engine** | Egress | NPC responses, generated content | ProxyWar validation |
| **Kernel → Storage** | Internal | All persistent data | Atomic write operations |
| **Kernel → External** | Egress (blocked) | Sync data | User opt-in required |

---

## 6. Deployment Procedures

### 6.1 Initial Deployment Flow

```mermaid
flowchart TB
    START([Start Deployment]) --> ENV[Setup Python Environment]
    ENV --> DEPS[Install Dependencies]
    DEPS --> MODELS[Download Models]
    MODELS --> CONFIG[Configure System]
    CONFIG --> STORAGE[Initialize Storage]
    STORAGE --> STARTUP[Start Services]
    STARTUP --> HEALTH[Health Check]
    
    HEALTH -->|Pass| VERIFY[Verify Integration]
    HEALTH -->|Fail| DEBUG[Debug Issues]
    DEBUG --> HEALTH
    
    VERIFY -->|Pass| COMPLETE([Deployment Complete])
    VERIFY -->|Fail| INTEGRATION[Integration Troubleshooting]
    INTEGRATION --> VERIFY
    
    subgraph ENV Details
        ENV --> PY[Python 3.13+]
        PY --> VENV[Create Virtual Environment]
        VENV --> ACTIVATE[Activate Environment]
    end
    
    subgraph MODELS Details
        MODELS --> API[Configure API Keys]
        MODELS --> OLLAMA[Install Ollama (optional)]
        API --> TEST[Test API Connection]
        OLLAMA --> PULL[Pull Local Models]
    end
    
    subgraph CONFIG Details
        CONFIG --> ENV_VARS[Set Environment Variables]
        CONFIG --> YAML[Edit Configuration Files]
        CONFIG --> SECRETS[Configure Secrets if needed]
    end
```

### 6.2 Installation Steps

| Step | Action | Command | Verification |
|------|--------|---------|--------------|
| 1 | Clone repository | `git clone <repo-url>` | `ls -la` |
| 2 | Create virtual environment | `python -m venv .venv` | `ls .venv` |
| 3 | Activate environment | `source .venv/bin/activate` (Unix) or `.venv\Scripts\activate` (Windows) | `which python` |
| 4 | Install dependencies | `pip install -r requirements.txt` | `pip list` |
| 5 | Set API keys | `export OPENAI_API_KEY=sk-...` or `export LITELLM_API_KEY=...` | `echo $OPENAI_API_KEY` |
| 6 | (Optional) Install Ollama | Download from ollama.ai | `ollama --version` |
| 7 | (Optional) Pull local model | `ollama pull llama3` | `ollama list` |
| 8 | Create directory structure | `mkdir -p data logs config` | `ls -R` |
| 9 | Copy configuration template | `cp config/config.yaml.example config/config.yaml` | `cat config/config.yaml` |
| 10 | Edit configuration | Edit `config/config.yaml` | Validate YAML |
| 11 | Initialize vector store | `python scripts/init_chroma.py` | `ls data/chroma/` |
| 12 | Run tests | `pytest tests/` | All tests pass |
| 13 | Start server | `uvicorn main:app --host 127.0.0.1 --port 8000` | `curl localhost:8000/health` |

### 6.3 Configuration Files

| File | Purpose | Location | Required |
|------|---------|----------|----------|
| **config.yaml** | Main application configuration | `./config/config.yaml` | Yes |
| **models.yaml** | Model paths and parameters | `./config/models.yaml` | Yes |
| **logging.yaml** | Logging configuration | `./config/logging.yaml` | No (defaults) |
| **secrets.yaml** | API keys (optional) | `./config/secrets.yaml` | No |
| **.env** | Environment variables | `./.env` | No |

### 6.4 Environment Variables

| Variable | Purpose | Default | Required |
|----------|---------|---------|----------|
| `WORLD_KERNEL_ENV` | Environment mode | `development` | No |
| `WORLD_KERNEL_LOG_LEVEL` | Logging level | `INFO` | No |
| `WORLD_KERNEL_HOST` | Server bind address | `127.0.0.1` | No |
| `WORLD_KERNEL_PORT` | Server port | `8000` | No |
| `LITELLM_MODEL` | Primary LLM model | `openai/gpt-4o` | Yes |
| `LITELLM_API_KEY` | Universal API key (optional override) | - | No |
| `OPENAI_API_KEY` | OpenAI API key | - | For OpenAI |
| `ANTHROPIC_API_KEY` | Anthropic API key | - | For Anthropic |
| `AZURE_API_KEY` | Azure OpenAI key | - | For Azure |
| `AZURE_API_BASE` | Azure endpoint | - | For Azure |
| `OLLAMA_API_BASE` | Ollama endpoint | `http://localhost:11434` | For Ollama |
| `CHROMA_PATH` | ChromaDB storage path | `./data/chroma/` | Yes |
| `CHECKPOINT_PATH` | Checkpoint storage path | `./data/checkpoints/` | Yes |
| `LOG_PATH` | Log file directory | `./logs/` | No |
| `MAX_TOKENS` | Max generation tokens | `1024` | No |

### 6.5 Service Startup Sequence

| Order | Service | Dependencies | Startup Command | Health Check |
|-------|---------|--------------|-----------------|--------------|
| 1 | Vector Store | None | Automatic on first API call | `GET /api/v1/health/db` |
| 2 | Model Loader | None | Automatic on first inference | `GET /api/v1/health/model` |
| 3 | API Server | Vector Store, Model Loader | `uvicorn main:app` | `GET /health` |
| 4 | WebSocket Handler | API Server | Automatic with API server | WebSocket connect |
| 5 | Checkpoint Engine | API Server | Background task | `GET /api/v1/health/checkpoint` |

### 6.6 Docker Deployment (Optional)

| Component | Dockerfile | Image Size | Notes |
|-----------|------------|------------|-------|
| **Base Image** | `python:3.13-slim` | ~150MB | Minimal footprint |
| **With CUDA** | `nvidia/cuda:12-runtime` | ~2GB | GPU support |
| **Full Stack** | Custom multi-stage | ~5GB | Includes models |

```yaml
# docker-compose.yml structure
services:
  world-kernel:
    build: .
    ports:
      - "8000:8000"
    volumes:
      - ./models:/app/models
      - ./data:/app/data
      - ./config:/app/config
    environment:
      - WORLD_KERNEL_ENV=production
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
```

---

## 7. Operations & Maintenance

### 7.1 Health Check Endpoints

| Endpoint | Purpose | Expected Response | Timeout |
|----------|---------|-------------------|---------|
| `GET /health` | Overall system health | `{"status": "healthy"}` | 5s |
| `GET /health/live` | Liveness probe | `{"alive": true}` | 2s |
| `GET /health/ready` | Readiness probe | `{"ready": true}` | 5s |
| `GET /api/v1/health/model` | Model loaded check | `{"model": "loaded", "name": "..."}` | 10s |
| `GET /api/v1/health/db` | Vector store check | `{"db": "connected", "collections": [...]}` | 5s |
| `GET /api/v1/health/checkpoint` | Checkpoint engine check | `{"checkpoint": "ready"}` | 5s |
| `GET /api/v1/health/memory` | Memory usage stats | `{"ram_used_gb": ..., "vram_used_gb": ...}` | 2s |

### 7.2 Log Management

| Log Type | Location | Rotation | Retention | Format |
|----------|----------|----------|-----------|--------|
| **Application** | `./logs/app.log` | Daily at midnight | 30 days | JSON structured |
| **Access** | `./logs/access.log` | Daily at midnight | 7 days | JSON structured |
| **Error** | `./logs/error.log` | Weekly | 90 days | JSON structured |
| **Inference** | `./logs/inference.log` | Daily at midnight | 14 days | JSON structured |
| **Debug** | `./logs/debug.log` | Size-based (100MB) | 3 days | Plain text |

### 7.3 Log Structure

| Field | Type | Purpose |
|-------|------|---------|
| `timestamp` | ISO 8601 | Event time |
| `level` | String | Log level (DEBUG, INFO, WARN, ERROR) |
| `module` | String | Source module |
| `message` | String | Log message |
| `request_id` | UUID | Request correlation |
| `duration_ms` | Integer | Operation duration |
| `metadata` | Object | Additional context |

### 7.4 Backup Procedures

| Data | Frequency | Method | Retention | Location |
|------|-----------|--------|-----------|----------|
| **ChromaDB** | Daily | `chroma backup` | 7 days | `./backups/chroma/` |
| **Checkpoints** | On save | Copy to backup dir | 10 versions | `./backups/checkpoints/` |
| **Configuration** | On change | Git commit | Indefinite | Git repository |
| **World Bible** | On change | Copy to backup dir | 5 versions | `./backups/world_bible/` |
| **Full Backup** | Weekly | Archive all data | 4 weeks | `./backups/full/` |

### 7.5 Update Procedures

| Component | Update Method | Downtime | Rollback | Verification |
|-----------|---------------|----------|----------|--------------|
| **Application Code** | Git pull + restart | 5-15s | `git checkout HEAD~1` | Run test suite |
| **Dependencies** | `pip install -U` | 1-2 min | Restore venv | Run test suite |
| **LLM Model** | Download + config update | 5-15s | Revert config | Benchmark inference |
| **Embedding Model** | Download + restart | 30s | Revert config | Test embeddings |
| **ChromaDB** | `pip install -U chromadb` | 1-2 min | Restore backup | Migration check |
| **Configuration** | Edit YAML + restart | 5-15s | Restore backup | Validate YAML |

### 7.6 Monitoring Dashboard

| Panel | Metrics | Refresh | Alert Threshold |
|-------|---------|---------|-----------------|
| **System Overview** | CPU, RAM, GPU usage | 5s | CPU >80%, RAM >90% |
| **Inference Latency** | P50, P95, P99 response times | 10s | P95 >1.5s |
| **Request Rate** | Requests/second | 5s | None |
| **Error Rate** | Errors/minute | 10s | >5 errors/min |
| **Memory Usage** | RAM, VRAM allocation | 5s | VRAM >90% |
| **Vector Store** | Collection sizes, query latency | 30s | Query >100ms |
| **Checkpoint Queue** | Pending saves, save duration | 10s | Queue >10 |

---

## 8. Security Considerations

### 8.1 Checkpoint Security

| Concern | Mitigation | Implementation |
|---------|------------|----------------|
| **State Tampering** | Checksum validation on load | SHA-256 hash stored in metadata |
| **Memory Inspection** | Process isolation | Run as non-root user |
| **Save File Corruption** | Atomic write operations | Write to temp, then rename |
| **Unauthorized Access** | File permissions | 600 for sensitive files |
| **Data Exfiltration** | No network egress | Localhost-only binding |

### 8.2 Vector DB Security

| Concern | Mitigation | Implementation |
|---------|------------|----------------|
| **Injection Attacks** | Input sanitization | Escape special characters in queries |
| **Unauthorized Access** | Local-only access | No network exposure |
| **Data Corruption** | Regular backups | Daily automated backups |
| **Memory Exhaustion** | Collection size limits | Configurable max documents |
| **Query DoS** | Query timeout | 30-second timeout per query |

### 8.3 Input Validation

| Input | Validation | Rejection |
|-------|------------|-----------|
| **Player Action** | JSON schema, field types | Malformed JSON, invalid types |
| **NPC Dialogue Request** | Max length 10000 chars | Oversized requests |
| **Context Query** | Allowed fields only | Unknown fields |
| **Checkpoint Data** | Schema validation | Invalid state structure |
| **Configuration** | YAML schema validation | Invalid configuration values |

### 8.4 Runtime Security

| Layer | Mechanism | Purpose |
|-------|-----------|---------|
| **Network** | Localhost binding only | Prevent external access |
| **API** | Pydantic validation | Schema enforcement |
| **Validation** | ProxyWar rules | Action sanitization |
| **Inference** | Output filtering | JSON schema validation |
| **Storage** | Atomic operations | Data integrity |
| **Process** | Non-root user | Privilege limitation |

### 8.5 Security Configuration

| Setting | Value | Purpose |
|---------|-------|---------|
| `bind_address` | `127.0.0.1` | Localhost only |
| `cors_origins` | `[]` | Disable CORS |
| `debug_mode` | `false` | Disable in production |
| `expose_metrics` | `false` | Hide internal metrics |
| `log_sensitive` | `false` | Never log sensitive data |

---

## 9. Compliance & Licensing

### 9.1 Privacy Compliance

| Regulation | Status | Reason |
|------------|--------|--------|
| **GDPR** | ✓ Compliant | No personal data leaves device, no telemetry |
| **CCPA** | ✓ Compliant | No data sale or sharing, no third-party access |
| **COPPA** | ✓ Compliant | No data collection from minors, local-only operation |

**Definitions:**

| Term | Definition |
|------|------------|
| **GDPR** | General Data Protection Regulation - EU regulation on data protection and privacy |
| **CCPA** | California Consumer Privacy Act - California state privacy law |
| **COPPA** | Children's Online Privacy Protection Act - US law protecting children's data |

### 9.2 Model Licensing

| Model/Provider | License | Restrictions | Commercial Use |
|----------------|---------|--------------|----------------|
| **OpenAI GPT-4** | OpenAI Terms | Usage-based pricing | Allowed with terms |
| **Anthropic Claude** | Anthropic Terms | Usage-based pricing | Allowed with terms |
| **Llama-3.x** | Llama Community License | <700M users limit | Allowed with license |
| **Mistral** | Apache 2.0 | None | Allowed |
| **Qwen** | Apache 2.0 | None | Allowed |
| **bge-large-en-v1.5** | MIT | None | Allowed |

### 9.3 Dependency Licenses

| Package | License | Compatibility | Notes |
|---------|---------|---------------|-------|
| **fastapi** | MIT | ✓ Compatible | Permissive |
| **uvicorn** | BSD-3 | ✓ Compatible | Permissive |
| **litellm** | MIT | ✓ Compatible | Permissive |
| **chromadb** | Apache 2.0 | ✓ Compatible | Permissive |
| **pydantic** | MIT | ✓ Compatible | Permissive |
| **httpx** | BSD-3 | ✓ Compatible | Permissive |
| **websockets** | BSD-3 | ✓ Compatible | Permissive |
| **orjson** | Apache 2.0 | ✓ Compatible | Permissive |
| **watchdog** | Apache 2.0 | ✓ Compatible | Permissive |
| **structlog** | MIT | ✓ Compatible | Permissive |
| **pytest** | MIT | ✓ Compatible | Dev dependency |

### 9.4 Compliance Checklist

| Requirement | Status | Evidence |
|-------------|--------|----------|
| No external API calls at runtime | ✓ Pass | Network monitoring logs |
| No telemetry enabled | ✓ Pass | Code audit, config review |
| No data egress | ✓ Pass | Firewall rules, network traces |
| Local-only storage | ✓ Pass | File system audit |
| User data ownership | ✓ Pass | Architecture documentation |
| License compliance | ✓ Pass | License file review |

---

## 10. Troubleshooting

### 10.1 Common Issues

| Issue | Symptoms | Diagnosis | Resolution |
|-------|----------|-----------|------------|
| **API Key Invalid** | 401 errors on inference | Check API key environment variable | Set correct key, restart |
| **Rate Limit Exceeded** | 429 errors | Check API usage limits | Wait or upgrade plan, use fallback |
| **Ollama Not Running** | Connection refused to localhost:11434 | Check Ollama service | `ollama serve` or restart Ollama |
| **ChromaDB Corruption** | Query errors, missing data | Check disk space, permissions | Restore from backup |
| **WebSocket Disconnects** | Frequent reconnections | Check network, timeout settings | Increase timeout, check stability |
| **Memory Leak** | Increasing RAM usage | Profile memory, check references | Restart service, fix code |
| **Config Parse Error** | Startup failure | Validate YAML syntax | Fix syntax, use linter |
| **Port Already in Use** | Bind error on startup | Check running processes | Kill process or change port |

### 10.2 Performance Issues

| Issue | Diagnosis | Resolution |
|-------|-----------|------------|
| **High CPU Usage** | Profile with `py-spy`, check async blocking | Optimize code, add caching |
| **High Memory Usage** | Check vector store size | Prune collections, reduce cache |
| **Slow API Response** | Check provider status, network latency | Use fallback provider, enable caching |
| **Slow Vector Search** | Check collection size, index status | Rebuild index, add HNSW |
| **Slow Checkpoint Save** | Check disk I/O, file size | Use SSD, enable async mode |
| **High Latency Variance** | Check for GC pauses, background tasks | Tune GC, reduce background work |

### 10.3 Provider-Specific Issues

| Issue | Provider | Diagnosis | Resolution |
|-------|----------|-----------|------------|
| **API Timeout** | Cloud | Check network, provider status | Increase timeout, use fallback |
| **Rate Limited** | OpenAI/Anthropic | Check usage limits | Wait, upgrade plan, or use local |
| **Ollama Connection Failed** | Local | Check Ollama service running | `ollama serve` or restart |
| **Model Not Found** | Ollama | Check model is pulled | `ollama pull <model>` |

### 10.4 Recovery Procedures

| Scenario | Procedure | Data Loss Risk |
|----------|-----------|----------------|
| **Service Crash** | Automatic restart via systemd/supervisor | In-flight requests lost |
| **Model Corruption** | Re-download model, verify checksum | None |
| **ChromaDB Corruption** | Restore from latest backup | Data since last backup |
| **Checkpoint Corruption** | Load previous checkpoint | Progress since last save |
| **Full Disk** | Clear logs, old backups | None if handled promptly |
| **Config Corruption** | Restore from git or backup | None |

### 10.5 Diagnostic Commands

| Purpose | Command |
|---------|---------|
| Check Ollama status | `ollama list` / `curl http://localhost:11434/api/tags` |
| Test API connection | `python -c "import litellm; print(litellm.completion('openai/gpt-4o', messages=[{'role': 'user', 'content': 'test'}]))"` |
| Check memory usage | `ps aux | grep python` / `htop` |
| Check disk usage | `df -h` / `du -sh ./data/*` |
| Check open ports | `lsof -i :8000` / `netstat -an | grep 8000` |
| Check logs | `tail -f ./logs/app.log` |
| Test vector store | `python scripts/test_chroma.py` |

---

## 11. Audit & Observability

### 11.1 Deployment Metrics

| Metric | Type | Purpose | Collection |
|--------|------|---------|------------|
| `deployment_version` | Gauge | Current deployed version | Startup |
| `deployment_timestamp` | Gauge | Deployment time | Startup |
| `uptime_seconds` | Counter | Service uptime | Continuous |
| `config_hash` | Gauge | Configuration version hash | Startup |
| `model_loaded` | Gauge | Model loaded status | Startup |
| `model_name` | Label | Active model identifier | Startup |
| `model_parameters` | Gauge | Model parameter count | Startup |

### 11.2 Operational Metrics

| Metric | Type | Purpose | Collection |
|--------|------|---------|------------|
| `inference_latency_seconds` | Histogram | LLM response time | Per request |
| `inference_tokens_generated` | Counter | Total tokens generated | Per request |
| `inference_requests_total` | Counter | Total inference requests | Per request |
| `inference_errors_total` | Counter | Failed inference requests | Per error |
| `embedding_latency_seconds` | Histogram | Embedding generation time | Per request |
| `vector_query_latency_seconds` | Histogram | Vector search time | Per query |
| `checkpoint_save_duration_seconds` | Histogram | Checkpoint save time | Per save |
| `checkpoint_size_bytes` | Gauge | Checkpoint file size | Per save |
| `websocket_connections_active` | Gauge | Active WebSocket connections | Continuous |
| `http_requests_total` | Counter | HTTP requests by endpoint | Per request |
| `http_request_duration_seconds` | Histogram | HTTP request latency | Per request |

### 11.3 Resource Metrics

| Metric | Type | Purpose | Collection |
|--------|------|---------|------------|
| `process_cpu_seconds_total` | Counter | CPU time used | Continuous |
| `process_resident_memory_bytes` | Gauge | RAM usage | Continuous |
| `gpu_memory_used_bytes` | Gauge | VRAM usage | Continuous |
| `gpu_utilization_percent` | Gauge | GPU compute usage | Continuous |
| `disk_usage_bytes` | Gauge | Storage used | Periodic |
| `disk_io_read_bytes` | Counter | Disk read bytes | Continuous |
| `disk_io_write_bytes` | Counter | Disk write bytes | Continuous |

### 11.4 Operational Alerts

| Alert | Condition | Severity | Action |
|-------|-----------|----------|--------|
| **HighLatency** | P95 latency >1.5s for 5 min | Warning | Check GPU, reduce load |
| **CriticalLatency** | P95 latency >3s for 2 min | Critical | Scale down, investigate |
| **HighMemory** | RAM usage >90% for 5 min | Warning | Check for leaks, restart |
| **CriticalMemory** | RAM usage >95% for 1 min | Critical | Immediate restart |
| **GPUOom** | VRAM allocation failure | Critical | Reduce model size |
| **InferenceError** | Error rate >5% for 5 min | Warning | Check model, logs |
| **ChromaDBError** | Vector store errors | Warning | Check disk, restore backup |
| **CheckpointFailure** | Save failure | Warning | Check disk space, permissions |
| **ServiceDown** | Health check failure | Critical | Restart service |

### 11.5 Audit Trail

| Event | Log Level | Fields | Retention |
|-------|-----------|--------|-----------|
| **Service Start** | INFO | version, config_hash, model_name | 90 days |
| **Service Stop** | INFO | reason, uptime_seconds | 90 days |
| **Model Load** | INFO | model_name, model_path, load_time_ms | 90 days |
| **Model Swap** | INFO | old_model, new_model, reason | 90 days |
| **Checkpoint Save** | INFO | checkpoint_id, size_bytes, duration_ms | 30 days |
| **Checkpoint Load** | INFO | checkpoint_id, load_time_ms | 30 days |
| **Config Change** | WARN | old_value, new_value, field | 90 days |
| **Error** | ERROR | error_type, message, stack_trace | 90 days |
| **Security Event** | WARN | event_type, details | 1 year |

### 11.6 Observability Architecture

```mermaid
flowchart LR
    subgraph Application[World Kernel Application]
        API[API Server]
        LLM[Inference Engine]
        VDB[Vector Store]
        CP[Checkpoint Engine]
    end
    
    subgraph Collection[Metrics Collection]
        METRICS[Metrics Aggregator]
        LOGS[Log Aggregator]
        TRACES[Trace Collector]
    end
    
    subgraph Storage[Observability Storage]
        PROM[Metrics Database]
        LOKI[Log Database]
        TEMP[Trace Database]
    end
    
    subgraph Visualization[Dashboards & Alerts]
        GRAF[Grafana Dashboard]
        ALERT[Alert Manager]
    end
    
    API --> METRICS
    LLM --> METRICS
    VDB --> METRICS
    CP --> METRICS
    
    API --> LOGS
    LLM --> LOGS
    VDB --> LOGS
    CP --> LOGS
    
    API --> TRACES
    
    METRICS --> PROM
    LOGS --> LOKI
    TRACES --> TEMP
    
    PROM --> GRAF
    LOKI --> GRAF
    TEMP --> GRAF
    
    PROM --> ALERT
    GRAF --> ALERT
```

---

## Appendix A: Quick Reference

### A.1 Essential Commands

| Task | Command |
|------|---------|
| Start server | `uvicorn main:app --host 127.0.0.1 --port 8000` |
| Run tests | `pytest tests/ -v` |
| Check health | `curl http://localhost:8000/health` |
| View logs | `tail -f logs/app.log` |
| Set API key | `export OPENAI_API_KEY=sk-...` or `export LITELLM_API_KEY=...` |
| Pull Ollama model | `ollama pull llama3` |
| Backup ChromaDB | `python scripts/backup_chroma.py` |
| Test API connection | `python -c "import litellm; ..."` |

### A.2 Configuration Quick Reference

| Setting | File | Default |
|---------|------|---------|
| Server host | config.yaml | `127.0.0.1` |
| Server port | config.yaml | `8000` |
| Primary model | env var | `openai/gpt-4o` |
| API keys | env vars | Provider-specific |
| Log level | logging.yaml | `INFO` |

---

## Appendix B: File Structure

```
the-world-kernel/
├── config/
│   ├── config.yaml          # Main configuration
│   ├── models.yaml          # Model configuration
│   ├── logging.yaml         # Logging configuration
│   └── secrets.yaml         # Secrets (optional)
├── data/
│   ├── chroma/              # ChromaDB storage
│   ├── checkpoints/         # Game checkpoints
│   └── world_bible/         # World lore cache
├── logs/
│   ├── app.log              # Application logs
│   ├── access.log           # Access logs
│   └── error.log            # Error logs
├── backups/
│   ├── chroma/              # ChromaDB backups
│   ├── checkpoints/         # Checkpoint backups
│   └── full/                # Full system backups
├── scripts/
│   ├── init_chroma.py       # Initialize vector store
│   ├── backup_chroma.py     # Backup script
│   ├── profile_inference.py # Performance profiling
│   └── test_embeddings.py   # Embedding tests
├── tests/                   # Test suite
├── main.py                  # Application entry point
├── requirements.txt         # Python dependencies
└── pyproject.toml           # Project configuration
```

---

## Appendix C: References

1. [TDD-0-Master.md](TDD-0-Master.md) - Master Technical Design Document
2. [TDD-1-Bridge.md](TDD-1-Bridge.md) - API & State Management
3. [TDD-2-Genesis.md](TDD-2-Genesis.md) - Genesis & Knowledge Base
4. [TDD-5-Eval.md](TDD-5-Eval.md) - Evaluation Framework
5. [TDD-6-Integration.md](TDD-6-Integration.md) - Integration Specification
6. LiteLLM Documentation: https://docs.litellm.ai
7. ChromaDB Documentation: https://docs.trychroma.com
8. FastAPI Documentation: https://fastapi.tiangolo.com
9. Ollama: https://ollama.ai

---

**Document End**
