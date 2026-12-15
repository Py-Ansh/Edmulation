"""Optional web search interface for Stage 1 research (disabled by default)."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
import re

import requests

from ..config import get_settings

_HTML_TAG_RE = re.compile(r"<[^>]+>")


@dataclass(frozen=True)
class SearchResult:
    """A single search snippet passed to Stage 1 when web search is enabled."""

    title: str
    url: str
    snippet: str


class SearchProvider(ABC):
    """Pluggable interface for fetching background snippets on a topic."""

    @abstractmethod
    def search(self, query: str, max_results: int = 5) -> list[SearchResult]:
        """Return up to `max_results` snippets for `query`."""


class NoOpSearchProvider(SearchProvider):
    """Default provider when ENABLE_WEB_SEARCH is false; performs no network calls."""

    def search(self, query: str, max_results: int = 5) -> list[SearchResult]:
        return []


class DuckDuckGoWikipediaSearchProvider(SearchProvider):
    """Pluggable SearchProvider combining Wikipedia and DuckDuckGo snippets."""

    def __init__(self, timeout_seconds: float = 8.0) -> None:
        self.timeout_seconds = timeout_seconds

    def _search_wikipedia(self, query: str, limit: int) -> list[SearchResult]:
        results: list[SearchResult] = []
        try:
            resp = requests.get(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "query",
                    "list": "search",
                    "srsearch": query,
                    "srlimit": limit,
                    "format": "json",
                },
                headers={"User-Agent": "Edmulation-LLM/0.1 (educational simulation builder)"},
                timeout=self.timeout_seconds,
            )
            resp.raise_for_status()
            items = resp.json().get("query", {}).get("search", [])
            for item in items:
                title = item.get("title", "").strip()
                snippet = _HTML_TAG_RE.sub("", item.get("snippet", "")).strip()
                if title and snippet:
                    slug = title.replace(" ", "_")
                    results.append(
                        SearchResult(
                            title=f"Wikipedia: {title}",
                            url=f"https://en.wikipedia.org/wiki/{slug}",
                            snippet=snippet,
                        )
                    )
        except Exception:
            return []
        return results

    def _search_duckduckgo(self, query: str, limit: int) -> list[SearchResult]:
        results: list[SearchResult] = []
        try:
            from duckduckgo_search import DDGS

            with DDGS(timeout=self.timeout_seconds) as ddgs:
                hits = ddgs.text(query, max_results=limit) or []
            for hit in hits:
                title = (hit.get("title") or "").strip()
                url = (hit.get("href") or "").strip()
                snippet = (hit.get("body") or "").strip()
                if title and snippet:
                    results.append(SearchResult(title=title, url=url, snippet=snippet))
        except Exception:
            return []
        return results

    def search(self, query: str, max_results: int = 5) -> list[SearchResult]:
        """Fetch snippets from Wikipedia and DuckDuckGo, deduplicated by URL."""
        wiki_limit = max(1, max_results // 2)
        ddg_limit = max_results

        combined = self._search_wikipedia(query, wiki_limit) + self._search_duckduckgo(
            query, ddg_limit
        )
        seen_urls: set[str] = set()
        unique: list[SearchResult] = []
        for item in combined:
            key = item.url or item.title
            if key in seen_urls:
                continue
            seen_urls.add(key)
            unique.append(item)
            if len(unique) >= max_results:
                break
        return unique


def get_search_provider() -> SearchProvider:
    """Return the active SearchProvider based on ENABLE_WEB_SEARCH."""
    settings = get_settings()
    if not settings.enable_web_search:
        return NoOpSearchProvider()
    return DuckDuckGoWikipediaSearchProvider()
