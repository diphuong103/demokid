"""Sinh bộ đề can/can't cỡ lớn từ một bảng "con vật x khả năng".

Ý tưởng: thay vì gõ tay từng câu JSON (dễ sai, khó cân bằng can/can't),
khai báo mỗi con vật kèm 3-4 khả năng đúng/sai có thật, rồi script tự:
  - ghép câu "A/An {animal} ___ {ability}." với mạo từ a/an đúng ngữ pháp
  - chọn bối cảnh (sky/water/grass/sand) và phụ kiện theo khả năng
  - xáo bài để 2 câu liền nhau không cùng một con vật (đỡ nhàm)
  - in thống kê để tự kiểm tra cân bằng can/can't trước khi render video

Chạy:  python tools/gen_animal_can_cant.py
Ra:    decks/animal-facts-80.json
"""
from __future__ import annotations

import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "decks" / "animal-facts-80.json"

# bối cảnh + phụ kiện theo từng khả năng — tái dùng đúng 4 bối cảnh đã có
# trong scenery.py (sky/water/grass/sand), không cần vẽ thêm loại nền mới
ABILITY_SCENE = {
    "fly": "sky", "swim": "water", "jump": "grass", "run": "grass",
    "climb": "grass", "dig": "sand", "walk": "sand",
}
PROP_POOL = {
    "sky": ["☁️", "⭐", "🌈", "☀️", "💙", "✨"],
    "water": ["🫧", "🐚", "💙", "⭐", "💦", "🌊"],
    "grass": ["🌸", "🦋", "⭐", "💚", "🌼", "🍀"],
    "sand": ["🌵", "🪨", "⭐", "🧡", "🐚", "☀️"],
}

# (emoji, ten, [(kha_nang, dung_hay_sai), ...]) — moi su that deu la that,
# vai cai la "fun fact" bat ngo (voi khong nhay duoc, ca map nhay duoc)
ANIMALS: list[tuple[str, str, list[tuple[str, bool]]]] = [
    ("🐰", "rabbit",   [("jump", True), ("fly", False), ("swim", False), ("run", True)]),
    ("🐟", "fish",     [("swim", True), ("walk", False), ("fly", False), ("jump", False)]),
    ("🐦", "bird",     [("fly", True), ("swim", False), ("walk", True), ("jump", False)]),
    ("🐶", "dog",      [("run", True), ("swim", True), ("fly", False), ("climb", False)]),
    ("🐱", "cat",      [("climb", True), ("fly", False), ("swim", False), ("jump", True)]),
    ("🦆", "duck",     [("swim", True), ("fly", True), ("walk", True), ("climb", False)]),
    ("🐸", "frog",     [("jump", True), ("swim", True), ("fly", False), ("climb", False)]),
    ("🐍", "snake",    [("swim", True), ("fly", False), ("jump", False), ("climb", True)]),
    ("🐢", "turtle",   [("swim", True), ("fly", False), ("jump", False), ("run", False)]),
    ("🐝", "bee",      [("fly", True), ("swim", False), ("climb", False), ("jump", False)]),
    ("🕷️", "spider",   [("climb", True), ("fly", False), ("swim", False), ("jump", True)]),
    ("🐧", "penguin",  [("swim", True), ("fly", False), ("walk", True), ("climb", False)]),
    ("🦘", "kangaroo", [("jump", True), ("fly", False), ("swim", True), ("climb", False)]),
    ("🐘", "elephant", [("swim", True), ("jump", False), ("run", True), ("fly", False)]),
    ("🐒", "monkey",   [("climb", True), ("fly", False), ("jump", True), ("swim", False)]),
    ("🐴", "horse",    [("run", True), ("fly", False), ("swim", True), ("jump", True)]),
    ("🐻", "bear",     [("swim", True), ("climb", True), ("fly", False), ("jump", False)]),
    ("🦉", "owl",      [("fly", True), ("swim", False), ("jump", False), ("run", False)]),
    ("🦈", "shark",    [("swim", True), ("fly", False), ("walk", False), ("jump", True)]),
    ("🦋", "butterfly", [("fly", True), ("swim", False), ("jump", False), ("run", False)]),
]

VOWELS = "aeiou"


def article(name: str) -> str:
    return "An" if name[0].lower() in VOWELS else "A"


def build_question(emoji: str, name: str, ability: str, ok: bool, seed: random.Random) -> dict:
    scene = ABILITY_SCENE[ability]
    text = f"{article(name)} {name} ___ {ability}."
    props = seed.sample(PROP_POOL[scene], 4)
    return {
        "text": text,
        "options": ["can", "can't"],
        "answer": "can" if ok else "can't",
        "emoji": emoji,
        "scene": scene,
        "props": props,
    }


def shuffle_no_adjacent_repeat(items: list[dict], seed: random.Random, key=lambda q: q["emoji"]) -> list[dict]:
    """Xáo bài nhưng tránh 2 câu liền nhau cùng một con vật, thử tối đa vài trăm lần."""
    items = items[:]
    for _ in range(500):
        seed.shuffle(items)
        if all(key(items[i]) != key(items[i + 1]) for i in range(len(items) - 1)):
            return items
    return items  # trường hợp xấu nhất vẫn trả về, hiếm khi xảy ra với 20 loài


def main() -> None:
    seed = random.Random(2024)
    questions = [
        build_question(emoji, name, ability, ok, seed)
        for emoji, name, facts in ANIMALS
        for ability, ok in facts
    ]
    questions = shuffle_no_adjacent_repeat(questions, seed)

    deck = {
        "title": "Animal Facts — Can or Can't?",
        "template": "fill_blank",
        "questions": questions,
    }
    OUT.write_text(json.dumps(deck, ensure_ascii=False, indent=2), encoding="utf-8")

    n = len(questions)
    n_can = sum(1 for q in questions if q["answer"] == "can")
    animals = len(ANIMALS)
    print(f"Da tao {n} cau ({animals} loai vat x ~4 kha nang) -> {OUT.relative_to(ROOT)}")
    print(f"  can: {n_can}  |  can't: {n - n_can}  ({n_can/n:.0%} / {(n-n_can)/n:.0%})")
    print(f"  do dai video: {n * 7.5:.0f}s = {n * 7.5 / 60:.1f} phut")


if __name__ == "__main__":
    main()
