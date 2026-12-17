"""Configuration settings loaded from environment variables (and optional LLM/.env)."""

from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv

PACKAGE_DIR = Path(__file__).resolve().parent
# Load LLM/.env first if present, then fall back to repo root .env without overriding shell vars.
load_dotenv(PACKAGE_DIR / ".env", override=False)
load_dotenv(PACKAGE_DIR.parent / ".env", override=False)


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _collect_api_keys() -> tuple[str, ...]:
    """Load up to 4+ deduplicated API keys from GEMINI_API_KEYS or GEMINI_API_KEY(_1..4)."""
    raw_candidates: list[str] = []
    for list_var in ("GEMINI_API_KEYS", "GOOGLE_API_KEYS"):
        raw = os.getenv(list_var, "")
        if raw:
            raw_candidates.extend(part.strip() for part in raw.replace("\n", ",").split(","))

    single_vars = (
        "GEMINI_API_KEY",
        "GEMINI_API_KEY_1",
        "GEMINI_API_KEY_2",
        "GEMINI_API_KEY_3",
        "GEMINI_API_KEY_4",
        "GOOGLE_API_KEY",
        "GOOGLE_API_KEY_1",
        "GOOGLE_API_KEY_2",
        "GOOGLE_API_KEY_3",
        "GOOGLE_API_KEY_4",
    )
    for var in single_vars:
        val = os.getenv(var, "").strip()
        if val:
            raw_candidates.append(val)

    seen: set[str] = set()
    keys: list[str] = []
    for candidate in raw_candidates:
        lowered = candidate.lower()
        if (
            not candidate
            or lowered.startswith("your_")
            or lowered in {"none", "null", "changeme"}
            or candidate in seen
        ):
            continue
        seen.add(candidate)
        keys.append(candidate)
    return tuple(keys)


@dataclass(frozen=True)
class Settings:
    """Runtime configuration for the simulation pipeline."""

    gemini_api_key: str
    gemini_api_keys: tuple[str, ...]
    model_name: str
    fallback_models: tuple[str, ...]
    max_api_retries: int
    max_context_examples: int
    request_timeout_seconds: int
    research_temperature: float
    build_temperature: float
    thinking_level: str
    enable_web_search: bool


def get_settings() -> Settings:
    """Build settings from environment variables (good models first, multi-key rotation)."""
    api_keys = _collect_api_keys()
    api_key = api_keys[0] if api_keys else ""
    model_name = os.getenv("LLM_MODEL") or os.getenv("GEMMA_MODEL") or "gemini-4-hydrogen"
    raw_fallbacks = os.getenv("LLM_FALLBACK_MODELS") or os.getenv(
        "GEMMA_FALLBACK_MODELS",
        "gemini-3.6-flash,gemini-3.8-flash,gemini-3.5-flash-lite",
    )
    fallbacks = tuple(m.strip() for m in raw_fallbacks.split(",") if m.strip())
    thinking_level = (os.getenv("LLM_THINKING_LEVEL", "HIGH") or "HIGH").strip().upper()
    return Settings(
        gemini_api_key=api_key,
        gemini_api_keys=api_keys,
        model_name=model_name,
        fallback_models=fallbacks,
        max_api_retries=int(os.getenv("LLM_API_RETRIES", "2")),
        max_context_examples=int(os.getenv("MAX_CONTEXT_EXAMPLES", "3")),
        request_timeout_seconds=int(os.getenv("LLM_TIMEOUT_SECONDS", "180")),
        research_temperature=0.3,
        build_temperature=0.3,
        thinking_level=thinking_level,
        enable_web_search=_env_bool("ENABLE_WEB_SEARCH", default=False),
    )

