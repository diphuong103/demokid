"""Template 2 — "Đây là con gì?": hình to làm đề bài, 4 chữ để chọn.

Ngược vai trò với Template 1 (fill_blank): ở đó hình chỉ minh hoạ cho một
câu có chỗ trống; ở đây hình LÀ đề bài, câu chữ chỉ là dòng dẫn ngắn
("What is this?") và bốn lựa chọn xếp lưới 2×2 thay vì một hàng ngang.

    9:16 (dọc)   băng rôn → dòng dẫn ngắn → hình to → lưới 2×2 → chân trang
    16:9 (ngang) băng rôn → chia cột: hình bên trái, dòng dẫn+lưới+chân bên phải

Mọi mảnh vẽ dùng chung (băng rôn, nút bấm, khung minh hoạ, đồng hồ, sparkle...)
nằm ở ``demo2kid/widgets.py`` — file này chỉ có phần bố cục + lưới riêng.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from PIL import Image, ImageDraw

from ... import assets as assetlib
from ... import draw as dw
from ... import theme
from ... import widgets as w
from ...theme import C, OPTION_COLORS
from ...widgets import State, state_at

DEFAULT_PROMPT = "What is this?"

#: vị trí tương đối (0..1 theo khung hình) của phụ kiện quanh mép
PROP_SPOTS = [(0.130, 0.155, 90), (0.870, 0.130, 78), (0.095, 0.845, 78), (0.905, 0.860, 84)]


@dataclass
class Layout:
    """Toạ độ tuyệt đối cho một tỉ lệ khung hình cụ thể."""

    w: int
    h: int
    margin: int
    banner: tuple[int, int, int, int]
    prompt_y: int
    art: tuple[int, int, int, int]
    art_radius: int
    content_cx: int
    content_w: int
    opt_top: int
    opt_row_h: int
    opt_row_gap: int
    opt_col_gap: int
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
    w_, h_, margin = 1080, 1920, 80
    return Layout(
        w=w_, h=h_, margin=margin,
        banner=(150, 96, w_ - 150, 238),
        prompt_y=356,
        art=(margin, 378, w_ - margin, 1268),
        art_radius=56,
        content_cx=w_ // 2, content_w=w_ - 2 * margin,
        opt_top=1310, opt_row_h=168, opt_row_gap=26, opt_col_gap=30,
        foot_cy=1810, foot_half_w=452, timer_r=84,
        confetti_zones=[(12, 62, 300, 1860), (w_ - 62, w_ - 12, 300, 1860)],
    )


def _layout_16x9() -> Layout:
    w_, h_, margin = 1920, 1080, 64
    art = (margin, 224, 1096, h_ - margin)            # cột trái — 1032 x 792
    right_x0, right_x1 = 1160, w_ - margin              # cột phải — 696 rộng
    return Layout(
        w=w_, h=h_, margin=margin,
        banner=(560, 34, 1360, 158),
        prompt_y=300,
        art=art, art_radius=52,
        content_cx=(right_x0 + right_x1) // 2, content_w=right_x1 - right_x0,
        opt_top=400, opt_row_h=150, opt_row_gap=26, opt_col_gap=28,
        foot_cy=880, foot_half_w=320, timer_r=70,
        # góc trống thật sự — né khe hẹp giữa cột hình/cột chữ (bài học từ Template 1)
        confetti_zones=[(20, 500, 14, 196), (1600, w_ - margin, 14, 196),
                        (16, 50, 240, h_ - margin), (140, 1800, h_ - margin + 6, h_ - 10)],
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


# ---------------------------------------------------------------- lời đọc
def question_prompt(q: dict) -> str:
    """Câu để đọc lúc bắt đầu — chính là dòng dẫn hiển thị trên khung hình."""
    return q.get("prompt", DEFAULT_PROMPT)


def answer_sentence(q: dict) -> str:
    """Câu hoàn chỉnh để đọc lại lúc lộ đáp án — "It's a/an {đáp án}."."""
    custom = q.get("answer_sentence")
    if custom:
        return custom
    answer = q["answer"]
    article = "an" if answer[:1].lower() in "aeiou" else "a"
    return f"It's {article} {answer}."


def _qseed(q: dict) -> int:
    return abs(hash(question_prompt(q) + "".join(q.get("options", [])) + str(q.get("answer", "")))) % 9999


# ---------------------------------------------------------------- mảnh vẽ riêng của template này
def _prompt_line(base: Image.Image, q: dict, L: Layout) -> None:
    text = question_prompt(q)
    fnt = dw.fit_font(text, L.content_w - 40, lambda s: theme.body_font(s, 700), 56, 30)
    dw.text(base, (L.content_cx, L.prompt_y), text, fnt, C.ink)


def _options_grid(base: Image.Image, q: dict, st: State, L: Layout) -> None:
    """Bốn lựa chọn xếp lưới 2×2 — khác hẳn hàng ngang của Template 1."""
    opts = q["options"]
    cols = 2
    col_w = (L.content_w - L.opt_col_gap * (cols - 1)) // cols
    x0 = L.content_cx - (col_w * cols + L.opt_col_gap * (cols - 1)) // 2
    seed = _qseed(q)

    for i, label in enumerate(opts):
        r, c = divmod(i, cols)
        x = x0 + c * (col_w + L.opt_col_gap)
        y = L.opt_top + r * (L.opt_row_h + L.opt_row_gap)

        appear = w.ease_pop(min(1.0, max(0.0, st.show_options * 1.6 - i * 0.10)))
        if appear <= 0.01:
            continue
        state, scale = "normal", appear
        if st.reveal > 0.05:
            if label == q["answer"]:
                state = "correct"
                scale = 1.0 + 0.06 * math.sin(min(1.0, st.reveal * 3) * math.pi)
            else:
                state = "wrong"

        box = (x, y, x + col_w, y + L.opt_row_h)
        w.option_button(base, box, label, OPTION_COLORS[i % len(OPTION_COLORS)], state, scale)
        if state == "correct":
            w.sparkle_burst(base, (box[2] - 20, box[1] - 2), st.reveal, seed, max_dist=42)


# ---------------------------------------------------------------- khung trần
def _slot_boxes(total: int, L: Layout) -> list[tuple[str, tuple[int, int, int, int]]]:
    ax0, ay0, ax1, ay1 = L.art
    aw, ah = ax1 - ax0, ay1 - ay0

    gap, r = 38, 13
    span = (total - 1) * gap
    dots = (L.banner_cx - span // 2 - 22, L.dots_y - 24, L.banner_cx + span // 2 + 22, L.dots_y + 24)

    hero_cx, hero_cy = ax0 + aw // 2, ay0 + int(ah * 0.50)
    hero_r = min(215, int(aw * 0.27), int(ah * 0.31))
    hero = (hero_cx - hero_r, hero_cy - hero_r, hero_cx + hero_r, hero_cy + hero_r)

    cols = 2
    col_w = (L.content_w - L.opt_col_gap * (cols - 1)) // cols
    x0 = L.content_cx - (col_w * cols + L.opt_col_gap * (cols - 1)) // 2

    slots = [
        ("Tiêu đề bộ đề  ·  JSON: title", L.banner),
        ("Chấm tiến độ · tự theo số câu", dots),
        ("Dòng dẫn  ·  JSON: prompt (tuỳ chọn)", (L.content_cx - L.content_w // 2, L.prompt_y - 40, L.content_cx + L.content_w // 2, L.prompt_y + 40)),
        ("hinh_nen.png", (ax0, ay0, ax1, ay1)),
        ("hinh_chu_de.png", hero),
    ]
    for i in range(4):
        r, c = divmod(i, cols)
        x = x0 + c * (col_w + L.opt_col_gap)
        y = L.opt_top + r * (L.opt_row_h + L.opt_row_gap)
        slots.append((f"Lựa chọn {i + 1}  ·  JSON: options[{i}]", (x, y, x + col_w, y + L.opt_row_h)))
    slots.append((
        "Đồng hồ đếm ngược / thanh đọc câu",
        (L.content_cx - L.foot_half_w, L.foot_cy - 76, L.content_cx + L.foot_half_w, L.foot_cy + 76),
    ))
    for i, (fx, fy, size) in enumerate(L.prop_spots):
        cx, cy = ax0 + int(aw * fx), ay0 + int(ah * fy)
        half = size // 2 + 6
        slots.append((f"phu_kien_{i + 1}.png", (cx - half, cy - half, cx + half, cy + half)))
    return slots


def _label_chip(base: Image.Image, box, text: str, colour: tuple, L: Layout) -> None:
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
    """Khung template rỗng — chỉ có phần cố định, mọi khe cắm để trống."""
    L = get_layout(size)
    base = w.background((L.w, L.h), L.confetti_zones, 0)

    x0, y0, x1, y1 = L.banner
    mid = (y0 + y1) // 2
    d = ImageDraw.Draw(base)
    for sx, direction in ((x0 + 12, -1), (x1 - 12, 1)):
        d.polygon([(sx, y0 + 16), (sx + direction * 46, mid), (sx, y1 - 16)], fill=C.banner_dark)
    dw.card(base, L.banner, radius=34, fill=C.banner, shadow=True, blur=16, offset=(0, 8), alpha=60)

    gap, r = 38, 13
    span = (total - 1) * gap
    for i in range(total):
        dw.circle(base, (L.banner_cx - span // 2 + i * gap, L.dots_y), r - 3, (226, 219, 240))

    # dòng dẫn rỗng
    d.rounded_rectangle((L.content_cx - 220, L.prompt_y - 20, L.content_cx + 220, L.prompt_y + 20),
                        radius=16, fill=(232, 227, 240))

    ax0, ay0, ax1, ay1 = L.art
    dw.card(base, L.art, radius=L.art_radius, fill=(255, 255, 255),
            shadow=True, blur=26, offset=(0, 16), alpha=75)
    inner = (ax0 + 10, ay0 + 10, ax1 - 10, ay1 - 10)
    d.rounded_rectangle(inner, radius=L.art_radius - 10, fill=(244, 241, 249))
    d.rounded_rectangle(L.art, radius=L.art_radius, outline=(255, 255, 255), width=10)

    cols = 2
    col_w = (L.content_w - L.opt_col_gap * (cols - 1)) // cols
    x_start = L.content_cx - (col_w * cols + L.opt_col_gap * (cols - 1)) // 2
    for i in range(4):
        r, c = divmod(i, cols)
        x = x_start + c * (col_w + L.opt_col_gap)
        y = L.opt_top + r * (L.opt_row_h + L.opt_row_gap)
        w.option_button(base, (x, y, x + col_w, y + L.opt_row_h), "",
                       OPTION_COLORS[i % len(OPTION_COLORS)], "normal", 1.0)

    cx, cy = L.content_cx, L.foot_cy
    dw.circle(base, (cx, cy), L.timer_r + 9, (255, 255, 255))
    dw.circle(base, (cx, cy), L.timer_r, (241, 236, 250))

    if annotate:
        overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
        palette = [(226, 84, 128), (58, 150, 214), (72, 176, 122), (168, 122, 214)]
        for i, (name, box) in enumerate(_slot_boxes(total, L)):
            colour = palette[i % len(palette)]
            w.dashed_rounded(overlay, box, 14, (*colour, 255), width=3, dash=14, gap=10)
            _label_chip(overlay, box, name, colour, L)
        base.alpha_composite(overlay)

    return base.convert("RGB")


def render(deck: dict, index: int, st: State, deck_path: str | None = None, size: str = "9:16") -> Image.Image:
    """Dựng một khung hình hoàn chỉnh cho câu hỏi thứ ``index``."""
    L = get_layout(size)
    q = deck["questions"][index]
    base = w.background((L.w, L.h), L.confetti_zones, index)
    art_assets = assetlib.load(deck_path, index, q)

    w.ribbon(base, L.banner, deck.get("title", "Quiz Time"))
    w.progress_dots(base, index, len(deck["questions"]), L.banner_cx, L.dots_y)

    if st.show_art > 0.2:
        _prompt_line(base, q, L)

    cache_key = (deck_path, index, L.art) if deck_path else None
    art_scale = min(1.0, 0.86 + 0.14 * w.ease_pop(st.show_art))
    w.artwork(base, q, art_scale, L.art, L.art_radius, L.prop_spots, st.t, art_assets, cache_key,
              hero_max_ratio=(0.56, 0.56), hero_max_cap=520)

    if st.show_options > 0.01:
        _options_grid(base, q, st, L)

    if st.reveal > 0.02:
        w.speech_bar(base, answer_sentence(q), st.reveal, (L.content_cx, L.foot_cy), L.foot_half_w)
    elif st.countdown is not None:
        w.timer_ring(base, st.countdown, st.countdown_total, (L.content_cx, L.foot_cy), L.timer_r)

    return base.convert("RGB")
