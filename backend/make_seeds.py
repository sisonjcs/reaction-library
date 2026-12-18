from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .app.config import SEED_DIR

CATEGORIES = [
    ("laugh-01.webp", "Demo: Laugh", "funny reaction laugh comedy meme", "Laugh / funny"),
    ("laugh-02.webp", "Demo: Smirk", "dry smirk funny reaction", "Laugh / funny"),
    ("cringe-01.webp", "Demo: Cringe", "cringe awkward embarrassed face", "Cringe / awkward"),
    ("cringe-02.webp", "Demo: Awkward", "awkward silence awkward photo", "Cringe / awkward"),
    ("shock-01.webp", "Demo: Shock", "shocked disbelief surprised face", "Shock / disbelief"),
    ("shock-02.webp", "Demo: Disbelief", "mind blown surprised reaction", "Shock / disbelief"),
    ("party-01.webp", "Demo: Celebration", "celebration excited cheering happy", "Celebration / excitement"),
    ("party-02.webp", "Demo: Excitement", "excited party energy reaction", "Celebration / excitement"),
    ("sad-01.webp", "Demo: Sympathy", "sympathetic sad comforting face", "Sympathy / sad"),
    ("sad-02.webp", "Demo: Sad", "sad quiet comforting reaction", "Sympathy / sad"),
    ("sarcasm-01.webp", "Demo: Deadpan", "sarcastic deadpan unimpressed dry", "Sarcastic / deadpan"),
    ("rage-01.webp", "Demo: Frustration", "frustrated rage annoyed angry face", "Frustration / rage"),
    ("relatable-01.webp", "Demo: Relatable", "relatable approval this is me amused", "Approval / relatable"),
    ("confusion-01.webp", "Demo: Confusion", "confused puzzled questioning huh", "Confusion / puzzled"),
    ("disappointed-01.webp", "Demo: Disappointment", "disappointed rolled eyes exasperated", "Disappointment / rolled eyes"),
]


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def main() -> None:
    SEED_DIR.mkdir(parents=True, exist_ok=True)
    records = []
    palette = [
        (250, 220, 120),
        (240, 160, 170),
        (150, 200, 245),
        (180, 235, 180),
        (210, 185, 240),
        (250, 190, 150),
        (170, 225, 225),
        (230, 210, 160),
        (200, 190, 240),
        (245, 175, 175),
        (185, 215, 190),
        (225, 205, 230),
        (210, 225, 250),
        (250, 230, 205),
        (205, 250, 220),
    ]
    for index, (filename, title, keywords, category) in enumerate(CATEGORIES):
        color = palette[index % len(palette)]
        image = Image.new("RGB", (720, 540), color)
        draw = ImageDraw.Draw(image)
        # Soft diagonal bands keep the demo images visually distinct without pretending to be photos.
        for band in range(12):
            offset = band * 55 - 100
            draw.polygon(
                [(0, offset), (720, offset - 40), (720, offset + 90), (0, offset + 140)],
                fill=tuple(max(0, min(255, channel - 18)) for channel in color),
            )
        draw.rectangle((34, 34, 686, 506), outline=(35, 35, 40), width=3)
        title_font = _font(34)
        key_font = _font(20)
        draw.text((48, 48), title, fill=(25, 25, 30), font=title_font)
        draw.text((48, 100), "Local demo image", fill=(40, 40, 45), font=key_font)
        draw.text((48, 470), f"Category: {category}", fill=(35, 35, 40), font=key_font)
        draw.text((48, 502), "Generated for local demo - not a real photograph", fill=(45, 45, 50), font=key_font)
        image.save(SEED_DIR / filename, "WEBP", quality=88)
        records.append(
            {
                "filename": filename,
                "title": title,
                "keywords": [keyword for keyword in keywords.split()],
                "category": category,
                "width": 720,
                "height": 540,
            }
        )
    (SEED_DIR / "seed_images.json").write_text(
        json.dumps({"images": records}, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
