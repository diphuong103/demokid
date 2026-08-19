"""Mốc thời gian dùng chung cho một câu hỏi — cả khung hình lẫn âm thanh đều bám theo đây."""
from __future__ import annotations

T_ART = 0.0                 # hình + câu hỏi bật lên
T_OPTIONS = 1.5              # hai lựa chọn hiện ra
T_COUNTDOWN_START = 2.0      # bắt đầu đếm 3-2-1
COUNTDOWN_TOTAL = 3.0
T_REVEAL = T_COUNTDOWN_START + COUNTDOWN_TOTAL  # 5.0 — lộ đáp án
QUESTION_DURATION = 7.5      # tổng thời lượng một câu, kể cả khoảng nghỉ trước câu kế
