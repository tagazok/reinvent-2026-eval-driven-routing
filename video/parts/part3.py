"""Part 3 — The method (storyboard-v7.md, 0:09–0:14).

Small tier is Luna. Haiku is not on this board.
"""
from __future__ import annotations

from board import Board, K, R, B, GREY
import tts

META = {"id": "part3", "number": 3, "title": "The method", "time": "0:09 – 0:14"}


def board(static: bool = False) -> Board:
    s = Board(1100, 680)
    s.begin("tiers", static=True)
    s.box(40, 40, 240, 120, "labelled\ntask set", K, 26)
    s.box(340, 30, 360, 70, "small · Luna", K, 26)
    s.box(340, 120, 360, 70, "medium · Sonnet", K, 26)
    s.box(340, 210, 360, 70, "large · Opus", K, 26)
    s.text(760, 80, "$", 32, R, "start", weight="bold")
    s.text(760, 165, "$$", 32, R, "start", weight="bold")
    s.text(760, 255, "$$$", 32, R, "start", weight="bold")
    s.begin("freeze", static=True)
    s.box(40, 340, 240, 110, "dev", K, 28)
    s.box(320, 340, 280, 110, "freeze + hash", B, 26)
    s.box(640, 340, 280, 110, "held-out once", K, 26)
    s.begin("rule", static=True)
    s.text(40, 520, "same generic prompt · no per-task tuning · every decision logged", 22, K, "start")
    s.text(40, 570, "same method, not always the same rule", 26, B, "start", weight="bold")
    s.text(40, 620, "small = GPT-6 Luna · medium = Sonnet 5.5 · large = Opus 5.5", 20, GREY, "start")
    return s


ITEMS = tts.spoken_items(3)
