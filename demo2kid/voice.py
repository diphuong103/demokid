"""Giọng đọc tiếng Anh — edge-tts, có cache để đỡ gọi mạng lại nhiều lần."""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

from pydub import AudioSegment

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "out" / "tts_cache"

VOICE = "en-US-AnaNeural"  # giọng nữ, mô tả sẵn "Cartoon, Cute" — hợp video trẻ em
RATE = "-8%"                # chậm hơn mặc định một chút cho trẻ dễ nghe theo


def _cache_path(text: str, voice: str, rate: str) -> Path:
    h = hashlib.sha1(f"{voice}|{rate}|{text}".encode("utf-8")).hexdigest()[:16]
    return CACHE_DIR / f"{h}.mp3"


def speak(text: str, voice: str = VOICE, rate: str = RATE) -> AudioSegment:
    """Đọc một câu tiếng Anh, trả về đoạn âm thanh. Kết quả cache theo (text, voice, rate)."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = _cache_path(text, voice, rate)
    if not path.exists():
        result = subprocess.run(
            [sys.executable, "-m", "edge_tts", "--voice", voice, f"--rate={rate}",
             "--text", text, "--write-media", str(path)],
            capture_output=True, text=True,
        )
        if result.returncode != 0 or not path.exists():
            raise RuntimeError(f"edge-tts loi ({voice!r}): {result.stderr.strip()}")
    return AudioSegment.from_file(path)


def speak_question(text: str) -> AudioSegment:
    """Đọc câu hỏi — chỗ trống ``___`` thay bằng một khoảng nghỉ ngắn tự nhiên."""
    return speak(text.replace("___", "..."))


def speak_answer(text: str, answer: str) -> AudioSegment:
    """Đọc nguyên câu đã điền đáp án đúng vào chỗ trống."""
    return speak(text.replace("___", answer))
