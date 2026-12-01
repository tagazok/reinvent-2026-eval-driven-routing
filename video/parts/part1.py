"""Part 1 — The misconception (storyboard-v7.md, 0:00–0:04).

Spoken lines are read from storyboard-v7.md. No measured results on this board.
"""
from __future__ import annotations

from board import Board, K, R, GREY
import tts

META = {"id": "part1", "number": 1, "title": "The misconception", "time": "0:00 – 0:04"}


def board(static: bool = False) -> Board:
    s = Board(1100, 680)
    s.begin("flat", static=True)
    s.box(40, 40, 480, 420, "", K)
    s.text(280, 110, "FLAT PLAN", 36, K, weight="bold")
    s.text(280, 170, "one monthly fee", 24, GREY)
    s.text(280, 280, "Opus = Luna", 40, K, weight="bold")
    s.text(280, 360, "“always the best model” = free", 22, K)
    s.begin("payg", static=True)
    s.box(560, 40, 500, 420, "", R)
    s.text(810, 110, "PAY AS YOU GO", 36, K, weight="bold")
    s.text(810, 170, "every token billed", 24, GREY)
    s.text(810, 280, "Opus $$$   Luna $", 32, R, weight="bold")
    s.text(810, 360, "“always the best model” = a cost", 22, R)
    s.begin("ask", static=True)
    s.text(550, 540, "Who pays per token? Who would notice if the bill doubled?", 24, K)
    return s


ITEMS = tts.spoken_items(1)
