"""Local few-shot example loader and similarity retriever for Stage 1 & Stage 2."""

from collections import Counter
from dataclasses import dataclass
import json
import math
from pathlib import Path
import re

EXAMPLES_DIR = Path(__file__).resolve().parent / "examples"
_TOKEN_RE = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class ExampleRecord:
    """One hand-verified example containing both Stage 1 brief and Stage 2 output."""

    filename: str
    topic: str
    keywords: tuple[str, ...]
    brief: dict
    output: dict
    searchable_text: str


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def load_examples(examples_dir: Path | None = None) -> list[ExampleRecord]:
    """Load all .json examples from `LLM/examples/` (drop-in extensible)."""
    folder = examples_dir or EXAMPLES_DIR
    if not folder.exists():
        return []

    records: list[ExampleRecord] = []
    for path in sorted(folder.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        topic = str(data.get("topic") or data.get("brief", {}).get("topic") or path.stem)
        keywords = tuple(str(k) for k in data.get("keywords", []))
        brief = data["brief"]
        output = data["output"]
        searchable = " ".join(
            [
                topic,
                " ".join(keywords),
                str(brief.get("summary", "")),
                str(brief.get("core_theory", "")),
                " ".join(output.get("libraries", [])),
            ]
        )
        records.append(
            ExampleRecord(
                filename=path.name,
                topic=topic,
                keywords=keywords,
                brief=brief,
                output=output,
                searchable_text=searchable,
            )
        )
    return records


def _tfidf_cosine_scores(query: str, docs: list[str]) -> list[float]:
    if not docs:
        return []
    q_tokens = _tokenize(query)
    if not q_tokens:
        return [0.0] * len(docs)

    doc_tokens = [_tokenize(d) for d in docs]
    n_docs = len(docs)
    df: Counter[str] = Counter()
    for toks in doc_tokens:
        df.update(set(toks))

    def idf(tok: str) -> float:
        return math.log((n_docs + 1) / (df.get(tok, 0) + 1)) + 1.0

    def vec(toks: list[str]) -> dict[str, float]:
        counts = Counter(toks)
        total = len(toks) or 1
        return {t: (c / total) * idf(t) for t, c in counts.items()}

    q_vec = vec(q_tokens)
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

    scores: list[float] = []
    for toks in doc_tokens:
        d_vec = vec(toks)
        d_norm = math.sqrt(sum(v * v for v in d_vec.values())) or 1.0
        dot = sum(val * d_vec.get(tok, 0.0) for tok, val in q_vec.items())
        scores.append(dot / (q_norm * d_norm))
    return scores


def retrieve_closest_examples(
    topic: str,
    k: int = 2,
    examples_dir: Path | None = None,
) -> list[ExampleRecord]:
    """Return the `k` closest examples to `topic` using TF-IDF + topic-keyword overlap."""
    records = load_examples(examples_dir=examples_dir)
    if not records:
        return []

    docs = [r.searchable_text for r in records]
    tfidf_scores = _tfidf_cosine_scores(topic, docs)
    query_tokens = set(_tokenize(topic))

    scored: list[tuple[float, str, ExampleRecord]] = []
    for rec, cos_sim in zip(records, tfidf_scores):
        kw_tokens = set(_tokenize(" ".join(rec.keywords) + " " + rec.topic))
        kw_bonus = 0.25 * len(query_tokens & kw_tokens)
        scored.append((cos_sim + kw_bonus, rec.filename, rec))

    # Highest score first; deterministic filename tie-break.
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [item[2] for item in scored[:k]]


def retrieve_stage1_examples(topic: str, k: int = 3, examples_dir: Path | None = None) -> list[dict]:
    """Return `k` closest Stage 1 full brief examples (fits easily in 250K TPM)."""
    records = retrieve_closest_examples(topic, k=k, examples_dir=examples_dir)
    return [{"topic": rec.topic, "brief": rec.brief} for rec in records]


def retrieve_stage2_examples(topic: str, k: int = 3, examples_dir: Path | None = None) -> list[dict]:
    """Return `k` closest Stage 2 examples with full brief + full HTML (fits easily in 250K TPM)."""
    records = retrieve_closest_examples(topic, k=k, examples_dir=examples_dir)
    return [
        {"topic": rec.topic, "brief": rec.brief, "output": rec.output}
        for rec in records
    ]

