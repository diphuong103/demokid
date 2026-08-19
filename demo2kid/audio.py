"""Ghép âm thanh hoàn chỉnh: giọng đọc + hiệu ứng + nhạc nền.

Mốc thời gian lấy từ :mod:`demo2kid.timeline`, cùng nguồn với phần khung hình
— sửa nhịp ở một chỗ là cả hình lẫn tiếng đều đổi theo.

Nhạc nền chạy LIÊN TỤC xuyên suốt cả video (:func:`deck_audio`) — không tự
sinh lại riêng cho từng câu, tránh nhảy cóc giai điệu ở ranh giới câu.
:func:`question_audio` (nghe thử một câu lẻ) là ngoại lệ duy nhất: nó lặp một
đoạn nhạc ngắn cho đủ độ dài, vì không có ngữ cảnh cả video.
"""
from __future__ import annotations

import numpy as np
from pydub import AudioSegment

from . import assets as assetlib
from . import sfx
from . import templates
from . import voice
from .timeline import COUNTDOWN_TOTAL, QUESTION_DURATION, T_COUNTDOWN_START, T_REVEAL

MUSIC_BASE_DB = -19        # mức nhạc nền lúc bình thường — chỉ đủ nghe, không cạnh tranh
MUSIC_DUCK_EXTRA_DB = -6   # hạ thêm khi đang có giọng đọc, để nhạc lùi lại nhường chỗ
DUCK_FADE_MS = 90          # vuốt mượt lúc nhạc hạ xuống / trở lại, tránh nghe hụt tiếng


def foreground_track(
    tpl, question: dict, duration_s: float = QUESTION_DURATION,
) -> tuple[AudioSegment, list[tuple[int, int]]]:
    """Giọng đọc + tick đếm ngược + chuông cho một câu — KHÔNG kèm nhạc nền.

    ``tpl`` là module template (từ ``demo2kid.templates.get``) — mỗi template
    tự quyết định câu chữ đọc lúc hỏi / lúc lộ đáp án qua ``question_prompt``
    và ``answer_sentence``, vì không phải template nào cũng có dạng "câu có
    chỗ trống" như fill_blank.

    Trả kèm danh sách (bắt_đầu_ms, kết_thúc_ms) đang có giọng nói, để lớp
    nhạc nền biết chỗ nào cần lùi âm lượng xuống thêm.
    """
    total_ms = int(duration_s * 1000)
    track = AudioSegment.silent(duration=total_ms, frame_rate=sfx.SR)
    q_audio = voice.speak(tpl.question_prompt(question))
    a_audio = voice.speak(tpl.answer_sentence(question))

    q_start = 150
    track = track.overlay(q_audio, position=q_start)
    windows = [(q_start, q_start + len(q_audio))]

    ticks = int(COUNTDOWN_TOTAL)  # 3 tick ứng với "3-2-1"
    for i in range(ticks):
        t_ms = int((T_COUNTDOWN_START + i) * 1000)
        track = track.overlay(sfx.tick(final=(i == ticks - 1)), position=t_ms)

    reveal_ms = int(T_REVEAL * 1000)
    track = track.overlay(sfx.chime(), position=reveal_ms)
    a_start = reveal_ms + 260
    track = track.overlay(a_audio, position=a_start)
    windows.append((a_start, a_start + len(a_audio)))

    return track, windows


