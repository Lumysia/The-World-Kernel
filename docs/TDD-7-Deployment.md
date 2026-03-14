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

The World Kernel implements a **local-first, offline-capable** deployment model designed to eliminate external API dependencies, ensure complete data privacy, and operate on consumer-grade hardware. This architecture prioritizes user sovereignty over data while maintaining real-time performance for interactive gameplay.

| Principle | Implementation | Benefit |
|-----------|----------------|---------|
| **Local-First** | All inference and storage on local machine | Zero API costs, complete data ownership |
| **Offline Operation** | Full functionality without network | No internet dependency, privacy guaranteed |
| **No Telemetry** | Disabled by default, no data egress | User privacy preserved |
| **Consumer Hardware** | Optimized for Apple Silicon and NVIDIA GPUs | Accessible deployment target |

### 1.2 Key Deployment Principles

| Principle | Description | Enforcement |
|-----------|-------------|-------------|
| **Zero API Costs** | No external API calls at runtime | Local GGUF inference, local vector store |
| **Privacy by Design** | No data leaves the machine | Network isolation, no telemetry |
| **Consumer Hardware** | Runs on gaming PCs and Macs | Quantized models, memory-efficient design |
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

### 2.1 Minimum Requirements

| Component | Requirement | Purpose |
|-----------|------------|---------|
| **CPU** | 4 cores, 2.5GHz+ | Async I/O, state serialization, background tasks |
| **RAM** | 16GB DDR4 | Model loading, vector store, runtime overhead |
| **GPU VRAM** | 8GB | 7B parameter model at 4-bit quantization |
| **Storage** | 50GB SSD | Model weights, vector database, checkpoints |
| **Network** | Not required | Offline operation supported |

### 2.2 Recommended Requirements

| Component | Requirement | Purpose |
|-----------|------------|---------|
| **CPU** | 8+ cores, 3.0GHz+ | Parallel inference, reduced latency |
| **RAM** | 32GB DDR4/DDR5 | Larger models, multiple collections, caching |
| **GPU VRAM** | 16GB+ | 13B parameter models, batch inference |
| **Storage** | 100GB NVMe SSD | Fast model loading, vector search performance |
| **Platform** | Apple Silicon M2+ | Unified memory architecture, Metal performance |

### 2.3 GPU Compatibility Matrix

| GPU Type | Models | Quantization | Performance Tier | Notes |
|----------|--------|--------------|------------------|-------|
| **Apple M2 Pro** | 7B-13B | 4-bit Q4_K_M | Excellent | Unified memory, 16GB+ recommended |
| **Apple M2 Max** | 7B-34B | 4-bit Q4_K_M | Excellent | 32GB+ unified memory |
| **Apple M3 Pro** | 7B-13B | 4-bit Q4_K_M | Excellent | Enhanced GPU cores |
| **Apple M3 Max** | 7B-34B | 4-bit Q4_K_M | Excellent | Best Apple Silicon option |
| **NVIDIA RTX 3060** | 7B | 4-bit Q4_K_M | Good | 12GB VRAM required |
| **NVIDIA RTX 3070** | 7B | 4-bit Q4_K_M | Good | 8GB VRAM sufficient |
| **NVIDIA RTX 3080** | 7B-13B | 4-bit Q4_K_M | Excellent | 10GB+ VRAM recommended |
| **NVIDIA RTX 3090** | 7B-34B | 4-bit Q4_K_M | Excellent | 24GB VRAM for larger models |
| **NVIDIA RTX 4070** | 7B-13B | 4-bit Q4_K_M | Excellent | 12GB VRAM |
| **NVIDIA RTX 4080** | 7B-34B | 4-bit Q4_K_M | Excellent | 16GB VRAM |
| **NVIDIA RTX 4090** | 7B-70B | 4-bit Q4_K_M | Premium | 24GB VRAM for largest models |
| **AMD RX 6800** | 7B | 4-bit Q4_K_M | Experimental | ROCm support limited |
| **AMD RX 7900** | 7B-13B | 4-bit Q4_K_M | Experimental | ROCm support improving |

### 2.4 Storage Requirements

