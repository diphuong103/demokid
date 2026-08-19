"""Ghép khung hình + âm thanh thành MP4 hoàn chỉnh, qua FFmpeg (pipe raw video vào stdin)."""
from __future__ import annotations

import subprocess
from pathlib import Path

from PIL import Image

from . import audio as audiolib
from . import templates
from .timeline import QUESTION_DURATION

FPS = 30
TRANSITION_S = 0.32  # thời lượng đẩy-cảnh giữa 2 câu


def _smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def _push_transition(prev_frame: Image.Image, next_frame: Image.Image, alpha: float) -> Image.Image:
    """Đẩy khung trước sang trái, khung sau trượt vào từ phải — thay cho cắt cứng."""
    w, h = next_frame.size
    offset = int(_smoothstep(alpha) * w)
    canvas = Image.new(next_frame.mode, (w, h))
    canvas.paste(prev_frame, (-offset, 0))
    canvas.paste(next_frame, (w - offset, 0))
    return canvas


def render_deck(
    deck_path: str, deck: dict, out_path: str, size: str = "9:16", fps: int = FPS,
    progress=None,
) -> None:
    """Dựng toàn bộ video cho một bộ đề.

    ``progress`` (tuỳ chọn): callback ``(frame_index, total_frames)`` gọi sau
    mỗi khung hình, để báo tiến độ khi render lâu.
    """
    tpl = templates.get(deck.get("template", "fill_blank"))
    questions = deck["questions"]
    n = len(questions)
    # ranh giới khung hình theo câu — tính bằng round() tích luỹ để không lệch
    # dần khi QUESTION_DURATION*fps không chia hết (vd fps lẻ)
    boundaries = [round(qi * QUESTION_DURATION * fps) for qi in range(n + 1)]
    total_frames = boundaries[-1]
    trans_frames = max(1, round(TRANSITION_S * fps))

    probe = tpl.render(deck, 0, tpl.State(), deck_path=deck_path, size=size)
    w, h = probe.size

    out_path = Path(out_path)
    audio_path = out_path.with_suffix(".wav")
    audiolib.deck_audio(deck_path, deck).export(audio_path, format="wav")

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "pipe:0",
        "-i", str(audio_path),
        "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k",
        "-shortest",
        str(out_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

    try:
        prev_last_frame = None  # khung CUỐI của câu trước, làm nền đẩy sang cho câu kế
        for qi in range(n):
            q_start, q_end = boundaries[qi], boundaries[qi + 1]
            frame = None
            for k in range(q_end - q_start):
                local_t = k / fps
                st = tpl.state_at(local_t)
                frame = tpl.render(deck, qi, st, deck_path=deck_path, size=size)

                if qi > 0 and k < trans_frames and prev_last_frame is not None:
                    out_frame = _push_transition(prev_last_frame, frame, (k + 1) / trans_frames)
                else:
                    out_frame = frame

                proc.stdin.write(out_frame.tobytes())
                if progress:
                    progress(q_start + k + 1, total_frames)
            prev_last_frame = frame
    finally:
        proc.stdin.close()
        err = proc.stderr.read().decode(errors="replace")
        ret = proc.wait()
        audio_path.unlink(missing_ok=True)

    if ret != 0:
        raise RuntimeError(f"ffmpeg loi (ma {ret}):\n{err[-4000:]}")