def _duck(bg: AudioSegment, windows_ms: list[tuple[int, int]], extra_db: float,
          fade_ms: int = DUCK_FADE_MS) -> AudioSegment:
    """Hạ thêm âm lượng nhạc nền trong các khoảng đang có giọng nói.

    Vẽ trực tiếp bằng numpy trên mẫu âm thanh (thay vì cắt/nối AudioSegment)
    để độ dài không bị lệch đi — khớp tuyệt đối vào thời điểm cần.
    """
    if not windows_ms:
        return bg
    arr = np.array(bg.get_array_of_samples()).astype(np.float32)
    channels = bg.channels
    if channels > 1:
        arr = arr.reshape(-1, channels)
    n = arr.shape[0]
    t_ms = np.arange(n) / bg.frame_rate * 1000.0
    env_db = np.zeros(n, dtype=np.float32)

    for start, end in windows_ms:
        hold = (t_ms >= start) & (t_ms <= end)
        env_db[hold] = np.minimum(env_db[hold], extra_db)
        m = (t_ms >= start - fade_ms) & (t_ms < start)
        if m.any():
            env_db[m] = np.minimum(env_db[m], extra_db * (t_ms[m] - (start - fade_ms)) / fade_ms)
        m = (t_ms > end) & (t_ms <= end + fade_ms)
        if m.any():
            env_db[m] = np.minimum(env_db[m], extra_db * (1 - (t_ms[m] - end) / fade_ms))

    gain = (10 ** (env_db / 20)).astype(np.float32)
    if channels > 1:
        gain = gain[:, None]
    arr = np.clip(arr * gain, -32768, 32767).astype(np.int16)
    return bg._spawn(arr.tobytes())


def load_deck_music(deck_path, duration_ms: int, seed: int = 0) -> AudioSegment:
    """Nhạc nền: ưu tiên file người dùng cung cấp trong assets/decks, thiếu thì tự sinh giai điệu."""
    path = assetlib.deck_music(deck_path)
    if path is not None:
        bg = AudioSegment.from_file(path)
        if len(bg) <= 0:
            return sfx.background_music(duration_ms, seed=seed)
        if len(bg) < duration_ms:
            bg = bg * (duration_ms // len(bg) + 1)
        return bg[:duration_ms]
    return sfx.background_music(duration_ms, seed=seed)


def question_audio(
    deck_path, question: dict, template: str = "fill_blank",
    deck_seed: int = 0, duration_s: float = QUESTION_DURATION,
) -> AudioSegment:
    """Âm thanh MỘT câu để nghe thử lẻ — nhạc nền lặp riêng cho đủ 7.5s này.

    Dùng ``deck_audio`` khi ghép cả video: nhạc ở đó liên tục thật, không lặp
    theo từng câu như hàm này.
    """
    tpl = templates.get(template)
    fg, windows = foreground_track(tpl, question, duration_s)
    bg = load_deck_music(deck_path, len(fg), seed=deck_seed) + MUSIC_BASE_DB
    bg = _duck(bg, windows, MUSIC_DUCK_EXTRA_DB)
    return bg.overlay(fg)


def deck_audio(deck_path, deck: dict) -> AudioSegment:
    """Âm thanh cho CẢ bộ đề nối liền nhau — một nền nhạc DUY NHẤT chạy xuyên
    suốt toàn bộ, giọng đọc + hiệu ứng của từng câu chỉ là lớp phủ lên trên.
    """
    tpl = templates.get(deck.get("template", "fill_blank"))
    questions = deck["questions"]
    per_q_ms = int(QUESTION_DURATION * 1000)
    total_ms = per_q_ms * len(questions)
    seed = abs(hash(deck.get("title", "deck"))) % 9999

    bg = load_deck_music(deck_path, total_ms, seed=seed) + MUSIC_BASE_DB
    bg = bg.fade_in(800).fade_out(1200)

    mix = AudioSegment.silent(duration=total_ms, frame_rate=sfx.SR)
    windows: list[tuple[int, int]] = []
    for i, q in enumerate(questions):
        fg, q_windows = foreground_track(tpl, q, QUESTION_DURATION)
        offset = i * per_q_ms
        mix = mix.overlay(fg, position=offset)
        windows.extend((s + offset, e + offset) for s, e in q_windows)

    bg = _duck(bg, windows, MUSIC_DUCK_EXTRA_DB)
    return bg.overlay(mix)
