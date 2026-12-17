"""SQLite3 memory of Playwright validation errors fed back into Stage 2 prompts."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sqlite3

PACKAGE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = PACKAGE_DIR / "data" / "playwright_errors.db"

_LINE_COL_RE = re.compile(r":\d+:\d+")
_LINE_ONLY_RE = re.compile(r"\bline\s+\d+\b", re.IGNORECASE)
_SPACE_RE = re.compile(r"\s+")


def get_error_db_path(db_path: Path | str | None = None) -> Path:
    """Resolve the SQLite database path (env override supported for isolated testing)."""
    if db_path is not None:
        return Path(db_path)
    env_path = os.getenv("PLAYWRIGHT_ERROR_DB_PATH", "").strip()
    if env_path:
        return Path(env_path)
    return DEFAULT_DB_PATH


def _ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS playwright_errors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            error_signature TEXT NOT NULL UNIQUE,
            raw_error TEXT NOT NULL,
            topic TEXT NOT NULL DEFAULT '',
            libraries TEXT NOT NULL DEFAULT '[]',
            occurrence_count INTEGER NOT NULL DEFAULT 1,
            first_seen_at TEXT NOT NULL,
            last_seen_at TEXT NOT NULL
        )
        """
    )
    conn.commit()


def normalize_error_signature(error_text: str) -> str:
    """Normalize a Playwright/static error so recurring mistakes aggregate cleanly."""
    first_line = (error_text or "").strip().splitlines()[0] if (error_text or "").strip() else ""
    cleaned = _LINE_COL_RE.sub(":<line>:<col>", first_line)
    cleaned = _LINE_ONLY_RE.sub("line <N>", cleaned)
    cleaned = _SPACE_RE.sub(" ", cleaned).strip()
    return cleaned[:240]


def record_playwright_errors(
    errors: list[str],
    topic: str = "",
    libraries: list[str] | None = None,
    db_path: Path | str | None = None,
) -> int:
    """Persist each unique validation failure into SQLite3 and increment repeat counts."""
    clean_errors = [str(e).strip() for e in (errors or []) if str(e).strip()]
    if not clean_errors:
        return 0

    target = get_error_db_path(db_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat()
    libs_json = json.dumps(list(libraries or []))

    # Deduplicate within the same failed attempt before updating DB counts.
    unique_by_sig: dict[str, str] = {}
    for err in clean_errors:
        sig = normalize_error_signature(err)
        if sig and sig not in unique_by_sig:
            unique_by_sig[sig] = err[:800]

    if not unique_by_sig:
        return 0

    conn = sqlite3.connect(str(target), timeout=10.0)
    try:
        _ensure_schema(conn)
        for sig, raw_err in unique_by_sig.items():
            conn.execute(
                """
                INSERT INTO playwright_errors (
                    error_signature, raw_error, topic, libraries,
                    occurrence_count, first_seen_at, last_seen_at
                )
                VALUES (?, ?, ?, ?, 1, ?, ?)
                ON CONFLICT(error_signature) DO UPDATE SET
                    occurrence_count = occurrence_count + 1,
                    raw_error = excluded.raw_error,
                    topic = CASE WHEN excluded.topic != '' THEN excluded.topic ELSE playwright_errors.topic END,
                    libraries = excluded.libraries,
                    last_seen_at = excluded.last_seen_at
                """,
                (sig, raw_err, topic.strip(), libs_json, now, now),
            )
        conn.commit()
    finally:
        conn.close()
    return len(unique_by_sig)


def get_top_error_pitfalls(
    limit: int = 10,
    db_path: Path | str | None = None,
) -> list[dict]:
    """Return the most frequent/recent recorded Playwright pitfalls."""
    target = get_error_db_path(db_path)
    if not target.exists():
        return []

    conn = sqlite3.connect(str(target), timeout=10.0)
    conn.row_factory = sqlite3.Row
    try:
        _ensure_schema(conn)
        rows = conn.execute(
            """
            SELECT error_signature, raw_error, topic, libraries, occurrence_count, first_seen_at, last_seen_at
            FROM playwright_errors
            ORDER BY occurrence_count DESC, last_seen_at DESC
            LIMIT ?
            """,
            (max(1, int(limit)),),
        ).fetchall()
        return [
            {
                "error_signature": row["error_signature"],
                "raw_error": row["raw_error"],
                "topic": row["topic"],
                "libraries": json.loads(row["libraries"] or "[]"),
                "occurrence_count": row["occurrence_count"],
                "first_seen_at": row["first_seen_at"],
                "last_seen_at": row["last_seen_at"],
            }
            for row in rows
        ]
    finally:
        conn.close()


def format_error_pitfalls_prompt(
    limit: int = 10,
    db_path: Path | str | None = None,
) -> str:
    """Format past SQLite Playwright errors as explicit guardrails for Stage 2 prompts."""
    pitfalls = get_top_error_pitfalls(limit=limit, db_path=db_path)
    if not pitfalls:
        return ""

    lines = [
        "PAST PLAYWRIGHT VALIDATION PITFALLS RECORDED IN THIS PROJECT (DO NOT REPEAT THESE MISTAKES):"
    ]
    for item in pitfalls:
        count = item["occurrence_count"]
        sig = item["error_signature"]
        lines.append(f"- [seen {count}x] {sig}")
    return "\n".join(lines)

