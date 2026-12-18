from __future__ import annotations

import hmac
import secrets
from pathlib import Path

from fastapi import Depends, HTTPException, Query, Header

from .config import TOKEN_FILE, ensure_dirs


def get_token() -> str:
    ensure_dirs()
    if TOKEN_FILE.exists():
        token = TOKEN_FILE.read_text(encoding="utf-8").strip()
        if token:
            return token
    token = secrets.token_urlsafe(24)
    TOKEN_FILE.write_text(token, encoding="utf-8")
    return token


def rotate_token() -> str:
    token = secrets.token_urlsafe(24)
    TOKEN_FILE.write_text(token, encoding="utf-8")
    return token


def verify_token(
    authorization: str | None = Header(default=None),
    x_token: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> None:
    provided = x_token or token
    if not provided and authorization:
        scheme, _, value = authorization.partition(" ")
        if scheme.lower() == "bearer":
            provided = value
    expected = get_token()
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Invalid or missing token")
