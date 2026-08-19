"""Template 1 — Điền chỗ trống, chọn 1 trong 2 (bản dựng lại tờ Can / Can't).

Hai tỉ lệ khung hình, MỘT bố cục ý tưởng khác nhau — không phải co giãn:

    9:16 (dọc, TikTok/Shorts)      xếp chồng: hình → câu hỏi → 2 nút → chân trang
    16:9 (ngang, YouTube/lớp học)  chia cột: hình bên trái, câu hỏi+nút+chân trang bên phải

Mọi toạ độ nằm trong :class:`Layout` — các hàm vẽ không tự đoán kích thước,
luôn nhận toạ độ cụ thể để biết vẽ vào đâu. Phần mảnh vẽ dùng chung với các
template khác (băng rôn, nút bấm, đồng hồ, khung minh hoạ...) nằm ở
``demo2kid/widgets.py``.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from PIL import Image, ImageDraw

from .. import assets as assetlib
from .. import draw as dw
from .. import theme
from .. import widgets as w
from ..theme import C, OPTION_COLORS
from ..timeline import COUNTDOWN_TOTAL, T_OPTIONS, T_REVEAL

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
    w_, h_, margin = 1080, 1920, 80
    return Layout(
        w=w_, h=h_, margin=margin,
        banner=(150, 96, w_ - 150, 238),
        art=(margin, 342, w_ - margin, 1102),
        art_radius=56,
        content_cx=w_ // 2, content_w=w_ - 2 * margin,
        q_y=1218,
        opt_top=1360, opt_h=178, opt_gap=76,
        foot_cy=1706, foot_half_w=452, timer_r=84,
        confetti_zones=[(12, 62, 330, 1780), (w_ - 62, w_ - 12, 330, 1780), (60, w_ - 60, 1830, 1900)],
    )


def _layout_16x9() -> Layout:
    w_, h_, margin = 1920, 1080, 64
    art = (margin, 224, 954, h_ - margin)               # cột trái — 890 x 792
    right_x0, right_x1 = 1018, w_ - margin                # cột phải — 838 rộng
    return Layout(
        w=w_, h=h_, margin=margin,
        banner=(560, 34, 1360, 158),
        art=art, art_radius=52,
        content_cx=(right_x0 + right_x1) // 2, content_w=right_x1 - right_x0,
        q_y=372,
        opt_top=486, opt_h=156, opt_gap=36,
        foot_cy=838, foot_half_w=390, timer_r=74,
        # rắc ở 4 góc trống thật sự — tránh khe hẹp giữa cột hình/cột chữ,
        # xếp dày trong khe hẹp trông như lỗi hiển thị chứ không phải trang trí
        confetti_zones=[(20, 520, 14, 196), (1420, w_ - margin, 14, 196),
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


# ---------------------------------------------------------------- lời đọc
def question_prompt(q: dict) -> str:
    """Câu để đọc lúc bắt đầu — chỗ trống ``___`` thay bằng khoảng nghỉ ngắn."""
    return q["text"].replace("___", "...")


def answer_sentence(q: dict) -> str:
    """Câu hoàn chỉnh để đọc lại lúc lộ đáp án."""
    return q["text"].replace("___", q["answer"])


# ---------------------------------------------------------------- mảnh vẽ riêng của template này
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
        w.dashed_rounded(base, box, 20, C.green, width=5)
        pop = w.ease_pop(min(1.0, reveal * 2.2))
        af = theme.body_font(max(10, int(size * pop)), 700)
        dw.text(base, ((box[0] + box[2]) // 2, cy), answer, af, C.green_dark)
    else:
        dw.card(base, box, radius=20, fill=(255, 255, 255), shadow=False)
        w.dashed_rounded(base, box, 20, C.pink, width=5)

    x += box_w
    dw.text(base, (x, cy), after, fnt, C.ink, anchor="lm")


def _options(base: Image.Image, q: dict, st: State, L: Layout) -> None:
    opts = q["options"]
    n = len(opts)
    bw = (L.content_w - L.opt_gap * (n - 1)) // n
    x = L.content_cx - (bw * n + L.opt_gap * (n - 1)) // 2

    for i, label in enumerate(opts):
        appear = w.ease_pop(min(1.0, max(0.0, st.show_options * 1.4 - i * 0.18)))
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
        w.option_button(base, box, label, OPTION_COLORS[i % len(OPTION_COLORS)], state, scale)
        if state == "correct":
            w.sparkle_burst(base, (box[2] - 22, box[1] - 4), st.reveal, abs(hash(q["text"])) % 9999)
        x += bw + L.opt_gap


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
    base = w.background((L.w, L.h), L.confetti_zones, 0)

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
    w.dashed_rounded(base, blank, 20, C.pink, width=5)

    # hai nút rỗng
    n = 2
    bw = (L.content_w - L.opt_gap * (n - 1)) // n
    bx = L.content_cx - (bw * n + L.opt_gap * (n - 1)) // 2
    for i in range(n):
        x = bx + i * (bw + L.opt_gap)
        w.option_button(base, (x, L.opt_top, x + bw, L.opt_top + L.opt_h), "",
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
            w.dashed_rounded(overlay, box, 14, (*colour, 255), width=3, dash=14, gap=10)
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
    base = w.background((L.w, L.h), L.confetti_zones, index)
    art_assets = assetlib.load(deck_path, index, q)

    w.ribbon(base, L.banner, deck.get("title", "Quiz Time"))
    w.progress_dots(base, index, len(deck["questions"]), L.banner_cx, L.dots_y)
    cache_key = (deck_path, index, L.art) if deck_path else None
    art_scale = min(1.0, 0.86 + 0.14 * w.ease_pop(st.show_art))
    w.artwork(base, q, art_scale, L.art, L.art_radius, L.prop_spots, st.t, art_assets, cache_key)

    if st.show_art > 0.35:
        _question(base, q, st.reveal, L)
    if st.show_options > 0.01:
        _options(base, q, st, L)

    if st.reveal > 0.02:
        w.speech_bar(base, answer_sentence(q), st.reveal, (L.content_cx, L.foot_cy), L.foot_half_w)
    elif st.countdown is not None:
        w.timer_ring(base, st.countdown, st.countdown_total, (L.content_cx, L.foot_cy), L.timer_r)

    return base.convert("RGB")
