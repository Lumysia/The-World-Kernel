# kernel_api/config.py
# Centralized configuration via environment variables per TDD-2 and TDD-7.

from dataclasses import dataclass, field
from os import getenv
from pathlib import Path


@dataclass
class ServerConfig:
    """Server configuration from environment variables."""

    host: str = "127.0.0.1"
    port: int = 8000
    reload: bool = False
    log_level: str = "info"


@dataclass
class LLMConfig:
    """LLM inference configuration from environment variables."""

    n_ctx: int = 4096
    n_gpu_layers: int = 0
    n_threads: int = 4
    n_batch: int = 512
    use_mmap: bool = True
    model_path: Path = field(default_factory=lambda: Path("./models/default.gguf"))
    fallback_model_path: Path | None = None
    default_quantization: str = "Q4_K_M"


@dataclass
class EmbeddingConfig:
    """Embedding model configuration from environment variables."""

    model_name: str = "Qwen/Qwen3-Embedding-0.6B"
    dimensions: int = 1024
    batch_size: int = 32
    device: str = "cpu"


@dataclass
class ChromaDBConfig:
    """ChromaDB configuration from environment variables."""

    persist_dir: Path = field(default_factory=lambda: Path("./data/chroma"))
    hnsw_m: int = 16
    hnsw_ef_construction: int = 200


@dataclass
class MemoryConfig:
    """RMM memory system configuration from environment variables."""

    l1_capacity: int = 9
    l2_capacity: int = 100
    l3_capacity: int = 10000
    lambda_working: float = 0.5
    lambda_short: float = 0.1
    lambda_long: float = 0.01
    beta: float = 0.1
    alpha: float = 0.5
    gamma: float = 0.5
    t_promote_l1_l2: float = 0.3
    t_promote_l2_l3: float = 0.5
    t_demote: float = 0.1
    a_min_l1_l2: int = 3
    a_min_l2_l3: int = 5
    a_min_l3_l4: int = 3


@dataclass
class GOAPConfig:
    """GOAP planning configuration from environment variables."""

    max_plan_depth: int = 10
    max_search_nodes: int = 1000
    heuristic_weight: float = 1.2
    action_cost_multiplier: float = 1.0
    replan_threshold: float = 0.3
    parallel_goal_limit: int = 3
    temporal_resolution: float = 1.0
    world_state_cache_ttl: float = 5.0
    failed_action_penalty: float = 2.0
    success_bonus: float = 0.8


@dataclass
class EvalConfig:
    """Evaluation configuration from environment variables."""

    judge_model_path: Path = field(default_factory=lambda: Path("models/default.gguf"))
    multi_pass_count: int = 3
    max_variance_threshold: float = 0.15


@dataclass
class ChromaConfig:
    """ChromaDB configuration from environment variables (legacy alias)."""

    persist_dir: Path = field(default_factory=lambda: Path("data/chroma"))


