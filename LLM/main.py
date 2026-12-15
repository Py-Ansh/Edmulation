"""Standalone FastAPI app for the two-stage simulation pipeline."""

import logging
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

from .client import GemmaClient, LLMClientError, TextGenerator
from .config import get_settings
from .research.stage1 import Stage1ValidationError, run_stage1
from .retrieval import retrieve_stage2_examples
from .schemas import (
    AttemptLog,
    GenerateRequest,
    GenerateResponse,
    HealthResponse,
    ResearchRequest,
    ResearchResponse,
)
from .stage2 import Stage2BuildError, run_stage2
from .validator import HTMLValidator, PlaywrightValidator

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title="Edmulation LLM Simulation Pipeline",
    version="0.1.0",
    description="Two-stage Gemma 4 31B pipeline generating self-contained educational simulations.",
)


def get_llm_client() -> TextGenerator:
    """FastAPI dependency returning the Gemma client (overrideable in tests)."""
    return GemmaClient()


def get_html_validator() -> HTMLValidator:
    """FastAPI dependency returning the Playwright HTML validator (overrideable in tests)."""
    return PlaywrightValidator()


@app.get("/", include_in_schema=False)
def playground() -> FileResponse:
    """Serve the single-page visual tester for Stage 1 research and Stage 2 simulation."""
    return FileResponse(STATIC_DIR / "playground.html", media_type="text/html")


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Basic service health and configuration status."""
    settings = get_settings()
    return HealthResponse(
        status="ok",
        model=settings.model_name,
        web_search_enabled=settings.enable_web_search,
    )


@app.post("/research", response_model=ResearchResponse)
def research(
    request: ResearchRequest,
    client: TextGenerator = Depends(get_llm_client),
) -> ResearchResponse:
    """Stage 1 endpoint: generate and validate a knowledge brief for a topic."""
    try:
        result = run_stage1(topic=request.topic, client=client)
    except Stage1ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except LLMClientError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return ResearchResponse(
        topic=request.topic,
        brief=result.brief,
        attempts=result.attempts,
        web_search_used=result.web_search_used,
    )


@app.post(
    "/generate",
    response_model=GenerateResponse,
    response_model_exclude_none=True,
)
def generate_simulation(
    request: GenerateRequest,
    debug: bool = Query(default=False, description="Include Stage 1 brief and attempt logs"),
    client: TextGenerator = Depends(get_llm_client),
    validator: HTMLValidator = Depends(get_html_validator),
) -> GenerateResponse | JSONResponse:
    """Two-stage endpoint: research topic -> build & Playwright-validate simulation HTML."""
    logs: list[AttemptLog] = []
    try:
        stage1_result = run_stage1(topic=request.topic, client=client)
        logs.append(AttemptLog(stage="stage1", attempt=stage1_result.attempts, ok=True))
    except Stage1ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except LLMClientError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    try:
        settings = get_settings()
        stage2_examples = retrieve_stage2_examples(
            request.topic, k=settings.max_context_examples
        )
        stage2_result = run_stage2(
            brief=stage1_result.brief,
            client=client,
            examples=stage2_examples,
            validator=validator,
            max_attempts=3,
        )
        logs.extend(stage2_result.attempt_logs)
    except Stage2BuildError as exc:
        logs.extend(exc.attempt_logs)
        return JSONResponse(
            status_code=422,
            content={
                "error": str(exc),
                "detail": str(exc),
                "attempt_logs": [log.model_dump() for log in logs] if debug else None,
            },
        )
    except LLMClientError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    out = stage2_result.output
    return GenerateResponse(
        title=out.title,
        explanation=out.explanation,
        equations=out.equations,
        libraries=out.libraries,
        html=out.html,
        brief=stage1_result.brief if debug else None,
        attempt_logs=logs if debug else None,
    )

