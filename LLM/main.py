"""Standalone FastAPI app for the two-stage simulation pipeline."""

import logging
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

from .client import GemmaClient, LLMClientError, TextGenerator
from .config import get_settings
from .error_memory import get_top_error_pitfalls
from .research.stage1 import Stage1ValidationError, run_stage1
from .schemas import (
    AttemptLog,
    EditSimulationRequest,
    GenerateRequest,
    GenerateResponse,
    HealthResponse,
    ResearchRequest,
    ResearchResponse,
)
from .stage2 import Stage2BuildError, run_stage2, run_stage2_edit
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


def _resolve_request_client(client: TextGenerator, requested_model: str | None) -> TextGenerator:
    """Require frontend-selected model for real requests and rotate keys only within that model."""
    if type(client) is GemmaClient:
        if not requested_model:
            raise HTTPException(
                status_code=422,
                detail="No model specified. Please select a model in the frontend.",
            )
        return GemmaClient(model=requested_model, fallback_models=())
    return client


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
        api_keys_configured=len(settings.gemini_api_keys),
        thinking_level=settings.thinking_level,
    )


@app.post("/research", response_model=ResearchResponse)
def research(
    request: ResearchRequest,
    client: TextGenerator = Depends(get_llm_client),
) -> ResearchResponse:
    """Stage 1 endpoint: generate and validate a knowledge brief for a topic (+ optional image)."""
    image_payload = request.image.model_dump() if request.image else None
    active_client = _resolve_request_client(client, request.model)
    try:
        result = run_stage1(
            topic=request.topic,
            client=active_client,
            image=image_payload,
            render_mode=request.render_mode,
        )
    except Stage1ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except LLMClientError as exc:
        raise HTTPException(status_code=getattr(exc, "status_code", 502), detail=str(exc)) from exc

    return ResearchResponse(
        topic=request.topic,
        brief=result.brief,
        attempts=result.attempts,
        web_search_used=result.web_search_used,
    )


@app.get("/errors")
def list_recorded_errors(limit: int = Query(default=25, ge=1, le=100)) -> dict:
    """Inspect recurring Playwright validation pitfalls stored in SQLite3."""
    return {"pitfalls": get_top_error_pitfalls(limit=limit)}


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
    """Two-stage endpoint: research topic (+ optional image) -> build & Playwright-validate simulation HTML."""
    logs: list[AttemptLog] = []
    image_payload = request.image.model_dump() if request.image else None
    active_client = _resolve_request_client(client, request.model)
    try:
        stage1_result = run_stage1(
            topic=request.topic,
            client=active_client,
            image=image_payload,
            render_mode=request.render_mode,
        )
        logs.append(AttemptLog(stage="stage1", attempt=stage1_result.attempts, ok=True))
    except Stage1ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except LLMClientError as exc:
        raise HTTPException(status_code=getattr(exc, "status_code", 502), detail=str(exc)) from exc

    try:
        stage2_result = run_stage2(
            brief=stage1_result.brief,
            client=active_client,
            validator=validator,
            max_attempts=3,
            render_mode=request.render_mode,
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
        raise HTTPException(status_code=getattr(exc, "status_code", 502), detail=str(exc)) from exc

    out = stage2_result.output
    return GenerateResponse(
        title=out.title,
        explanation=out.explanation,
        equations=out.equations,
        libraries=out.libraries,
        render_mode=out.render_mode,
        html=out.html,
        brief=stage1_result.brief if debug else None,
        attempt_logs=logs if debug else None,
    )


@app.post(
    "/edit",
    response_model=GenerateResponse,
    response_model_exclude_none=True,
)
def edit_simulation(
    request: EditSimulationRequest,
    debug: bool = Query(default=False, description="Include brief and edit attempt logs"),
    client: TextGenerator = Depends(get_llm_client),
    validator: HTMLValidator = Depends(get_html_validator),
) -> GenerateResponse | JSONResponse:
    """Text-only endpoint to edit an existing simulation HTML and Playwright-validate the update."""
    logs: list[AttemptLog] = []
    active_client = _resolve_request_client(client, request.model)
    try:
        stage2_result = run_stage2_edit(
            current_html=request.current_html,
            instruction=request.instruction,
            client=active_client,
            title=request.title,
            explanation=request.explanation,
            equations=request.equations,
            libraries=request.libraries,
            brief=request.brief,
            validator=validator,
            max_attempts=3,
            render_mode=request.render_mode,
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
        raise HTTPException(status_code=getattr(exc, "status_code", 502), detail=str(exc)) from exc

    out = stage2_result.output
    return GenerateResponse(
        title=out.title,
        explanation=out.explanation,
        equations=out.equations,
        libraries=out.libraries,
        render_mode=out.render_mode,
        html=out.html,
        brief=request.brief if debug else None,
        attempt_logs=logs if debug else None,
    )

