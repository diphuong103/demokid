"""Các mảnh vẽ dùng chung: nền chuyển sắc, thẻ bo góc có đổ bóng, chữ, emoji."""
from __future__ import annotations

from PIL import Image, ImageDraw, ImageFilter

from . import theme
from .theme import C

Box = tuple[int, int, int, int]


def vgradient(size: tuple[int, int], top: tuple, bottom: tuple) -> Image.Image:
    """Nền chuyển sắc dọc, dựng ở chiều cao 1px rồi kéo giãn cho nhanh."""
    w, h = size
    strip = Image.new("RGB", (1, h))
    px = strip.load()
    for y in range(h):
        t = y / max(1, h - 1)
        px[0, y] = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
    return strip.resize((w, h), Image.BILINEAR)


def soft_shadow(
    base: Image.Image,
    box: Box,
    radius: int,
    blur: int = 22,
    offset: tuple[int, int] = (0, 12),
    alpha: int = 70,
) -> None:
    """Vẽ bóng mềm dưới một hình bo góc, ngay lên ``base`` (RGBA).

    Blur chỉ tính trên một lớp nhỏ vừa đủ quanh ``box`` — không phải cả
    canvas — vì GaussianBlur trên toàn khung hình rất tốn (đây từng là
    nguyên nhân chính khiến dựng video chậm: mỗi nút bấm/thẻ đều gọi hàm
    này, có khung hình gọi tới 4-5 lần).
    """
    x0, y0, x1, y1 = box
    pad = blur * 3
    lw, lh = int(x1 - x0 + 2 * pad), int(y1 - y0 + 2 * pad)
    layer = Image.new("RGBA", (lw, lh), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle(
        (pad + offset[0], pad + offset[1], pad + offset[0] + (x1 - x0), pad + offset[1] + (y1 - y0)),
        radius=radius,
        fill=(*C.shadow, alpha),
    )
    layer = layer.filter(ImageFilter.GaussianBlur(blur))

    # alpha_composite không nhận toạ độ âm — tự cắt phần tràn ra ngoài canvas
    px, py = int(x0 - pad), int(y0 - pad)
    src_x, src_y = max(0, -px), max(0, -py)
    dst_x, dst_y = max(0, px), max(0, py)
    copy_w = min(lw - src_x, base.width - dst_x)
    copy_h = min(lh - src_y, base.height - dst_y)
    if copy_w <= 0 or copy_h <= 0:
        return
    cropped = layer.crop((src_x, src_y, src_x + copy_w, src_y + copy_h))
    base.alpha_composite(cropped, (dst_x, dst_y))


def card(
    base: Image.Image,
    box: Box,
    radius: int,
    fill: tuple,
    outline: tuple | None = None,
    width: int = 0,
    shadow: bool = True,
    blur: int = 22,
    offset: tuple[int, int] = (0, 12),
    alpha: int = 70,
) -> None:
    """Thẻ bo góc kèm bóng mềm."""
    if shadow:
        soft_shadow(base, box, radius, blur=blur, offset=offset, alpha=alpha)
    d = ImageDraw.Draw(base)
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def text(
    base: Image.Image,
    xy: tuple[int, int],
    s: str,
    fnt,
    fill: tuple,
    anchor: str = "mm",
    stroke: int = 0,
    stroke_fill: tuple | None = None,
) -> None:
    d = ImageDraw.Draw(base)
    d.text(
        xy, s, font=fnt, fill=fill, anchor=anchor,
        stroke_width=stroke, stroke_fill=stroke_fill,
    )


def measure(s: str, fnt) -> tuple[int, int]:
    """Trả về (rộng, cao) của chuỗi theo phông đã cho."""
    x0, y0, x1, y1 = fnt.getbbox(s)
    return x1 - x0, y1 - y0


def fit_font(s: str, max_width: int, maker, start: int, minimum: int = 24):
    """Thu nhỏ cỡ chữ đến khi chuỗi lọt vào ``max_width``."""
    size = start
    while size > minimum:
        fnt = maker(size)
        if measure(s, fnt)[0] <= max_width:
            return fnt
        size -= 2
    return maker(minimum)


def emoji(ch: str, size: int) -> Image.Image:
    """Vẽ emoji màu ra ảnh RGBA đã cắt sát mép."""
    fnt = theme.emoji_font(size)
    pad = int(size * 0.8)
    img = Image.new("RGBA", (size + pad * 2, size + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((img.width // 2, img.height // 2), ch, font=fnt, embedded_color=True, anchor="mm")
    bbox = img.getbbox()
    return img.crop(bbox) if bbox else img


def paste(base: Image.Image, sprite: Image.Image, center: tuple[int, int]) -> None:
    """Dán ảnh RGBA vào ``base`` theo toạ độ tâm."""
    x = int(center[0] - sprite.width / 2)
    y = int(center[1] - sprite.height / 2)
    base.alpha_composite(sprite, (x, y))


def cover_fit(img: Image.Image, size: tuple[int, int]) -> Image.Image:
    """Co giãn rồi cắt ảnh cho phủ kín khung, giữ tỉ lệ (kiểu CSS background-size: cover)."""
    w, h = size
    sw, sh = img.size
    scale = max(w / sw, h / sh)
    nw, nh = max(1, round(sw * scale)), max(1, round(sh * scale))
    resized = img.resize((nw, nh), Image.LANCZOS)
    x, y = (nw - w) // 2, (nh - h) // 2
    return resized.crop((x, y, x + w, y + h))


def contain_fit(img: Image.Image, max_dim: int) -> Image.Image:
    """Co ảnh sao cho cạnh dài nhất bằng ``max_dim``, giữ tỉ lệ, không cắt."""
    sw, sh = img.size
    scale = max_dim / max(sw, sh)
    nw, nh = max(1, round(sw * scale)), max(1, round(sh * scale))
    return img.resize((nw, nh), Image.LANCZOS)


def circle(base: Image.Image, center: tuple[int, int], r: int, fill: tuple,
           outline: tuple | None = None, width: int = 0) -> None:
    d = ImageDraw.Draw(base)
    cx, cy = center
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill, outline=outline, width=width)
