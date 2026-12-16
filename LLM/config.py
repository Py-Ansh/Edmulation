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


@dataclass(frozen=True)
class Settings:
    """Runtime configuration for the simulation pipeline."""

    gemini_api_key: str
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
    """Build settings from current environment variables (Gemini 3.5 Flash-Lite defaults)."""
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or ""
    model_name = os.getenv("LLM_MODEL") or os.getenv("GEMMA_MODEL") or "gemini-3.5-flash-lite"
    raw_fallbacks = os.getenv("LLM_FALLBACK_MODELS") or os.getenv(
        "GEMMA_FALLBACK_MODELS", "gemini-3.8-flash,gemini-3.6-flash"
    )
    fallbacks = tuple(m.strip() for m in raw_fallbacks.split(",") if m.strip())
    thinking_level = (os.getenv("LLM_THINKING_LEVEL", "HIGH") or "HIGH").strip().upper()
    return Settings(
        gemini_api_key=api_key,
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

