from __future__ import annotations

import json
import threading
import time
import traceback
from pathlib import Path
from typing import Any

import numpy as np

from .db import connect, ensure_tag, list_categories, list_providers, utcnow
from .config import IMAGE_DIR, THUMB_DIR
from .sources import Candidate, DemoSeedProvider, OpenverseProvider, SourceError, dedupe_key, sorted_candidates
from .util import find_duplicate, normalize_image
from .vision import analyze_image

ACTIVE_JOB_ID: int | None = None
ACTIVE_LOCK = threading.Lock()


def _provider_from_row(row: dict[str, Any]):
    if row["kind"] == "openverse":
        return OpenverseProvider()
    if row["kind"] == "demo-seed":
        return DemoSeedProvider()
    raise SourceError(f"Unknown provider kind: {row['kind']}")


def job_to_dict(row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "type": row["type"],
        "status": row["status"],
        "options": json.loads(row["options"] or "{}"),
        "stats": json.loads(row["stats"] or "{}"),
        "error": row["error"],
        "created_at": row["created_at"],
        "started_at": row["started_at"],
        "finished_at": row["finished_at"],
    }


def _existing_id(conn, candidate: Candidate) -> int | None:
    if candidate.local_path is not None:
        row = conn.execute(
            "SELECT id FROM images WHERE source_url = ? LIMIT 1",
            (str(candidate.local_path),),
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT id FROM images WHERE source_url = ? OR page_url = ? LIMIT 1",
            (candidate.image_url, candidate.page_url),
        ).fetchone()
    return int(row["id"]) if row is not None else None


def _add_tag(conn, image_id: int, name: str, kind: str, score: float, source: str = "vision") -> None:
    clean_name = name.strip()
    if not clean_name:
        return
    tag_id = ensure_tag(conn, clean_name[:120], kind)
    conn.execute(
        "INSERT OR IGNORE INTO image_tags (image_id, tag_id, source, score) VALUES (?, ?, ?, ?)",
        (image_id, tag_id, source, score),
    )


def _process_candidate(
    conn,
    candidate: Candidate,
    categories: list[dict[str, Any]],
    stats: dict[str, int],
) -> bool:
    global ACTIVE_JOB_ID
    source_bytes = candidate.local_path.read_bytes() if candidate.local_path is not None else None
    if source_bytes is None:
        from .util import download_bytes

        try:
            source_bytes = download_bytes(candidate.image_url)
        except Exception as exc:
            stats["errors"] += 1
            conn.execute(
                "INSERT INTO images (filename, source_provider, source_url, page_url, title, license, attribution, is_demo, discovered_at, status, error, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, 'error', ?, ?)",
                (
                    f"error-{utcnow().replace(':', '')}-{abs(hash(dedupe_key(candidate))) % 100000}.webp",
                    candidate.provider,
                    candidate.image_url,
                    candidate.page_url,
                    candidate.title,
                    candidate.license,
                    candidate.attribution,
                    utcnow(),
                    str(exc)[:500],
                    utcnow(),
                ),
            )
            conn.commit()
            return False

    meta = normalize_image(source_bytes)
    duplicate_id = find_duplicate(conn, meta["content_hash"], meta["phash"])
    if duplicate_id is not None:
        stats["skipped_duplicate"] += 1
        (IMAGE_DIR / meta["filename"]).unlink(missing_ok=True)
        (THUMB_DIR / Path(meta["thumb_path"]).name).unlink(missing_ok=True)
        return False

    image_id = conn.execute(
        """
        INSERT INTO images (
            filename, thumb_path, source_provider, source_url, page_url, title, license, attribution,
            width, height, format, bytes, content_hash, phash, is_demo, discovered_at, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending_review', ?)
        """,
        (
            meta["filename"],
            meta["thumb_path"],
            candidate.provider,
            str(candidate.local_path) if candidate.local_path is not None else candidate.image_url,
            candidate.page_url,
            candidate.title,
            candidate.license,
            candidate.attribution,
            meta["width"],
            meta["height"],
            meta["format"],
            meta["bytes"],
            meta["content_hash"],
            meta["phash"],
            1 if candidate.is_demo else 0,
            utcnow(),
            utcnow(),
        ),
    )
    image_id = int(image_id.lastrowid)
    conn.commit()

    context = {
        "title": candidate.title,
        "source_url": candidate.image_url,
        "page_url": candidate.page_url,
        "keywords": candidate.keywords or [],
        "is_demo": candidate.is_demo,
    }
    try:
        result = analyze_image(IMAGE_DIR / meta["filename"], context, categories)
    except Exception as exc:
        conn.execute(
            "UPDATE images SET status = 'error', error = ?, vision_source = 'none' WHERE id = ?",
            (str(exc)[:500], image_id),
        )
        conn.commit()
        stats["errors"] += 1
        return False

    for item in result.categories:
        if item["score"] > 0.14:
            _add_tag(conn, image_id, item["name"], "category", float(item["score"]))
    for tag in result.tags:
        kind = "category" if tag.get("kind") == "category" else str(tag.get("kind") or "general")
        _add_tag(conn, image_id, tag["name"], kind, float(tag.get("score") or 0.3))

    if result.embedding:
        model_id = f"{result.provider}-v1"
        conn.execute(
            "INSERT OR REPLACE INTO embeddings (image_id, model_id, dimensions, vector) VALUES (?, ?, ?, ?)",
            (image_id, model_id, len(result.embedding), np.asarray(result.embedding, dtype=np.float32).tobytes()),
        )

    conn.execute(
        "UPDATE images SET caption = ?, safety = ?, vision_source = ?, error = NULL WHERE id = ?",
        (result.caption[:500], result.safety, result.provider, image_id),
    )
    conn.commit()
    stats["added"] += 1
    return True


