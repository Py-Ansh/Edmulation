"""Stage 1: Convert a student topic into a validated KnowledgeBrief."""

from dataclasses import dataclass
import json
import re

from pydantic import ValidationError

from ..client import TextGenerator
from ..config import get_settings
from ..retrieval import retrieve_stage1_examples
from ..schemas import KnowledgeBrief
from .search import SearchProvider, SearchResult, get_search_provider

CATALOG_LIBRARY_NAMES = [
    "chartjs",
    "matterjs",
    "katex",
    "threejs",
    "mathjs",
    "p5js",
    "d3",
    "plotly",
]

STAGE1_SYSTEM_PROMPT = """You are a science and mathematics simulation architect.
Given a physics, chemistry, or mathematics topic, produce a structured JSON "knowledge brief"
that a front-end simulation builder can implement accurately without internet access.

Return ONLY valid JSON (no markdown fences, no commentary outside JSON) matching this exact structure:
{
  "topic": "string",
  "summary": "short, accurate, student-level summary (2-4 sentences)",
  "core_theory": "concise explanation of the underlying principles (4-6 sentences)",
  "equations": [
    {
      "name": "Equation name",
      "latex": "LaTeX string (no surrounding $$)",
      "symbols": [
        {"symbol": "x", "meaning": "what it represents", "si_unit": "m"}
      ]
    }
  ],
  "parameters": [
    {
      "name": "Parameter label",
      "symbol": "m",
      "default": 1.0,
      "min": 0.1,
      "max": 10.0,
      "step": 0.1,
      "unit": "kg"
    }
  ],
  "derived_quantities": [
    {
      "name": "Total Energy",
      "symbol": "E",
      "unit": "J",
      "formula_description": "K + U = 0.5*m*v^2 + m*g*h"
    }
  ],
  "assumptions": ["idealization 1", "..."],
  "limits_of_validity": ["where the model breaks down", "..."],
  "common_misconceptions": ["student misconception and correction", "..."],
  "numerical_method": {
    "method": "RK4 (or Velocity Verlet, etc.)",
    "dt": 0.016,
    "stability_notes": "why this dt and integrator are stable"
  },
  "visualization": {
    "main_animation": "what the main canvas/scene draws and animates",
    "graphs": [
      {
        "title": "Graph title",
        "x_label": "Time (s)",
        "y_label": "Angle (rad)",
        "description": "what curve(s) are plotted"
      }
    ],
    "parameter_range_notes": "why the chosen min/max/default ranges show interesting behavior"
  },
  "recommended_libraries": ["chartjs", "katex"]
}

Rules:
- Include at least 1 governing equation (2-3 key equations preferred); define EVERY symbol in each equation with its SI unit.
- Include 2-5 interactive parameters with min < max and min <= default <= max, using clean ASCII symbols/keys where convenient (e.g. "v0", "theta0", "L", "g").
- Write explicit math formulas in `derived_quantities[*].formula_description` (e.g. "0.5 * m * v^2") so the builder codes exact physics with zero ambiguity.
- Specify clear world-coordinate bounds and axis ranges in `visualization.main_animation` and `visualization.graphs`.
- Recommend libraries ONLY from this catalog: chartjs, matterjs, katex, threejs, mathjs, p5js, d3, plotly.
- Include "katex" in `recommended_libraries` so governing equations render cleanly with LaTeX, and use custom HTML5 `<canvas>` (not chartjs/p5) for 2D scenes and live plots unless 3D (`threejs`) is required.
- Double-check all physics/chemistry/math equations, signs, and units."""


class Stage1ValidationError(RuntimeError):
    """Raised when Stage 1 fails to produce a valid KnowledgeBrief after retry."""


@dataclass(frozen=True)
class Stage1Result:
    """Outcome of Stage 1 research."""

    brief: KnowledgeBrief
    attempts: int
    web_search_used: bool


def extract_json_object(raw_text: str) -> dict:
    """Extract and parse a JSON object from LLM output (tolerating code fences)."""
    cleaned = raw_text.strip()

    # Strip ```json ... ``` or ``` ... ``` wrappers if the model adds them.
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned, flags=re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    # Fallback: slice from first '{' to last '}' if prose leaked around the JSON.
    if not cleaned.startswith("{"):
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]

    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("Expected top-level JSON object.")
    return parsed


def _format_user_prompt(
    topic: str,
    snippets: list[SearchResult],
    examples: list[dict] | None = None,
) -> str:
    prompt = f"Topic: {topic}\n\nProduce the complete JSON knowledge brief for this topic."
    if snippets:
        formatted = "\n".join(
            f"- {item.title} ({item.url}): {item.snippet}" for item in snippets
        )
        prompt += f"\n\nOptional web context snippets:\n{formatted}"
    if examples:
        ex_text = "\n\n".join(
            f"Example {i} (Topic: {ex['topic']}):\n{json.dumps(ex.get('brief') or ex.get('brief_summary') or ex, ensure_ascii=False)}"
            for i, ex in enumerate(examples, start=1)
        )
        prompt += f"\n\nReference examples (match this depth, symbol units, and JSON schema):\n{ex_text}"
    return prompt


def run_stage1(
    topic: str,
    client: TextGenerator,
    search_provider: SearchProvider | None = None,
    examples: list[dict] | None = None,
) -> Stage1Result:
    """Run Stage 1 research with schema validation and one automatic error-feedback retry."""
    settings = get_settings()
    provider = search_provider or get_search_provider()
    snippets = provider.search(topic) if settings.enable_web_search else []
    web_search_used = bool(snippets)
    few_shot_examples = (
        retrieve_stage1_examples(topic, k=settings.max_context_examples)
        if examples is None
        else examples
    )

    messages: list[dict[str, str]] = [
        {"role": "user", "content": _format_user_prompt(topic, snippets, few_shot_examples)}
    ]

    last_error = ""
    max_attempts = 2  # Initial attempt + 1 retry with validation error.
    for attempt in range(1, max_attempts + 1):
        raw_output = client.generate(
            system=STAGE1_SYSTEM_PROMPT,
            messages=messages,
            temperature=settings.research_temperature,
        )
        try:
            payload = extract_json_object(raw_output)
            brief = KnowledgeBrief.model_validate(payload)
            # Filter recommended_libraries to known catalog names (empty [] is valid).
            brief.recommended_libraries = [
                lib for lib in brief.recommended_libraries if lib in CATALOG_LIBRARY_NAMES
            ]
            return Stage1Result(brief=brief, attempts=attempt, web_search_used=web_search_used)
        except (json.JSONDecodeError, ValueError, ValidationError) as exc:
            last_error = str(exc)
            if attempt < max_attempts:
                messages.append({"role": "assistant", "content": raw_output})
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            "Your JSON failed validation with this error:\n"
                            f"{last_error}\n\n"
                            "Fix all issues (including ensuring non-empty equations with symbol SI units, "
                            "non-empty parameters with min <= default <= max, and valid JSON syntax) "
                            "and return ONLY the corrected JSON object."
                        ),
                    }
                )

    raise Stage1ValidationError(
        f"Stage 1 failed schema validation after {max_attempts} attempts: {last_error}"
    )

