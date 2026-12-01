"""Part 2 — The question: a curve (storyboard-v7.md, 0:04–0:09).

X% and Y% stay blank. No measured results.
"""
from __future__ import annotations

from board import Board, K, R, G, B, GREY
import tts

META = {"id": "part2", "number": 2, "title": "The question: a curve, not one number", "time": "0:04 – 0:09"}


def board(static: bool = False) -> Board:
    s = Board(1100, 680)
    s.begin("axes", static=True)
    s.line(80, 520, 620, 520, K)
    s.line(80, 520, 80, 80, K)
    s.text(340, 580, "cost + latency", 24, R)
    s.text(100, 70, "quality", 24, G, "start")
    s.text(560, 120, "always the largest", 22, K)
    s.begin("point", static=True)
    s.circle(280, 300, 16, B, sw=4)
    s.text(700, 220, "X% less quality", 32, G, "start", weight="bold")
    s.text(700, 280, "for Y% less cost", 32, R, "start", weight="bold")
    s.text(700, 340, "and latency: acceptable?", 28, K, "start")
    s.text(700, 430, "a human picks the point", 26, B, "start")
    return s


ITEMS = tts.spoken_items(2)
