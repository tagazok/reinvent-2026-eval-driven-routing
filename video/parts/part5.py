"""Part 5 — Mixed held-out (storyboard-v7.md, 0:20–0:26).

Paired differences stay on screen. Plan D, heldout_v2, WALKTHROUGH.md §4.
"""
from __future__ import annotations

from board import Board, K, R, G, GREY
import tts

META = {"id": "part5", "number": 5, "title": "Mixed tasks", "time": "0:20 – 0:26"}


def board(static: bool = False) -> Board:
    s = Board(1180, 700)
    s.begin("table", static=True)
    s.text(40, 40, "plan D · 1,350 items · Opus judge · no Luna in this mix", 22, GREY, "start")
    rows = [
        (120, "routed  Sonnet; Opus if extraction is unsure", "74.1%", "$6.74", "3.2 s"),
        (180, "always Opus", "72.9%", "$13.84", "5.1 s"),
        (240, "always Sonnet", "72.7%", "$4.94", "2.7 s"),
    ]
    for y, name, q, cost, lat in rows:
        s.text(40, y, name, 24, K, "start", weight="bold")
        s.text(780, y, q, 24, G)
        s.text(900, y, cost, 24, R)
        s.text(1040, y, lat, 24, R)
    s.begin("diff", static=True)
    s.text(40, 340, "routed − Opus: +1.26 pp [−0.15, +2.59]", 24, K, "start", weight="bold")
    s.text(40, 390, "51% of answer cost saved    −36% p50", 24, R, "start", weight="bold")
    s.text(40, 440, "the interval is a tie: not a win, and not a ruled-out small loss", 20, K, "start")
    s.text(40, 490, "routed − Sonnet: +1.41 pp [0.00, +2.89], from extraction", 20, K, "start")
    s.text(40, 520, "extraction: +9.0 pp", 22, K, "start")
    s.text(40, 600, "judging adds ≈ $10.7 per arm · 254 of 1,350 went to Opus", 20, GREY, "start")
    return s


ITEMS = tts.spoken_items(5)
