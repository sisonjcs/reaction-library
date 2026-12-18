from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

import numpy as np
from PIL import Image

from .util import color_name


@dataclass
class VisionResult:
    caption: str
    tags: list[dict[str, Any]] = field(default_factory=list)
    categories: list[dict[str, Any]] = field(default_factory=list)
    embedding: list[float] = field(default_factory=list)
    safety: str = "ok"
    provider: str = "heuristic"


def _tokens(text: str) -> list[str]:
    cleaned = "".join(char.lower() if char.isalnum() else " " for char in text)
    return [token for token in cleaned.split() if len(token) > 1]


CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "Laugh / funny": ["funny", "laugh", "laughing", "comedy", "comedic", "haha", "joke", "meme"],
    "Cringe / awkward": ["cringe", "awkward", "embarrass", "uncomfortable", "second hand", "second-hand"],
    "Shock / disbelief": ["shock", "shocked", "disbelief", "surprised", "surprise", "mind blown", "unbelievable"],
    "Celebration / excitement": ["celebration", "celebrate", "excited", "excitement", "cheer", "happy", "party"],
    "Sympathy / sad": ["sympathy", "sympathetic", "sad", "sadness", "comfort", "comforting", "cry"],
    "Sarcastic / deadpan": ["sarcastic", "sarcasm", "deadpan", "dry", "unimpressed", "flat"],
    "Frustration / rage": ["frustration", "frustrated", "rage", "angry", "annoyed", "anger", "furious"],
    "Approval / relatable": ["approval", "relatable", "this is me", "me too", "amused", "accurate"],
    "Confusion / puzzled": ["confusion", "confused", "puzzled", "questioning", "huh", "wat"],
    "Disappointment / rolled eyes": ["disappointment", "disappointed", "rolled eyes", "let down", "letdown", "exasperated"],
}

GENERIC_TAGS = ["photo", "reaction", "image"]


def _category_scores(text: str, extra_terms: Iterable[str], categories: list[dict[str, Any]]) -> list[dict[str, Any]]:
    haystack = f"{text} {' '.join(extra_terms)}".lower()
    tokens = set(_tokens(haystack))
    scored: list[dict[str, Any]] = []
    for category in categories:
        name = category["name"]
        description = category.get("description") or ""
        keywords = CATEGORY_KEYWORDS.get(name, [])
        keyword_hits = sum(1 for keyword in keywords if keyword in haystack or keyword in tokens)
        description_hits = sum(1 for token in _tokens(description) if token in tokens and len(token) > 3)
        score = 0.0
        if keyword_hits:
            score += min(0.75, 0.28 * keyword_hits)
        if description_hits:
            score += min(0.25, 0.08 * description_hits)
        if name.split("/")[0].strip().lower() in haystack:
            score += 0.2
        scored.append({"name": name, "score": round(score, 4)})
    scored.sort(key=lambda item: item["score"], reverse=True)
    return scored


def _embedding(text: str, rgb: tuple[int, int, int], dimensions: int = 96) -> list[float]:
    vector = np.zeros(dimensions, dtype=np.float32)
    for token in _tokens(text):
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "big") % (dimensions - 32)
        vector[index] += 1.0
    red, green, blue = rgb
    bins = (
        int(red / 256 * 8),
        int(green / 256 * 8),
        int(blue / 256 * 8),
    )
    vector[dimensions - 32 + sum(bins) % 32] += 1.5
    norm = float(np.linalg.norm(vector))
    if norm:
        vector /= norm
    return [round(float(value), 6) for value in vector]


class HeuristicVision:
    provider_name = "heuristic"

    def analyze(self, image_path: Path, context: dict[str, Any], categories: list[dict[str, Any]]) -> VisionResult:
        with Image.open(image_path) as image:
            rgb_image = image.convert("RGB")
            small = rgb_image.resize((32, 32), Image.Resampling.LANCZOS)
            pixels = list(small.getdata())
            red = sum(pixel[0] for pixel in pixels) // len(pixels)
            green = sum(pixel[1] for pixel in pixels) // len(pixels)
            blue = sum(pixel[2] for pixel in pixels) // len(pixels)
            brightness = (red + green + blue) / 3
            rgb = (red, green, blue)

        text_parts = [context.get("title") or "", context.get("source_url") or "", context.get("page_url") or ""]
        extra_terms = list(context.get("keywords") or [])
        text = " ".join(text_parts)
        scores = _category_scores(text, extra_terms, categories)
        if not any(item["score"] > 0 for item in scores):
            scores = [{"name": category["name"], "score": 1.0 / max(1, len(categories))} for category in categories]

        total = sum(item["score"] for item in scores) or 1.0
        top = [{"name": item["name"], "score": round(item["score"] / total, 4)} for item in scores[:3]]
        if top[0]["score"] < 0.16:
            top = [{"name": category["name"], "score": 0.15} for category in categories[:1]]

        label_text = f"{text} {' '.join(extra_terms)}".lower()
        blocked = ["explicit", "nude", "naked", "porn", "gore"]
        safety = "review" if any(word in label_text for word in blocked) else "ok"

        tags: list[dict[str, Any]] = [
            {"name": item["name"], "kind": "category", "score": item["score"]} for item in top if item["score"] > 0.12
        ]
        existing = {tag["name"].lower() for tag in tags}
        for term in extra_terms[:6]:
            clean = str(term).strip()
            if clean and clean.lower() not in existing:
                tags.append({"name": clean[:60], "kind": "keyword", "score": 0.5})
                existing.add(clean.lower())
        for generic in GENERIC_TAGS:
            if generic not in existing:
                tags.append({"name": generic, "kind": "general", "score": 0.35})
                existing.add(generic)
        tags = tags[:14]

        if context.get("is_demo"):
            caption = f"Demo image: {context.get('title') or 'local sample'}"
        else:
            caption = f"Local analysis of {context.get('title') or 'this image'}"
        if brightness < 55:
            caption += " Dark tones."
        elif brightness > 190:
            caption += " Very bright, high-key tones."
        else:
            caption += f" Dominant {color_name(rgb)} tones."

        embedding = _embedding(f"{text} {' '.join(extra_terms)}", rgb)
        return VisionResult(
            caption=caption,
            tags=tags,
            categories=top,
            embedding=embedding,
            safety=safety,
            provider=self.provider_name,
        )


