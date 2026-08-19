"""Nền bối cảnh vẽ bằng thuật toán cho khung hình minh hoạ.

Không cần file ảnh nào — trời, nước, cỏ, cát đều dựng bằng hình khối cơ bản,
nên tool chạy được hoàn toàn ngoại tuyến.
"""
from __future__ import annotations

import random

from PIL import Image, ImageDraw

from . import draw as dw
from .theme import C


def _cloud(img: Image.Image, cx: int, cy: int, scale: float, alpha: int = 235) -> None:
    """Mây bồng bềnh ghép từ vài hình tròn chồng nhau."""
    d = ImageDraw.Draw(img)
    blobs = [(-1.0, 0.10, 0.52), (0.0, -0.20, 0.68), (1.0, 0.05, 0.56), (0.15, 0.28, 0.50)]
    for dx, dy, r in blobs:
        rr = r * scale
        x, y = cx + dx * scale, cy + dy * scale
        d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=(255, 255, 255, alpha))


def _bubble(img: Image.Image, cx: int, cy: int, r: int) -> None:
    d = ImageDraw.Draw(img)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 255, 255, 190), width=max(2, r // 5))
    hl = max(2, r // 4)
    d.ellipse((cx - r * 0.45 - hl, cy - r * 0.45 - hl, cx - r * 0.45 + hl, cy - r * 0.45 + hl),
              fill=(255, 255, 255, 220))


def _seaweed(img: Image.Image, x: int, base_y: int, h: int, rng: random.Random) -> None:
    d = ImageDraw.Draw(img)
    colour = (86, 178, 130, 220)
    pts = []
    for i in range(9):
        t = i / 8
        pts.append((x + rng.choice([-1, 1]) * 16 * (t * 3.1 % 1.0), base_y - h * t))
    d.line(pts, fill=colour, width=13, joint="curve")


def _grass_tuft(img: Image.Image, x: int, base_y: int, h: int) -> None:
    d = ImageDraw.Draw(img)
    for dx, hh in ((-14, 0.72), (0, 1.0), (14, 0.66)):
        d.line([(x + dx, base_y), (x + dx * 1.7, base_y - h * hh)],
               fill=(104, 178, 96, 230), width=9)


def _flower(img: Image.Image, x: int, y: int, colour: tuple) -> None:
    d = ImageDraw.Draw(img)
    for ang in range(0, 360, 72):
        import math
        px = x + 11 * math.cos(math.radians(ang))
        py = y + 11 * math.sin(math.radians(ang))
        d.ellipse((px - 8, py - 8, px + 8, py + 8), fill=(*colour, 245))
    d.ellipse((x - 6, y - 6, x + 6, y + 6), fill=(255, 219, 110, 255))


def build(kind: str, size: tuple[int, int], seed: int = 0) -> Image.Image:
    """Dựng ảnh nền RGBA cho một bối cảnh."""
    w, h = size
    rng = random.Random(seed)
    kind = (kind or "sky").lower()

    palettes = {
        "sky": (C.sky_top, C.sky_bot),
        "water": (C.water_top, C.water_bot),
        "grass": (C.grass_top, C.grass_bot),
        "sand": (C.sand_top, C.sand_bot),
    }
    top, bot = palettes.get(kind, palettes["sky"])
    img = dw.vgradient((w, h), top, bot).convert("RGBA")
    d = ImageDraw.Draw(img)

    if kind == "sky":
        _cloud(img, int(w * 0.20), int(h * 0.20), w * 0.10)
        _cloud(img, int(w * 0.78), int(h * 0.32), w * 0.075, alpha=215)
        _cloud(img, int(w * 0.55), int(h * 0.12), w * 0.055, alpha=190)
        # vệt cỏ mờ dưới chân trời cho đỡ trống
        d.ellipse((-w * 0.2, h * 0.86, w * 1.2, h * 1.5), fill=(178, 224, 165, 255))

    elif kind == "water":
        d.ellipse((-w * 0.25, h * 0.80, w * 1.25, h * 1.45), fill=(246, 226, 180, 255))
        for _ in range(9):
            _bubble(img, rng.randint(int(w * 0.06), int(w * 0.94)),
                    rng.randint(int(h * 0.10), int(h * 0.80)), rng.randint(9, 26))
        _seaweed(img, int(w * 0.88), int(h * 0.92), int(h * 0.34), rng)
        _seaweed(img, int(w * 0.11), int(h * 0.94), int(h * 0.24), rng)

    elif kind == "grass":
        d.ellipse((-w * 0.25, h * 0.62, w * 1.25, h * 1.6), fill=(150, 210, 132, 255))
        for i in range(7):
            _grass_tuft(img, int(w * (0.08 + i * 0.14)), int(h * (0.90 + (i % 2) * 0.04)), 46)
        _flower(img, int(w * 0.17), int(h * 0.80), (255, 150, 176))
        _flower(img, int(w * 0.83), int(h * 0.74), (255, 190, 120))
        _cloud(img, int(w * 0.24), int(h * 0.16), w * 0.075, alpha=225)
        _cloud(img, int(w * 0.76), int(h * 0.13), w * 0.055, alpha=200)

    elif kind == "sand":
        for _ in range(16):
            r = rng.randint(7, 17)
            x = rng.randint(int(w * 0.05), int(w * 0.95))
            y = rng.randint(int(h * 0.66), int(h * 0.94))
            d.ellipse((x - r, y - r * 0.7, x + r, y + r * 0.7), fill=(226, 190, 138, 235))
        # gợn sóng cát cho đỡ phẳng
        for i in range(3):
            yy = h * (0.42 + i * 0.14)
            d.arc((-w * 0.1, yy, w * 1.1, yy + h * 0.22), 190, 350,
                  fill=(228, 194, 144, 200), width=6)

    return img


def rounded_mask(size: tuple[int, int], radius: int) -> Image.Image:
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius=radius, fill=255)
    return m
