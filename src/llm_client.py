"""Google Gemini API istemcisi: hiperparametreler, native JSON şema, retry ve metrik kaydı."""

from __future__ import annotations

import json
import re
import time
from typing import Optional, Type, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

from src.config import MODEL_NAME, StepHyperparams
from src.schemas import LLMCallMetrics

T = TypeVar("T", bound=BaseModel)


def extract_json_candidate(raw_text: str) -> str:
    """v1 gibi native şemasız ham metin çıktılarından olası JSON bloğunu ayıklar."""
    text = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text, flags=re.IGNORECASE)
    if fence_match:
        return fence_match.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1].strip()
    return text


class GeminiLLMClient:
    """StudyGuard AI için hız, token ve şema kontrollü Gemini API sarmalayıcısı."""

    def __init__(
        self,
        api_key: str,
        model_name: str = MODEL_NAME,
        max_retries: int = 3,
        base_retry_delay: float = 4.0,
    ) -> None:
        if not api_key or not api_key.strip():
            raise ValueError("Geçerli bir GEMINI_API_KEY sağlanmalıdır.")
        self.api_key = api_key.strip()
        self.model_name = model_name
        self.max_retries = max_retries
        self.base_retry_delay = base_retry_delay
        self._client = genai.Client(api_key=self.api_key)

    def _build_config(
        self,
        hyperparams: StepHyperparams,
        system_prompt: Optional[str],
        response_schema: Optional[Type[T]],
        use_native_schema: bool,
    ) -> types.GenerateContentConfig:
        config_kwargs: dict[str, object] = {
            "temperature": hyperparams.temperature,
            "top_p": hyperparams.top_p,
            "max_output_tokens": hyperparams.max_output_tokens,
        }
        if system_prompt:
            config_kwargs["system_instruction"] = system_prompt

        if use_native_schema and response_schema is not None:
            config_kwargs["response_mime_type"] = "application/json"
            config_kwargs["response_schema"] = response_schema

        # Opsiyonel thinking bütçesi (yalnızca model tarafından desteklenip açıkça ayarlandıysa)
        if hyperparams.thinking_budget is not None and hasattr(types, "ThinkingConfig"):
            config_kwargs["thinking_config"] = types.ThinkingConfig(
                thinking_budget=hyperparams.thinking_budget
            )

        return types.GenerateContentConfig(**config_kwargs)

    def generate_structured(
        self,
        *,
        step_name: str,
        user_prompt: str,
        response_model: Type[T],
        hyperparams: StepHyperparams,
        system_prompt: Optional[str] = None,
        use_native_schema: bool = True,
    ) -> tuple[Optional[T], LLMCallMetrics]:
        """Modeli çağırır, latency/token metriklerini kaydeder ve Pydantic şemasıyla doğrular."""
        config = self._build_config(
            hyperparams=hyperparams,
            system_prompt=system_prompt,
            response_schema=response_model,
            use_native_schema=use_native_schema,
        )

        last_error: Optional[str] = None
        response = None
        latency = 0.0

        for attempt in range(self.max_retries + 1):
            t0 = time.perf_counter()
            try:
                response = self._client.models.generate_content(
                    model=self.model_name,
                    contents=user_prompt,
                    config=config,
                )
                latency = time.perf_counter() - t0
                last_error = None
                break
            except Exception as exc:
                latency = time.perf_counter() - t0
                last_error = f"{type(exc).__name__}: {exc}"
                err_lower = last_error.lower()
                is_transient = any(
                    token in err_lower
                    for token in ("429", "resource_exhausted", "quota", "503", "unavailable", "rate")
                )
                if is_transient and attempt < self.max_retries:
                    sleep_s = self.base_retry_delay * (2**attempt)
                    time.sleep(sleep_s)
                    continue
                break

        metrics = LLMCallMetrics(
            step_name=step_name,
            model_name=self.model_name,
            latency_seconds=round(latency, 3),
            use_native_schema=use_native_schema,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )

        if response is None:
            metrics.error = last_error or "Bilinmeyen API hatası."
            return None, metrics

        # Token kullanım metriklerini çıkar
        usage = getattr(response, "usage_metadata", None)
        if usage is not None:
            metrics.prompt_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
            metrics.output_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)
            metrics.total_tokens = int(
                getattr(usage, "total_token_count", 0)
                or (metrics.prompt_tokens + metrics.output_tokens)
            )

        raw_text = getattr(response, "text", None) or ""
        metrics.raw_text = raw_text

        # Native parsed çıktı varsa önce onu dene
        parsed_obj: Optional[T] = None
        if use_native_schema and getattr(response, "parsed", None) is not None:
            candidate = response.parsed
            if isinstance(candidate, response_model):
                parsed_obj = candidate
            else:
                try:
                    parsed_obj = response_model.model_validate(candidate)
                except ValidationError as exc:
                    metrics.error = f"Pydantic validation error: {exc}"

        if parsed_obj is None:
            json_candidate = extract_json_candidate(raw_text)
            try:
                data = json.loads(json_candidate)
                parsed_obj = response_model.model_validate(data)
            except (json.JSONDecodeError, ValidationError) as exc:
                metrics.error = f"JSON/Pydantic ayrıştırma hatası: {exc}"
                return None, metrics

        metrics.parsed_ok = True
        return parsed_obj, metrics