@dataclass
class Config:
    """Application configuration aggregated from environment variables."""

    server: ServerConfig = field(default_factory=ServerConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    chroma: ChromaConfig = field(default_factory=ChromaConfig)
    embedding: EmbeddingConfig = field(default_factory=EmbeddingConfig)
    chromadb: ChromaDBConfig = field(default_factory=ChromaDBConfig)
    memory: MemoryConfig = field(default_factory=MemoryConfig)
    goap: GOAPConfig = field(default_factory=GOAPConfig)
    eval: EvalConfig = field(default_factory=EvalConfig)


def _parse_bool(value: str) -> bool:
    """Parse boolean from string environment variable."""
    return value.lower() in ("true", "1", "yes")


def load_server_config() -> ServerConfig:
    """Load server configuration from environment variables."""
    reload_val = getenv("WORLD_KERNEL_RELOAD", "false")
    return ServerConfig(
        host=getenv("WORLD_KERNEL_HOST", "127.0.0.1"),
        port=int(getenv("WORLD_KERNEL_PORT", "8000")),
        reload=_parse_bool(reload_val),
        log_level=getenv("LOG_LEVEL", "info").lower(),
    )


def load_llm_config() -> LLMConfig:
    """Load LLM configuration from environment variables."""
    model_path_str = getenv("MODEL_PATH", "./models/default.gguf")
    fallback_str = getenv("FALLBACK_MODEL_PATH")
    use_mmap_val = getenv("LLAMA_USE_MMAP", "true")
    return LLMConfig(
        n_ctx=int(getenv("LLAMA_N_CTX", "4096")),
        n_gpu_layers=int(getenv("LLAMA_N_GPU_LAYERS", "0")),
        n_threads=int(getenv("LLAMA_N_THREADS", "4")),
        n_batch=int(getenv("LLAMA_N_BATCH", "512")),
        use_mmap=_parse_bool(use_mmap_val),
        model_path=Path(model_path_str),
        fallback_model_path=Path(fallback_str) if fallback_str else None,
        default_quantization=getenv("LLAMA_DEFAULT_QUANTIZATION", "Q4_K_M"),
    )


def load_embedding_config() -> EmbeddingConfig:
    """Load embedding configuration from environment variables."""
    return EmbeddingConfig(
        model_name=getenv("EMBEDDING_MODEL", "Qwen/Qwen3-Embedding-0.6B"),
        dimensions=int(getenv("EMBEDDING_DIMENSIONS", "1024")),
        batch_size=int(getenv("EMBEDDING_BATCH_SIZE", "32")),
        device=getenv("EMBEDDING_DEVICE", "cpu"),
    )


def load_chromadb_config() -> ChromaDBConfig:
    """Load ChromaDB configuration from environment variables."""
    persist_dir_str = getenv("CHROMA_PERSIST_DIR", "data/chroma")
    return ChromaDBConfig(
        persist_dir=Path(persist_dir_str),
        hnsw_m=int(getenv("CHROMA_HNSW_M", "16")),
        hnsw_ef_construction=int(getenv("CHROMA_HNSW_EF_CONSTRUCTION", "200")),
    )


def load_memory_config() -> MemoryConfig:
    """Load memory system configuration from environment variables."""
    return MemoryConfig(
        l1_capacity=int(getenv("MEMORY_L1_CAPACITY", "9")),
        l2_capacity=int(getenv("MEMORY_L2_CAPACITY", "100")),
        l3_capacity=int(getenv("MEMORY_L3_CAPACITY", "10000")),
        lambda_working=float(getenv("MEMORY_LAMBDA_WORKING", "0.5")),
        lambda_short=float(getenv("MEMORY_LAMBDA_SHORT", "0.1")),
        lambda_long=float(getenv("MEMORY_LAMBDA_LONG", "0.01")),
        beta=float(getenv("MEMORY_BETA", "0.1")),
        alpha=float(getenv("MEMORY_ALPHA", "0.5")),
        gamma=float(getenv("MEMORY_GAMMA", "0.5")),
        t_promote_l1_l2=float(getenv("MEMORY_T_PROMOTE_L1_L2", "0.3")),
        t_promote_l2_l3=float(getenv("MEMORY_T_PROMOTE_L2_L3", "0.5")),
        t_demote=float(getenv("MEMORY_T_DEMOTE", "0.1")),
        a_min_l1_l2=int(getenv("MEMORY_A_MIN_L1_L2", "3")),
        a_min_l2_l3=int(getenv("MEMORY_A_MIN_L2_L3", "5")),
        a_min_l3_l4=int(getenv("MEMORY_A_MIN_L3_L4", "3")),
    )


def load_goap_config() -> GOAPConfig:
    """Load GOAP planning configuration from environment variables."""
    return GOAPConfig(
        max_plan_depth=int(getenv("GOAP_MAX_PLAN_DEPTH", "10")),
        max_search_nodes=int(getenv("GOAP_MAX_SEARCH_NODES", "1000")),
        heuristic_weight=float(getenv("GOAP_HEURISTIC_WEIGHT", "1.2")),
        action_cost_multiplier=float(getenv("GOAP_ACTION_COST_MULTIPLIER", "1.0")),
        replan_threshold=float(getenv("GOAP_REPLAN_THRESHOLD", "0.3")),
        parallel_goal_limit=int(getenv("GOAP_PARALLEL_GOAL_LIMIT", "3")),
        temporal_resolution=float(getenv("GOAP_TEMPORAL_RESOLUTION", "1.0")),
        world_state_cache_ttl=float(getenv("GOAP_WORLD_STATE_CACHE_TTL", "5.0")),
        failed_action_penalty=float(getenv("GOAP_FAILED_ACTION_PENALTY", "2.0")),
        success_bonus=float(getenv("GOAP_SUCCESS_BONUS", "0.8")),
    )


def load_eval_config() -> EvalConfig:
    """Load evaluation configuration from environment variables."""
    default_judge_path = "models/default.gguf"
    return EvalConfig(
        judge_model_path=Path(getenv("JUDGE_MODEL_PATH", default_judge_path)),
        multi_pass_count=int(getenv("EVAL_MULTI_PASS_COUNT", "3")),
        max_variance_threshold=float(getenv("EVAL_MAX_VARIANCE_THRESHOLD", "0.15")),
    )


def load_chroma_config() -> ChromaConfig:
    """Load ChromaDB configuration from environment variables (legacy alias)."""
    persist_dir_str = getenv("CHROMA_PERSIST_DIR", "./data/chroma")
    return ChromaConfig(persist_dir=Path(persist_dir_str))


def load_config() -> Config:
    """Load all configuration from environment variables."""
    return Config(
        server=load_server_config(),
        llm=load_llm_config(),
        chroma=load_chroma_config(),
        embedding=load_embedding_config(),
        chromadb=load_chromadb_config(),
        memory=load_memory_config(),
        goap=load_goap_config(),
        eval=load_eval_config(),
    )


config = load_config()
