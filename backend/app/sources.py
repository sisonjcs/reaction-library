from __future__ import annotations

import http.client
import json
import math
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from .config import SEED_DIR

USER_AGENT = "ReactionLibrary/1.0 (personal use; local tool)"
OPENVERSE_BASE = "https://api.openverse.org/v1/images/"
MAX_REQUESTS_PER_WINDOW = 5
RATE_WINDOW_SECONDS = 60


@dataclass
class Candidate:
    provider: str
    title: str
    image_url: str
    page_url: str
    license: str
    attribution: str
    width: int | None = None
    height: int | None = None
    local_path: Path | None = None
    is_demo: bool = False
    keywords: list[str] | None = None


class SourceError(RuntimeError):
    pass


class RateLimitedError(SourceError):
    """Raised when a provider returns HTTP 429 Too Many Requests."""


def _tokens(text: str) -> list[str]:
    return [token for token in re.split(r"[^a-z0-9]+", text.lower()) if token]


def _openverse_request(url: str, retries: int = 2, base_delay: float = 3.0) -> dict[str, Any]:
    """Fetch Openverse with retry on HTTP 429 so individual queries can recover."""
    last_error: Exception | None = None
    for attempt in range(retries):
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code == 429:
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                delay = float(retry_after) if retry_after and str(retry_after).isdigit() else base_delay * (attempt + 1)
                time.sleep(min(delay, 20))
                continue
            raise SourceError(f"Openverse request failed: HTTP {exc.code}") from exc
        except Exception as exc:
            last_error = exc
            if attempt < retries - 1:
                time.sleep(base_delay)
                continue
            raise SourceError(f"Openverse request failed: {exc}") from exc
    raise RateLimitedError(f"Openverse rate-limited after {retries} attempts: {last_error}")


class OpenverseProvider:
    name = "Openverse"
    kind = "openverse"

    def search(self, query: str, limit: int = 12) -> list[Candidate]:
        limit = max(1, min(int(limit), 20))
        params = {
            "q": query,
            "page_size": str(limit),
            "mature": "false",
        }
        url = OPENVERSE_BASE + "?" + urllib.parse.urlencode(params)
        try:
            payload = _openverse_request(url)
        except RateLimitedError as exc:
            raise SourceError(str(exc)) from exc
        except SourceError:
            raise
        except Exception as exc:
            raise SourceError(f"Openverse request failed: {exc}") from exc

        results = payload.get("results") or []
        candidates: list[Candidate] = []
        for item in results[:limit]:
            image_url = item.get("url") or ""
            if not image_url:
                continue
            title = item.get("title") or "Untitled image"
            creator = item.get("creator") or "Unknown creator"
            license_name = item.get("license") or "unknown"
            license_version = item.get("license_version") or ""
            attribution = f"{creator} / {license_name}" + (f" {license_version}" if license_version else "")
            page_url = item.get("foreign_landing_url") or image_url
            candidates.append(
                Candidate(
                    provider=self.name,
                    title=title,
                    image_url=image_url,
                    page_url=page_url,
                    license=license_name,
                    attribution=attribution,
                    width=int(item["width"]) if item.get("width") else None,
                    height=int(item["height"]) if item.get("height") else None,
                    is_demo=False,
                )
            )
        return candidates


class DemoSeedProvider:
    name = "Demo seeds"
    kind = "demo-seed"

    def __init__(self, seed_dir: Path | None = None) -> None:
        self.seed_dir = seed_dir or (SEED_DIR)
        self._images: list[dict[str, Any]] = []
        self._load()

    def _load(self) -> None:
        path = self.seed_dir / "seed_images.json"
        if not path.exists():
            return
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return
        self._images = payload.get("images", [])

    def search(self, query: str, limit: int = 12) -> list[Candidate]:
        limit = max(1, min(int(limit), 50))
        query_tokens = set(_tokens(query))
        scored: list[tuple[float, dict[str, Any]]] = []
        for item in self._images:
            haystack = " ".join(
                [str(item.get("title", "")), " ".join(item.get("keywords") or []), str(item.get("category", ""))]
            ).lower()
            haystack_tokens = set(_tokens(haystack))
            overlap = len(query_tokens & haystack_tokens)
            score = float(overlap)
            if query.lower() in haystack:
                score += 2.0
            scored.append((score, item))
        scored.sort(key=lambda pair: (-pair[0], str(pair[1].get("title", ""))))
        # Always return something for the demo so the app is usable offline.
        selected = [item for score, item in scored if score > 0][:limit]
        if len(selected) < min(limit, len(self._images)):
            selected = [item for _, item in scored[:limit]]
        candidates: list[Candidate] = []
        for item in selected[:limit]:
            local_path = self.seed_dir / str(item.get("filename", ""))
            if not local_path.exists():
                continue
            candidates.append(
                Candidate(
                    provider=self.name,
                    title=str(item.get("title") or local_path.stem),
                    image_url="",
                    page_url=f"demo://seed/{item.get('filename', '')}",
                    license="demo-generated",
                    attribution="Generated locally for demo",
                    width=int(item["width"]) if item.get("width") else None,
                    height=int(item["height"]) if item.get("height") else None,
                    local_path=local_path,
                    is_demo=True,
                    keywords=[str(key) for key in (item.get("keywords") or [])],
                )
            )
        return candidates


def get_providers() -> list[OpenverseProvider | DemoSeedProvider]:
    return [OpenverseProvider(), DemoSeedProvider()]


def provider_by_kind(kind: str) -> OpenverseProvider | DemoSeedProvider | None:
    for provider in get_providers():
        if provider.kind == kind:
            return provider
    return None


def dedupe_key(candidate: Candidate) -> str:
    return candidate.page_url or candidate.image_url or (str(candidate.local_path) if candidate.local_path else "")


def score_candidate(candidate: Candidate, query: str) -> float:
    text = f"{candidate.title} {' '.join(candidate.keywords or [])}".lower()
    query_tokens = set(_tokens(query))
    if not query_tokens:
        return 0.0
    hits = sum(1 for token in query_tokens if token in text)
    return hits / len(query_tokens)


def sorted_candidates(candidates: Iterable[Candidate], query: str) -> list[Candidate]:
    return sorted(candidates, key=lambda item: (-score_candidate(item, query), item.title.lower()))