| Data Type | Size | Growth Rate | Location |
|-----------|------|-------------|----------|
| **GGUF Model Weights** | 4-20GB per model | Static | `./models/` |
| **Embedding Model** | 1.34GB | Static | `./models/embeddings/` |
| **ChromaDB Vector Store** | 1-5GB initial | 10-50MB per session | `./data/chroma/` |
| **Checkpoint Files** | 10-100MB each | 1-5MB per save | `./data/checkpoints/` |
| **World Bible Cache** | 50-200MB | Static | `./data/world_bible/` |
| **Log Files** | 10-100MB | 5-20MB per day | `./logs/` |
| **Configuration** | <1MB | Static | `./config/` |

### 2.5 Memory Allocation Guidelines

| Component | Minimum Allocation | Recommended | Peak Usage |
|-----------|-------------------|-------------|------------|
| **LLM Model** | 4GB (7B Q4) | 8GB (13B Q4) | 16GB (34B Q4) |
| **Embedding Model** | 1.5GB | 1.5GB | 1.5GB |
| **ChromaDB** | 500MB | 2GB | 4GB |
| **Python Runtime** | 500MB | 1GB | 2GB |
| **FastAPI Server** | 200MB | 500MB | 1GB |
| **System Overhead** | 2GB | 4GB | 4GB |
| **Total** | ~9GB | ~17GB | ~28GB |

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
| **llama-cpp-python** | 0.3+ | GGUF model inference | See platform-specific commands |
| **chromadb** | 0.5+ | Vector database | `pip install chromadb` |
| **pydantic** | 2.0+ | Data validation | `pip install pydantic` |
| **httpx** | 0.27+ | Async HTTP client | `pip install httpx` |
| **websockets** | 12+ | WebSocket support | `pip install websockets` |
| **orjson** | 3.10+ | Fast JSON serialization | `pip install orjson` |
| **watchdog** | 5+ | File system monitoring | `pip install watchdog` |
| **structlog** | 24+ | Structured logging | `pip install structlog` |
| **pytest** | 8+ | Testing framework | `pip install pytest pytest-asyncio` |
| **sentence-transformers** | 2.2+ | Embedding generation | `pip install sentence-transformers` |

### 3.4 Platform-Specific llama-cpp-python Installation

| Platform | Install Command | Notes |
|----------|-----------------|-------|
| **macOS Apple Silicon** | `CMAKE_ARGS="-DLLAMA_METAL=on" pip install llama-cpp-python` | Metal GPU acceleration |
| **macOS Intel** | `pip install llama-cpp-python` | CPU only |
| **Windows CUDA** | `CMAKE_ARGS="-DLLAMA_CUBLAS=on" pip install llama-cpp-python` | CUDA GPU acceleration |
| **Linux CUDA** | `CMAKE_ARGS="-DLLAMA_CUBLAS=on" pip install llama-cpp-python` | CUDA GPU acceleration |
| **Linux ROCm** | `CMAKE_ARGS="-DLLAMA_HIPBLAS=on" pip install llama-cpp-python` | AMD GPU acceleration |
| **CPU Only** | `pip install llama-cpp-python` | Fallback for all platforms |

### 3.5 System Libraries

| Library | Purpose | Installation |
|---------|---------|--------------|
| **CUDA Toolkit** | NVIDIA GPU support | Download from NVIDIA website |
| **cuDNN** | Deep learning primitives | Included with CUDA |
| **Metal** | Apple GPU framework | Included with macOS |
| **ROCm** | AMD GPU support | Download from AMD website |
| **OpenMP** | Parallel processing | `brew install libomp` (macOS) / `apt install libomp-dev` (Ubuntu) |

---

## 4. Model Deployment

### 4.1 GGUF Model Selection

