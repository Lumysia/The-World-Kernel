# kernel_genesis/inference.py
# GGUF Inference Engine for local LLM execution via llama-cpp-python.

from __future__ import annotations

import time
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from llama_cpp import Llama

from kernel_api.config import load_llm_config
from kernel_genesis.schemas import InferenceRequest, InferenceResponse, StreamingToken


class ModelLoadError(Exception):
    """Raised when model loading fails."""

    def __init__(
        self,
        message: str,
        model_path: Path | None = None,
        reason: str | None = None,
    ) -> None:
        super().__init__(message)
        self.model_path = model_path
        self.reason = reason


class OutOfMemoryError(Exception):
    """Raised when GPU/system memory is insufficient."""

    def __init__(
        self,
        message: str,
        memory_required: int | None = None,
        memory_available: int | None = None,
    ) -> None:
        super().__init__(message)
        self.memory_required = memory_required
        self.memory_available = memory_available


@dataclass
class ModelConfig:
    """Configuration for GGUF model loading."""

    model_path: Path
    quantization: str
    n_ctx: int = 8192
    n_gpu_layers: int = -1
    n_batch: int = 512
    n_threads: int = 8
    use_mmap: bool = True


class LLMEngine:
    """GGUF inference engine with lazy loading and model caching."""

    def __init__(
        self,
        primary_config: ModelConfig | None = None,
        fallback_config: ModelConfig | None = None,
    ) -> None:
        if primary_config is None:
            llm_config = load_llm_config()
            primary_config = ModelConfig(
                model_path=llm_config.model_path,
                quantization=llm_config.default_quantization,
                n_ctx=llm_config.n_ctx,
                n_gpu_layers=llm_config.n_gpu_layers,
                n_batch=llm_config.n_batch,
                n_threads=llm_config.n_threads,
                use_mmap=llm_config.use_mmap,
            )
            if llm_config.fallback_model_path is not None:
                fallback_config = ModelConfig(
                    model_path=llm_config.fallback_model_path,
                    quantization=llm_config.default_quantization,
                    n_ctx=llm_config.n_ctx,
                    n_gpu_layers=llm_config.n_gpu_layers,
                    n_batch=llm_config.n_batch,
                    n_threads=llm_config.n_threads,
                    use_mmap=llm_config.use_mmap,
                )
        self._primary_config = primary_config
        self._fallback_config = fallback_config
        self._model: Llama | None = None
        self._fallback_model: Llama | None = None
        self._active_model_id: str = ""
        self._active_quantization: str = ""
        self._fallback_used: bool = False

    def _load_model(self, config: ModelConfig) -> Llama:
        try:
            return Llama(
                model_path=str(config.model_path),
                n_ctx=config.n_ctx,
                n_gpu_layers=config.n_gpu_layers,
                n_batch=config.n_batch,
                n_threads=config.n_threads,
                use_mmap=config.use_mmap,
                verbose=False,
            )
        except MemoryError as e:
            raise OutOfMemoryError(
                f"Insufficient memory to load model: {config.model_path}"
            ) from e
        except Exception as e:
            raise ModelLoadError(
                f"Failed to load model {config.model_path}: {e}"
            ) from e

    def _ensure_model_loaded(self) -> None:
        if self._model is not None:
            return

        try:
            self._model = self._load_model(self._primary_config)
            self._active_model_id = self._primary_config.model_path.stem
            self._active_quantization = self._primary_config.quantization
            self._fallback_used = False
        except (ModelLoadError, OutOfMemoryError):
            if self._fallback_config is not None:
                self._model = self._load_model(self._fallback_config)
                self._active_model_id = self._fallback_config.model_path.stem
                self._active_quantization = self._fallback_config.quantization
                self._fallback_used = True
            else:
                raise

    def generate(self, request: InferenceRequest) -> InferenceResponse:
        self._ensure_model_loaded()
        assert self._model is not None

        start_time = time.perf_counter()

        stop_sequences = request.stop_sequences if request.stop_sequences else None

        result = self._model(
            prompt=request.prompt,
            max_tokens=request.max_tokens,
            temperature=request.temperature,
            top_p=request.top_p,
            top_k=request.top_k,
            stop=stop_sequences,
            echo=False,
        )

        end_time = time.perf_counter()
        latency_ms = int((end_time - start_time) * 1000)

        # Type cast result for mypy - llama-cpp-python returns dict-like objects
        result_dict: dict[str, Any] = result  # type: ignore[assignment]
        choices = result_dict["choices"][0]
        usage = result_dict["usage"]

        generated_text = choices["text"]
        tokens_generated = usage["completion_tokens"]
        prompt_tokens = usage["prompt_tokens"]
        total_tokens = usage["total_tokens"]

        tokens_per_second = (
            tokens_generated / (latency_ms / 1000) if latency_ms > 0 else 0.0
        )

        finish_reason = choices.get("finish_reason", "stop")
        if finish_reason == "length":
            finish_reason = "length"
        elif finish_reason in ("stop", "eos"):
            finish_reason = "stop"
        else:
            finish_reason = "stop"

        return InferenceResponse(
            request_id=request.request_id,
            generated_text=generated_text,
            tokens_generated=tokens_generated,
            prompt_tokens=prompt_tokens,
            total_tokens=total_tokens,
            latency_ms=latency_ms,
            tokens_per_second=tokens_per_second,
            finish_reason=finish_reason,
            model_id=self._active_model_id,
            quantization=self._active_quantization,
            fallback_used=self._fallback_used,
        )

    async def generate_stream(
        self, request: InferenceRequest
    ) -> AsyncIterator[StreamingToken]:
        self._ensure_model_loaded()
        assert self._model is not None

        stop_sequences = request.stop_sequences if request.stop_sequences else None

        token_index = 0
        for token_data in self._model(
            prompt=request.prompt,
            max_tokens=request.max_tokens,
            temperature=request.temperature,
            top_p=request.top_p,
            top_k=request.top_k,
            stop=stop_sequences,
            echo=False,
            stream=True,
        ):
            # Type cast for mypy - streaming returns dict-like objects
            token_dict: dict[str, Any] = token_data  # type: ignore[assignment]
            choices = token_dict["choices"][0]

            token_text = choices.get("text", "")
            if not token_text:
                continue

            finish_reason = choices.get("finish_reason")
            is_final = finish_reason is not None

            logprob = None
            if "logprobs" in choices and choices["logprobs"]:
                token_logprobs = choices["logprobs"].get("token_logprobs", [])
                if token_logprobs:
                    logprob = token_logprobs[-1]

            yield StreamingToken(
                request_id=request.request_id,
                token=token_text,
                token_index=token_index,
                is_final=is_final,
                logprob=logprob,
            )
            token_index += 1

    def unload_model(self) -> None:
        if self._model is not None:
            del self._model
            self._model = None
        if self._fallback_model is not None:
            del self._fallback_model
            self._fallback_model = None
        self._active_model_id = ""
        self._active_quantization = ""

    @property
    def is_model_loaded(self) -> bool:
        return self._model is not None

    @property
    def model_id(self) -> str:
        return self._active_model_id

    @property
    def quantization(self) -> str:
        return self._active_quantization
