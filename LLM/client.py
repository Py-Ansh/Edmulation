"""Single-interface wrapper around Gemma 4 via the Google GenAI SDK, tuned for 16K TPM limits."""

import logging
import random
import re
import time
from typing import Protocol

from google import genai
from google.genai import types

from .config import get_settings

logger = logging.getLogger("llm.client")


class TextGenerator(Protocol):
    """Minimal protocol satisfied by GemmaClient and test doubles."""

    def generate(
        self,
        system: str,
        messages: list[dict[str, str]],
        temperature: float = 0.3,
    ) -> str:
        """Generate a text completion from system instructions and chat messages."""


class LLMClientError(RuntimeError):
    """Raised when the LLM backend is misconfigured or fails to respond."""


def _is_transient_error(exc: Exception) -> bool:
    """Return True for rate-limit (429) or temporary capacity (503/500) errors."""
    msg = str(exc).lower()
    markers = (
        "503",
        "504",
        "429",
        "unavailable",
        "deadline_exceeded",
        "resource_exhausted",
        "high demand",
        "rate limit",
        "quota",
        "overloaded",
        "try again later",
        "timed out",
        "timeout",
    )
    return any(marker in msg for marker in markers)


def _is_quota_429(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "429" in msg or "resource_exhausted" in msg


class GemmaClient:
    """Calls Gemma 4 via Google's `google-genai` SDK with fast retry + model fallback."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        fallback_models: tuple[str, ...] | None = None,
        max_retries: int | None = None,
        timeout_seconds: int | None = None,
    ) -> None:
        settings = get_settings()
        self.api_key = api_key if api_key is not None else settings.gemini_api_key
        self.model = model or settings.model_name
        self.fallback_models = (
            fallback_models if fallback_models is not None else settings.fallback_models
        )
        self.max_retries = max_retries if max_retries is not None else settings.max_api_retries
        self.timeout_seconds = (
            timeout_seconds if timeout_seconds is not None else settings.request_timeout_seconds
        )
        self._client: genai.Client | None = None

    def _get_client(self) -> genai.Client:
        if self._client is None:
            if not self.api_key:
                raise LLMClientError(
                    "Missing GEMINI_API_KEY (or GOOGLE_API_KEY). Set it in your environment or LLM/.env."
                )
            self._client = genai.Client(
                api_key=self.api_key,
                http_options=types.HttpOptions(timeout=self.timeout_seconds * 1000),
            )
        return self._client

    def _candidate_models(self) -> list[str]:
        seen: set[str] = set()
        models: list[str] = []
        for m in (self.model, *self.fallback_models):
            if m and m not in seen:
                seen.add(m)
                models.append(m)
        return models

    def generate(
        self,
        system: str,
        messages: list[dict[str, str]],
        temperature: float = 0.3,
    ) -> str:
        """Send system instructions + message list to Gemma and return raw text."""
        client = self._get_client()
        contents = [
            types.Content(
                role="model" if msg["role"] in ("assistant", "model") else "user",
                parts=[types.Part.from_text(text=msg["content"])],
            )
            for msg in messages
        ]
        approx_tokens = (len(system) + sum(len(m["content"]) for m in messages)) // 4
        config = types.GenerateContentConfig(
            system_instruction=system,
            temperature=temperature,
        )

        candidates = self._candidate_models()
        last_exc: Exception | None = None
        for model_idx, model_name in enumerate(candidates):
            has_next_model = model_idx < len(candidates) - 1
            for attempt in range(1, max(1, self.max_retries) + 1):
                t0 = time.time()
                logger.info(
                    "[LLM] Calling %s (attempt=%d/%d, ~%d input tokens, temp=%.1f)",
                    model_name,
                    attempt,
                    self.max_retries,
                    approx_tokens,
                    temperature,
                )
                try:
                    response = client.models.generate_content(
                        model=model_name,
                        contents=contents,
                        config=config,
                    )
                    text = getattr(response, "text", None) or ""
                    if text.strip():
                        logger.info(
                            "[LLM] %s succeeded in %.1fs (%d chars)",
                            model_name,
                            time.time() - t0,
                            len(text),
                        )
                        return text.strip()
                    last_exc = LLMClientError(f"{model_name} returned an empty response.")
                except Exception as exc:
                    last_exc = exc
                    if not _is_transient_error(exc):
                        raise LLMClientError(f"Google GenAI request failed ({model_name}): {exc}") from exc

                    # On 429 quota/TPM error, switch immediately to a fallback model's separate quota
                    # instead of sleeping 40s on the saturated model.
                    if _is_quota_429(exc) and has_next_model:
                        logger.warning("[LLM] %s hit 429 quota; switching to fallback model.", model_name)
                        break

                if attempt < self.max_retries:
                    retry_match = re.search(r"retry in (\d+(?:\.\d+)?)s", str(last_exc), re.IGNORECASE)
                    if retry_match:
                        delay = min(20.0, float(retry_match.group(1)) + 1.0)
                    else:
                        delay = min(8.0, 2.0 ** attempt) + random.uniform(0.1, 0.5)
                    logger.warning("[LLM] %s transient error; retrying in %.1fs", model_name, delay)
                    time.sleep(delay)

        raise LLMClientError(
            f"Google GenAI request failed after retries across {candidates}: {last_exc}"
        ) from last_exc


_default_client: GemmaClient | None = None


def generate(
    system: str,
    messages: list[dict[str, str]],
    temperature: float = 0.3,
) -> str:
    """Module-level single-interface helper for calling the default Gemma client."""
    global _default_client
    if _default_client is None:
        _default_client = GemmaClient()
    return _default_client.generate(system=system, messages=messages, temperature=temperature)
