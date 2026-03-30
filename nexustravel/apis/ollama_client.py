from __future__ import annotations

import json
import re
from typing import TypeVar

import aiohttp
from aiolimiter import AsyncLimiter
from pydantic import BaseModel
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from config.settings import settings
from nexustravel.apis.base_client import BaseAPIClient
from nexustravel.utils.logger import get_logger

log = get_logger(__name__)

T = TypeVar("T", bound=BaseModel)


def _repair_json(raw: str) -> str:
    """Best-effort JSON repair pipeline."""
    # Strip markdown fences
    raw = re.sub(r"```(?:json)?\s*", "", raw)
    raw = raw.strip("`").strip()

    # Strip any leading text before the first { or [
    match = re.search(r"[\[{]", raw)
    if match:
        raw = raw[match.start():]

    # Close any unterminated string value (truncated mid-string).
    # Count unescaped quotes; if odd, the last string is open.
    unescaped_quotes = re.findall(r'(?<!\\)"', raw)
    if len(unescaped_quotes) % 2 != 0:
        raw += '"'

    # Find the last matching } or ] and truncate anything after
    if raw.startswith("{"):
        last = raw.rfind("}")
        if last != -1:
            raw = raw[: last + 1]
    elif raw.startswith("["):
        last = raw.rfind("]")
        if last != -1:
            raw = raw[: last + 1]

    # Remove trailing commas before } or ]
    raw = re.sub(r",\s*([}\]])", r"\1", raw)

    # Remove single-line comments (// ...) that some LLMs add
    raw = re.sub(r"//[^\n]*", "", raw)

    # Fix unquoted keys: {key: "value"} -> {"key": "value"}
    raw = re.sub(r'(?<=[{,])\s*([a-zA-Z_]\w*)\s*:', r' "\1":', raw)

    # Balance brackets only if truncated (no closing found above)
    opens = raw.count("{") - raw.count("}")
    if opens > 0:
        raw += "}" * opens
    closes = raw.count("[") - raw.count("]")
    if closes > 0:
        raw += "]" * closes

    # Final pass: remove trailing commas that may appear after bracket balancing
    raw = re.sub(r",\s*([}\]])", r"\1", raw)

    return raw


class OllamaClient(BaseAPIClient):
    """Client for LLM API — uses Groq when GROQ_API_KEY is set, else Ollama."""

    RATE_LIMIT: float = settings.rate_limit_ollama

    # Shared rate limiter across all instances so Groq quota is respected
    # even when multiple PlannerAgent instances are created per scenario.
    _shared_groq_limiter: AsyncLimiter | None = None

    def __init__(self, base_url: str | None = None, model: str | None = None) -> None:
        self._groq_key = settings.groq_api_key.strip()
        self._use_groq = bool(self._groq_key) and not settings.force_ollama

        if self._use_groq:
            self.BASE_URL = "https://api.groq.com/openai/v1"
            self._model = model or settings.groq_model
            self.RATE_LIMIT = settings.rate_limit_groq
            log.info("LLM backend: Groq (model=%s, rate=%.2f req/s)", self._model, self.RATE_LIMIT)
        else:
            self.BASE_URL = base_url or settings.ollama_base_url
            self._model = model or settings.ollama_model
            log.info("LLM backend: Ollama (model=%s)", self._model)

        super().__init__()

        # Replace per-instance limiter with shared one for Groq
        if self._use_groq:
            if OllamaClient._shared_groq_limiter is None:
                OllamaClient._shared_groq_limiter = self._limiter
            else:
                self._limiter = OllamaClient._shared_groq_limiter

    async def _request(self, method, path, *, params=None, json_body=None, use_cache=True):
        """Override to inject Groq auth header."""
        if self._use_groq and self._session:
            self._session.headers.update({
                "Authorization": f"Bearer {self._groq_key}",
                "Content-Type": "application/json",
            })
        return await super()._request(
            method, path, params=params, json_body=json_body, use_cache=use_cache
        )

    async def generate(
        self,
        prompt: str,
        *,
        system: str = "",
        temperature: float | None = None,
    ) -> str:
        """Send a generate request and return the raw response text."""
        temp = temperature or settings.ollama_temperature

        if self._use_groq:
            # Groq uses OpenAI-compatible chat completions API
            messages = []
            if system:
                messages.append({"role": "system", "content": system})
            messages.append({"role": "user", "content": prompt})

            # Detect if caller expects JSON (structured generation)
            wants_json = "JSON" in (system or "")

            body: dict = {
                "model": self._model,
                "messages": messages,
                "temperature": temp,
                "max_tokens": settings.groq_max_tokens,
            }
            if wants_json:
                body["response_format"] = {"type": "json_object"}

            data = await self.post("chat/completions", json_body=body)
            content = data.get("choices", [{}])[0].get("message", {}).get("content", "")

            # Check for truncation (finish_reason != "stop")
            finish = data.get("choices", [{}])[0].get("finish_reason", "stop")
            if finish == "length" and content:
                log.warning("Groq response truncated (finish_reason=length), %d chars", len(content))

            return content
        else:
            # Ollama native API
            body = {
                "model": self._model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": temp,
                    "num_predict": settings.ollama_max_tokens,
                },
            }
            if system:
                body["system"] = system

            data = await self.post("api/generate", json_body=body)
            return data.get("response", "")

    async def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        system: str = "",
        temperature: float | None = None,
        max_attempts: int = 3,
    ) -> T:
        """Generate and parse a structured Pydantic model from LLM output.

        Injects the JSON schema into the system prompt, then validates
        the response. Retries with increasing temperature on parse failure.
        """
        schema_json = json.dumps(schema.model_json_schema(), indent=2)
        full_system = (
            f"{system}\n\n"
            f"You MUST respond with ONLY valid JSON matching this schema:\n"
            f"{schema_json}\n"
            f"No extra text, no markdown fences, no comments."
        )

        last_error: Exception | None = None

        for attempt in range(max_attempts):
            temp = (temperature or settings.ollama_temperature) + (attempt * 0.1)
            log.info(
                "generate_structured attempt %d/%d (temp=%.2f)",
                attempt + 1, max_attempts, temp,
            )

            try:
                raw = await self.generate(prompt, system=full_system, temperature=temp)

                if not raw or not raw.strip():
                    log.warning("Empty response from LLM on attempt %d", attempt + 1)
                    last_error = ValueError("Empty LLM response")
                    continue

                repaired = _repair_json(raw)
                parsed = json.loads(repaired)
                return schema.model_validate(parsed)

            except json.JSONDecodeError as exc:
                log.warning(
                    "JSON decode failed on attempt %d, raw=%s",
                    attempt + 1, raw[:300] if raw else "(empty)",
                )
                last_error = exc
            except aiohttp.ClientResponseError as exc:
                # HTTP errors (429 rate limit, 400 bad request, etc.)
                # should propagate immediately — retrying with higher
                # temperature won't fix an API-level error.
                log.warning(
                    "HTTP error on attempt %d: %s", attempt + 1, exc
                )
                raise
            except (ValueError, Exception) as exc:
                log.warning(
                    "Validation failed on attempt %d: %s", attempt + 1, exc
                )
                last_error = exc

        raise last_error or ValueError("generate_structured failed after all attempts")
