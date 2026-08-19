"""Bảng màu, phông chữ và kích thước khung hình."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONT_DIR = ROOT / "assets" / "fonts"
EMOJI_FONT = Path("C:/Windows/Fonts/seguiemj.ttf")

# Khung dọc 9:16 cho TikTok / Shorts / Reels
W, H = 1080, 1920


class C:
    """Bảng màu. Tông kem ấm giống tờ bài tập gốc."""

    cream_top = (255, 252, 244)
    cream_bot = (255, 240, 214)

    paper = (255, 255, 255)
    paper_edge = (255, 226, 173)

    ink = (66, 63, 85)
    ink_soft = (145, 140, 168)

    banner = (167, 139, 219)
    banner_dark = (135, 105, 195)

    blue = (63, 160, 234)
    blue_dark = (43, 128, 196)
    pink = (244, 112, 140)
    pink_dark = (214, 82, 112)

    green = (79, 191, 135)
    green_dark = (52, 158, 106)
    grey = (198, 194, 210)
    grey_dark = (168, 163, 184)

    sun = (255, 214, 92)
    shadow = (150, 120, 90)

    amber = (247, 181, 66)
    amber_dark = (219, 150, 40)
    teal = (58, 191, 179)
    teal_dark = (38, 158, 148)

    # nền cho từng bối cảnh trong khung hình minh hoạ
    sky_top = (188, 231, 255)
    sky_bot = (232, 248, 255)
    water_top = (150, 214, 240)
    water_bot = (206, 240, 250)
    grass_top = (206, 240, 198)
    grass_bot = (168, 219, 152)
    sand_top = (253, 232, 190)
    sand_bot = (240, 208, 152)


#: Cặp màu (nền, viền đậm) cho từng ô lựa chọn, xoay vòng theo thứ tự.
#: Không dùng xanh lá — màu đó dành riêng cho trạng thái "đúng" lúc lộ đáp án.
OPTION_COLORS = [
    (C.blue, C.blue_dark), (C.pink, C.pink_dark),
    (C.amber, C.amber_dark), (C.teal, C.teal_dark),
]


@lru_cache(maxsize=128)
def font(name: str, size: int, weight: int | None = None) -> ImageFont.FreeTypeFont:
    """Nạp phông biến thiên và đặt độ đậm.

    ``name`` là tên file trong ``assets/fonts`` (không cần đuôi .ttf).
    """
    path = FONT_DIR / f"{name}.ttf"
    f = ImageFont.truetype(str(path), size)
    if weight is not None:
        try:
            axes = f.get_variation_axes()
            values = []
            for axis in axes:
                label = axis["name"]
                label = label.decode() if isinstance(label, bytes) else label
                if label == "Weight":
                    values.append(max(axis["minimum"], min(axis["maximum"], weight)))
                else:
                    values.append(axis["default"])
            f.set_variation_by_axes(values)
        except OSError:
            pass  # phông tĩnh, bỏ qua
    return f


def title_font(size: int) -> ImageFont.FreeTypeFont:
    return font("Fredoka", size, 700)


def body_font(size: int, weight: int = 600) -> ImageFont.FreeTypeFont:
    return font("Baloo2", size, weight)


@lru_cache(maxsize=64)
def emoji_font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(EMOJI_FONT), size)


@lru_cache(maxsize=32)
def ui_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """Phông cho chú thích kỹ thuật — Segoe UI chắc chắn có dấu tiếng Việt."""
    name = "segoeuib.ttf" if bold else "segoeui.ttf"
    return ImageFont.truetype(f"C:/Windows/Fonts/{name}", size)
