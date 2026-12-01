"""Part 4 — ARC, router v2 (storyboard-v7.md, 0:14–0:20).

On screen: RESULTS-arc.md. routed − Opus = −2.33 pp [−4.33, −0.67]. Not router v3.
"""
from __future__ import annotations

from board import Board, K, R, G, B, GREY
import tts

META = {"id": "part4", "number": 4, "title": "ARC, router v2", "time": "0:14 – 0:20"}


def board(static: bool = False) -> Board:
    s = Board(1180, 700)
    s.begin("table", static=True)
    s.text(40, 40, "router v2 · 300 held-out · exact match", 26, K, "start", weight="bold")
    s.text(520, 90, "accuracy", 20, G)
    s.text(720, 90, "$ / answer", 20, R)
    s.text(960, 90, "p50", 20, R)
    rows = [
        (150, "router v2 = Luna  300/300", "97.3%", "$0.000031", "0.55 s"),
        (210, "always Opus  299/300", "99.7%", "$0.004176", "2.2 s"),
        (270, "always Sonnet  300/300", "100%", "$0.001746", "1.5 s"),
    ]
    for y, name, acc, cost, lat in rows:
        s.text(40, y, name, 24, K, "start", weight="bold")
        s.text(520, y, acc, 24, G)
        s.text(720, y, cost, 24, R)
        s.text(960, y, lat, 24, R)
    s.begin("gap", static=True)
    s.text(40, 360, "router v2 gives up 2.33 points [0.67, 4.33]", 26, K, "start", weight="bold")
    s.text(40, 420, "~135× cost    ~4× latency", 28, R, "start", weight="bold")
    s.begin("box", static=True)
    s.box(40, 470, 700, 120, "the router does not decide for you:\nit puts the tradeoff on the table", B, 22)
    s.text(40, 640, "ceiling: Sonnet 300/300, Opus 299/300", 22, GREY, "start")
    return s


ITEMS = tts.spoken_items(4)
