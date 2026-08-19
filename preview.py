"""Xuất ảnh tĩnh để duyệt bố cục trước khi render cả video.

    python preview.py                      # câu 1, đủ 4 giai đoạn
    python preview.py --q 6                 # xem câu số 6
    python preview.py --all                 # mỗi câu một ảnh ở lúc lộ đáp án
    python preview.py --deck decks/can-cant.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# console Windows mặc định cp1252, không in được tiếng Việt
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from demo2kid import assets as assetlib
from demo2kid import templates
from demo2kid.templates.fill_blank import State

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out" / "preview"

#: 4 mốc thời gian tiêu biểu trong vòng đời một câu hỏi — có ``t`` thật để
#: hiệu ứng "thở" + lia máy chậm hiện đúng như trong video (không phải t=0)
PHASES = {
    "1-hien-cau-hoi": State(show_art=1.0, show_options=0.0, t=0.2),
    "2-hien-lua-chon": State(show_art=1.0, show_options=1.0, t=1.7),
    "3-dem-nguoc": State(show_art=1.0, show_options=1.0, countdown=2.4, countdown_total=3.0, t=3.6),
    "4-lo-dap-an": State(show_art=1.0, show_options=1.0, reveal=0.6, t=5.3),
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--deck", default="decks/can-cant.json")
    ap.add_argument("--q", type=int, default=1, help="số thứ tự câu hỏi, tính từ 1")
    ap.add_argument("--all", action="store_true", help="xuất mọi câu ở lúc lộ đáp án")
    ap.add_argument("--blank", action="store_true",
                    help="xuất khung template rỗng, kèm bản chú thích khe cắm")
    ap.add_argument("--scaffold", action="store_true",
                    help="tạo sẵn thư mục assets/decks/<bo-de>/cau-N/ + README cho bộ đề")
    ap.add_argument("--size", default="9:16", choices=["9:16", "16:9"],
                    help="tỉ lệ khung hình: 9:16 (dọc, mặc định) hoặc 16:9 (ngang)")
    args = ap.parse_args()

    deck = json.loads((ROOT / args.deck).read_text(encoding="utf-8"))
    tpl = templates.get(deck.get("template", "fill_blank"))
    OUT.mkdir(parents=True, exist_ok=True)
    tag = "" if args.size == "9:16" else "-16x9"

    if args.scaffold:
        folder = assetlib.scaffold(args.deck, len(deck["questions"]))
        print(f"  Da tao {folder.relative_to(ROOT)}\\cau-1 .. cau-{len(deck['questions'])}")
        print(f"  Doc {folder.relative_to(ROOT)}\\README.md de biet dat ten file")
        return

    if args.blank:
        n = len(deck["questions"])
        for name, annotate in (("khung-tran", False), ("khung-chu-thich", True)):
            path = OUT / f"{name}{tag}.png"
            tpl.render_blank(total=n, annotate=annotate, size=args.size).save(path)
            print(f"  {path.relative_to(ROOT)}")
    elif args.all:
        for i in range(len(deck["questions"])):
            img = tpl.render(deck, i, PHASES["4-lo-dap-an"], deck_path=args.deck, size=args.size)
            path = OUT / f"cau-{i + 1}{tag}.png"
            img.save(path)
            print(f"  {path.relative_to(ROOT)}")
    else:
        i = max(0, min(len(deck["questions"]) - 1, args.q - 1))
        for name, st in PHASES.items():
            img = tpl.render(deck, i, st, deck_path=args.deck, size=args.size)
            path = OUT / f"cau{i + 1}-{name}{tag}.png"
            img.save(path)
            print(f"  {path.relative_to(ROOT)}")

    print(f"\nXong. Ảnh nằm ở {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
