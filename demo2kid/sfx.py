"""Hiệu ứng âm thanh tự tổng hợp bằng sóng sin — không cần file, không lo bản quyền."""
from __future__ import annotations

import numpy as np
from pydub import AudioSegment

SR = 44100


def _segment(samples: np.ndarray) -> AudioSegment:
    pcm = (np.clip(samples, -1, 1) * 32767).astype(np.int16)
    return AudioSegment(pcm.tobytes(), frame_rate=SR, sample_width=2, channels=1)


def _tone(freq: float, ms: float, vol: float = 0.5, fade_ms: float = 12, wave: str = "sine") -> AudioSegment:
    n = int(SR * ms / 1000)
    t = np.arange(n) / SR
    if wave == "triangle":
        s = 2 * np.abs(2 * (t * freq - np.floor(t * freq + 0.5))) - 1
    else:
        s = np.sin(2 * np.pi * freq * t)

    fn = int(SR * min(fade_ms, ms / 3) / 1000)
    if fn > 0:
        env = np.ones(n)
        env[:fn] = np.linspace(0, 1, fn)
        env[-fn:] = np.linspace(1, 0, fn)
        s = s * env
    return _segment(s * vol)


def tick(final: bool = False) -> AudioSegment:
    """Tiếng tick đếm ngược — giây cuối (final=True) cao hơn để nhấn nhá."""
    return _tone(1175 if final else 880, 90, vol=0.34)


def chime() -> AudioSegment:
    """Chuông nhỏ vui tai lúc lộ đáp án — hai nốt đi lên (G5 -> C6)."""
    return _tone(784, 130, vol=0.30) + _tone(1046, 220, vol=0.32)


def pop() -> AudioSegment:
    """Tiếng bốp nhẹ lúc lựa chọn bật ra trên màn hình."""
    return _tone(660, 55, vol=0.20)


def background_music(duration_ms: int, seed: int = 0) -> AudioSegment:
    """Nhạc nền tự sinh — giai điệu marimba nhẹ, ngũ cung, lặp vòng.

    Dùng khi bộ đề chưa có file nhạc riêng. Cùng seed luôn ra cùng giai điệu,
    để một bộ đề nghe nhất quán qua nhiều lần render.
    """
    rng = np.random.default_rng(seed)
    scale = [261.63, 293.66, 329.63, 392.00, 440.00, 523.25]  # C ngũ cung, dịu tai
    bar_ms = 480
    bars = duration_ms // bar_ms + 2
    track = AudioSegment.silent(duration=bars * bar_ms, frame_rate=SR)
    for i in range(bars):
        note = scale[rng.integers(0, len(scale))]
        track = track.overlay(_tone(note, bar_ms * 0.92, vol=0.13, wave="triangle", fade_ms=70),
                              position=i * bar_ms)
        if i % 4 == 0:  # nốt trầm lót nhịp mỗi 2 giây
            track = track.overlay(_tone(note / 2, bar_ms * 3.6, vol=0.07, wave="sine", fade_ms=200),
                                  position=i * bar_ms)
    return track[:duration_ms]