| Model | Parameters | Quantization | Size | Use Case | VRAM Required |
|-------|------------|--------------|------|----------|---------------|
| **Qwen3.5-4B-Uncensored-HauhauCS-Aggressive** | 4B | Q4_K_M | 2.5GB | Primary dialogue model, uncensored | 5GB |
| **Qwen3.5-4B-Uncensored-HauhauCS-Aggressive** | 4B | Q5_K_M | 3.0GB | Higher quality dialogue | 6GB |
| **Mistral-7B-Instruct-v0.3** | 7B | Q4_K_M | 4.4GB | Alternative dialogue model | 6GB |
| **Mistral-7B-Instruct-v0.3** | 7B | Q5_K_M | 5.3GB | Higher quality dialogue | 7GB |
| **Llama-3.1-8B-Instruct** | 8B | Q4_K_M | 4.9GB | High-quality dialogue | 7GB |
| **Llama-3.1-8B-Instruct** | 8B | Q5_K_M | 5.8GB | Premium dialogue quality | 8GB |
| **Mistral-Nemo-12B-Instruct** | 12B | Q4_K_M | 7.4GB | Complex reasoning | 10GB |
| **Llama-3.1-13B-Instruct** | 13B | Q4_K_M | 7.4GB | Best quality/speed balance | 10GB |
| **Qwen2.5-14B-Instruct** | 14B | Q4_K_M | 8.5GB | Multilingual support | 12GB |
| **Gemma-2-27B-Instruct** | 27B | Q4_K_M | 15GB | Judge model for evaluation | 18GB |
| **Llama-3.1-70B-Instruct** | 70B | Q4_K_M | 40GB | Premium tier (RTX 4090) | 42GB |

### 4.2 Model Download & Verification

| Step | Action | Command/Method |
|------|--------|----------------|
| 1 | Create models directory | `mkdir -p models/llm models/embeddings` |
| 2 | Download GGUF model | `huggingface-cli download <repo> <file> --local-dir models/llm/` |
| 3 | Verify file integrity | `sha256sum -c checksums.txt` |
| 4 | Test model loading | `python -c "from llama_cpp import Llama; Llama('models/llm/model.gguf')"` |
| 5 | Benchmark inference | `python scripts/benchmark_model.py --model models/llm/model.gguf` |

### 4.3 Model Download Sources

| Model | HuggingFace Repository | Recommended File |
|-------|------------------------|------------------|
| **Qwen3.5-4B-Uncensored-HauhauCS-Aggressive** | `HauhauCS/Qwen3.5-4B-Uncensored-HauhauCS-Aggressive` | `Qwen3.5-4B-Uncensored-HauhauCS-Aggressive-Q4_K_M.gguf` |
| **Mistral-7B-Instruct-v0.3** | `bartowski/Mistral-7B-Instruct-v0.3-GGUF` | `Mistral-7B-Instruct-v0.3-Q4_K_M.gguf` |
| **Llama-3.1-8B-Instruct** | `bartowski/Llama-3.1-8B-Instruct-GGUF` | `Llama-3.1-8B-Instruct-Q4_K_M.gguf` |
| **Llama-3.1-13B-Instruct** | `bartowski/Llama-3.1-13B-Instruct-GGUF` | `Llama-3.1-13B-Instruct-Q4_K_M.gguf` |
| **Gemma-2-27B-Instruct** | `bartowski/gemma-2-27b-it-GGUF` | `gemma-2-27b-it-Q4_K_M.gguf` |

### 4.4 Model Loading Configuration

| Parameter | Value | Purpose |
|-----------|-------|---------|
| **n_ctx** | 4096 | Context window size |
| **n_gpu_layers** | -1 (all) | GPU offloading for all layers |
| **n_batch** | 512 | Batch size for prompt processing |
| **n_threads** | 4-8 | CPU threads for fallback |
| **f16_kv** | True | Use FP16 for KV cache |
| **use_mmap** | True | Memory-mapped model loading |
| **use_mlock** | False | Memory locking (requires root) |
| **verbose** | False | Suppress debug output |

### 4.5 Embedding Model Setup

| Step | Action | Configuration |
|------|--------|---------------|
| 1 | Download embedding model | `sentence-transformers download Qwen/Qwen3-Embedding-0.6B` |
| 2 | Configure model path | `EMBEDDING_MODEL_PATH=./models/embeddings/Qwen3-Embedding-0.6B` |
| 3 | Set embedding dimension | `EMBEDDING_DIM=1024` |
| 4 | Configure batch size | `EMBEDDING_BATCH_SIZE=32` |
| 5 | Test embedding generation | `python scripts/test_embeddings.py` |

### 4.6 Model Hot-Swap Strategy

