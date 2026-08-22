"""Mảnh vẽ + hiệu ứng dùng chung giữa mọi template — băng rôn, nút bấm, đồng
hồ đếm ngược, thanh đọc câu, sparkle lúc đúng, và khung minh hoạ (nền cảnh có
máy quay lia chậm + nhân vật thở nhẹ).

Mỗi template tự định nghĩa ``Layout`` riêng (bố cục khác nhau thật sự, không
phải cùng một khuôn co giãn) và chỉ gọi các hàm ở đây bằng toạ độ cụ thể —
để hàm không phải biết template nào đang gọi mình.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

from PIL import Image, ImageDraw

from . import draw as dw
from . import scenery
from . import theme
from .theme import C
from .timeline import COUNTDOWN_TOTAL, QUESTION_DURATION, T_COUNTDOWN_START, T_OPTIONS, T_REVEAL


def _q_seed_text(q: dict) -> str:
    """Chuỗi định danh câu hỏi để làm seed ngẫu nhiên — không phải template nào
    cũng có trường ``text`` (vd image_prompt chỉ có prompt + options + answer),
    nên thử vài khoá phổ biến rồi mới đành ghép các lựa chọn lại.
    """
    return (
        q.get("text") or q.get("prompt")
        or "".join(q.get("options", [])) + str(q.get("answer", ""))
    )


@dataclass
class State:
    """Trạng thái hiển thị của một khung hình — giống nhau cho MỌI template,
    vì mọi template đều theo cùng một nhịp thời gian (xem demo2kid/timeline.py).
    """

    show_art: float = 1.0       # 0..1 tỉ lệ hiện ra của hình + câu hỏi
    show_options: float = 0.0   # 0..1 tỉ lệ hiện ra của các lựa chọn
    countdown: float | None = None  # giây còn lại, None = không hiện đồng hồ
    countdown_total: float = 3.0
    reveal: float = 0.0         # 0..1 tiến trình lộ đáp án
    t: float = 0.0               # giây tính từ đầu câu — dùng cho hiệu ứng "sống" (thở, lia máy)


def state_at(t: float) -> State:
    """Trạng thái tại giây ``t`` tính từ đầu MỘT câu hỏi (0..QUESTION_DURATION).

    Dùng khi dựng video thật (nhiều khung hình liên tục) — ``preview.py`` chỉ
    cần 4 mốc tĩnh nên tự dựng ``State`` tay, không cần hàm này.
    """
    show_art = min(1.0, max(0.0, t / 0.35))
    show_options = min(1.0, max(0.0, (t - T_OPTIONS) / 0.4))
    # countdown chỉ có giá trị (khác None) từ đúng lúc bắt đầu đếm — trước đó
    # để None, không phải 0 hay số dương, vì render() coi "countdown is not
    # None" là tín hiệu để vẽ vòng tròn. Từng để luôn có giá trị ở đây khiến
    # đồng hồ hiện sai số (5, 4...) ngay từ lúc câu hỏi vừa bật lên.
    countdown = max(0.0, T_REVEAL - t) if t >= T_COUNTDOWN_START else None
    reveal = min(1.0, max(0.0, (t - T_REVEAL) / 0.5))
    return State(show_art=show_art, show_options=show_options,
                countdown=countdown, countdown_total=COUNTDOWN_TOTAL, reveal=reveal, t=t)

# ---------------------------------------------------------------- easing
def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - pow(1 - t, 3)


def ease_pop(t: float) -> float:
    """Bật lên hơi quá đà rồi lắc về, tạo cảm giác nảy."""
    t = max(0.0, min(1.0, t))
    if t >= 1:
        return 1.0
    return 1 + 2.70158 * pow(t - 1, 3) + 1.70158 * pow(t - 1, 2)


# ---------------------------------------------------------------- mảnh vẽ cơ bản
def dashed_rounded(base, box, radius, colour, width=5, dash=20, gap=15) -> None:
    """Viền nét đứt bo góc — góc vẽ liền, cạnh thẳng vẽ đứt quãng."""
    d = ImageDraw.Draw(base)
    x0, y0, x1, y1 = box
    r2 = radius * 2
    for xy, start, end in (
        ((x0, y0, x0 + r2, y0 + r2), 180, 270),
        ((x1 - r2, y0, x1, y0 + r2), 270, 360),
        ((x0, y1 - r2, x0 + r2, y1), 90, 180),
        ((x1 - r2, y1 - r2, x1, y1), 0, 90),
    ):
        d.arc(xy, start, end, fill=colour, width=width)

    runs = (
        (x0 + radius, y0, x1 - radius, y0),
        (x0 + radius, y1, x1 - radius, y1),
        (x0, y0 + radius, x0, y1 - radius),
        (x1, y0 + radius, x1, y1 - radius),
    )
    for ax, ay, bx, by in runs:
        length = math.hypot(bx - ax, by - ay)
        if length <= 0:
            continue
        ux, uy = (bx - ax) / length, (by - ay) / length
        pos = 0.0
        while pos < length:
            seg = min(dash, length - pos)
            d.line(
                [(ax + ux * pos, ay + uy * pos), (ax + ux * (pos + seg), ay + uy * (pos + seg))],
                fill=colour, width=width,
            )
            pos += dash + gap


def check_mark(base: Image.Image, center: tuple[int, int], r: float, colour: tuple) -> None:
    """Dấu tích vẽ tay — phông chữ không có sẵn ký tự này."""
    cx, cy = center
    pts = [
        (cx - r * 0.46, cy + r * 0.02),
        (cx - r * 0.12, cy + r * 0.36),
        (cx + r * 0.48, cy - r * 0.36),
    ]
    ImageDraw.Draw(base).line(pts, fill=colour, width=max(4, int(r * 0.26)), joint="curve")


def ribbon(base: Image.Image, box, text: str) -> None:
    """Băng rôn tím có đuôi hai bên — tiêu đề bộ đề, dùng chung mọi template."""
    x0, y0, x1, y1 = box
    mid = (y0 + y1) // 2
    tail = 46
    d = ImageDraw.Draw(base)
    for sx, direction in ((x0 + 12, -1), (x1 - 12, 1)):
        d.polygon([(sx, y0 + 16), (sx + direction * tail, mid), (sx, y1 - 16)], fill=C.banner_dark)
    dw.card(base, (x0, y0, x1, y1), radius=34, fill=C.banner,
            shadow=True, blur=16, offset=(0, 8), alpha=60)
    fnt = dw.fit_font(text, (x1 - x0) - 80, theme.title_font, 76, 34)
    dw.text(base, ((x0 + x1) // 2, mid - 4), text, fnt, (255, 255, 255))


def progress_dots(base: Image.Image, index: int, total: int, cx: int, y: int, max_width: int = 560) -> None:
    """Chấm tròn từng câu — tự chuyển sang thanh tiến độ khi quá nhiều câu.

    Ở khoảng cách 38px/chấm, quá ~15 câu là tràn khỏi ``max_width`` (dựng cho
    bộ đề chục câu như demo, không tính trước cho bộ đề chục-câu-mươi như
    "Animal Facts" 80 câu). Vượt ngưỡng thì hiện "N / Tổng" + thanh lấp đầy
    thay vì hàng chấm dày đặc trông như một vệt lỗi.
    """
    gap, r = 38, 13
    span = (total - 1) * gap
    if total <= 1 or span <= max_width:
        x = cx - span // 2
        for i in range(total):
            px = x + i * gap
            if i == index:
                dw.circle(base, (px, y), r + 3, C.banner)
            elif i < index:
                dw.circle(base, (px, y), r - 2, C.banner)
            else:
                dw.circle(base, (px, y), r - 3, (226, 219, 240))
        return

    label = f"{index + 1} / {total}"
    fnt = theme.body_font(24, 700)
    lw, lh = dw.measure(label, fnt)
    bar_h = 14
    gap_lh = 8
    bar_w = max_width
    top = y - (lh + gap_lh + bar_h) // 2
    dw.text(base, (cx, top + lh // 2), label, fnt, C.ink_soft)

    bar_top = top + lh + gap_lh
    track = (cx - bar_w // 2, bar_top, cx + bar_w // 2, bar_top + bar_h)
    d = ImageDraw.Draw(base)
    d.rounded_rectangle(track, radius=bar_h // 2, fill=(226, 219, 240))
    frac = (index + 1) / total
    fill_w = max(bar_h, int(bar_w * frac))
    fill_box = (track[0], track[1], track[0] + fill_w, track[3])
    d.rounded_rectangle(fill_box, radius=bar_h // 2, fill=C.banner)


def option_button(base: Image.Image, box, label: str, colours, state: str, scale: float) -> None:
    """Nút kẹo bo tròn. ``state``: normal | correct | wrong."""
    x0, y0, x1, y1 = box
    if scale != 1.0:
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        hw, hh = (x1 - x0) / 2 * scale, (y1 - y0) / 2 * scale
        x0, y0, x1, y1 = int(cx - hw), int(cy - hh), int(cx + hw), int(cy + hh)

    face, edge = colours
    if state == "correct":
        face, edge = C.green, C.green_dark
    elif state == "wrong":
        face, edge = C.grey, C.grey_dark

    radius = (y1 - y0) // 2
    dw.card(base, (x0, y0 + 12, x1, y1 + 12), radius=radius, fill=edge,
            shadow=True, blur=18, offset=(0, 10), alpha=60)
    ImageDraw.Draw(base).rounded_rectangle((x0, y0, x1, y1), radius=radius, fill=face)

    fnt = dw.fit_font(label, (x1 - x0) - 70, lambda s: theme.body_font(s, 700), 74, 26)
    dw.text(base, ((x0 + x1) // 2, (y0 + y1) // 2 - 4), label, fnt, (255, 255, 255))

    if state == "correct":
        badge = (x1 - 22, y0 - 4)
        dw.circle(base, badge, 36, (255, 255, 255))
        dw.circle(base, badge, 29, C.green)
        check_mark(base, badge, 29, (255, 255, 255))


def sparkle_burst(base: Image.Image, center: tuple[float, float], reveal: float, seed: int,
                  max_dist: float = 78) -> None:
    """Vài ngôi sao bung ra quanh đáp án đúng, đúng nhịp 0.5s lúc lộ ra rồi tự tan.

    ``max_dist`` giới hạn bán kính bung — lưới nhiều ô sát nhau (image_prompt)
    cần giá trị nhỏ hơn hàng 2 nút giãn cách (fill_blank) để không tràn
    sang ô kế bên.
    """
    amt = math.sin(min(1.0, max(0.0, reveal)) * math.pi)  # 0 -> 1 -> 0, đỉnh giữa quãng bung
    if amt <= 0.03:
        return
    rng = random.Random(seed)
    cx, cy = center
    dist = max_dist * ease_out(min(1.0, reveal * 1.6))
    for i in range(6):
        ang = (2 * math.pi * i / 6) + rng.uniform(-0.22, 0.22)
        x = cx + dist * math.cos(ang)
        y = cy + dist * math.sin(ang) * 0.85
        size = rng.randint(24, 38)
        spark = dw.emoji(rng.choice(["✨", "⭐"]), size)
        r, g, b, a = spark.split()
        a = a.point(lambda p, m=amt: int(p * m))
        spark = Image.merge("RGBA", (r, g, b, a))
        dw.paste(base, spark, (int(x), int(y)))


def timer_ring(base: Image.Image, remaining: float, total: float, center: tuple[int, int], radius: int) -> None:
    """Vòng tròn đếm ngược."""
    cx, cy = center
    frac = max(0.0, min(1.0, remaining / max(0.001, total)))
    dw.circle(base, (cx, cy), radius + 9, (255, 255, 255))
    dw.circle(base, (cx, cy), radius, (241, 236, 250))

    colour = C.banner if frac > 0.34 else C.pink
    ImageDraw.Draw(base).arc(
        (cx - radius + 10, cy - radius + 10, cx + radius - 10, cy + radius - 10),
        -90, -90 + 360 * frac, fill=colour, width=18,
    )
    n = max(1, math.ceil(remaining - 0.001)) if remaining > 0.05 else 1
    beat = 1.0 + 0.14 * (1 - (remaining % 1.0))
    dw.text(base, (cx, cy - 2), str(n), theme.title_font(int(68 * beat)), colour)


def speech_bar(base: Image.Image, sentence: str, reveal: float, center: tuple[int, int], half_w: int) -> None:
    """Thanh đọc lại nguyên câu đúng — lúc trẻ nghe được mẫu câu hoàn chỉnh."""
    appear = ease_out(min(1.0, reveal * 1.8))
    if appear <= 0.02:
        return

    cx, cy = center
    hw, hh = int(half_w * appear), int(74 * appear)
    box = (cx - hw, cy - hh, cx + hw, cy + hh)
    dw.card(base, box, radius=int(hh), fill=(255, 255, 255),
            shadow=True, blur=20, offset=(0, 10), alpha=55)
    ImageDraw.Draw(base).rounded_rectangle(box, radius=int(hh), outline=C.green, width=5)

    if appear < 0.85:
        return
    icon = dw.emoji("🔊", 56)
    dw.paste(base, icon, (cx - hw + 74, cy))
    fnt = dw.fit_font(sentence, 2 * hw - 190, lambda s: theme.body_font(s, 600), 56, 22)
    dw.text(base, (cx + 40, cy - 4), sentence, fnt, C.ink)


def background(size: tuple[int, int], confetti_zones: list[tuple[int, int, int, int]], seed: int = 0) -> Image.Image:
    """Nền kem ấm rắc confetti mờ — nhẹ tay để không tranh chỗ với nội dung."""
    base = dw.vgradient(size, C.cream_top, C.cream_bot).convert("RGBA")
    d = ImageDraw.Draw(base)
    rng = random.Random(seed or 7)
    tints = [(255, 205, 168, 58), (186, 220, 255, 58), (214, 198, 246, 55), (255, 232, 160, 62)]
    for _ in range(22):
        xa, xb, ya, yb = rng.choice(confetti_zones)
        x, y = rng.randint(xa, xb), rng.randint(ya, yb)
        r = rng.randint(6, 14)
        d.ellipse((x - r, y - r, x + r, y + r), fill=rng.choice(tints))
    return base


# ---------------------------------------------------------------- khung minh hoạ
#: cache NỀN CẢNH (trời/nước/cỏ/cát + phụ kiện + bóng đổ) theo cache_key do
#: template truyền vào (thường là (deck_path, index, box)) — trong một câu
#: hỏi, phần này không đổi suốt cả câu. Nhân vật KHÔNG nằm trong cache vì nó
#: cần "thở" (nhún nhẹ) mỗi khung.
_BG_CACHE: dict[tuple, Image.Image] = {}
#: mặt nạ bo góc chỉ phụ thuộc kích thước hộp, dùng chung mọi câu/khung hình
_MASK_CACHE: dict[tuple, Image.Image] = {}

KB_ZOOM_MAX = 0.05     # máy quay lia chậm, phóng to tối đa 5% trong suốt câu
KB_START = 0.4          # đợi hết hiệu ứng bật lên rồi mới bắt đầu lia
BOB_AMP_RATIO = 0.035   # biên độ "thở" của nhân vật, tính theo % kích thước nhân vật
BOB_PERIOD = 2.3        # giây / một nhịp thở


def _build_bg_panel(q: dict, size: tuple[int, int], prop_spots, assets: dict, art_radius: int) -> Image.Image:
    """Nền cảnh + phụ kiện + bóng đổ — KHÔNG gồm nhân vật chính."""
    w, h = size
    scene = q.get("scene", "sky")

    if "hinh_nen" in assets:
        panel = dw.cover_fit(assets["hinh_nen"], (w, h)).convert("RGBA")
    else:
        panel = scenery.build(scene, (w, h), seed=abs(hash(_q_seed_text(q))) % 9999)

    props = q.get("props", [])
    for i, (fx, fy, size_) in enumerate(prop_spots):
        key = f"phu_kien_{i + 1}"
        if key in assets:
            sprite = dw.contain_fit(assets[key], size_)
        elif i < len(props):
            sprite = dw.emoji(props[i], size_)
        else:
            continue
        dw.paste(panel, sprite, (int(w * fx), int(h * fy)))

    has_hero = assets.get("hinh_chu_de") is not None or q.get("emoji")
    if has_hero and scene in ("grass", "sand"):
        hero_y = int(h * 0.46)
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse(
            (w // 2 - 150, hero_y + 176, w // 2 + 150, hero_y + 232),
            fill=(120, 92, 60, 70),
        )
        panel.alpha_composite(sh)

    return panel


def _mask_for(w: int, h: int, radius: int) -> Image.Image:
    key = (w, h, radius)
    m = _MASK_CACHE.get(key)
    if m is None:
        m = scenery.rounded_mask((w, h), radius)
        _MASK_CACHE[key] = m
    return m


def artwork(
    base: Image.Image, q: dict, scale: float, box, art_radius: int, prop_spots,
    t: float = 0.0, assets: dict | None = None, cache_key: tuple | None = None,
    hero_max_ratio: tuple[float, float] = (0.5, 0.58), hero_max_cap: int = 460,
) -> None:
    """Khung hình: nền bối cảnh (lia máy chậm) + nhân vật chính (thở nhẹ) + phụ kiện.

    ``assets`` là ảnh thật lấy từ thư mục người dùng (xem demo2kid/assets.py).
    Khe nào không có ảnh thật thì tự vẽ lại bằng hình thuật toán / emoji —
    hai nguồn trộn lẫn thoải mái trong cùng một câu hỏi. ``cache_key`` (tuỳ
    chọn) tránh vẽ lại nền cảnh khi gọi liên tiếp cho cùng một câu (video).
    ``t`` là giây tính từ đầu câu, dùng để lia máy + cho nhân vật nhún nhẹ.
    """
    assets = assets or {}
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0

    bg = _BG_CACHE.get(cache_key) if cache_key else None
    if bg is None:
        bg = _build_bg_panel(q, (w, h), prop_spots, assets, art_radius)
        if cache_key:
            _BG_CACHE[cache_key] = bg

    # máy quay lia chậm: phóng to dần bằng cách cắt vùng giữa rồi phóng lại cỡ cũ
    kb_t = max(0.0, t - KB_START) / max(0.001, QUESTION_DURATION - KB_START)
    kb_zoom = 1.0 + KB_ZOOM_MAX * min(1.0, kb_t)
    if kb_zoom > 1.001:
        cw, ch = w / kb_zoom, h / kb_zoom
        cx0, cy0 = (w - cw) / 2, (h - ch) / 2
        panel = bg.resize((w, h), Image.LANCZOS, box=(cx0, cy0, cx0 + cw, cy0 + ch))
    else:
        panel = bg.copy()

    hero_img = assets.get("hinh_chu_de")
    hero_emoji = q.get("emoji")
    if hero_img is not None or hero_emoji:
        scene = q.get("scene", "sky")
        hero_y = int(h * (0.46 if scene in ("grass", "sand") else 0.50))
        hero_max = min(hero_max_cap, int(w * hero_max_ratio[0]), int(h * hero_max_ratio[1]))

        bob_mix = min(1.0, max(0.0, (t - KB_START) / 0.3))
        phase = (abs(hash(_q_seed_text(q))) % 100) / 100 * 2 * math.pi
        bob = math.sin(2 * math.pi * t / BOB_PERIOD + phase) * hero_max * BOB_AMP_RATIO * bob_mix

        sprite = dw.contain_fit(hero_img, hero_max) if hero_img is not None else dw.emoji(hero_emoji, hero_max)
        dw.paste(panel, sprite, (w // 2, int(hero_y + bob)))

    panel.putalpha(_mask_for(w, h, art_radius - 10))

    if scale < 0.999:
        nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
        panel = panel.resize((nw, nh), Image.LANCZOS)
        ox, oy = x0 + (w - nw) // 2, y0 + (h - nh) // 2
        out_box = (ox, oy, ox + nw, oy + nh)
    else:
        out_box = (x0, y0, x1, y1)

    dw.card(base, out_box, radius=art_radius, fill=(255, 255, 255),
            shadow=True, blur=26, offset=(0, 16), alpha=75)
    base.alpha_composite(panel, (out_box[0] + 10, out_box[1] + 10))
    ImageDraw.Draw(base).rounded_rectangle(out_box, radius=art_radius, outline=(255, 255, 255), width=10)
