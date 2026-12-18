"""Single-interface wrapper around Gemma 4 via the Google GenAI SDK, tuned for 16K TPM limits."""

import base64
import logging
import random
import re
import time
from typing import Any, Protocol

from google import genai
from google.genai import types

from .config import get_settings

logger = logging.getLogger("llm.client")


class TextGenerator(Protocol):
    """Minimal protocol satisfied by GemmaClient and test doubles."""

    def generate(
        self,
        system: str,
        messages: list[dict[str, Any]],
        temperature: float = 0.3,
    ) -> str:
        """Generate a text completion from system instructions and chat messages (with optional images)."""


class LLMClientError(RuntimeError):
    """Raised when the LLM backend is misconfigured or fails to respond."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


class LLMServiceUnavailableError(LLMClientError):
    """Raised when all API keys fail with transient/503/quota errors on the selected model."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=503)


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


def _is_auth_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    markers = ("401", "403", "api_key_invalid", "api key not valid", "permission_denied")
    return any(m in msg for m in markers)


class GemmaClient:
    """Calls Gemini/Gemma models via `google-genai` with multi-key rotation, HIGH thinking, and fallback."""

    def __init__(
        self,
        api_key: str | None = None,
        api_keys: tuple[str, ...] | list[str] | None = None,
        model: str | None = None,
        fallback_models: tuple[str, ...] | None = None,
        max_retries: int | None = None,
        timeout_seconds: int | None = None,
        thinking_level: str | None = None,
    ) -> None:
        settings = get_settings()
        if api_keys is not None:
            resolved_keys = tuple(dict.fromkeys(k.strip() for k in api_keys if k and k.strip()))
        elif api_key is not None:
            resolved_keys = (api_key.strip(),) if api_key.strip() else ()
        else:
            resolved_keys = settings.gemini_api_keys
        self.api_keys: tuple[str, ...] = resolved_keys
        self.api_key: str = resolved_keys[0] if resolved_keys else ""
        self.model = (model or "").strip()
        self.fallback_models = tuple(fallback_models) if fallback_models is not None else ()
        self.max_retries = max_retries if max_retries is not None else settings.max_api_retries
        self.timeout_seconds = (
            timeout_seconds if timeout_seconds is not None else settings.request_timeout_seconds
        )
        raw_thinking = settings.thinking_level if thinking_level is None else thinking_level
        self.thinking_level = raw_thinking.strip().upper()
        self._client: genai.Client | None = None
        self._clients_by_key: dict[str, genai.Client] = {}

    def _get_client(self, api_key: str | None = None, api_version: str | None = None) -> genai.Client:
        # Preserve direct `client._client = FakeGenAI()` injection used in unit tests.
        if self._client is not None and api_version is None and (api_key is None or api_key == self.api_key):
            return self._client
        key = api_key or self.api_key
        if not key:
            raise LLMClientError(
                "Missing GEMINI_API_KEY / GEMINI_API_KEYS (or GOOGLE_API_KEY). "
                "Set 1 to 4 keys in your environment or LLM/.env."
            )
        cache_key = f"{key}:{api_version or 'default'}"
        cached = self._clients_by_key.get(cache_key)
        if cached is None and api_version is None:
            cached = self._clients_by_key.get(key)
        if cached is None:
            http_kwargs: dict[str, Any] = {"timeout": self.timeout_seconds * 1000}
            if api_version:
                http_kwargs["api_version"] = api_version
            cached = genai.Client(
                api_key=key,
                http_options=types.HttpOptions(**http_kwargs),
            )
            self._clients_by_key[cache_key] = cached
            if self._client is None and key == self.api_key and api_version is None:
                self._client = cached
        return cached

    def _candidate_models(self) -> list[str]:
        seen: set[str] = set()
        models: list[str] = []
        for m in (self.model, *self.fallback_models):
            if m and m not in seen:
                seen.add(m)
                models.append(m)
        return models

    def _build_config(
        self,
        model_name: str,
        system: str,
        temperature: float,
        use_thinking: bool = True,
    ) -> types.GenerateContentConfig:
        config_kwargs: dict[str, object] = {
            "system_instruction": system,
            "temperature": temperature,
        }
        valid_levels = {"MINIMAL", "LOW", "MEDIUM", "HIGH", "XHIGH"}
        if (
            use_thinking
            and model_name.lower().startswith("gemini-")
            and self.thinking_level in valid_levels
        ):
            config_kwargs["thinking_config"] = types.ThinkingConfig(
                thinking_level=self.thinking_level
            )
        return types.GenerateContentConfig(**config_kwargs)

    def generate(
        self,
        system: str,
        messages: list[dict[str, Any]],
        temperature: float = 0.3,
    ) -> str:
        """Send request trying the chosen model across all API keys (no auto model switching)."""
        if self._client is None and not self.api_keys:
            raise LLMClientError(
                "Missing GEMINI_API_KEY / GEMINI_API_KEYS (or GOOGLE_API_KEY). "
                "Set 1 to 4 keys in your environment or LLM/.env."
            )
        if not self.model:
            raise LLMClientError(
                "No model specified. Select a model from the frontend.",
                status_code=400,
            )
        contents: list[types.Content] = []
        text_chars = len(system)
        for msg in messages:
            parts: list[types.Part] = []
            text_val = msg.get("content") or ""
            if text_val:
                parts.append(types.Part.from_text(text=text_val))
                text_chars += len(text_val)
            for img in msg.get("images") or ():
                if isinstance(img, dict) and img.get("data") and img.get("mime_type"):
                    raw_bytes = base64.b64decode(img["data"])
                    parts.append(types.Part.from_bytes(data=raw_bytes, mime_type=img["mime_type"]))
            contents.append(
                types.Content(
                    role="model" if msg["role"] in ("assistant", "model") else "user",
                    parts=parts,
                )
            )
        approx_tokens = text_chars // 4

        key_ring = list(self.api_keys) if self.api_keys else [self.api_key]
        dead_keys: set[str] = set()
        candidates = self._candidate_models()
        last_exc: Exception | None = None
        rounds = max(1, self.max_retries)

        for model_idx, model_name in enumerate(candidates):
            has_next_model = model_idx < len(candidates) - 1
            allow_thinking = True

            for round_idx in range(1, rounds + 1):
                usable_keys = [k for k in key_ring if k not in dead_keys]
                if not usable_keys:
                    break
                total_keys = len(usable_keys)

                for key_pos, api_key in enumerate(usable_keys, start=1):
                    api_version = "v1beta" if model_name.endswith("-preview") else None
                    client = self._get_client(api_key=api_key, api_version=api_version)
                    config = self._build_config(model_name, system, temperature, use_thinking=allow_thinking)
                    active_thinking = (
                        self.thinking_level
                        if (allow_thinking and getattr(config, "thinking_config", None) is not None)
                        else "default"
                    )
                    t0 = time.time()
                    logger.info(
                        "[LLM] Calling %s [key %d/%d] (round=%d/%d, ~%d input tokens, temp=%.1f, thinking=%s)",
                        model_name,
                        key_pos,
                        total_keys,
                        round_idx,
                        rounds,
                        approx_tokens,
                        temperature,
                        active_thinking,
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
                                "[LLM] %s [key %d/%d] succeeded in %.1fs (%d chars)",
                                model_name,
                                key_pos,
                                total_keys,
                                time.time() - t0,
                                len(text),
                            )
                            return text.strip()
                        last_exc = LLMClientError(f"{model_name} returned an empty response.")
                    except Exception as exc:
                        last_exc = exc
                        msg_lower = str(exc).lower()
                        if (
                            allow_thinking
                            and "thinking" in msg_lower
                            and ("400" in msg_lower or "invalid" in msg_lower)
                        ):
                            logger.warning(
                                "[LLM] %s rejected thinking_config; retrying with default thinking.",
                                model_name,
                            )
                            allow_thinking = False
                            config = self._build_config(model_name, system, temperature, use_thinking=False)
                            try:
                                response = client.models.generate_content(
                                    model=model_name,
                                    contents=contents,
                                    config=config,
                                )
                                text = getattr(response, "text", None) or ""
                                if text.strip():
                                    return text.strip()
                            except Exception as fallback_exc:
                                last_exc = fallback_exc

                        if _is_auth_error(last_exc) and len(usable_keys) > 1:
                            logger.warning(
                                "[LLM] API key %d/%d failed auth on %s; skipping key.",
                                key_pos,
                                total_keys,
                                model_name,
                            )
                            dead_keys.add(api_key)
                            continue

                        if not _is_transient_error(last_exc):
                            raise LLMClientError(f"Google GenAI request failed ({model_name}): {last_exc}") from last_exc

                    if key_pos < total_keys:
                        logger.warning(
                            "[LLM] %s transient/unavailable error on key %d/%d; switching to next API key immediately.",
                            model_name,
                            key_pos,
                            total_keys,
                        )

                if round_idx < rounds:
                    retry_match = re.search(r"retry in (\d+(?:\.\d+)?)s", str(last_exc), re.IGNORECASE)
                    retry_hint = float(retry_match.group(1)) if retry_match else None
                    # With multiple keys exhausted or long 429 cooldown, move quickly to the next model.
                    if _is_quota_429(last_exc) and has_next_model and (retry_hint is None or retry_hint > 12.0):
                        logger.warning("[LLM] %s hit 429 quota across keys; falling back to next model.", model_name)
                        break
                    if retry_hint is not None:
                        delay = min(15.0, retry_hint + 1.0)
                    elif total_keys > 1:
                        delay = 1.0
                    else:
                        delay = min(8.0, 2.0 ** round_idx) + random.uniform(0.1, 0.5)
                    logger.warning(
                        "[LLM] %s transient error; retrying in %.1fs (%s)",
                        model_name,
                        delay,
                        last_exc,
                    )
                    time.sleep(delay)

        if last_exc is not None and _is_transient_error(last_exc):
            raise LLMServiceUnavailableError(
                f"Service unavailable: {candidates[-1]} returned 503/transient failure across all configured API keys ({last_exc})"
            ) from last_exc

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