def run_job(job_id: int, options: dict[str, Any]) -> None:
    global ACTIVE_JOB_ID
    conn = connect()
    try:
        conn.execute("UPDATE jobs SET status = 'running', started_at = ? WHERE id = ?", (utcnow(), job_id))
        conn.commit()
        stats = {"found": 0, "added": 0, "skipped_duplicate": 0, "errors": 0, "processed": 0, "providers": {}}
        categories = list_categories()
        providers_rows = list_providers()
        if options.get("category_ids"):
            selected = {int(value) for value in options["category_ids"]}
            categories = [category for category in categories if category["id"] in selected]
        if options.get("provider_ids"):
            selected_providers = {int(value) for value in options["provider_ids"]}
            providers_rows = [row for row in providers_rows if row["id"] in selected_providers]
        providers_rows = [row for row in providers_rows if row["enabled"]]
        providers = [_provider_from_row(row) for row in providers_rows]
        for provider in providers:
            stats["providers"][provider.name] = {"found": 0, "errors": 0}
        per_query = max(1, min(int(options.get("per_query", 12)), 20))
        max_new = max(1, min(int(options.get("max_new", 240)), 1000))
        seen: set[str] = set()
        provider_delay = 0.3
        provider_consecutive_failures: dict[str, int] = {}
        max_consecutive_failures = 3

        for category in categories:
            queries = category.get("queries") or []
            for provider in providers:
                if provider_consecutive_failures.get(provider.name, 0) >= max_consecutive_failures:
                    continue
                for query in queries:
                    if stats["added"] >= max_new:
                        break
                    try:
                        results = provider.search(query, limit=per_query)
                    except SourceError as exc:
                        stats["errors"] += 1
                        stats["providers"][provider.name]["errors"] += 1
                        provider_consecutive_failures[provider.name] = (
                            provider_consecutive_failures.get(provider.name, 0) + 1
                        )
                        # Only stop querying this provider after several consecutive failures.
                        continue
                    except Exception as exc:
                        stats["errors"] += 1
                        stats["providers"][provider.name]["errors"] += 1
                        provider_consecutive_failures[provider.name] = (
                            provider_consecutive_failures.get(provider.name, 0) + 1
                        )
                        continue
                    provider_consecutive_failures[provider.name] = 0
                    stats["found"] += len(results)
                    stats["providers"][provider.name]["found"] += len(results)
                    for candidate in sorted_candidates(results, query):
                        if stats["added"] >= max_new:
                            break
                        key = dedupe_key(candidate)
                        if key in seen:
                            continue
                        seen.add(key)
                        existing = _existing_id(conn, candidate)
                        if existing is not None:
                            stats["skipped_duplicate"] += 1
                            continue
                        stats["processed"] += 1
                        try:
                            _process_candidate(conn, candidate, categories, stats)
                        except Exception as exc:
                            stats["errors"] += 1
                        conn.commit()
                        conn.execute("UPDATE jobs SET stats = ? WHERE id = ?", (json.dumps(stats), job_id))
                        conn.commit()
                    time.sleep(provider_delay)
                if stats["added"] >= max_new:
                    break
            if stats["added"] >= max_new:
                break

        conn.execute(
            "UPDATE jobs SET status = 'completed', finished_at = ?, stats = ? WHERE id = ?",
            (utcnow(), json.dumps(stats), job_id),
        )
        conn.commit()
    except Exception as exc:
        conn.execute(
            "UPDATE jobs SET status = 'failed', error = ?, finished_at = ?, stats = ? WHERE id = ?",
            (str(exc)[:1000], utcnow(), json.dumps(stats), job_id),
        )
        conn.commit()
        traceback.print_exc()
    finally:
        conn.close()
        with ACTIVE_LOCK:
            if ACTIVE_JOB_ID == job_id:
                ACTIVE_JOB_ID = None


def start_ingest(options: dict[str, Any] | None = None) -> dict[str, Any]:
    global ACTIVE_JOB_ID
    options = options or {}
    with ACTIVE_LOCK:
        if ACTIVE_JOB_ID is not None:
            raise RuntimeError("An ingest job is already running")
        conn = connect()
        try:
            cur = conn.execute(
                "INSERT INTO jobs (type, status, options, stats, created_at) VALUES (?, 'queued', ?, '{}', ?)",
                ("ingest", json.dumps(options), utcnow()),
            )
            job_id = int(cur.lastrowid)
            conn.commit()
        finally:
            conn.close()
        ACTIVE_JOB_ID = job_id
    thread = threading.Thread(target=run_job, args=(job_id, options), daemon=True)
    thread.start()
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return job_to_dict(row)
    finally:
        conn.close()
