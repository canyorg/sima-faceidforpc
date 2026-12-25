"""Sima's face and the pill, drawn large and scaled down for smooth edges."""
from __future__ import annotations

import math

from PIL import Image, ImageDraw, ImageFont

GREEN, AMBER, DARK = (140, 242, 140), (255, 209, 89), (12, 14, 20)
SCALE = 4


def mark(size: int, state: str = "smile", t: float = 0.3) -> Image.Image:
    """state: smile, posture, away or ok."""
    n = size * SCALE
    u = n / 100
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    color = AMBER if state in ("posture", "away") else GREEN
    ring = [6 * u, 6 * u, 94 * u, 94 * u]
    width = round(6 * u)
    if state == "ok":
        d.ellipse(ring, outline=color, width=width)
        d.line([(32 * u, 52 * u), (44 * u, 65 * u), (70 * u, 37 * u)], fill=color,
               width=round(8 * u), joint="curve")
        return im.resize((size, size), Image.LANCZOS)
    for i in range(3):
        start = math.degrees(t * 1.6) + i * 120 + 16
        d.arc(ring, start, start + 88, fill=color, width=width)
    if state == "away":
        d.rounded_rectangle([32 * u, 46 * u, 68 * u, 74 * u], 4 * u, fill=color)
        d.arc([39 * u, 28 * u, 61 * u, 54 * u], 180, 360, fill=color, width=width)
        d.line([(42 * u, 40 * u), (42 * u, 48 * u)], fill=color, width=width)
        d.line([(58 * u, 40 * u), (58 * u, 48 * u)], fill=color, width=width)
        return im.resize((size, size), Image.LANCZOS)
    up = min(1.0, max(0.0, (t % 2 - 0.4) / 0.5)) if state == "posture" else 1.0
    dy = 12 * (1 - up)
    for x in (38, 62):
        d.ellipse([(x - 5.5) * u, (33.5 + dy) * u, (x + 5.5) * u, (44.5 + dy) * u], fill=color)

    def curve(depth: float) -> list[tuple[float, float]]:
        return [((27 + 46 * k / 24) * u, (56 + dy + depth * 4 * (k / 24) * (1 - k / 24)) * u)
                for k in range(25)]
    d.polygon(curve(8) + curve(18)[::-1], fill=color)
    return im.resize((size, size), Image.LANCZOS)


def _font(size: int) -> ImageFont.FreeTypeFont:
    for name in ("seguisb.ttf", "segoeui.ttf", "arial.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def pill(text: str, state: str, t: float, scale: float = 1.0) -> Image.Image:
    font = _font(round(17 * scale))
    icon, pad = round(46 * scale), round(13 * scale)
    width = round(font.getlength(text)) + icon + pad * 4
    height = icon + pad * 2
    big = Image.new("L", (width * SCALE, height * SCALE), 0)
    ImageDraw.Draw(big).rounded_rectangle(
        [0, 0, width * SCALE - 1, height * SCALE - 1], height * SCALE // 2, fill=255)
    im = Image.new("RGBA", (width, height), (*DARK, 0))
    im.paste((*DARK, 255), mask=big.resize((width, height), Image.LANCZOS))
    face = mark(icon, state, t)
    im.paste(face, (pad, pad), face)
    ImageDraw.Draw(im).text((icon + pad * 2, height / 2), text, font=font, fill="white",
                            anchor="lm")
    return im
