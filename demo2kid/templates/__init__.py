"""Các template bố cục. Mỗi template lo phần vẽ, phần video/âm thanh dùng chung."""

from . import fill_blank
from . import image_prompt

REGISTRY = {
    "fill_blank": fill_blank,
    "image_prompt": image_prompt,
}


def get(name: str):
    if name not in REGISTRY:
        raise KeyError(f"Không có template {name!r}. Hiện có: {', '.join(REGISTRY)}")
    return REGISTRY[name]
