"""Tự động tìm ảnh động vật THẬT từ Openverse và lắp vào khe ảnh của 1 câu hỏi.

Openverse gom ảnh được cấp phép Creative Commons từ nhiều nguồn (Flickr,
Wikimedia...), tìm qua API công khai — không cần đăng ký / API key. Mặc định
chỉ lấy ảnh cho phép dùng thương mại + chỉnh sửa lại (an toàn cho video công khai).

Ảnh thật không có nền trong suốt như emoji, nên mặc định lắp vào khe
``hinh_nen`` (phủ kín khung, kiểu "cover") thay vì ``hinh_chu_de`` — nhìn tự
nhiên hơn nhiều so với dán một tấm ảnh chữ nhật đè lên nền vẽ tay.

Chạy:
    python tools/fetch_stock_animal.py --deck decks/can-cant.json --q 2 --query "fish swimming underwater"
"""
from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from demo2kid import assets as assetlib  # noqa: E402

OPENVERSE_URL = "https://api.openverse.org/v1/images/"
HEADERS = {"User-Agent": "demo2kid-stock-fetch/1.0 (educational kids video tool)"}


def search(query: str, page_size: int = 10) -> list[dict]:
    params = {
        "q": query,
        "page_size": page_size,
        "license_type": "commercial,modification",  # an toan dung lai / chinh sua
        "extension": "jpg,png",
    }
    resp = requests.get(OPENVERSE_URL, params=params, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    return resp.json().get("results", [])


def pick_best(results: list[dict]) -> dict | None:
    """Ưu tiên ảnh khá lớn và ngang (hợp khung 'cover') hơn ảnh dọc/nhỏ."""
    def score(r: dict) -> tuple:
        w, h = r.get("width") or 0, r.get("height") or 0
        big_enough = w >= 640 and h >= 480
        landscape = w >= h
        return (big_enough, landscape, w * h)

    ranked = sorted(results, key=score, reverse=True)
    return ranked[0] if ranked else None


def download_image(url: str) -> Image.Image:
    resp = requests.get(url, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    return Image.open(io.BytesIO(resp.content)).convert("RGB")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--deck", required=True)
    ap.add_argument("--q", type=int, required=True, help="số thứ tự câu hỏi, tính từ 1")
    ap.add_argument("--query", required=True, help="từ khoá tìm ảnh, vd: 'fish swimming underwater'")
    ap.add_argument("--slot", default="hinh_nen", choices=["hinh_nen", "hinh_chu_de"])
    args = ap.parse_args()

    print(f"Dang tim anh cho: {args.query!r} ...")
    results = search(args.query)
    if not results:
        print("Khong tim thay anh nao phu hop.")
        return

    pick = pick_best(results)
    print(f"Chon: {pick['title']!r}")
    print(f"  Tac gia: {pick['creator']}  |  Giay phep: {(pick['license'] or '').upper()} {pick.get('license_version', '')}")
    print(f"  Kich thuoc: {pick.get('width')}x{pick.get('height')}  |  Nguon: {pick['foreign_landing_url']}")

    img = download_image(pick["url"])

    folder = assetlib.deck_dir(args.deck) / f"cau-{args.q}"
    folder.mkdir(parents=True, exist_ok=True)
    for ext in assetlib.EXTS:  # xoá ảnh cũ cùng khe (khác đuôi) trước khi lưu ảnh mới
        old = folder / f"{args.slot}{ext}"
        if old.exists():
            old.unlink()
    dest = folder / f"{args.slot}.jpg"
    img.save(dest, quality=90)
    print(f"Da luu -> {dest.relative_to(ROOT)}")

    attr = (
        f"{pick['title']}\n"
        f"Tac gia: {pick['creator']}\n"
        f"Giay phep: {(pick['license'] or '').upper()} {pick.get('license_version', '')}\n"
        f"Nguon: {pick['foreign_landing_url']}\n"
    )
    (folder / f"{args.slot}.attribution.txt").write_text(attr, encoding="utf-8")


if __name__ == "__main__":
    main()
