from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.environ.get("REACTION_DATA_DIR", PROJECT_ROOT / "data")).resolve()
IMAGE_DIR = (DATA_DIR / "images").resolve()
THUMB_DIR = (DATA_DIR / "thumbs").resolve()
TMP_DIR = (DATA_DIR / "tmp").resolve()
DB_PATH = (DATA_DIR / "library.db").resolve()
TOKEN_FILE = (DATA_DIR / "token").resolve()
SEED_DIR = BACKEND_DIR / "seeds"
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"

HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8000"))
VISION_PROVIDER = os.environ.get("VISION_PROVIDER", "auto").lower()

MAX_IMAGE_BYTES = int(os.environ.get("MAX_IMAGE_BYTES", str(20 * 1024 * 1024)))
MIN_SIDE = int(os.environ.get("MIN_SIDE", "512"))
DOWNLOAD_TIMEOUT = float(os.environ.get("DOWNLOAD_TIMEOUT", "30"))


def ensure_dirs() -> None:
    for path in (DATA_DIR, IMAGE_DIR, THUMB_DIR, TMP_DIR):
        path.mkdir(parents=True, exist_ok=True)