| Scenario | Procedure | Downtime | Data Loss Risk |
|----------|-----------|----------|----------------|
| **Planned Model Upgrade** | 1. Drain active requests, 2. Unload current model, 3. Load new model, 4. Resume | 5-15s | None |
| **Emergency Model Swap** | 1. Immediate unload, 2. Load fallback model, 3. Replay pending requests | 2-5s | Pending requests may timeout |
| **Memory Pressure** | 1. Unload secondary model, 2. Compact memory, 3. Reload if needed | 1-3s | None |
| **Model Corruption** | 1. Detect corruption, 2. Download fresh copy, 3. Verify and load | 1-5 min | None (auto-recovery) |

---

## 5. Local-First Architecture

### 5.1 Offline Operation Guarantees

| Feature | Offline Support | Fallback | Implementation |
|---------|-----------------|----------|----------------|
| **LLM Inference** | ✓ Full | N/A | Local GGUF models |
| **Embedding Generation** | ✓ Full | N/A | Local sentence-transformers |
| **Vector Search** | ✓ Full | N/A | Local ChromaDB |
| **World Generation** | ✓ Full | N/A | Local inference |
| **NPC Dialogue** | ✓ Full | N/A | Local inference |
| **Checkpoint Save/Load** | ✓ Full | N/A | Local file system |
| **Configuration** | ✓ Full | N/A | Local YAML/JSON |
| **Discord Cloud Sync** | ✗ Requires network | Queue for later | Optional feature |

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
            LLM[GGUF Inference]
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
        MODELS --> LLM[Download GGUF Model]
        MODELS --> EMBED[Download Embedding Model]
        LLM --> VERIFY_MODEL[Verify Model Checksum]
        EMBED --> VERIFY_EMBED[Verify Embedding Model]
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
| 3 | Activate environment | `source .venv/bin/activate` | `which python` |
| 4 | Install base dependencies | `pip install -r requirements.txt` | `pip list` |
| 5 | Install llama-cpp-python | See platform-specific command | `python -c "import llama_cpp"` |
| 6 | Create directory structure | `mkdir -p models data logs config` | `ls -R` |
| 7 | Download LLM model | `huggingface-cli download ...` | `ls models/llm/` |
| 8 | Download embedding model | `python -c "from sentence_transformers import ..."` | `ls models/embeddings/` |
| 9 | Copy configuration template | `cp config/config.yaml.example config/config.yaml` | `cat config/config.yaml` |
| 10 | Edit configuration | Edit `config/config.yaml` | Validate YAML |
| 11 | Initialize vector store | `python scripts/init_chroma.py` | `ls data/chroma/` |
| 12 | Run tests | `pytest tests/` | All tests pass |
| 13 | Start server | `uvicorn main:app --host 0.0.0.0 --port 8000` | `curl localhost:8000/health` |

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
| `MODEL_PATH` | Primary LLM model path | `./models/llm/` | Yes |
| `EMBEDDING_MODEL_PATH` | Embedding model path | `./models/embeddings/` | Yes |
| `CHROMA_PATH` | ChromaDB storage path | `./data/chroma/` | Yes |
| `CHECKPOINT_PATH` | Checkpoint storage path | `./data/checkpoints/` | Yes |
| `LOG_PATH` | Log file directory | `./logs/` | No |
| `GPU_LAYERS` | GPU offload layers | `-1` (all) | No |
| `CONTEXT_SIZE` | LLM context window | `4096` | No |
| `MAX_TOKENS` | Max generation tokens | `512` | No |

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

| Model | License | Restrictions | Commercial Use |
|-------|---------|--------------|----------------|
| **Llama-3.2-3B** | Llama Community License | <700M users limit | Allowed with license |
| **Llama-3.1-8B/13B** | Llama Community License | <700M users limit | Allowed with license |
| **Mistral-7B** | Apache 2.0 | None | Allowed |
| **Mistral-Nemo-12B** | Apache 2.0 | None | Allowed |
| **Qwen2.5-14B** | Apache 2.0 | None | Allowed |
| **Gemma-2-27B** | Gemma Terms of Use | Google terms apply | Allowed with terms |
| **bge-large-en-v1.5** | MIT | None | Allowed |

### 9.3 Dependency Licenses

