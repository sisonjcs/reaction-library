from __future__ import annotations

import secrets
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, status
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ingest
from .config import FRONTEND_DIST, IMAGE_DIR, THUMB_DIR
from .db import (
    add_category,
    connect,
    delete_category,
    get_category,
    list_categories,
    list_providers,
    update_category,
    utcnow,
)
from .security import verify_token
from .util import human_size
from .vision import get_vision_provider

app = FastAPI(title="Reaction Library", version="0.1.0")
from .db import init_db  # noqa: E402

init_db()

api = APIRouter(dependencies=[Depends(verify_token)])


class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    queries: list[str] = Field(default_factory=list)


class IngestRequest(BaseModel):
    category_ids: list[int] | None = None
    provider_ids: list[int] | None = None
    per_query: int = Field(default=12, ge=1, le=20)
    max_new: int = Field(default=240, ge=1, le=1000)


class SelectionIn(BaseModel):
    image_ids: list[int] = Field(min_length=1, max_length=24)


class TagUpdateIn(BaseModel):
    add: list[str] = Field(default_factory=list)
    remove: list[str] = Field(default_factory=list)


def _payload(conn, row: Any) -> dict[str, Any]:
    item = dict(row)
    rows = conn.execute(
        """
        SELECT t.id, t.name, t.kind, it.score, it.source
        FROM image_tags it
        JOIN tags t ON t.id = it.tag_id
        WHERE it.image_id = ?
        ORDER BY CASE t.kind WHEN 'category' THEN 0 WHEN 'keyword' THEN 1 ELSE 2 END, t.name
        """,
        (item["id"],),
    ).fetchall()
    item["tags"] = [dict(row) for row in rows]
    item["thumb_url"] = f"/api/images/{item['id']}/thumb"
    item["file_url"] = f"/api/images/{item['id']}/file"
    return item


