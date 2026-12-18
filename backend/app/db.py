from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import DATA_DIR, DB_PATH, ensure_dirs

STARTER_CATEGORIES: list[dict[str, Any]] = [
    {
        "name": "Laugh / funny",
        "description": "Photos that read as a genuine laugh or a clean comedy reaction.",
        "queries": ["funny reaction meme face", "laughing meme photo", "comedic reaction portrait"],
    },
    {
        "name": "Cringe / awkward",
        "description": "Awkward, cringey, or second-hand-embarrassment reactions.",
        "queries": ["cringe awkward meme face", "awkward reaction photo", "embarrassed meme portrait"],
    },
    {
        "name": "Shock / disbelief",
        "description": "Surprise, disbelief, and reaction faces for unexpected news.",
        "queries": ["shocked disbelief meme face", "surprised reaction photo", "mind blown meme portrait"],
    },
    {
        "name": "Celebration / excitement",
        "description": "Excited, cheering, and celebratory reaction energy.",
        "queries": ["celebration excited meme face", "happy excitement reaction photo", "cheering meme portrait"],
    },
    {
        "name": "Sympathy / sad",
        "description": "Sympathetic, sad, or comforting reactions for low moments.",
        "queries": ["sympathetic sad reaction face", "sad meme reaction photo", "comforting meme portrait"],
    },
    {
        "name": "Sarcastic / deadpan",
        "description": "Deadpan, sarcastic, and unimpressed reaction looks.",
        "queries": ["sarcastic deadpan meme face", "dry reaction photo", "unimpressed meme portrait"],
    },
    {
        "name": "Frustration / rage",
        "description": "Frustrated, annoyed, or rageful reaction energy.",
        "queries": ["frustrated rage meme face", "angry reaction photo", "annoyed meme portrait"],
    },
    {
        "name": "Approval / relatable",
        "description": 'Relatable approval and "this is me" reaction moments.',
        "queries": ["relatable approval meme face", "this is me reaction photo", "amused meme portrait"],
    },
    {
        "name": "Confusion / puzzled",
        "description": "Puzzled, confused, or questioning reactions.",
        "queries": ["confused puzzled meme face", "confused reaction photo", "questioning meme portrait"],
    },
    {
        "name": "Disappointment / rolled eyes",
        "description": "Disappointment, exasperation, and rolled-eye reactions.",
        "queries": ["disappointed rolled eyes meme face", "let down reaction photo", "unimpressed meme portrait"],
    },
]


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    ensure_dirs()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


