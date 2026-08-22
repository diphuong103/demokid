"""Thư mục ảnh người dùng tự cung cấp — mỗi câu hỏi một thư mục, tên file cố định.

    assets/decks/<ten-bo-de>/cau-1/
        hinh_nen.png        nền bối cảnh, phủ kín khung hình minh hoạ
        hinh_chu_de.png     nhân vật / vật thể chính (nên có nền trong suốt)
        phu_kien_1.png      phụ kiện góc trên-trái     (tuỳ chọn)
        phu_kien_2.png      phụ kiện góc trên-phải     (tuỳ chọn)
        phu_kien_3.png      phụ kiện góc dưới-trái     (tuỳ chọn)
        phu_kien_4.png      phụ kiện góc dưới-phải     (tuỳ chọn)

    assets/decks/<ten-bo-de>/
        nhac_nen.mp3         nhạc nền cho CẢ bộ đề (không phải từng câu)

``<ten-bo-de>`` là tên file JSON của bộ đề, bỏ đuôi .json (vd: can-cant.json
-> thư mục can-cant/). ``cau-N`` đếm từ 1 theo đúng thứ tự câu trong JSON.

Thiếu file nào thì khe đó tự vẽ lại / tự tạo lại bằng thuật toán (hình
thuật toán, emoji, hoặc giai điệu tự sinh cho nhạc nền) — trộn ảnh/nhạc
thật với phần tự sinh trong cùng một bộ đề vẫn chạy bình thường. Nhận
.png, .webp, .jpg, .jpeg cho ảnh; .mp3, .wav, .ogg, .m4a cho nhạc.

Muốn đặt thư mục ở chỗ khác, thêm "assets_dir" vào câu hỏi trong JSON,
đường dẫn tính từ gốc dự án.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DECKS_ASSET_DIR = ROOT / "assets" / "decks"

#: khe -> tên file gốc (không đuôi)
SLOT_FILES = {
    "hinh_nen": "hinh_nen",
    "hinh_chu_de": "hinh_chu_de",
    "phu_kien_1": "phu_kien_1",
    "phu_kien_2": "phu_kien_2",
    "phu_kien_3": "phu_kien_3",
    "phu_kien_4": "phu_kien_4",
}
EXTS = (".png", ".webp", ".jpg", ".jpeg")
MUSIC_EXTS = (".mp3", ".wav", ".ogg", ".m4a")


def deck_dir(deck_path: str | Path) -> Path:
    return DECKS_ASSET_DIR / Path(deck_path).stem


def deck_music(deck_path: str | Path | None) -> Path | None:
    """File nhạc nền của cả bộ đề, nếu có. None thì phần âm thanh tự sinh giai điệu thay."""
    if not deck_path:
        return None
    folder = deck_dir(deck_path)
    for ext in MUSIC_EXTS:
        p = folder / f"nhac_nen{ext}"
        if p.exists():
            return p
    return None


def question_dir(deck_path: str | Path | None, index: int, question: dict) -> Path | None:
    custom = question.get("assets_dir")
    if custom:
        return (ROOT / custom).resolve()
    if not deck_path:
        return None
    return deck_dir(deck_path) / f"cau-{index + 1}"


def _find(folder: Path, base_name: str) -> Path | None:
    for ext in EXTS:
        p = folder / f"{base_name}{ext}"
        if p.exists():
            return p
    return None


def load(deck_path: str | Path | None, index: int, question: dict) -> dict[str, Image.Image]:
    """Trả về {tên khe: ảnh RGBA} cho những file thật sự có mặt trên đĩa."""
    folder = question_dir(deck_path, index, question)
    found: dict[str, Image.Image] = {}
    if not folder or not folder.is_dir():
        return found
    for slot, base in SLOT_FILES.items():
        path = _find(folder, base)
        if path:
            try:
                found[slot] = Image.open(path).convert("RGBA")
            except Exception:
                pass  # file hỏng — coi như không có, để khe tự vẽ lại
    return found


def slot_file(deck_path: str | Path | None, index: int, question: dict, slot: str) -> Path | None:
    """File thật (nếu có) của MỘT khe cụ thể — dùng cho giao diện hiển thị trạng thái từng ô."""
    folder = question_dir(deck_path, index, question)
    if not folder or not folder.is_dir() or slot not in SLOT_FILES:
        return None
    return _find(folder, SLOT_FILES[slot])


def scaffold(deck_path: str | Path, question_count: int) -> Path:
    """Tạo sẵn các thư mục cau-1..cau-N rỗng cho một bộ đề, kèm README hướng dẫn."""
    stem = Path(deck_path).stem
    base = DECKS_ASSET_DIR / stem
    for i in range(question_count):
        (base / f"cau-{i + 1}").mkdir(parents=True, exist_ok=True)
    readme = base / "README.md"
    if not readme.exists():
        readme.write_text(_README_TEXT, encoding="utf-8")
    return base


_README_TEXT = """\
# Thư mục ảnh cho bộ đề

Mỗi thư mục `cau-N` ứng với câu hỏi thứ N trong file JSON của bộ đề.
Thả file vào đúng tên là tool tự nhận, không cần sửa gì trong code hay JSON.

| Tên file (không quan trọng đuôi) | Vẽ vào đâu | Gợi ý |
|---|---|---|
| `hinh_nen`     | phủ kín khung hình minh hoạ | ảnh ngang/vuông, tool tự cắt cho vừa (kiểu "cover") |
| `hinh_chu_de`  | nhân vật / vật thể chính, giữa khung | nền trong suốt (PNG) để không đè lên hinh_nen |
| `phu_kien_1`   | góc trên-trái trong khung | icon nhỏ, nền trong suốt |
| `phu_kien_2`   | góc trên-phải trong khung | icon nhỏ, nền trong suốt |
| `phu_kien_3`   | góc dưới-trái trong khung | icon nhỏ, nền trong suốt |
| `phu_kien_4`   | góc dưới-phải trong khung | icon nhỏ, nền trong suốt |

Nhận đuôi: `.png`, `.webp`, `.jpg`, `.jpeg`.

Thiếu file nào thì khe đó tự vẽ lại bằng hình thuật toán / emoji có sẵn —
không bắt buộc phải làm đủ cả 6 ảnh. Câu hỏi, lựa chọn, đáp án vẫn luôn
lấy từ file JSON của bộ đề, không đổi qua thư mục ảnh này.

## Nhạc nền

Đặt file `nhac_nen.mp3` (hoặc `.wav` / `.ogg` / `.m4a`) ngay trong thư mục
này — cùng cấp với các thư mục `cau-N`, không phải bên trong. Áp dụng cho
CẢ bộ đề, tự lặp lại nếu ngắn hơn video. Không có file thì tool tự sinh
một giai điệu nhẹ thay thế.
"""
