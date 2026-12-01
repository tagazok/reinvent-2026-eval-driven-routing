"""Part 7 — Who judges the judge? (storyboard-v7.md, 0:33–0:38).

Agreement and judge cost only. No Decider, no Nova Micro, no 0.98 target.
"""
from __future__ import annotations

from board import Board, K, R, G, GREY
import tts

META = {"id": "part7", "number": 7, "title": "Who judges the judge?", "time": "0:33 – 0:38"}


def board(static: bool = False) -> Board:
    s = Board(1100, 680)
    s.begin("judges", static=True)
    s.text(40, 40, "dev, 360 requests", 22, GREY, "start")
    s.box(40, 80, 460, 120, "GPT-5.6 Sol\njudges every answer", K, 24)
    s.box(560, 80, 460, 120, "Opus 5.5\njudges every answer", K, 24)
    s.begin("agree", static=True)
    s.text(40, 280, "agree  86.3%    kappa 0.69", 32, G, "start", weight="bold")
    s.text(40, 350, "out-of-scope only:  agree 63.4%  ·  kappa 0.27", 24, R, "start")
    s.text(40, 410, "OOS answers passed:  Sol 49.9%  ·  Opus 13.3%", 24, K, "start")
    s.begin("cost", static=True)
    s.box(40, 470, 640, 120, "judge cost counts\ntotal = $ answers + $ judging", R, 24)
    s.text(720, 530, "mixed run: ≈ $10.7 per arm", 22, R, "start", weight="bold")
    return s


ITEMS = tts.spoken_items(7)
