"""Part 9 — Cascade bonus (storyboard-v7.md, 0:46–0:50).

A design. No measured numbers. Not the Day 90 board.
"""
from __future__ import annotations

from board import Board, K, R, G, GREY
import tts

META = {"id": "part9", "number": 9, "title": "Decide once, keep deciding, stay up", "time": "0:46 – 0:50"}


def board(static: bool = False) -> Board:
    s = Board(1100, 680)
    s.begin("lanes", static=True)
    s.text(40, 50, "DECIDE ONCE · router", 26, K, "start", weight="bold")
    s.text(40, 100, "request → one tier → answer, from measured quality", 22, K, "start")
    s.text(40, 180, "KEEP DECIDING · cascade", 26, K, "start", weight="bold")
    s.text(40, 230, "as in coding-agent cascades", 20, GREY, "start")
    s.text(40, 280, "start small · independent check · escalate upward only", 22, K, "start")
    s.text(40, 360, "STAY UP · gateway fallback", 26, K, "start", weight="bold")
    s.text(40, 410, "primary fails or times out → backup", 22, K, "start")
    s.text(40, 460, "for availability, not quality", 22, R, "start")
    s.begin("rule", static=True)
    s.box(40, 510, 520, 100, "every switch\nmust pass an eval", R, 26)
    s.text(600, 560, "open: when does checking", 22, GREY, "start")
    s.text(600, 600, "cost less than it saves?", 22, GREY, "start")
    return s


ITEMS = tts.spoken_items(9)
