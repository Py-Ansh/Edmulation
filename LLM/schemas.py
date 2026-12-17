"""Pydantic schemas for Stage 1 (knowledge brief) and API endpoints."""

from pydantic import BaseModel, Field, field_validator, model_validator


class SymbolSpec(BaseModel):
    """Definition of a single symbol appearing in a governing equation."""

    symbol: str = Field(..., min_length=1, description="LaTeX or plain symbol, e.g. 'g' or '\\theta'")
    meaning: str = Field(..., min_length=1, description="Physical or chemical meaning")
    si_unit: str = Field(..., min_length=1, description="SI unit, e.g. 'm/s^2' or 'dimensionless'")


class EquationSpec(BaseModel):
    """A governing equation in LaTeX along with all symbol definitions."""

    name: str = Field(..., min_length=1)
    latex: str = Field(..., min_length=1)
    symbols: list[SymbolSpec] = Field(..., min_length=1)


class ParameterSpec(BaseModel):
    """Interactive parameter exposed to the user via a slider or input."""

    name: str = Field(..., min_length=1)
    symbol: str = Field(..., min_length=1)
    default: float
    min: float
    max: float
    step: float | None = None
    unit: str = Field(..., min_length=1)

    @model_validator(mode="after")
    def check_bounds(self) -> "ParameterSpec":
        if self.min >= self.max:
            raise ValueError(f"Parameter '{self.name}': min ({self.min}) must be < max ({self.max})")
        if not (self.min <= self.default <= self.max):
            raise ValueError(
                f"Parameter '{self.name}': default ({self.default}) must lie in [{self.min}, {self.max}]"
            )
        return self


class DerivedQuantitySpec(BaseModel):
    """A live readout computed from the simulation state."""

    name: str = Field(..., min_length=1)
    symbol: str = Field(..., min_length=1)
    unit: str = Field(..., min_length=1)
    formula_description: str = Field(..., min_length=1)


class NumericalMethodSpec(BaseModel):
    """Recommended numerical integrator and stability notes."""

    method: str = Field(..., min_length=1, description="e.g. 'RK4', 'Velocity Verlet', 'Fixed-dt Euler'")
    dt: float = Field(..., gt=0, description="Suggested fixed time step in simulation units")
    stability_notes: str = Field(..., min_length=1)


class GraphSpec(BaseModel):
    """Specification for a graph to plot in the simulation."""

    title: str = Field(..., min_length=1)
    x_label: str = Field(..., min_length=1)
    y_label: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)


class VisualizationSpec(BaseModel):
    """What to animate, plot, and what parameter ranges make sense."""

    main_animation: str = Field(..., min_length=1)
    graphs: list[GraphSpec] = Field(default_factory=list)
    parameter_range_notes: str = Field(..., min_length=1)


class KnowledgeBrief(BaseModel):
    """Structured Stage 1 output passed to Stage 2."""

    topic: str = Field(..., min_length=1)
    summary: str = Field(..., min_length=1)
    core_theory: str = Field(..., min_length=1)
    equations: list[EquationSpec] = Field(..., min_length=1)
    parameters: list[ParameterSpec] = Field(..., min_length=1)
    derived_quantities: list[DerivedQuantitySpec] = Field(..., min_length=1)
    assumptions: list[str] = Field(..., min_length=1)
    limits_of_validity: list[str] = Field(..., min_length=1)
    common_misconceptions: list[str] = Field(..., min_length=1)
    numerical_method: NumericalMethodSpec
    visualization: VisualizationSpec
    recommended_libraries: list[str] = Field(default_factory=list)
    detailed_prompt: str = Field(
        default="",
        description="Complete Stage 2 specification prompt covering theme, UI, 3D/2D views, physics, graphs, KaTeX, and QA.",
    )


class ResearchRequest(BaseModel):
    """Request body for POST /research."""

    topic: str = Field(..., min_length=2, max_length=300)

    @field_validator("topic")
    @classmethod
    def strip_topic(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("topic must contain at least 2 non-whitespace characters")
        return cleaned


class ResearchResponse(BaseModel):
    """Response body for POST /research."""

    topic: str
    brief: KnowledgeBrief
    attempts: int
    web_search_used: bool


class HealthResponse(BaseModel):
    """Response body for GET /health."""

    status: str
    model: str
    web_search_enabled: bool
    api_keys_configured: int = 0
    thinking_level: str = "HIGH"


class Stage2Output(BaseModel):
    """Structured Stage 2 JSON returned by Gemma before/after HTML post-processing."""

    title: str = Field(..., min_length=1)
    explanation: str = Field(..., min_length=1)
    equations: list[str] = Field(..., min_length=1)
    libraries: list[str] = Field(default_factory=list)
    html: str = Field(..., min_length=50)


class GenerateRequest(BaseModel):
    """Request body for POST /generate."""

    topic: str = Field(..., min_length=2, max_length=300)

    @field_validator("topic")
    @classmethod
    def strip_topic(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("topic must contain at least 2 non-whitespace characters")
        return cleaned


class AttemptLog(BaseModel):
    """Diagnostic entry recorded during Stage 1 / Stage 2 / repair attempts."""

    stage: str
    attempt: int
    ok: bool
    error: str | None = None


class GenerateResponse(BaseModel):
    """Response body for POST /generate (debug fields omitted when debug=false)."""

    title: str
    explanation: str
    equations: list[str]
    libraries: list[str]
    html: str
    brief: KnowledgeBrief | None = None
    attempt_logs: list[AttemptLog] | None = None