class _torch_grad_disabled:
    def __enter__(self):
        import torch

        self._torch = torch
        self._previous = torch.is_grad_enabled()
        torch.set_grad_enabled(False)
        return self

    def __exit__(self, exc_type, exc, traceback):
        try:
            self._torch.set_grad_enabled(self._previous)
        except Exception:
            pass
        return False


class TransformersVision:
    provider_name = "transformers"

    def __init__(self) -> None:
        self._captioner = None
        self._zs_pipeline = None
        self._clip_model = None
        self._clip_processor = None

    def _load(self) -> None:
        if self._captioner is not None:
            return
        from transformers import CLIPModel, CLIPProcessor, pipeline

        caption_model = os.environ.get("CAPTION_MODEL", "Salesforce/blip-image-captioning-base")
        clip_model_name = os.environ.get("CLIP_MODEL", "openai/clip-vit-base-patch32")
        self._captioner = pipeline("image-to-text", model=caption_model)
        self._zs_pipeline = pipeline(
            "zero-shot-image-classification",
            model=clip_model_name,
            hypothesis_template="This is a photo that looks like {}.",
        )
        self._clip_model = CLIPModel.from_pretrained(clip_model_name)
        self._clip_processor = CLIPProcessor.from_pretrained(clip_model_name)
        self._clip_model.eval()

    def _embedding(self, image: Image.Image) -> list[float]:
        inputs = self._clip_processor(images=image, return_tensors="pt")
        with _torch_grad_disabled():
            features = self._clip_model.get_image_features(**inputs)
            features = features / features.norm(dim=-1, keepdim=True)
        return [round(float(value), 6) for value in features[0].tolist()]

    def analyze(self, image_path: Path, context: dict[str, Any], categories: list[dict[str, Any]]) -> VisionResult:
        self._load()
        with Image.open(image_path) as raw:
            image = raw.convert("RGB")
            labels = [category["name"] for category in categories]
            zero_rows = self._zs_pipeline(image, candidate_labels=labels, top_k=3)
            caption_rows = self._captioner(image, max_new_tokens=40)
            caption = caption_rows[0].get("generated_text", "") if caption_rows else ""
            categories_out = [
                {"name": row["label"], "score": round(float(row["score"]), 4)} for row in zero_rows
            ]
            embedding = self._embedding(image)
        tags = [{"name": item["name"], "kind": "category", "score": item["score"]} for item in categories_out]
        tags.append({"name": "photo", "kind": "general", "score": 0.4})
        if context.get("is_demo"):
            caption = f"Demo image: {context.get('title') or 'local sample'}"
        return VisionResult(
            caption=caption or "Local image analysis",
            tags=tags[:14],
            categories=categories_out,
            embedding=embedding,
            safety="ok",
            provider=self.provider_name,
        )


_vision_cache: HeuristicVision | TransformersVision | None = None


def get_vision_provider() -> HeuristicVision | TransformersVision:
    global _vision_cache
    if _vision_cache is not None:
        return _vision_cache
    requested = os.environ.get("VISION_PROVIDER", "auto").lower()
    if requested in {"auto", "transformers"}:
        try:
            import transformers  # noqa: F401

            _vision_cache = TransformersVision()
            return _vision_cache
        except Exception:
            if requested == "transformers":
                raise
    _vision_cache = HeuristicVision()
    return _vision_cache


def analyze_image(
    image_path: Path,
    context: dict[str, Any],
    categories: list[dict[str, Any]],
) -> VisionResult:
    provider = get_vision_provider()
    try:
        return provider.analyze(image_path, context, categories)
    except Exception:
        if isinstance(provider, TransformersVision):
            fallback = HeuristicVision()
            result = fallback.analyze(image_path, context, categories)
            result.caption += " (local vision model unavailable; heuristic fallback used)"
            return result
        raise
