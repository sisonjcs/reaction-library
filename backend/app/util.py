from __future__ import annotations

import hashlib
import io
import math
import os
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps, UnidentifiedImageError

from .config import DOWNLOAD_TIMEOUT, IMAGE_DIR, MAX_IMAGE_BYTES, MIN_SIDE, THUMB_DIR

USER_AGENT = "ReactionLibrary/1.0 (personal use; local tool)"
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP", "BMP", "TIFF"}


def utcnow() -> str:
    return os.environ.get("REACTION_NOW") or __import__("datetime").datetime.now(
        __import__("datetime").timezone.utc
    ).isoformat(timespec="seconds")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_bytes(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "image/*"})
    with urllib.request.urlopen(request, timeout=DOWNLOAD_TIMEOUT) as response:
        content_type = (response.headers.get("Content-Type") or "").lower()
        if content_type and not any(token in content_type for token in ("image/", "application/octet-stream")):
            raise ValueError(f"Not an image: {content_type}")
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = response.read(64 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_IMAGE_BYTES:
                raise ValueError("Image exceeds size limit")
            chunks.append(chunk)
        return b"".join(chunks)


def _open_image(source: bytes | Path) -> Image.Image:
    if isinstance(source, Path):
        source = source.read_bytes()
    try:
        image = Image.open(io.BytesIO(source))
        image.verify()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValueError(f"Unsupported or corrupted image: {exc}") from exc
    image = Image.open(io.BytesIO(source))
    if image.format not in ALLOWED_FORMATS:
        raise ValueError(f"Unsupported image format: {image.format}")
    image = ImageOps.exif_transpose(image)
    if getattr(image, "n_frames", 1) > 1:
        raise ValueError("Animated images are not supported in v1")
    return image


def phash(image: Image.Image, hash_size: int = 8) -> str:
    grayscale = image.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = list(grayscale.getdata())
    bits = 0
    for row in range(hash_size):
        for col in range(hash_size):
            left = pixels[row * (hash_size + 1) + col]
            right = pixels[row * (hash_size + 1) + col + 1]
            bits = (bits << 1) | (1 if left > right else 0)
    return format(bits, f"0{hash_size * hash_size}b")


def hamming(a: str, b: str) -> int:
    if len(a) != len(b):
        return len(a) + len(b)
    return sum(bit_a != bit_b for bit_a, bit_b in zip(a, b))


def _dominant_color(image: Image.Image) -> tuple[int, int, int]:
    small = image.convert("RGB").resize((16, 16), Image.Resampling.LANCZOS)
    pixels = list(small.getdata())
    # Simple average; adequate for a descriptive caption/heuristic.
    red = sum(pixel[0] for pixel in pixels) // len(pixels)
    green = sum(pixel[1] for pixel in pixels) // len(pixels)
    blue = sum(pixel[2] for pixel in pixels) // len(pixels)
    return red, green, blue


def color_name(rgb: tuple[int, int, int]) -> str:
    red, green, blue = rgb
    max_value = max(rgb)
    min_value = min(rgb)
    if max_value - min_value < 25:
        if max_value < 55:
            return "near-black"
        if max_value > 195:
            return "near-white"
        return "gray"
    if red >= green and red >= blue:
        return "warm orange" if green > blue * 1.25 else "red"
    if green >= red and green >= blue:
        return "green"
    return "blue"


def normalize_image(source: bytes | Path) -> dict[str, Any]:
    image = _open_image(source)
    width, height = image.size
    if min(width, height) < MIN_SIDE:
        raise ValueError(f"Image is too small ({width}x{height}); minimum side is {MIN_SIDE}px")
    if width > 8000 or height > 8000 or width * height > 40_000_000:
        raise ValueError("Image dimensions are too large")
    if image.mode in ("RGBA", "LA", "P"):
        image = image.convert("RGBA")
        background = Image.new("RGB", image.size, (255, 255, 255))
        background.paste(image, mask=image.split()[-1])
        image = background
    else:
        image = image.convert("RGB")

    digest_source = source.read_bytes() if isinstance(source, Path) else source
    content_hash = sha256_bytes(digest_source)
    filename = f"{content_hash[:32]}.webp"
    image_path = IMAGE_DIR / filename
    image.save(image_path, "WEBP", quality=88, method=6)

    thumb_image = image.copy()
    thumb_image.thumbnail((480, 480), Image.Resampling.LANCZOS)
    thumb_name = f"{content_hash[:32]}-thumb.webp"
    thumb_image.save(THUMB_DIR / thumb_name, "WEBP", quality=82)

    rgb = _dominant_color(image)
    return {
        "filename": filename,
        "thumb_path": f"thumbs/{thumb_name}",
        "width": width,
        "height": height,
        "format": "WEBP",
        "bytes": len(digest_source),
        "content_hash": content_hash,
        "phash": phash(image),
        "dominant_color": color_name(rgb),
        "dominant_rgb": rgb,
    }


def find_duplicate(conn, content_hash: str, phash_value: str, exclude_image_id: int | None = None) -> int | None:
    row = conn.execute(
        "SELECT id FROM images WHERE content_hash = ? AND id != ? LIMIT 1",
        (content_hash, exclude_image_id or -1),
    ).fetchone()
    if row is not None:
        return int(row["id"])
    rows = conn.execute("SELECT id, phash FROM images WHERE phash IS NOT NULL AND id != ?", (exclude_image_id or -1,)).fetchall()
    for candidate in rows:
        if candidate["phash"] and hamming(phash_value, candidate["phash"]) <= 4:
            return int(candidate["id"])
    return None


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def softmax(values: list[float]) -> list[float]:
    if not values:
        return []
    max_value = max(values)
    exps = [math.exp(value - max_value) for value in values]
    total = sum(exps)
    return [value / total for value in exps]


def human_size(num_bytes: int | None) -> str:
    if num_bytes is None:
        return "-"
    value = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


def safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default
