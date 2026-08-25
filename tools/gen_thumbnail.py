"""Dựng thumbnail YouTube 1280x720 cho bộ đề Animal Facts — Can or Can't?

Dùng lại đúng phông/màu/nút đã có trong demo2kid (không phải ảnh AI) — chắc
chắn chữ nét, đúng nhận diện với video. Đơn giản có chủ đích: không confetti,
không nhiều hơn 3 màu, chỉ 2 con vật + chữ cốt lõi.

Chạy:  python tools/gen_thumbnail.py
Ra:    out/thumbnails/animal-facts-can-cant.png
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # script nam trong tools/, can them goc du an de import duoc demo2kid

from PIL import ImageDraw

from demo2kid import draw as dw
from demo2kid import widgets as w
from demo2kid.theme import C, OPTION_COLORS

OUT = ROOT / "out" / "thumbnails" / "animal-facts-can-cant.png"

W, H = 1280, 720


def main() -> None:
    base = dw.vgradient((W, H), C.cream_top, C.cream_bot).convert("RGBA")

    # băng rôn tiêu đề — dùng lại đúng mảnh vẽ trong video cho nhận diện nhất quán
    banner = (290, 44, 990, 168)
    w.ribbon(base, banner, "CAN or CAN'T?")

    # hai con vật đại diện — thỏ NHẢY được (can), cá KHÔNG ĐI được (can't)
    rabbit_cx, fish_cx, hero_y = 380, 900, 400
    dw.paste(base, dw.emoji("🐰", 320), (rabbit_cx, hero_y))
    dw.paste(base, dw.emoji("🐟", 300), (fish_cx, hero_y))

    # bóng đổ nhẹ dưới chân, tránh cảm giác lơ lửng
    d = ImageDraw.Draw(base)
    for cx in (rabbit_cx, fish_cx):
        d.ellipse((cx - 110, 560, cx + 110, 592), fill=(150, 120, 90, 45))

    # 2 nhãn — đúng màu OPTION_COLORS dùng xuyên suốt video (xanh/hồng)
    pill_w, pill_h = 230, 84
    can_box = (rabbit_cx - pill_w // 2, 600, rabbit_cx + pill_w // 2, 600 + pill_h)
    cant_box = (fish_cx - pill_w // 2, 600, fish_cx + pill_w // 2, 600 + pill_h)
    w.option_button(base, can_box, "CAN", OPTION_COLORS[0], "normal", 1.0)
    w.option_button(base, cant_box, "CAN'T", OPTION_COLORS[1], "normal", 1.0)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    base.convert("RGB").save(OUT, quality=95)
    print("Da luu ->", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