| Package | License | Compatibility | Notes |
|---------|---------|---------------|-------|
| **fastapi** | MIT | ✓ Compatible | Permissive |
| **uvicorn** | BSD-3 | ✓ Compatible | Permissive |
| **llama-cpp-python** | MIT | ✓ Compatible | Permissive |
| **chromadb** | Apache 2.0 | ✓ Compatible | Permissive |
| **pydantic** | MIT | ✓ Compatible | Permissive |
| **httpx** | BSD-3 | ✓ Compatible | Permissive |
| **websockets** | BSD-3 | ✓ Compatible | Permissive |
| **orjson** | Apache 2.0 | ✓ Compatible | Permissive |
| **watchdog** | Apache 2.0 | ✓ Compatible | Permissive |
| **structlog** | MIT | ✓ Compatible | Permissive |
| **pytest** | MIT | ✓ Compatible | Dev dependency |
| **sentence-transformers** | Apache 2.0 | ✓ Compatible | Permissive |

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
| **Model Load Failure** | Error on startup, OOM | Check VRAM, model size | Use smaller quantization or model |
| **Slow Inference** | >2s response time | Check GPU utilization | Verify GPU offload, reduce context |
| **ChromaDB Corruption** | Query errors, missing data | Check disk space, permissions | Restore from backup |
| **WebSocket Disconnects** | Frequent reconnections | Check network, timeout settings | Increase timeout, check stability |
| **Memory Leak** | Increasing RAM usage | Profile memory, check references | Restart service, fix code |
| **Config Parse Error** | Startup failure | Validate YAML syntax | Fix syntax, use linter |
| **Permission Denied** | File access errors | Check file permissions | `chmod` as needed |
| **Port Already in Use** | Bind error on startup | Check running processes | Kill process or change port |

### 10.2 Performance Issues

| Issue | Diagnosis | Resolution |
|-------|-----------|------------|
| **High CPU Usage** | Profile with `py-spy`, check async blocking | Optimize code, add caching |
| **High Memory Usage** | Check model size, vector store size | Reduce context, prune collections |
| **GPU Underutilization** | Check `n_gpu_layers` setting | Set to -1 for full offload |
| **Slow Vector Search** | Check collection size, index status | Rebuild index, add HNSW |
| **Slow Checkpoint Save** | Check disk I/O, file size | Use SSD, enable async mode |
| **High Latency Variance** | Check for GC pauses, background tasks | Tune GC, reduce background work |

### 10.3 GPU-Specific Issues

| Issue | Platform | Diagnosis | Resolution |
|-------|----------|-----------|------------|
| **Metal Not Found** | macOS | Check Metal installation | Reinstall llama-cpp-python with Metal |
| **CUDA Out of Memory** | NVIDIA | Check VRAM, model size | Reduce batch size, use smaller model |
| **ROCm Compatibility** | AMD | Check ROCm version | Update ROCm, use compatible version |
| **GPU Driver Crash** | All | Check driver version | Update GPU drivers |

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
| Check GPU status | `nvidia-smi` (NVIDIA) / `sudo powermetrics --samplers gpu_power` (macOS) |
| Check memory usage | `ps aux | grep python` / `htop` |
| Check disk usage | `df -h` / `du -sh ./data/*` |
| Check open ports | `lsof -i :8000` / `netstat -an | grep 8000` |
| Check logs | `tail -f ./logs/app.log` |
| Profile inference | `python scripts/profile_inference.py` |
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
| Download model | `huggingface-cli download <repo> <file> --local-dir ./models/llm/` |
| Backup ChromaDB | `python scripts/backup_chroma.py` |
| Profile inference | `python scripts/profile_inference.py --model ./models/llm/model.gguf` |

### A.2 Configuration Quick Reference

| Setting | File | Default |
|---------|------|---------|
| Server host | config.yaml | `127.0.0.1` |
| Server port | config.yaml | `8000` |
| Model path | config.yaml | `./models/llm/` |
| Context size | config.yaml | `4096` |
| GPU layers | config.yaml | `-1` (all) |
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
├── models/
│   ├── llm/                 # GGUF model files
│   └── embeddings/          # Embedding model files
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
6. llama.cpp Documentation: https://github.com/ggerganov/llama.cpp
7. ChromaDB Documentation: https://docs.trychroma.com
8. FastAPI Documentation: https://fastapi.tiangolo.com
9. HuggingFace Hub: https://huggingface.co

---

**Document End**
