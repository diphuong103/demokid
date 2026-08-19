"""Template 1 — Điền chỗ trống, chọn 1 trong 2 (bản dựng lại tờ Can / Can't).

Hai tỉ lệ khung hình, MỘT bố cục ý tưởng khác nhau — không phải co giãn:

    9:16 (dọc, TikTok/Shorts)      xếp chồng: hình → câu hỏi → 2 nút → chân trang
    16:9 (ngang, YouTube/lớp học)  chia cột: hình bên trái, câu hỏi+nút+chân trang bên phải

Mọi toạ độ nằm trong :class:`Layout` — các hàm vẽ không tự đoán kích thước,
luôn nhận ``L`` để biết vẽ vào đâu.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from PIL import Image, ImageDraw

from .. import assets as assetlib
from .. import draw as dw
from .. import scenery
from .. import theme
from ..theme import C, OPTION_COLORS
from ..timeline import COUNTDOWN_TOTAL, QUESTION_DURATION, T_OPTIONS, T_REVEAL

#: vị trí tương đối (0..1 theo khung hình) của phụ kiện, tránh nhân vật ở giữa
PROP_SPOTS = [(0.145, 0.200, 96), (0.855, 0.165, 84), (0.098, 0.545, 84), (0.905, 0.495, 88)]


@dataclass
class Layout:
    """Toạ độ tuyệt đối cho một tỉ lệ khung hình cụ thể."""

    w: int
    h: int
    margin: int
    banner: tuple[int, int, int, int]
    art: tuple[int, int, int, int]
    art_radius: int
    content_cx: int   # trục ngang để căn giữa câu hỏi / lựa chọn / chân trang
    content_w: int     # bề rộng khả dụng cho câu hỏi / lựa chọn / chân trang
    q_y: int
    opt_top: int
    opt_h: int
    opt_gap: int
    foot_cy: int
    foot_half_w: int
    timer_r: int
    confetti_zones: list[tuple[int, int, int, int]]
    prop_spots: list[tuple[float, float, int]] = field(default_factory=lambda: list(PROP_SPOTS))

    @property
    def banner_cx(self) -> int:
        return (self.banner[0] + self.banner[2]) // 2

    @property
    def dots_y(self) -> int:
        return self.banner[3] + 50


def _layout_9x16() -> Layout:
    w, h, margin = 1080, 1920, 80
    return Layout(
        w=w, h=h, margin=margin,
        banner=(150, 96, w - 150, 238),
        art=(margin, 342, w - margin, 1102),
        art_radius=56,
        content_cx=w // 2, content_w=w - 2 * margin,
        q_y=1218,
        opt_top=1360, opt_h=178, opt_gap=76,
        foot_cy=1706, foot_half_w=452, timer_r=84,
        confetti_zones=[(12, 62, 330, 1780), (w - 62, w - 12, 330, 1780), (60, w - 60, 1830, 1900)],
    )


def _layout_16x9() -> Layout:
    w, h, margin = 1920, 1080, 64
    art = (margin, 224, 954, h - margin)               # cột trái — 890 x 792
    right_x0, right_x1 = 1018, w - margin                # cột phải — 838 rộng
    return Layout(
        w=w, h=h, margin=margin,
        banner=(560, 34, 1360, 158),
        art=art, art_radius=52,
        content_cx=(right_x0 + right_x1) // 2, content_w=right_x1 - right_x0,
        q_y=372,
        opt_top=486, opt_h=156, opt_gap=36,
        foot_cy=838, foot_half_w=390, timer_r=74,
        # rắc ở 4 góc trống thật sự — tránh khe hẹp giữa cột hình/cột chữ,
        # xếp dày trong khe hẹp trông như lỗi hiển thị chứ không phải trang trí
        confetti_zones=[(20, 520, 14, 196), (1420, w - margin, 14, 196),
                        (16, 50, 240, h - margin), (140, 1800, h - margin + 6, h - 10)],
    )


_LAYOUTS = {
    "9:16": _layout_9x16, "portrait": _layout_9x16,
    "16:9": _layout_16x9, "landscape": _layout_16x9,
}


def get_layout(size: str = "9:16") -> Layout:
    try:
        return _LAYOUTS[size]()
    except KeyError:
        raise KeyError(f"Ti le khung khong ho tro: {size!r}. Dung: 9:16 hoac 16:9") from None


@dataclass
class State:
    """Trạng thái hiển thị của một khung hình."""

    show_art: float = 1.0       # 0..1 tỉ lệ hiện ra của hình + câu hỏi
    show_options: float = 0.0   # 0..1 tỉ lệ hiện ra của hai ô lựa chọn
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
    remaining = max(0.0, T_REVEAL - t)
    reveal = min(1.0, max(0.0, (t - T_REVEAL) / 0.5))
    return State(show_art=show_art, show_options=show_options,
                countdown=remaining, countdown_total=COUNTDOWN_TOTAL, reveal=reveal, t=t)


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - pow(1 - t, 3)


def ease_pop(t: float) -> float:
    """Bật lên hơi quá đà rồi lắc về, tạo cảm giác nảy."""
    t = max(0.0, min(1.0, t))
    if t >= 1:
        return 1.0
    return 1 + 2.70158 * pow(t - 1, 3) + 1.70158 * pow(t - 1, 2)


# ---------------------------------------------------------------- mảnh vẽ
def _dashed_rounded(base, box, radius, colour, width=5, dash=20, gap=15) -> None:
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


def _check(base: Image.Image, center: tuple[int, int], r: float, colour: tuple) -> None:
    """Dấu tích vẽ tay — phông chữ không có sẵn ký tự này."""
    cx, cy = center
    pts = [
        (cx - r * 0.46, cy + r * 0.02),
        (cx - r * 0.12, cy + r * 0.36),
        (cx + r * 0.48, cy - r * 0.36),
    ]
    ImageDraw.Draw(base).line(pts, fill=colour, width=max(4, int(r * 0.26)), joint="curve")


def _ribbon(base: Image.Image, box, text: str) -> None:
    """Băng rôn tím có đuôi hai bên."""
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


def _progress_dots(base: Image.Image, index: int, total: int, L: Layout) -> None:
    gap, r = 38, 13
    span = (total - 1) * gap
    x = L.banner_cx - span // 2
    for i in range(total):
        cx = x + i * gap
        if i == index:
            dw.circle(base, (cx, L.dots_y), r + 3, C.banner)
        elif i < index:
            dw.circle(base, (cx, L.dots_y), r - 2, C.banner)
        else:
            dw.circle(base, (cx, L.dots_y), r - 3, (226, 219, 240))


#: cache NỀN CẢNH (trời/nước/cỏ/cát + phụ kiện + bóng đổ) theo
#: (deck_path, index, art_box) — trong một câu hỏi, phần này không đổi suốt
#: 7.5s. Nhân vật chính KHÔNG nằm trong cache vì nó cần "thở" (nhún nhẹ)
#: mỗi khung — tách riêng để vẫn né được phần vẽ tốn nhất (mây, bong bóng,
#: cỏ...) mà nhân vật vẫn động đậy được.
_BG_CACHE: dict[tuple, Image.Image] = {}
#: mặt nạ bo góc chỉ phụ thuộc kích thước hộp, dùng chung cho mọi câu/khung hình
_MASK_CACHE: dict[tuple, Image.Image] = {}

KB_ZOOM_MAX = 0.05    # máy quay lia chậm, phóng to tối đa 5% trong suốt câu
KB_START = 0.4        # đợi hết hiệu ứng bật lên rồi mới bắt đầu lia
BOB_AMP_RATIO = 0.035  # biên độ "thở" của nhân vật, tính theo % kích thước nhân vật
BOB_PERIOD = 2.3       # giây / một nhịp thở


def _build_bg_panel(q: dict, L: Layout, assets: dict) -> Image.Image:
    """Nền cảnh + phụ kiện + bóng đổ — KHÔNG gồm nhân vật chính."""
    x0, y0, x1, y1 = L.art
    w, h = x1 - x0, y1 - y0
    scene = q.get("scene", "sky")

    if "hinh_nen" in assets:
        panel = dw.cover_fit(assets["hinh_nen"], (w, h)).convert("RGBA")
    else:
        panel = scenery.build(scene, (w, h), seed=abs(hash(q["text"])) % 9999)

    # phụ kiện nhỏ nằm quanh mép trong, không đụng nhân vật ở giữa
    props = q.get("props", [])
    for i, (fx, fy, size) in enumerate(L.prop_spots):
        key = f"phu_kien_{i + 1}"
        if key in assets:
            sprite = dw.contain_fit(assets[key], size)
        elif i < len(props):
            sprite = dw.emoji(props[i], size)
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


def _artwork(base: Image.Image, q: dict, scale: float, L: Layout, t: float = 0.0,
            assets: dict | None = None, cache_key: tuple | None = None) -> None:
    """Khung hình: nền bối cảnh (lia máy chậm) + nhân vật chính (thở nhẹ) + phụ kiện.

    ``assets`` là ảnh thật lấy từ thư mục người dùng (xem demo2kid/assets.py).
    Khe nào không có ảnh thật thì tự vẽ lại bằng hình thuật toán / emoji —
    hai nguồn trộn lẫn thoải mái trong cùng một câu hỏi. ``cache_key`` (tuỳ
    chọn) tránh vẽ lại nền cảnh khi gọi liên tiếp cho cùng một câu (video).
    ``t`` là giây tính từ đầu câu, dùng để lia máy + cho nhân vật nhún nhẹ.
    """
    assets = assets or {}
    x0, y0, x1, y1 = L.art
    w, h = x1 - x0, y1 - y0

    bg = _BG_CACHE.get(cache_key) if cache_key else None
    if bg is None:
        bg = _build_bg_panel(q, L, assets)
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
        hero_max = min(460, int(w * 0.5), int(h * 0.58))

        # thở nhẹ: nhún lên xuống, mỗi câu một nhịp pha khác nhau cho đỡ đều
        bob_mix = min(1.0, max(0.0, (t - KB_START) / 0.3))
        phase = (abs(hash(q["text"])) % 100) / 100 * 2 * math.pi
        bob = math.sin(2 * math.pi * t / BOB_PERIOD + phase) * hero_max * BOB_AMP_RATIO * bob_mix

        sprite = dw.contain_fit(hero_img, hero_max) if hero_img is not None else dw.emoji(hero_emoji, hero_max)
        dw.paste(panel, sprite, (w // 2, int(hero_y + bob)))

    panel.putalpha(_mask_for(w, h, L.art_radius - 10))

    if scale < 0.999:
        nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
        panel = panel.resize((nw, nh), Image.LANCZOS)
        ox, oy = x0 + (w - nw) // 2, y0 + (h - nh) // 2
        box = (ox, oy, ox + nw, oy + nh)
    else:
        box = (x0, y0, x1, y1)

    dw.card(base, box, radius=L.art_radius, fill=(255, 255, 255),
            shadow=True, blur=26, offset=(0, 16), alpha=75)
    base.alpha_composite(panel, (box[0] + 10, box[1] + 10))
    ImageDraw.Draw(base).rounded_rectangle(box, radius=L.art_radius, outline=(255, 255, 255), width=10)


def _question(base: Image.Image, q: dict, reveal: float, L: Layout) -> None:
    """Câu hỏi với ô trống; khi lộ đáp án thì điền chữ vào ô."""
    raw = q["text"]
    before, _, after = raw.partition("___")
    before, after = before.rstrip() + " ", " " + after.lstrip()
    answer = q["answer"]

    def mk_layout(size: int):
        fnt = theme.body_font(size, 700)
        bw = max(dw.measure(o, fnt)[0] for o in q["options"]) + 76
        return fnt, bw, dw.measure(before, fnt)[0] + bw + dw.measure(after, fnt)[0]

    size = 78
    while size > 34:
        fnt, box_w, total = mk_layout(size)
        if total <= L.content_w:
            break
        size -= 2

    box_h = int(size * 1.42)
    x = L.content_cx - total // 2
    cy = L.q_y

    dw.text(base, (x, cy), before, fnt, C.ink, anchor="lm")
    x += dw.measure(before, fnt)[0]

    box = (x, cy - box_h // 2, x + box_w, cy + box_h // 2)
    if reveal > 0.02:
        dw.card(base, box, radius=20, fill=(226, 248, 236), shadow=False)
        _dashed_rounded(base, box, 20, C.green, width=5)
        pop = ease_pop(min(1.0, reveal * 2.2))
        af = theme.body_font(max(10, int(size * pop)), 700)
        dw.text(base, ((box[0] + box[2]) // 2, cy), answer, af, C.green_dark)
    else:
        dw.card(base, box, radius=20, fill=(255, 255, 255), shadow=False)
        _dashed_rounded(base, box, 20, C.pink, width=5)

    x += box_w
    dw.text(base, (x, cy), after, fnt, C.ink, anchor="lm")


def _option_button(base: Image.Image, box, label: str, colours, state: str, scale: float) -> None:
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

    fnt = dw.fit_font(label, (x1 - x0) - 70, lambda s: theme.body_font(s, 700), 74, 30)
    dw.text(base, ((x0 + x1) // 2, (y0 + y1) // 2 - 4), label, fnt, (255, 255, 255))

    if state == "correct":
        badge = (x1 - 22, y0 - 4)
        dw.circle(base, badge, 36, (255, 255, 255))
        dw.circle(base, badge, 29, C.green)
        _check(base, badge, 29, (255, 255, 255))


def _sparkle_burst(base: Image.Image, center: tuple[float, float], reveal: float, seed: int) -> None:
    """Vài ngôi sao bung ra quanh đáp án đúng, đúng nhịp 0.5s lúc lộ ra rồi tự tan."""
    amt = math.sin(min(1.0, max(0.0, reveal)) * math.pi)  # 0 -> 1 -> 0, đỉnh giữa quãng bung
    if amt <= 0.03:
        return
    rng = random.Random(seed)
    cx, cy = center
    dist = 78 * ease_out(min(1.0, reveal * 1.6))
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


def _options(base: Image.Image, q: dict, st: State, L: Layout) -> None:
    opts = q["options"]
    n = len(opts)
    bw = (L.content_w - L.opt_gap * (n - 1)) // n
    x = L.content_cx - (bw * n + L.opt_gap * (n - 1)) // 2

    for i, label in enumerate(opts):
        appear = ease_pop(min(1.0, max(0.0, st.show_options * 1.4 - i * 0.18)))
        if appear <= 0.01:
            x += bw + L.opt_gap
            continue
        state, scale = "normal", appear
        if st.reveal > 0.05:
            if label == q["answer"]:
                state = "correct"
                scale = 1.0 + 0.06 * math.sin(min(1.0, st.reveal * 3) * math.pi)
            else:
                state = "wrong"
        box = (x, L.opt_top, x + bw, L.opt_top + L.opt_h)
        _option_button(base, box, label, OPTION_COLORS[i % len(OPTION_COLORS)], state, scale)
        if state == "correct":
            _sparkle_burst(base, (box[2] - 22, box[1] - 4), st.reveal, abs(hash(q["text"])) % 9999)
        x += bw + L.opt_gap


def _timer(base: Image.Image, remaining: float, total: float, L: Layout) -> None:
    """Vòng tròn đếm ngược ở chân trang."""
    cx, cy = L.content_cx, L.foot_cy
    frac = max(0.0, min(1.0, remaining / max(0.001, total)))
    dw.circle(base, (cx, cy), L.timer_r + 9, (255, 255, 255))
    dw.circle(base, (cx, cy), L.timer_r, (241, 236, 250))

    colour = C.banner if frac > 0.34 else C.pink
    r = L.timer_r
    ImageDraw.Draw(base).arc(
        (cx - r + 10, cy - r + 10, cx + r - 10, cy + r - 10),
        -90, -90 + 360 * frac, fill=colour, width=18,
    )
    n = max(1, math.ceil(remaining - 0.001)) if remaining > 0.05 else 1
    beat = 1.0 + 0.14 * (1 - (remaining % 1.0))
    dw.text(base, (cx, cy - 2), str(n), theme.title_font(int(68 * beat)), colour)


def _speech_bar(base: Image.Image, q: dict, reveal: float, L: Layout) -> None:
    """Thanh đọc lại nguyên câu đúng — đây là lúc trẻ nghe được mẫu câu hoàn chỉnh."""
    sentence = q["text"].replace("___", q["answer"])
    appear = ease_out(min(1.0, reveal * 1.8))
    if appear <= 0.02:
        return

    cx, cy = L.content_cx, L.foot_cy
    half_w, half_h = int(L.foot_half_w * appear), int(74 * appear)
    box = (cx - half_w, cy - half_h, cx + half_w, cy + half_h)
    dw.card(base, box, radius=int(half_h), fill=(255, 255, 255),
            shadow=True, blur=20, offset=(0, 10), alpha=55)
    ImageDraw.Draw(base).rounded_rectangle(box, radius=int(half_h), outline=C.green, width=5)

    if appear < 0.85:
        return
    icon = dw.emoji("🔊", 56)
    dw.paste(base, icon, (cx - half_w + 74, cy))
    fnt = dw.fit_font(sentence, 2 * half_w - 190, lambda s: theme.body_font(s, 600), 56, 22)
    dw.text(base, (cx + 40, cy - 4), sentence, fnt, C.ink)


def _background(seed: int, L: Layout) -> Image.Image:
    """Nền kem ấm rắc confetti mờ — nhẹ tay để không tranh chỗ với nội dung."""
    base = dw.vgradient((L.w, L.h), C.cream_top, C.cream_bot).convert("RGBA")
    d = ImageDraw.Draw(base)
    rng = random.Random(seed or 7)
    tints = [(255, 205, 168, 58), (186, 220, 255, 58), (214, 198, 246, 55), (255, 232, 160, 62)]
    for _ in range(22):
        xa, xb, ya, yb = rng.choice(L.confetti_zones)
        x, y = rng.randint(xa, xb), rng.randint(ya, yb)
        r = rng.randint(6, 14)
        d.ellipse((x - r, y - r, x + r, y + r), fill=rng.choice(tints))
    return base


# ---------------------------------------------------------------- khung trần
def _slot_boxes(total: int, L: Layout) -> list[tuple[str, tuple[int, int, int, int]]]:
    """Toạ độ và tên của từng khe cắm nội dung."""
    ax0, ay0, ax1, ay1 = L.art
    aw, ah = ax1 - ax0, ay1 - ay0

    gap, r = 38, 13
    span = (total - 1) * gap
    dots = (L.banner_cx - span // 2 - 22, L.dots_y - 24, L.banner_cx + span // 2 + 22, L.dots_y + 24)

    hero_cx, hero_cy = ax0 + aw // 2, ay0 + int(ah * 0.50)
    hero_r = min(215, int(aw * 0.27), int(ah * 0.31))
    hero = (hero_cx - hero_r, hero_cy - hero_r, hero_cx + hero_r, hero_cy + hero_r)

    n = 2
    bw = (L.content_w - L.opt_gap * (n - 1)) // n
    bx = L.content_cx - (bw * n + L.opt_gap * (n - 1)) // 2

    slots = [
        ("Tiêu đề bộ đề  ·  JSON: title", L.banner),
        ("Chấm tiến độ · tự theo số câu", dots),
        ("hinh_nen.png", (ax0, ay0, ax1, ay1)),
        ("hinh_chu_de.png", hero),
        ("Câu hỏi  ·  JSON: text", (L.content_cx - L.content_w // 2, L.q_y - 62, L.content_cx + L.content_w // 2, L.q_y + 62)),
        ("Ô trống → điền đáp án  ·  JSON: answer",
         (L.content_cx - 120, L.q_y - 56, L.content_cx + 120, L.q_y + 56)),
        ("Lựa chọn 1  ·  JSON: options[0]", (bx, L.opt_top, bx + bw, L.opt_top + L.opt_h)),
        ("Lựa chọn 2  ·  JSON: options[1]",
         (bx + bw + L.opt_gap, L.opt_top, bx + 2 * bw + L.opt_gap, L.opt_top + L.opt_h)),
        ("Đồng hồ đếm ngược / thanh đọc câu",
         (L.content_cx - L.foot_half_w, L.foot_cy - 76, L.content_cx + L.foot_half_w, L.foot_cy + 76)),
    ]
    for i, (fx, fy, size) in enumerate(L.prop_spots):
        cx, cy = ax0 + int(aw * fx), ay0 + int(ah * fy)
        half = size // 2 + 6
        slots.append((f"phu_kien_{i + 1}.png", (cx - half, cy - half, cx + half, cy + half)))
    return slots


def _label_chip(base: Image.Image, box, text: str, colour: tuple, L: Layout) -> None:
    """Nhãn nhỏ dán cạnh mỗi khe cắm."""
    fnt = theme.ui_font(23, bold=True)
    tw, th = dw.measure(text, fnt)
    pad_x, pad_y = 14, 9
    cw, ch = tw + pad_x * 2, th + pad_y * 2

    x = max(6, min(L.w - cw - 6, box[0]))
    y = box[1] - ch - 6
    if y < 6:
        y = min(L.h - ch - 6, box[3] + 6)

    d = ImageDraw.Draw(base)
    d.rounded_rectangle((x, y, x + cw, y + ch), radius=9, fill=colour)
    d.text((x + pad_x, y + pad_y - 2), text, font=fnt, fill=(255, 255, 255))


def render_blank(total: int = 6, annotate: bool = False, size: str = "9:16") -> Image.Image:
    """Khung template rỗng — chỉ có phần cố định, mọi khe cắm để trống.

    ``annotate`` bật thì vẽ thêm viền và nhãn cho từng khe. ``size`` chọn tỉ lệ
    khung hình: ``"9:16"`` (dọc) hoặc ``"16:9"`` (ngang).
    """
    L = get_layout(size)
    base = _background(0, L)

    # băng rôn rỗng
    x0, y0, x1, y1 = L.banner
    mid = (y0 + y1) // 2
    d = ImageDraw.Draw(base)
    for sx, direction in ((x0 + 12, -1), (x1 - 12, 1)):
        d.polygon([(sx, y0 + 16), (sx + direction * 46, mid), (sx, y1 - 16)], fill=C.banner_dark)
    dw.card(base, L.banner, radius=34, fill=C.banner, shadow=True, blur=16, offset=(0, 8), alpha=60)

    # chấm tiến độ, chưa tô câu nào
    gap, r = 38, 13
    span = (total - 1) * gap
    for i in range(total):
        dw.circle(base, (L.banner_cx - span // 2 + i * gap, L.dots_y), r - 3, (226, 219, 240))

    # khung hình rỗng
    ax0, ay0, ax1, ay1 = L.art
    dw.card(base, L.art, radius=L.art_radius, fill=(255, 255, 255),
            shadow=True, blur=26, offset=(0, 16), alpha=75)
    inner = (ax0 + 10, ay0 + 10, ax1 - 10, ay1 - 10)
    d.rounded_rectangle(inner, radius=L.art_radius - 10, fill=(244, 241, 249))
    d.rounded_rectangle(L.art, radius=L.art_radius, outline=(255, 255, 255), width=10)

    # dòng câu hỏi rỗng + ô trống
    half = L.content_w // 2
    for lx0, lx1 in ((L.content_cx - half + 30, L.content_cx - 130), (L.content_cx + 130, L.content_cx + half - 30)):
        d.rounded_rectangle((lx0, L.q_y - 16, lx1, L.q_y + 16), radius=16, fill=(232, 227, 240))
    blank = (L.content_cx - 120, L.q_y - 56, L.content_cx + 120, L.q_y + 56)
    dw.card(base, blank, radius=20, fill=(255, 255, 255), shadow=False)
    _dashed_rounded(base, blank, 20, C.pink, width=5)

    # hai nút rỗng
    n = 2
    bw = (L.content_w - L.opt_gap * (n - 1)) // n
    bx = L.content_cx - (bw * n + L.opt_gap * (n - 1)) // 2
    for i in range(n):
        x = bx + i * (bw + L.opt_gap)
        _option_button(base, (x, L.opt_top, x + bw, L.opt_top + L.opt_h), "",
                       OPTION_COLORS[i % len(OPTION_COLORS)], "normal", 1.0)

    # vòng đồng hồ rỗng
    cx, cy = L.content_cx, L.foot_cy
    dw.circle(base, (cx, cy), L.timer_r + 9, (255, 255, 255))
    dw.circle(base, (cx, cy), L.timer_r, (241, 236, 250))

    if annotate:
        overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
        palette = [(226, 84, 128), (58, 150, 214), (72, 176, 122), (168, 122, 214)]
        for i, (name, box) in enumerate(_slot_boxes(total, L)):
            colour = palette[i % len(palette)]
            _dashed_rounded(overlay, box, 14, (*colour, 255), width=3, dash=14, gap=10)
            _label_chip(overlay, box, name, colour, L)
        base.alpha_composite(overlay)

    return base.convert("RGB")


def render(deck: dict, index: int, st: State, deck_path: str | None = None, size: str = "9:16") -> Image.Image:
    """Dựng một khung hình hoàn chỉnh cho câu hỏi thứ ``index``.

    ``deck_path`` (đường dẫn tới file JSON của bộ đề) dùng để tìm thư mục
    ảnh người dùng ở ``assets/decks/<ten-bo-de>/cau-N/``. Bỏ trống thì mọi
    khe hình đều tự vẽ bằng thuật toán / emoji. ``size`` chọn tỉ lệ khung
    hình: ``"9:16"`` (dọc, mặc định) hoặc ``"16:9"`` (ngang).
    """
    L = get_layout(size)
    q = deck["questions"][index]
    base = _background(index, L)
    art_assets = assetlib.load(deck_path, index, q)

    _ribbon(base, L.banner, deck.get("title", "Quiz Time"))
    _progress_dots(base, index, len(deck["questions"]), L)
    cache_key = (deck_path, index, L.art) if deck_path else None
    _artwork(base, q, min(1.0, 0.86 + 0.14 * ease_pop(st.show_art)), L, st.t, art_assets, cache_key)

    if st.show_art > 0.35:
        _question(base, q, st.reveal, L)
    if st.show_options > 0.01:
        _options(base, q, st, L)

    if st.reveal > 0.02:
        _speech_bar(base, q, st.reveal, L)
    elif st.countdown is not None:
        _timer(base, st.countdown, st.countdown_total, L)

    return base.convert("RGB")