def _json_loads(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


def ensure_tag(conn: sqlite3.Connection, name: str, kind: str = "category") -> int:
    cur = conn.execute("INSERT OR IGNORE INTO tags (name, kind) VALUES (?, ?)", (name, kind))
    row = conn.execute("SELECT id FROM tags WHERE name = ? AND kind = ?", (name, kind)).fetchone()
    return int(row["id"])


def init_db() -> None:
    from .config import DB_PATH  # local import to avoid cycles

    ensure_dirs()
    conn = connect()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                description TEXT NOT NULL DEFAULT '',
                queries TEXT NOT NULL DEFAULT '[]',
                position INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS providers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                kind TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1,
                config TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS images (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL UNIQUE,
                thumb_path TEXT,
                source_provider TEXT NOT NULL,
                source_url TEXT,
                page_url TEXT,
                title TEXT,
                license TEXT,
                attribution TEXT,
                width INTEGER,
                height INTEGER,
                format TEXT,
                bytes INTEGER,
                content_hash TEXT NOT NULL,
                phash TEXT,
                caption TEXT,
                safety TEXT,
                is_demo INTEGER NOT NULL DEFAULT 0,
                discovered_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending_review',
                error TEXT,
                vision_source TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS tags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                kind TEXT NOT NULL DEFAULT 'category'
            );

            CREATE TABLE IF NOT EXISTS image_tags (
                image_id INTEGER NOT NULL REFERENCES images(id) ON DELETE CASCADE,
                tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
                source TEXT NOT NULL DEFAULT 'ai',
                score REAL,
                PRIMARY KEY (image_id, tag_id)
            );

            CREATE TABLE IF NOT EXISTS embeddings (
                image_id INTEGER PRIMARY KEY REFERENCES images(id) ON DELETE CASCADE,
                model_id TEXT NOT NULL,
                dimensions INTEGER NOT NULL,
                vector BLOB NOT NULL
            );

            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                type TEXT NOT NULL,
                status TEXT NOT NULL,
                options TEXT NOT NULL DEFAULT '{}',
                stats TEXT NOT NULL DEFAULT '{}',
                error TEXT,
                created_at TEXT NOT NULL,
                started_at TEXT,
                finished_at TEXT
            );

            CREATE TABLE IF NOT EXISTS selections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                target TEXT NOT NULL DEFAULT 'iphone',
                token TEXT NOT NULL UNIQUE,
                sent_at TEXT
            );

            CREATE TABLE IF NOT EXISTS selection_images (
                selection_id INTEGER NOT NULL REFERENCES selections(id) ON DELETE CASCADE,
                image_id INTEGER NOT NULL REFERENCES images(id) ON DELETE CASCADE,
                PRIMARY KEY (selection_id, image_id)
            );

            CREATE INDEX IF NOT EXISTS idx_images_status ON images(status);
            CREATE INDEX IF NOT EXISTS idx_images_source_url ON images(source_url);
            CREATE INDEX IF NOT EXISTS idx_image_tags_tag ON image_tags(tag_id);
            """
        )

        now = utcnow()
        for position, item in enumerate(STARTER_CATEGORIES):
            conn.execute(
                """
                INSERT OR IGNORE INTO categories (name, description, queries, position, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (item["name"], item["description"], json.dumps(item["queries"]), position, now),
            )
            ensure_tag(conn, item["name"], "category")

        conn.execute(
            """
            INSERT OR IGNORE INTO providers (name, kind, enabled, config, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("Openverse", "openverse", 1, "{}", now),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO providers (name, kind, enabled, config, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("Demo seeds", "demo-seed", 1, "{}", now),
        )
        conn.commit()
    finally:
        conn.close()


def list_categories() -> list[dict[str, Any]]:
    conn = connect()
    try:
        rows = conn.execute(
            """
            SELECT c.*,
               (SELECT COUNT(*) FROM image_tags it
                JOIN tags t ON t.id = it.tag_id
                WHERE t.name = c.name AND t.kind = 'category') AS image_count
            FROM categories c
            ORDER BY c.position, c.name
            """
        ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["queries"] = _json_loads(item.get("queries"), [])
            result.append(item)
        return result
    finally:
        conn.close()


def get_category(category_id: int) -> dict[str, Any] | None:
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM categories WHERE id = ?", (category_id,)).fetchone()
        if row is None:
            return None
        item = dict(row)
        item["queries"] = _json_loads(item.get("queries"), [])
        return item
    finally:
        conn.close()


def add_category(name: str, description: str, queries: list[str]) -> dict[str, Any]:
    conn = connect()
    try:
        max_pos = conn.execute("SELECT COALESCE(MAX(position), -1) AS p FROM categories").fetchone()["p"]
        cur = conn.execute(
            "INSERT INTO categories (name, description, queries, position, created_at) VALUES (?, ?, ?, ?, ?)",
            (name, description, json.dumps(queries), int(max_pos) + 1, utcnow()),
        )
        ensure_tag(conn, name, "category")
        conn.commit()
        return get_category(int(cur.lastrowid)) or {}
    finally:
        conn.close()


def update_category(category_id: int, name: str, description: str, queries: list[str]) -> dict[str, Any] | None:
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM categories WHERE id = ?", (category_id,)).fetchone()
        if row is None:
            return None
        old_name = row["name"]
        conn.execute(
            "UPDATE categories SET name = ?, description = ?, queries = ? WHERE id = ?",
            (name, description, json.dumps(queries), category_id),
        )
        if old_name != name:
            conn.execute("UPDATE tags SET name = ? WHERE kind = 'category' AND name = ?", (name, old_name))
        conn.commit()
        return get_category(category_id)
    finally:
        conn.close()


def delete_category(category_id: int) -> bool:
    conn = connect()
    try:
        row = conn.execute("SELECT name FROM categories WHERE id = ?", (category_id,)).fetchone()
        if row is None:
            return False
        conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))
        conn.execute("DELETE FROM tags WHERE kind = 'category' AND name = ?", (row["name"],))
        conn.commit()
        return True
    finally:
        conn.close()


def list_providers() -> list[dict[str, Any]]:
    conn = connect()
    try:
        rows = conn.execute("SELECT * FROM providers ORDER BY id").fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["enabled"] = bool(item["enabled"])
            item["config"] = _json_loads(item.get("config"), {})
            result.append(item)
        return result
    finally:
        conn.close()
