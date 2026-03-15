# kernel_genesis/inference.py
# LiteLLM inference engine for multi-provider LLM execution.

from __future__ import annotations

import time
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

import litellm

from kernel_api.config import load_llm_config
from kernel_genesis.schemas import InferenceRequest, InferenceResponse, StreamingToken


class ModelLoadError(Exception):
    """Raised when model configuration is invalid."""

    def __init__(
        self,
        message: str,
        model: str | None = None,
        reason: str | None = None,
    ) -> None:
        super().__init__(message)
        self.model = model
        self.reason = reason


class InferenceError(Exception):
    """Raised when inference fails."""

    def __init__(
        self,
        message: str,
        model: str | None = None,
        reason: str | None = None,
    ) -> None:
        super().__init__(message)
        self.model = model
        self.reason = reason


@dataclass
class ModelConfig:
    """Configuration for LiteLLM model."""

    model: str
    api_key: str | None = None
    api_base: str | None = None


class LLMEngine:
    """LiteLLM inference engine with fallback support."""

    def __init__(
        self,
        primary_config: ModelConfig | None = None,
        fallback_config: ModelConfig | None = None,
    ) -> None:
        if primary_config is None:
            llm_config = load_llm_config()
            primary_config = ModelConfig(
                model=llm_config.model,
                api_key=llm_config.api_key,
                api_base=llm_config.api_base,
            )
            if llm_config.fallback_model is not None:
                fallback_config = ModelConfig(
                    model=llm_config.fallback_model,
                    api_key=llm_config.api_key,
                    api_base=llm_config.api_base,
                )
        self._primary_config = primary_config
        self._fallback_config = fallback_config
        self._active_model_id: str = primary_config.model
        self._fallback_used: bool = False

    def _build_messages(
        self, prompt: str, system_prompt: str | None = None
    ) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        return messages

    def _get_completion_kwargs(
        self,
        config: ModelConfig,
        request: InferenceRequest,
        stream: bool = False,
    ) -> dict[str, Any]:
        kwargs: dict[str, Any] = {
            "model": config.model,
            "messages": self._build_messages(request.prompt, request.system_prompt),
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "stream": stream,
        }
        if config.api_key:
            kwargs["api_key"] = config.api_key
        if config.api_base:
            kwargs["api_base"] = config.api_base
        if request.stop_sequences:
            kwargs["stop"] = request.stop_sequences
        if request.top_p < 1.0:
            kwargs["top_p"] = request.top_p
        if request.response_format:
            kwargs["response_format"] = request.response_format
        return kwargs

    async def generate_stream(
        self, request: InferenceRequest
    ) -> AsyncIterator[StreamingToken]:
        config = self._primary_config
        kwargs = self._get_completion_kwargs(config, request, stream=True)

        token_index = 0
        try:
            response = litellm.completion(**kwargs)
            for chunk in response:
                delta = chunk.choices[0].delta
                content = (
                    getattr(delta, "content", None)
                    or getattr(delta, "reasoning_content", None)
                    or ""
                )
                if not content:
                    continue

                finish_reason = chunk.choices[0].finish_reason
                is_final = finish_reason is not None

                yield StreamingToken(
                    request_id=request.request_id,
                    token=content,
                    token_index=token_index,
                    is_final=is_final,
                    logprob=None,
                )
                token_index += 1
        except Exception:
            if self._fallback_config is not None:
                self._fallback_used = True
                self._active_model_id = self._fallback_config.model
                kwargs = self._get_completion_kwargs(
                    self._fallback_config, request, stream=True
                )
                response = litellm.completion(**kwargs)
                for chunk in response:
                    delta = chunk.choices[0].delta
                    content = (
                        getattr(delta, "content", None)
                        or getattr(delta, "reasoning_content", None)
                        or ""
                    )
                    if not content:
                        continue

                    finish_reason = chunk.choices[0].finish_reason
                    is_final = finish_reason is not None

                    yield StreamingToken(
                        request_id=request.request_id,
                        token=content,
                        token_index=token_index,
                        is_final=is_final,
                        logprob=None,
                    )
                    token_index += 1
            else:
                raise

    def generate(self, request: InferenceRequest) -> InferenceResponse:
        """Synchronous generation method."""
        config = self._primary_config
        kwargs = self._get_completion_kwargs(config, request, stream=False)

        start_time = time.time()
        fallback_used = False

        try:
            response = litellm.completion(**kwargs)
        except Exception:
            if self._fallback_config is not None:
                self._fallback_used = True
                self._active_model_id = self._fallback_config.model
                fallback_used = True
                kwargs = self._get_completion_kwargs(
                    self._fallback_config, request, stream=False
                )
                response = litellm.completion(**kwargs)
            else:
                raise

        end_time = time.time()
        latency_ms = int((end_time - start_time) * 1000)

        message = response.choices[0].message
        content = message.content or getattr(message, "reasoning_content", None) or ""
        prompt_tokens = response.usage.prompt_tokens if response.usage else 0
        completion_tokens = response.usage.completion_tokens if response.usage else 0
        total_tokens = response.usage.total_tokens if response.usage else 0

        tokens_per_second = (
            completion_tokens / ((end_time - start_time) + 0.001)
            if completion_tokens > 0
            else 0.0
        )

        return InferenceResponse(
            request_id=request.request_id,
            generated_text=content,
            tokens_generated=completion_tokens,
            prompt_tokens=prompt_tokens,
            total_tokens=total_tokens,
            latency_ms=latency_ms,
            tokens_per_second=tokens_per_second,
            finish_reason=response.choices[0].finish_reason or "stop",
            model_id=self._active_model_id,
            quantization="n/a",
            fallback_used=fallback_used,
        )

    @property
    def is_model_loaded(self) -> bool:
        return True

    @property
    def model_id(self) -> str:
        return self._active_model_id

    @property
    def quantization(self) -> str:
        return "n/a"