def _get_image(conn, image_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM images WHERE id = ?", (image_id,)).fetchone()
    return _payload(conn, row) if row is not None else None


def _tag_ids(conn, names: list[str], kind: str | None = None) -> list[int]:
    ids: list[int] = []
    for name in names:
        clean = name.strip()[:120]
        if not clean:
            continue
        row = conn.execute("SELECT id FROM tags WHERE name = ? AND (? IS NULL OR kind = ?)", (clean, kind)).fetchone()
        if row is not None:
            ids.append(int(row["id"]))
    return ids


@api.get("/health")
def health():
    conn = connect()
    try:
        categories = conn.execute("SELECT COUNT(*) AS n FROM categories").fetchone()["n"]
        images = conn.execute("SELECT COUNT(*) AS n FROM images").fetchone()["n"]
        approved = conn.execute("SELECT COUNT(*) AS n FROM images WHERE status = 'approved'").fetchone()["n"]
        pending = conn.execute("SELECT COUNT(*) AS n FROM images WHERE status = 'pending_review'").fetchone()["n"]
    finally:
        conn.close()
    return {
        "ok": True,
        "service": "reaction-library",
        "version": app.version,
        "vision_provider": get_vision_provider().provider_name,
        "categories": categories,
        "images": images,
        "approved": approved,
        "pending_review": pending,
    }


@api.get("/categories")
def get_categories():
    return list_categories()


@api.post("/categories", status_code=status.HTTP_201_CREATED)
def create_category(payload: CategoryIn):
    name = payload.name.strip()
    if not name:
        raise HTTPException(400, "Category name is required")
    queries: list[str] = []
    for query in payload.queries:
        clean = query.strip()
        if clean:
            queries.append(clean[:300])
    return add_category(name, payload.description.strip()[:500], queries[:10])


@api.patch("/categories/{category_id}")
def update_category(category_id: int, payload: CategoryIn):
    name = payload.name.strip()
    if not name:
        raise HTTPException(400, "Category name is required")
    queries = [query.strip()[:300] for query in payload.queries if query.strip()][:10]
    result = update_category(category_id, name, payload.description.strip()[:500], queries)
    if result is None:
        raise HTTPException(404, "Category not found")
    return result


@api.delete("/categories/{category_id}")
def remove_category(category_id: int):
    if not delete_category(category_id):
        raise HTTPException(404, "Category not found")
    return {"ok": True}


@api.get("/images")
def get_images(
    status: str = "approved",
    q: str | None = None,
    category: str | None = None,
    limit: int = Query(default=48, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    conn = connect()
    try:
        where = ["1=1"]
        params: list[Any] = []
        if status and status != "all":
            if status not in {"pending_review", "approved", "rejected", "error"}:
                raise HTTPException(400, "Invalid status")
            where.append("i.status = ?")
            params.append(status)
        if category:
            where.append(
                "EXISTS (SELECT 1 FROM image_tags it JOIN tags t ON t.id = it.tag_id WHERE it.image_id = i.id AND t.name = ? AND t.kind = 'category')"
            )
            params.append(category)
        if q:
            like = f"%{q.strip()}%"
            where.append(
                "(i.title LIKE ? OR i.source_url LIKE ? OR i.page_url LIKE ? OR i.caption LIKE ? OR EXISTS (SELECT 1 FROM image_tags it2 JOIN tags t2 ON t2.id = it2.tag_id WHERE it2.image_id = i.id AND t2.name LIKE ?))"
            )
            params.extend([like, like, like, like, like])
        rows = conn.execute(
            f"SELECT i.* FROM images i WHERE {' AND '.join(where)} ORDER BY i.discovered_at DESC, i.id DESC LIMIT ? OFFSET ?",
            [*params, limit, offset],
        ).fetchall()
        total = conn.execute(
            f"SELECT COUNT(*) AS n FROM images i WHERE {' AND '.join(where)}",
            params,
        ).fetchone()["n"]
        return {"items": [_payload(conn, row) for row in rows], "total": total, "limit": limit, "offset": offset}
    finally:
        conn.close()


@api.get("/images/{image_id}")
def get_image(image_id: int):
    conn = connect()
    try:
        item = _get_image(conn, image_id)
        if item is None:
            raise HTTPException(404, "Image not found")
        return item
    finally:
        conn.close()


@api.post("/images/{image_id}/approve")
def approve_image(image_id: int):
    conn = connect()
    try:
        row = conn.execute("SELECT id FROM images WHERE id = ?", (image_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Image not found")
        conn.execute("UPDATE images SET status = 'approved', error = NULL WHERE id = ?", (image_id,))
        conn.commit()
        return _get_image(conn, image_id)
    finally:
        conn.close()


@api.post("/images/{image_id}/reject")
def reject_image(image_id: int):
    conn = connect()
    try:
        row = conn.execute("SELECT id FROM images WHERE id = ?", (image_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Image not found")
        conn.execute("UPDATE images SET status = 'rejected', error = NULL WHERE id = ?", (image_id,))
        conn.commit()
        return _get_image(conn, image_id)
    finally:
        conn.close()


@api.patch("/images/{image_id}/tags")
def update_tags(image_id: int, payload: TagUpdateIn):
    conn = connect()
    try:
        row = conn.execute("SELECT id FROM images WHERE id = ?", (image_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Image not found")
        category_names = {category["name"] for category in list_categories()}
        for name in payload.add:
            clean = name.strip()[:120]
            if not clean:
                continue
            kind = "category" if clean in category_names else "general"
            from .db import ensure_tag

            tag_id = ensure_tag(conn, clean, kind)
            conn.execute(
                "INSERT OR IGNORE INTO image_tags (image_id, tag_id, source, score) VALUES (?, ?, 'user', 1.0)",
                (image_id, tag_id),
            )
        for name in payload.remove:
            clean = name.strip()[:120]
            if not clean:
                continue
            conn.execute(
                "DELETE FROM image_tags WHERE image_id = ? AND tag_id IN (SELECT id FROM tags WHERE name = ?)",
                (image_id, clean),
            )
        conn.commit()
        return _get_image(conn, image_id)
    finally:
        conn.close()


@api.get("/jobs")
def get_jobs():
    conn = connect()
    try:
        rows = conn.execute("SELECT * FROM jobs ORDER BY id DESC LIMIT 50").fetchall()
        return [ingest.job_to_dict(row) for row in rows]
    finally:
        conn.close()


@api.post("/ingest")
def start_ingest(payload: IngestRequest | None = None):
    try:
        job = ingest.start_ingest((payload.model_dump() if payload else {}))
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc
    return job


@api.get("/jobs/{job_id}")
def get_job(job_id: int):
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Job not found")
        return ingest.job_to_dict(row)
    finally:
        conn.close()


@api.post("/selections")
def create_selection(payload: SelectionIn):
    conn = connect()
    try:
        placeholders = ",".join("?" for _ in payload.image_ids)
        rows = conn.execute(
            f"SELECT id FROM images WHERE id IN ({placeholders}) AND status = 'approved'",
            payload.image_ids,
        ).fetchall()
        if len(rows) != len(set(payload.image_ids)):
            raise HTTPException(400, "Some images were not found or are not approved")
        token = secrets.token_urlsafe(18)
        cur = conn.execute(
            "INSERT INTO selections (created_at, target, token) VALUES (?, 'iphone', ?)",
            (utcnow(), token),
        )
        selection_id = int(cur.lastrowid)
        conn.executemany(
            "INSERT OR IGNORE INTO selection_images (selection_id, image_id) VALUES (?, ?)",
            [(selection_id, int(image_id)) for image_id in dict.fromkeys(payload.image_ids)],
        )
        conn.commit()
        return {"id": selection_id, "token": token, "image_ids": [int(row["id"]) for row in rows]}
    finally:
        conn.close()


@api.get("/selections/{selection_id}")
def get_selection(selection_id: int):
    conn = connect()
    try:
        selection = conn.execute("SELECT * FROM selections WHERE id = ?", (selection_id,)).fetchone()
        if selection is None:
            raise HTTPException(404, "Selection not found")
        rows = conn.execute(
            "SELECT i.* FROM images i JOIN selection_images si ON si.image_id = i.id WHERE si.selection_id = ? ORDER BY i.id",
            (selection_id,),
        ).fetchall()
        return {
            "id": selection_id,
            "created_at": selection["created_at"],
            "target": selection["target"],
            "sent_at": selection["sent_at"],
            "images": [_payload(conn, row) for row in rows],
        }
    finally:
        conn.close()


@api.get("/settings")
def get_settings():
    conn = connect()
    try:
        counts = {
            "categories": conn.execute("SELECT COUNT(*) AS n FROM categories").fetchone()["n"],
            "images": conn.execute("SELECT COUNT(*) AS n FROM images").fetchone()["n"],
            "approved": conn.execute("SELECT COUNT(*) AS n FROM images WHERE status = 'approved'").fetchone()["n"],
            "pending_review": conn.execute("SELECT COUNT(*) AS n FROM images WHERE status = 'pending_review'").fetchone()["n"],
            "rejected": conn.execute("SELECT COUNT(*) AS n FROM images WHERE status = 'rejected'").fetchone()["n"],
            "errors": conn.execute("SELECT COUNT(*) AS n FROM images WHERE status = 'error'").fetchone()["n"],
        }
    finally:
        conn.close()
    return {
        "vision_provider": get_vision_provider().provider_name,
        "providers": list_providers(),
        "counts": counts,
        "data_dir": str(Path(__file__).resolve().parents[2] / "data"),
        "image_dir": str(IMAGE_DIR),
        "thumb_dir": str(THUMB_DIR),
        "max_image_bytes": 20 * 1024 * 1024,
        "min_side": 512,
    }


@api.get("/images/{image_id}/thumb")
def image_thumb(image_id: int):
    conn = connect()
    try:
        row = conn.execute("SELECT thumb_path FROM images WHERE id = ?", (image_id,)).fetchone()
        if row is None or not row["thumb_path"]:
            raise HTTPException(404, "Thumbnail not found")
        path = THUMB_DIR / Path(row["thumb_path"]).name
        if not path.exists():
            raise HTTPException(404, "Thumbnail not found")
        return FileResponse(path, media_type="image/webp")
    finally:
        conn.close()


@api.get("/images/{image_id}/file")
def image_file(image_id: int):
    conn = connect()
    try:
        row = conn.execute("SELECT filename FROM images WHERE id = ?", (image_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Image not found")
        path = IMAGE_DIR / row["filename"]
        if not path.exists():
            raise HTTPException(404, "Image not found")
        return FileResponse(path, media_type="image/webp")
    finally:
        conn.close()


# The routes above are under the /api prefix; mount them before the SPA fallback.
app.include_router(api, prefix="/api")


if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/")
    def index():
        return FileResponse(FRONTEND_DIST / "index.html")

    @app.get("/selection/{selection_id}")
    def selection_page(selection_id: int):
        return FileResponse(FRONTEND_DIST / "index.html")

    @app.get("/{full_path:path}")
    def spa_fallback(full_path: str):
        if full_path.startswith("api/"):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
else:
    @app.get("/")
    def index_missing():
        return JSONResponse(
            {"detail": "Frontend build not found. Run `npm.cmd run build` in frontend/."},
            status_code=404,
        )
