"""Rebuild COM322.pptx on the re:Invent template: storyline v9 (problem first, static router, v1 -> v2 -> v3, cascade).

Every number comes from the repo on main (BENCHMARK.md, board/*, demo/data/live/plan.json); notes name the source.
"""
import copy
import sys

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData, XyChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

SRC, OUT = sys.argv[1], sys.argv[2]
p = Presentation(SRC)
L = {l.name: l for l in p.slide_layouts}

WHITE, ORANGE = RGBColor(0xFF, 0xFF, 0xFF), RGBColor(0xFF, 0x62, 0x00)
GREY, MUTED = RGBColor(0xB5, 0xB1, 0xA9), RGBColor(0x7E, 0x7A, 0x72)
CARD, CARD2 = RGBColor(0x1E, 0x1E, 0x1E), RGBColor(0x26, 0x26, 0x26)
GREEN, RED, BLUE = RGBColor(0x6E, 0xE7, 0x50), RGBColor(0xFF, 0x4D, 0x8B), RGBColor(0x05, 0x78, 0xFF)
X0, W = 0.38, 12.58


def new(layout, title=None, notes=""):
    s = p.slides.add_slide(L[layout])
    if title is not None and s.shapes.title is not None:
        s.shapes.title.text = title
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


def text(s, x, y, w, h, runs, size=16, color=WHITE, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, name=None):
    """runs: str, or list of paragraphs; a paragraph is str or list of (text, {size,color,bold})."""
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for side in ("left", "right", "top", "bottom"):
        setattr(tf, f"margin_{side}", 0)
    paras = runs if isinstance(runs, list) else [runs]
    for i, para in enumerate(paras):
        pp = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        pp.alignment = align
        pp.space_after = Pt(6)
        for t, o in ([(para, {})] if isinstance(para, str) else para):
            r = pp.add_run()
            r.text = t
            r.font.size = Pt(o.get("size", size))
            r.font.bold = o.get("bold", bold)
            r.font.color.rgb = o.get("color", color)
    return tb


def label(s, x, y, w, t, color=GREY):
    return text(s, x, y, w, 0.3, t.upper(), size=11, color=color, bold=True)


def box(s, x, y, w, h, fill=CARD, line=None, shape=MSO_SHAPE.RECTANGLE, name=None):
    b = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    b.fill.solid()
    b.fill.fore_color.rgb = fill
    if line is None:
        b.line.fill.background()
    else:
        b.line.color.rgb = line
        b.line.width = Pt(1.5)
    b.shadow.inherit = False
    if name:
        b.name = name
    b.text_frame.text = ""
    return b


def card(s, x, y, w, h, head, body, accent=ORANGE, head_size=18, body_size=14, fill=CARD):
    box(s, x, y, w, h, fill)
    text(s, x + 0.2, y + 0.18, w - 0.4, 0.5, head, size=head_size, bold=True, color=accent)
    text(s, x + 0.2, y + 0.18 + head_size / 72 * 1.6, w - 0.4, h - 0.6, body, size=body_size, color=WHITE)


def stat(s, x, y, w, big, small, color=ORANGE, size=54):
    text(s, x, y, w, 1.0, big, size=size, bold=True, color=color)
    text(s, x, y + size / 72 * 1.25, w, 0.6, small, size=14, color=GREY)


def demo_tag(s, step):
    box(s, 11.36, 0.42, 1.6, 0.36, ORANGE, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    text(s, 11.36, 0.45, 1.6, 0.32, f"DEMO · STEP {step}", size=11, bold=True, color=RGBColor(0, 0, 0), align=PP_ALIGN.CENTER)


def table(s, x, y, w, rows, col_w, header=True, size=13, row_h=0.36, highlight=None):
    shp = s.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(row_h * len(rows)))
    t = shp.table
    tbl = shp._element.graphic.graphicData.tbl
    tbl.getparent()  # keep
    style = tbl.tblPr
    style.set("bandRow", "0")
    style.set("firstRow", "0")
    for j, cw in enumerate(col_w):
        t.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        t.rows[i].height = Inches(row_h)
        for j, v in enumerate(row):
            c = t.cell(i, j)
            c.fill.solid()
            c.fill.fore_color.rgb = CARD2 if (header and i == 0) else (RGBColor(0x33, 0x22, 0x15) if highlight == i else CARD)
            c.margin_left = c.margin_right = Inches(0.08)
            c.margin_top = c.margin_bottom = Inches(0.03)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = c.text_frame
            tf.text = ""
            r = tf.paragraphs[0].add_run()
            r.text = str(v)
            r.font.size = Pt(size)
            r.font.bold = header and i == 0
            r.font.color.rgb = GREY if (header and i == 0) else WHITE
            tf.paragraphs[0].alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.RIGHT
    return shp


def style_chart(ch, size=12):
    ch.font.size = Pt(size)
    ch.font.color.rgb = GREY
    ch.has_legend = False




# =================================================================== hidden board slides: one architecture per router version
def _node(s, x, y, w, h, label, sub="", col=WHITE, fill=CARD2, dash=False):
    b = box(s, x, y, w, h, fill, line=col, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    if dash:
        b.line.dash_style = 4
    text(s, x, y + (0.12 if sub else h / 2 - 0.2), w, 0.4, label, size=16, bold=True, color=col, align=PP_ALIGN.CENTER)
    if sub:
        text(s, x + 0.1, y + 0.5, w - 0.2, h - 0.55, sub, size=11, color=GREY, align=PP_ALIGN.CENTER)
    return (x, y, w, h)


def _arrow(s, a, b, col=MUTED, label="", dash=False, start="r", end="l"):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    p0 = {"r": (ax + aw, ay + ah / 2), "b": (ax + aw / 2, ay + ah), "t": (ax + aw / 2, ay)}[start]
    p1 = {"l": (bx, by + bh / 2), "t": (bx + bw / 2, by), "b": (bx + bw / 2, by + bh)}[end]
    c = s.shapes.add_connector(1, Inches(p0[0]), Inches(p0[1]), Inches(p1[0]), Inches(p1[1]))
    c.line.color.rgb = col
    c.line.width = Pt(2)
    if dash:
        c.line.dash_style = 4
    ln = c.line._get_or_add_ln()
    tail = etree.SubElement(ln, "{http://schemas.openxmlformats.org/drawingml/2006/main}tailEnd")
    tail.set("type", "triangle")
    if label:
        text(s, (p0[0] + p1[0]) / 2 - 0.9, (p0[1] + p1[1]) / 2 - 0.32, 1.8, 0.3, label, size=11, color=col, align=PP_ALIGN.CENTER)


MODEL_COL = {"Luna": GREEN, "Sonnet": WHITE, "Opus": ORANGE}


def draw_loop(s, param):
    """Feedback loop on a board slide: judged sample -> eval set -> re-tune -> new frozen version (A), and the online
    variant (B) in one line."""
    n = _node(s, 10.45, 4.55, 2.5, 0.45, "eval set grows", col=GREEN, fill=CARD)
    text(s, 7.2, 4.6, 3.2, 0.35, "judged sample (Opus + Sol) →", size=11, color=GREEN, align=PP_ALIGN.RIGHT)
    _ = n
    text(s, X0, 6.42, W, 0.3, f"A: on a trigger, re-tune {param} on the eval set → new frozen version → sealed held-out → deploy"
         f"   ·   B: {param} moves during traffic", size=11, color=GREEN)


def board_slide(title, decision, models, offline, note, extra=None, dw=2.5, step=3.0, rw=1.7, mw=2.4, loop=None):
    """Hidden slide: what to draw on the board for one router version. decision: list of (label, sub) boxes between
    the request and the models; models: names reachable at run time; offline: list of (label, sub) for the dev loop."""
    s = new("Title Only", f"Board · {title}", notes="HIDDEN: board reference for this version. " + note)
    s._element.set("show", "0")
    label(s, X0, 1.75, 6, "Runtime: every request", color=GREY)
    req = _node(s, X0, 2.85, rw, 0.9, "request")
    prev, x = req, X0 + rw + 0.5
    for lab, sub in decision:
        n = _node(s, x, 2.6, dw, 1.4, lab, sub, col=GREEN if lab.startswith("Luna") else ORANGE)
        _arrow(s, prev, n)
        prev, x = n, x + step
    ys = {1: [2.85], 2: [2.2, 3.5], 3: [1.95, 2.85, 3.75]}[len(models)]
    mx = max(x, 9.6)
    for m, y in zip(models, ys):
        n = _node(s, mx, y, mw, 0.75, m, col=MODEL_COL[m])
        _arrow(s, prev, n, col=MODEL_COL[m])
    if extra:
        extra(s)
    label(s, X0, 4.75, 8, "Offline: before any held-out request", color=GREY)
    prev, x = None, X0
    w = (W - 0.4 * (len(offline) - 1)) / len(offline)
    for lab, sub in offline:
        n = _node(s, x, 5.1, w, 1.25, lab, sub, col=BLUE if "freeze" in lab else GREY, fill=CARD, dash=True)
        if prev:
            _arrow(s, prev, n, col=MUTED, dash=True)
        prev, x = n, x + w + 0.4
    if loop:
        draw_loop(s, loop)
    return s

# =================================================================== slides (talk order)
title_slide, end_slide = p.slides[0], p.slides[6]
title_slide.notes_slide.notes_text_frame.text = (
    "Luca opens. Chalk talk: interrupt us. Storyline v9 (2026-11-30): problem first, then the router built live, "
    "version by version, on the board and in the demo.")

# 2 — the provocation
s = new("Quote", "Please stop using Claude Opus 5.5 for everything", notes=(
    "Say it flat, pause, then go straight to the next slide as if the talk were over."))
s.placeholders[14].text = "LUCA BIANCHI · OLIVIER LEPLUS"
s.placeholders[15].text = "COM322"

# 3 — fake ending, then the animated "maybe, not so fast"
s = new("Thank you", notes=(
    "Fake ending: wait two seconds. Click once: '…maybe, not so fast.' fades in (entrance animation on click). "
    "Then: 'Let's see why you keep doing it.'"))
for idx, v in ((10, "Luca Bianchi"), (11, "AWS AI Hero"), (12, "Olivier Leplus"), (14, "Senior Developer Advocate, AWS")):
    s.placeholders[idx].text = v
for idx in (13, 15):
    s.placeholders[idx]._element.getparent().remove(s.placeholders[idx]._element)
maybe = text(s, 0.62, 5.55, 9.0, 0.9, "…maybe, not so fast.", size=40, bold=True, color=ORANGE, name="MaybeNotSoFast")
FAKE_THANKS = s

# 4 — agenda
s = new("Agenda", "Agenda", notes="Five parts. The router is built on the board while the demo runs each version.")
tf = s.placeholders[10].text_frame
items = [("Why we use frontier models for everything", "the flat tier habit"),
         ("Pay as you go without going bankrupt", "or staying on the flat tier"),
         ("Routing: the idea, the datasets, the method", "nine public datasets plus a mixed set"),
         ("How should we route?", "static first, then router v1 → v2 → v3 and a cascade, live"),
         ("Who judges the judge, and where you stop", "the point on the curve is yours to pick")]
for i, (a, b) in enumerate(items):
    pp = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
    r = pp.add_run()
    r.text = a
    r.font.bold = True
    r2 = pp.add_run()
    r2.text = f": {b}"

# 5 — bias + flat tier (merged)
s = new("Title Only", "We use the biggest model for everything", notes=(
    "Merged problem + cause slide. The flat tier hides the price of a request, so model choice carries no cost "
    "signal: you pick the biggest one (maybe not Fable, but Opus). Board: b1-misconception (flat plan vs pay as you go). "
    "Ask: who here pays per token today? Who would notice if the bill doubled?"))
label(s, X0, 2.05, 6, "The flat tier")
for i, (price, sub) in enumerate((("$20", "per month"), ("$100", "per month"), ("$200", "per month"))):
    x = X0 + i * 2.1
    box(s, x, 2.45, 1.9, 1.55, CARD)
    text(s, x, 2.6, 1.9, 0.8, price, size=36, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    text(s, x, 3.4, 1.9, 0.4, sub, size=12, color=GREY, align=PP_ALIGN.CENTER)
text(s, X0, 4.25, 6.1, 1.6, [
    [("Any model, same price. ", {"bold": True}), ("So you always pick the biggest one: maybe not Fable, but… Opus.", {})],
    [("“Always the best model” is a habit from flat plans, not a decision.", {"color": GREY})]], size=16)
box(s, 7.0, 2.45, 5.96, 3.4, CARD)
label(s, 7.25, 2.65, 5.5, "Same request, two ways to pay")
text(s, 7.25, 3.1, 5.5, 2.6, [
    [("Flat plan  ", {"bold": True, "color": GREY}), ("Opus = Luna, they feel like the same price", {})],
    [("Every token billed  ", {"bold": True, "color": GREY}), ("Opus ", {}), ("$4.40 / $22", {"color": ORANGE, "bold": True}),
     ("   Luna ", {}), ("$0.10 / $0.50", {"color": GREEN, "bold": True})],
    [("per 1M input / output tokens on Amazon Bedrock", {"size": 12, "color": MUTED})],
    [("This bill is about to knock on your door.", {"bold": True, "color": ORANGE, "size": 18})]], size=16)

# 6 — pay as you go
s = new("Title Only", "Pay as you go without going bankrupt", notes=(
    "Why you end up paying per token anyway. Keep the regulation point about requirements (where data is processed, "
    "under which contract), not about any provider being 'non-compliant'."))
card(s, X0, 2.1, 6.15, 3.9, "Agents and APIs in production", [
    "Service traffic, not a person at a keyboard: seat plans don't cover it.",
    "Every request, retry and tool call is a billed token.",
    "Your budget is now a per-request decision, made millions of times."])
card(s, 6.81, 2.1, 6.15, 3.9, "Regulated workloads", [
    "Data must be processed in a given region, under your cloud contract (residency, DPA, audit).",
    "Where a provider's direct plans don't meet those terms, you run the models through your cloud account.",
    "That account bills per token, by model."], accent=BLUE)

# 7 — stay on the flat tier: real burn, real limits
s = new("Title Only", "What if I want to stay on the flat tier?", notes=(
    "Left: this talk's own spend ledger (demo/data/spend_ledger.jsonl), every paid Bedrock call from 31 Oct to 29 Nov "
    "2026: 87,922 calls, 42.1M input + 12.7M output tokens, $314.97. Opus 5.5: 25,921 calls (29%) and $226.97 (72%). "
    "GPT-6 Luna: 8,147 calls, $0.60. Right: Anthropic's weekly limits as announced on 28 Jul 2025 (TechCrunch): two "
    "weekly limits, one overall and one for the top model; limits trigger on tokens, not time; $200 Max estimate 24-40 "
    "hours of Opus per week. Anthropic no longer publishes hour figures; say the date."))
label(s, X0, 2.0, 7.5, "This talk's own eval, one month · spend ledger")
for k, (big, small) in enumerate((("87,922", "Bedrock calls"), ("54.8M", "tokens"), ("$314.97", "spent"))):
    stat(s, X0 + k * 2.55, 2.35, 2.45, big, small, color=ORANGE if k == 2 else WHITE, size=40)
card(s, X0, 4.0, 7.45, 2.15, "Even we defaulted to the biggest model", [
    "Opus made 29% of the calls and took 72% of the bill: $227.",
    "Luna made 8,147 calls for $0.60 in total."], head_size=17)
box(s, 8.05, 2.0, 4.91, 4.15, CARD2)
label(s, 8.3, 2.2, 4.4, "The flat tier has a meter too")
text(s, 8.3, 2.65, 4.4, 3.4, [
    [("Two weekly limits: ", {"bold": True}), ("one for all models, one for the top model.", {})],
    [("They trigger on tokens, ", {"bold": True}), ("not on hours.", {})],
    [("$200 Max: 24–40 h of Opus a week", {"bold": True, "color": ORANGE}), (" (Anthropic estimate, Jul 2025).", {})],
    [("Anthropic via TechCrunch, 28 Jul 2025", {"size": 11, "color": MUTED})]], size=15)

# 8 — sub-agents: published multipliers, our prices
s = new("Title Only", "Agents firing sub-agents: the bill multiplies", notes=(
    "Anthropic Engineering, 'How we built our multi-agent research system': agents use about 4x the tokens of chat, "
    "multi-agent systems about 15x; token usage alone explains 80% of performance variance; Opus 4 lead + Sonnet 4 "
    "sub-agents beat single-agent Opus 4 by 90.2% on their research eval. Prices: our ledger's mean cost per call, "
    "Opus 5.5 $0.00876 (683 in / 261 out tokens), GPT-6 Luna $0.00007; x15 for a multi-agent turn."))
box(s, X0, 2.3, 2.4, 0.9, ORANGE, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, X0, 2.45, 2.4, 0.6, "lead agent", size=16, bold=True, color=RGBColor(0, 0, 0), align=PP_ALIGN.CENTER)
for i in range(5):
    y = 1.95 + i * 0.85
    box(s, 3.6, y, 2.0, 0.62, CARD2, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    text(s, 3.6, y + 0.14, 2.0, 0.4, f"sub-agent {i + 1}", size=13, color=WHITE, align=PP_ALIGN.CENTER)
    ln = s.shapes.add_connector(1, Inches(X0 + 2.4), Inches(2.75), Inches(3.6), Inches(y + 0.31))
    ln.line.color.rgb = MUTED
stat(s, 6.3, 1.95, 2.1, "4×", "tokens: agent vs chat", color=WHITE, size=48)
stat(s, 8.5, 1.95, 2.1, "15×", "multi-agent vs chat", color=ORANGE, size=48)
stat(s, 10.7, 1.95, 2.2, "80%", "of quality variance is token use", color=WHITE, size=48)
card(s, 6.3, 3.6, 6.66, 1.55, "Anthropic routes inside its own agents", [
    "Opus lead + Sonnet sub-agents beat single-agent Opus by 90.2%."], head_size=16, accent=GREEN)
text(s, 6.3, 5.35, 6.66, 0.9, [[("One Opus call in our eval: $0.0088. ", {"bold": True}),
                               ("× 15 ≈ $0.13 per multi-agent turn. Luna: $0.001.", {})],
                              [("Anthropic Engineering, multi-agent research system · demo/data/spend_ledger.jsonl", {"size": 11, "color": MUTED})]],
     size=15)

# 9 — the idea
s = new("Quote", "Route each request to the most efficient model that is still effective enough for it", notes=(
    "Board: b2-question (quality vs cost + latency curve). The question is a point on a curve, not one number."))
s.placeholders[14].text = "THE IDEA"
s.placeholders[15].text = "Efficient: cost and latency. Effective: measured quality."

# 10 — datasets
s = new("Title Only", "Nine public datasets, plus a mixed set", notes=(
    "All pinned to a Hub commit and sha256 (demo/data/build_*.py, docs/datasets/DATASETS-*.md). Dev from train/dev "
    "splits, held-out from test, zero overlap; held-out read once per frozen router. BigCodeBench: 297 of 300 held-out "
    "items (3 gold solutions need network). Mixed set: demo/DATASETS.md. All items pooled: demo/data/mixed_unified/."))
DS = [("ARC", "science multiple choice", "allenai/ai2_arc", "300"),
      ("SQuAD 2.0", "reading comprehension, incl. unanswerable", "rajpurkar/squad_v2", "300"),
      ("IFEval", "verifiable instructions", "google/IFEval", "300"),
      ("BigCodeBench", "Python with unit tests (v0.1.4)", "bigcode/bigcodebench", "297"),
      ("MMLU-Pro", "10-option knowledge", "TIGER-Lab/MMLU-Pro", "300"),
      ("BIG-Bench Hard", "multi-step reasoning", "suzgunmirac/BIG-Bench-Hard (GitHub)", "300"),
      ("DROP", "numeric reasoning over passages", "ucinlp/drop", "300"),
      ("CLINC150", "intents incl. out-of-scope", "clinc/clinc_oos (plus)", "300"),
      ("Banking77", "77 banking intents", "PolyAI/banking77", "300"),
      ("Mixed", "FAQ, contract extraction, math, out-of-scope", "Banking77 + CLINC + GSM8K + CUAD", "1,350")]
cw, gap = 2.36, 0.195
for k, (name, what, src, n) in enumerate(DS):
    r, c = divmod(k, 5)
    x, y = X0 + c * (cw + gap), 2.0 + r * 2.2
    fill = RGBColor(0x33, 0x22, 0x15) if name == "Mixed" else CARD
    box(s, x, y, cw, 2.0, fill)
    text(s, x + 0.15, y + 0.12, cw - 0.3, 0.4, name, size=17, bold=True, color=ORANGE if name == "Mixed" else WHITE)
    text(s, x + 0.15, y + 0.55, cw - 0.3, 0.6, what, size=12, color=WHITE)
    text(s, x + 0.15, y + 1.2, cw - 0.3, 0.4, src, size=10, color=GREY)
    text(s, x + 0.15, y + 1.58, cw - 0.3, 0.3, f"held-out {n}", size=11, bold=True, color=GREY)
text(s, X0, 6.45, W, 0.3, "Pinned commit + sha256 · dev from train, held-out from test, zero overlap · same generic prompt for every model",
     size=11, color=MUTED)

# 11 — the board (placeholder, nothing to say on the slide)
s = new("Blank", notes=(
    "Board placeholder: draw a message on the left, the models on the right, and leave the middle empty. "
    "Say nothing about the empty space yet; every router version is drawn into it."))
if s.shapes.title is not None:
    s.shapes.title._element.getparent().remove(s.shapes.title._element)
box(s, 1.0, 3.1, 2.4, 1.3, CARD2, line=WHITE, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 1.0, 3.5, 2.4, 0.5, "request", size=22, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
for i, (m, cost, col) in enumerate((("Luna", "$", GREEN), ("Sonnet", "$$", WHITE), ("Opus", "$$$", ORANGE))):
    y = 1.6 + i * 1.6
    box(s, 9.6, y, 2.8, 1.15, CARD2, line=col, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    text(s, 9.6, y + 0.3, 2.8, 0.5, f"{m}   {cost}", size=22, bold=True, color=col, align=PP_ALIGN.CENTER)

# 12 — the question
s = new("Quote", "The solution is a router. How should we route requests?", notes=(
    "A router is an if-statement. The hard part is knowing which branch is good enough: that's an eval problem."))
s.placeholders[14].text = "THE QUESTION"
s.placeholders[15].text = "Dev → freeze + hash → held-out once"

# 13 — section
s = new("Section Header", "Solution #1: route statically", notes=(
    "Static = decided before any traffic is seen: every request goes to the model you trust, Opus. No routing at all."))

# 14 — first run, Opus on everything
s = new("Title Only", "Baseline: everything to Opus", notes=(
    "The habit from slide 5, measured: every request to the largest model. Everything after is compared with this. Held-out, recorded always-Opus arm (Opus 5.5 medium), 2,697 items. Source: BENCHMARK.md, 'Pass rates, all four "
    "arms' and 'Held-out, nine datasets'. Mixed set: board b5 (Plan D held-out, 1,350 items, Opus judge)."))
demo_tag(s, 1)
cd = CategoryChartData()
cd.categories = ["ARC", "SQuAD", "IFEval", "BCB", "MMLU-Pro", "BBH", "DROP", "CLINC", "Bank77"]
cd.add_series("Opus 5.5 pass rate", (99.7, 88.0, 94.0, 92.9, 92.7, 98.3, 89.7, 96.7, 86.0))
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(X0), Inches(2.0), Inches(8.4), Inches(4.4), cd)
ch = gf.chart
style_chart(ch)
ch.has_title = True
ch.chart_title.text_frame.text = "Opus 5.5 pass rate, held-out"
for run in ch.chart_title.text_frame.paragraphs[0].runs:
    run.font.size = Pt(13)
    run.font.color.rgb = GREY
pl = ch.plots[0]
pl.gap_width = 60
pl.has_data_labels = True
pl.data_labels.number_format = '0.0'
pl.data_labels.number_format_is_linked = False
pl.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
pl.data_labels.font.size = Pt(11)
pl.data_labels.font.color.rgb = WHITE
pl.series[0].format.fill.solid()
pl.series[0].format.fill.fore_color.rgb = ORANGE
va = ch.value_axis
va.minimum_scale, va.maximum_scale = 50, 100
va.has_major_gridlines = False
va.visible = False
ch.category_axis.tick_labels.font.color.rgb = GREY
ch.category_axis.format.line.color.rgb = MUTED
stat(s, 9.2, 2.1, 3.7, "93.1%", "mean pass rate, nine datasets", color=WHITE)
stat(s, 9.2, 3.65, 3.7, "$26.50", "for 2,697 answers", color=ORANGE)
text(s, 9.2, 5.25, 3.7, 1.0, [[("Mixed set: ", {"bold": True}), ("72.9% for $13.84 (1,350 answers)", {})],
                              [("The habit, at full price.", {"color": ORANGE, "bold": True})]], size=14, color=GREY)

# 15a — route statically: one model for everything
s = new("Title Only", "Route statically: one model for everything", notes=(
    "Solution #1. Pick one model for all traffic from an eval on a representative sample: no router, no per-request "
    "decision. It does not need every message in advance, only a sample. The three options are the recorded always-arms "
    "on the nine held-out sets (BENCHMARK.md 'Held-out, nine datasets'); mixed set from board b5. Which one you freeze "
    "is your point on the curve. Demo: cli.py run --config always-sonnet / always-opus (mixed dev replay)."))
demo_tag(s, 2)
OPTS = [("Luna", "73.9%", "$0.19", "−19.2 pp", "99% cheaper", GREY, CARD),
        ("Sonnet", "86.3%", "$8.81", "−6.8 pp", "67% cheaper", ORANGE, RGBColor(0x33, 0x22, 0x15)),
        ("Opus", "93.1%", "$26.50", "baseline", "", GREY, CARD)]
for k, (m, acc, usd, gap, cheaper, col, fill) in enumerate(OPTS):
    x = X0 + k * 4.26
    box(s, x, 2.0, 4.06, 2.75, fill, line=col if m == "Sonnet" else None)
    text(s, x + 0.25, 2.15, 3.6, 0.5, f"Always {m}", size=20, bold=True, color=col if m == "Sonnet" else WHITE)
    stat(s, x + 0.25, 2.7, 1.8, acc, "pass rate", color=WHITE, size=36)
    stat(s, x + 2.1, 2.7, 1.8, usd, "2,697 answers", color=ORANGE if m != "Luna" else GREEN, size=36)
    text(s, x + 0.25, 4.15, 3.6, 0.4, f"{gap}   {cheaper}".strip(), size=14, bold=True, color=GREY)
text(s, X0, 5.0, W, 1.3, [[("Needs a representative sample, not every message. ", {"bold": True}),
                          ("The model you freeze is your point on the curve.", {})],
                         [("Mixed set: Sonnet ties Opus, 72.7% vs 72.9%, at −64% cost.", {"color": GREY})]], size=16)

board_slide("static: one model for everything", [("fixed choice", "set once, from a sample")], ["Sonnet"],
            [("sample of traffic", "representative, labelled"), ("answer it 3 ways", "Luna, Sonnet, Opus · same prompt"),
             ("pick one model", "your point on the curve"), ("freeze + hash", "config before held-out")],
            "Draw: request → one box 'fixed choice' → a single arrow to the chosen model (Sonnet here). Nothing decides per request.")

# 15 — why not choose per dataset
s = new("Title Only", "Per dataset? Only with hindsight", notes=(
    "Hindsight number, $0 replay of recorded answers: per dataset, the cheapest of Luna / Sonnet / Opus within 2 pp of the best dev150 pass rate (ARC → Luna, DROP → Sonnet, the rest → Opus) gives 92.8% for $24.17 on held-out, vs 93.1% / $26.50 all-Opus (demo/data/live/plan.json before the static change; live_routers history). It is not affordable: it needs to know, for every incoming request, which dataset it belongs to, and the traffic in advance to choose. "
    "Picking Luna for ARC or Sonnet for DROP is hindsight: it needs every message in advance, labelled by type. "
    "Production traffic arrives one request at a time, unlabelled, and the mix shifts. So the static choice is the safe "
    "one, Opus for everything (previous slide), and anything cheaper needs a decision per request: a router. "
    "Luca's answer 1: sometimes the best router is no router, but you need an eval to know, and a router to make the "
    "call with a safety net."))
stat(s, X0, 1.95, 3.0, "92.8%", "vs 93.1% all-Opus", color=GREY, size=44)
stat(s, 3.5, 1.95, 3.0, "−8.8%", "cost vs all-Opus", color=GREY, size=44)
text(s, 6.9, 2.0, 6.06, 1.0, [[("Not affordable: ", {"bold": True, "color": ORANGE}),
                              ("we don't know our questions in advance, so we can't know which model each one needs.", {})]], size=18)
card(s, X0, 3.3, 4.06, 2.7, "You don't have the messages", ["Requests arrive one at a time.",
                                                            "You can't route on data you haven't seen yet."], head_size=17)
card(s, X0 + 4.26, 3.3, 4.06, 2.7, "They don't come labelled", ["Nobody tags a request as FAQ, maths or code.",
                                                                "The type has to be inferred, request by request."],
     head_size=17, accent=BLUE)
card(s, X0 + 8.52, 3.3, 4.06, 2.7, "The mix keeps moving", ["A launch, a season or a new feature shifts the traffic.",
                                                           "A choice made last month is stale today."],
     head_size=17, accent=RED)
text(s, X0, 6.25, W, 0.35, "So: decide per request. That needs a router, and an eval to trust it.", size=14, bold=True, color=WHITE)

# 16 — mixed traffic
s = new("Title Only", "Real traffic doesn't come labelled", notes=(
    "Plan D on the mixed held-out set (1,350 items, fresh answers, Opus judge on every answer), board b5-mixed. "
    "A fixed type→model table, but a Decider predicts the type: FAQ, reasoning, out-of-scope → Sonnet; extraction → "
    "Sonnet if the Decider is ≥ 0.90 confident, else Opus. The interval includes zero: a tie, not a win. "
    "Judging adds ≈ $10.7 per arm on top. Demo: cli.py run --config headline --rule opus."))
demo_tag(s, 3)
rows = [["mixed held-out, 1,350", "quality", "answers $", "p50"],
        ["routed (Sonnet; Opus if extraction is unsure)", "74.1%", "$6.74", "3.2 s"],
        ["always Opus", "72.9%", "$13.84", "5.1 s"],
        ["always Sonnet", "72.7%", "$4.94", "2.7 s"]]
table(s, X0, 2.05, 8.2, rows, [4.6, 1.2, 1.2, 1.2], size=14, row_h=0.5, highlight=1)
stat(s, 9.0, 2.0, 3.9, "−51%", "answer cost vs Opus", color=ORANGE)
stat(s, 9.0, 3.6, 3.9, "+1.26 pp", "[−0.15, +2.59]: a tie", color=WHITE, size=40)
text(s, X0, 4.4, 8.2, 1.9, [[("Routing pays where it is targeted: ", {"bold": True, "color": GREEN}),
                             ("vs always Sonnet, +1.4 pp [0.00, +2.89] for +36% answer cost, all from extraction (+9.0 pp). "
                              "254 of 1,350 requests went to Opus.", {})],
                            [("A classifier picks the type first. ", {"bold": True}),
                             ("Its errors are part of the result: that is the first thing to unfold.", {})]], size=15)

board_slide("Plan D (mixed traffic)", [("Decider", "type + confidence"), ("policy table", "type → model")], ["Sonnet", "Opus"],
            [("dev 360 (mixed)", "4 request types"), ("answers + Opus judge", "per type"),
             ("per-type quality target", "≥ 98% of Opus"), ("freeze + hash", "before held-out")],
            "Draw: request → Decider (predicts FAQ / extraction / reasoning / out-of-scope with a confidence) → policy table → "
            "Sonnet, or Opus when extraction is unsure (confidence < 0.90). Low confidence falls back UP.")

# 17 — section
s = new("Section Header", "Building the router, one version at a time", notes=(
    "Board: bm-models then bv1, bv2, bv3. Same method every time (b3); only the rule changes. Held-out mean over the "
    "nine datasets, 2,697 items; BENCHMARK.md 'Held-out, nine datasets'."))

# 17b — how to read the next slides
s = new("Title Only", "How to read the next slides", notes=(
    "Glossary for v1 to v3 and the curve. λ and the L-points: BENCHMARK.md 'Router v3' (frozen λ from "
    "demo/data/summary/v3_dev.json; L86 = λ ∞ and equals L80 on gold). Gold vs judge: the judge audit flags SQuAD, "
    "IFEval, BigCodeBench and DROP as POOR, so the headline uses gold."))
TERMS = [
    ("Luna · Sonnet · Opus", "GPT-6 Luna (effort none) $ · Sonnet 5.5 medium $$ · Opus 5.5 medium $$$, on Amazon Bedrock"),
    ("dev · held-out", "dev tunes the rule (40 items/dataset in v1, 150 in v2–v3) · held-out: 2,697 items, read once"),
    ("freeze + hash", "the rule is written down and hashed before held-out is opened; the result is checked against the hash"),
    ("gold · judge", "gold: pass/fail from the reference answer · judge: an LLM grades it without seeing gold"),
    ("Decider · category", "a small local model labels each request (category + confidence); the rule maps it to a model"),
    ("λ (lambda)", "dollars per 1,000 answers you accept to pay for one more accuracy point"),
    ("L50 · L80", "frozen λ: smallest λ whose dev cost reaches 50% / 80% of always-Opus (L86 = ∞ = L80)"),
    ("pp · cost saved · L / S / O", "points given up vs always-Opus · % of answer cost saved · share of requests sent to each model"),
]
box(s, X0, 1.85, W, 1.12, CARD2)
label(s, X0 + 0.2, 1.93, 6.0, "The method · the same for every version", color=ORANGE)
METHOD = ["Public, labelled task sets, pinned to a version", "Same generic prompt for every model, no per-task tuning",
          "Measure quality, cost and latency on every answer", "Every routing decision and every call is logged"]
for i, m in enumerate(METHOD):
    text(s, X0 + 0.2 + (i % 2) * 6.3, 2.25 + (i // 2) * 0.34, 6.1, 0.32, "•  " + m, size=13, color=WHITE)
for i, (term, meaning) in enumerate(TERMS):
    y = 3.1 + i * 0.47
    box(s, X0, y, W, 0.43, CARD if i % 2 == 0 else CARD2)
    text(s, X0 + 0.2, y + 0.07, 3.3, 0.33, term, size=14, bold=True, color=ORANGE)
    text(s, X0 + 3.6, y + 0.08, 8.8, 0.33, meaning, size=13, color=WHITE)

VERS = [
    ("Router v1: Luna or Opus, from 40 dev items", 4, "86.3%", "$13.20", "6.8 pp", "50.2%", "42.8%", "53.5 / 0 / 46.5",
     ["Per category, Opus only if it passed more than one more dev item than Luna.",
      "Never Sonnet. Frozen before any held-out answer."],
     "Same accuracy as the static Sonnet choice (86.3%) at 50% more cost: 40 dev items picked the wrong model.",
     "Board bv1-router. Freeze bfa56b9 / b7d1b9b, held-out 140c1b7. Live: live_run.py --router v1."),
    ("Router v2: same question, 150 dev items", 5, "91.4%", "$22.84", "1.7 pp", "13.8%", "17.7%", "24.0 / 0 / 76.0",
     ["Opus if it beats Luna by more than max(1, 5% of the category).",
      "More evidence: Opus wins almost everywhere."],
     "Close to Opus quality, but only 13.8% cheaper. ARC: all to Luna, 97.3% vs 99.7%, ~135× cheaper, ~4× faster (p50 0.55 s vs 2.2 s).",
     "Board bv2-router and b4-arc (ARC, gives up 2.33 pp [0.67, 4.33]). Freeze a9d5b8e, held-out 87c66e6. Demo: cli.py run --router v2."),
]
for title, step, acc, usd, gave, saved, p50, mix, rule, take, note in VERS:
    s = new("Title Only", title, notes=note + " Source: BENCHMARK.md.")
    demo_tag(s, step)
    stat(s, X0, 2.0, 3.0, acc, "mean pass rate", color=WHITE)
    stat(s, 3.5, 2.0, 3.0, usd, "answer cost, 2,697 items", color=ORANGE)
    stat(s, 6.6, 2.0, 3.0, f"−{gave}", "vs always-Opus", color=WHITE)
    stat(s, 9.7, 2.0, 3.2, f"{saved}", "cost saved vs Opus", color=GREEN)
    card(s, X0, 3.85, 6.15, 2.3, "The rule", rule, head_size=16)
    card(s, 6.81, 3.85, 6.15, 2.3, "What happened", [take, f"Mix Luna / Sonnet / Opus: {mix}%   ·   p50 saved {p50}"],
         head_size=16, accent=GREEN)
    if step == 4:
        board_slide("router v1", [("Decider", "category per dataset"), ("tier map", "category → Luna | Opus")], ["Luna", "Opus"],
                    [("dev: 40 items", "per dataset"), ("answers: Luna + Opus", "gold pass/fail"),
                     ("rule per category", "Opus if it wins by > 1 dev item"), ("freeze + hash", "before held-out")],
                    "Draw: request → Decider (category) → tier map → Luna or Opus. Offline: 40 dev items, Opus only if it "
                    "passes more than one more item than Luna in that category. Never Sonnet.")
    else:
        board_slide("router v2", [("Decider", "category (criteria v3)"), ("tier map", "category → Luna | Opus")], ["Luna", "Opus"],
                    [("dev: 150 items", "per dataset"), ("answers: Luna + Opus", "gold pass/fail"),
                     ("rule per category", "Opus if it wins by > max(1, 5%)"), ("freeze + hash", "before held-out")],
                    "Draw: same shape as v1; only the offline row changes: 150 dev items and a 5% margin. Still never Sonnet.")

# 20 — v3
s = new("Title Only", "Router v3: you set the price of accuracy", notes=(
    "Idea: instead of a fixed margin, a human sets λ, the dollars per 1,000 answers they accept to pay for one more "
    "accuracy point. Each λ gives a different frozen router: L50 is cheaper, L80 is more accurate. Neither wins; you pick one. "
    "Board bv3-router. Pre-register 05c6181, freeze 42b2f8f, held-out ffe39d7. λ = USD per 1,000 answers per accuracy "
    "point, set on dev. L80 = L86 on gold. Demo: cli.py run (default L50 and L80). BENCHMARK.md 'Router v3'."))
demo_tag(s, 6)
text(s, X0, 1.62, W, 0.4, [[("λ = what one more accuracy point is worth to you, in $ per 1,000 answers. ", {"color": WHITE}),
                           ("Each λ freezes a different router.", {"color": ORANGE, "bold": True})]], size=16)
card(s, X0, 2.05, 4.3, 4.1, "The rule", [
    "Adds Sonnet to the pool.",
    "Keep the cheapest model unless a pricier one buys accuracy at no more than λ per point.",
    "A human sets λ on dev; the config is hashed; held-out is read once."], head_size=16)
rows = [["held-out, 2,697", "λ", "accuracy", "$", "vs Opus", "saved", "L / S / O %"],
        ["v3 L50", "$1.00", "90.3%", "$14.93", "−2.8 pp", "43.7%", "24.5 / 34.0 / 41.5"],
        ["v3 L80", "$5.01", "92.5%", "$22.91", "−0.6 pp", "13.5%", "11.3 / 20.2 / 68.5"],
        ["v2 (for reference)", "—", "91.4%", "$22.84", "−1.7 pp", "13.8%", "24.0 / 0 / 76.0"]]
table(s, 4.9, 2.05, 8.06, rows, [1.75, 0.75, 1.0, 0.95, 1.0, 0.85, 1.76], size=13, row_h=0.5)
text(s, 4.9, 4.4, 8.06, 1.7, [[("L50: ", {"bold": True}), ("1.1 pp below v2 at 35% less cost.", {})],
                              [("L80: ", {"bold": True}), ("1.1 pp above v2 at the same cost.", {})],
                              [("Neither is “better”: they are two points, and you pick one.", {"color": ORANGE, "bold": True})]], size=16)

board_slide("router v3 (λ)", [("Decider", "category"), ("λ policy", "cheapest unless a pricier model buys points ≤ λ")],
            ["Luna", "Sonnet", "Opus"],
            [("dev: 150 items", "Luna, Sonnet, Opus answers"), ("quality gain + extra cost", "per category, vs Luna"),
             ("human sets λ", "L50 / L80 from dev cost"), ("freeze + hash", "one router per λ")],
            "Draw: v2's shape plus Sonnet as a third branch, and a dial labelled λ on the policy box. Offline: a human picks λ on dev; each λ freezes its own router. "
            "Then close the loop: judged production samples grow the eval set; on a trigger the λ policy is re-tuned and frozen again (A); "
            "or the category's model moves up during traffic when Opus and Sol agree it fails (B, v3_online).", loop="the λ policy")

# 21 — same method different curves
s = new("Title Only", "Same method, different curves", notes=(
    "Board b6. Router v3 gold, held-out once. Judge-only is not the headline here: the judge audit is POOR on SQuAD, "
    "IFEval, BigCodeBench, DROP. BENCHMARK.md 'Per dataset'."))
for i, (name, base, lines) in enumerate((
        ("SQuAD 2.0", "Luna 67.0 · Sonnet 77.0 · Opus 88.0", ["v3 L50–L86: 87.7%", "0.3 pp given up", "0.8% cost saved", "295 of 300 go to Opus"]),
        ("IFEval", "Luna 85.0 · Sonnet 87.7 · Opus 94.0", ["L50: 90.0%, −4.0 pp, 61.4% saved", "L80: 93.7%, −0.3 pp, 3.2% saved", "the dial is visible"]),
        ("BigCodeBench", "Luna 49.2 · Sonnet 66.7 · Opus 92.9", ["L50: 86.9%, −6.1 pp, 18.2% saved", "L60+: 92.9%, 0% saved", "cheaper only with a real gap"]))):
    x = X0 + i * 4.24
    box(s, x, 2.05, 4.1, 4.1, CARD)
    text(s, x + 0.2, 2.2, 3.7, 0.5, name, size=20, bold=True, color=WHITE)
    text(s, x + 0.2, 2.75, 3.7, 0.4, base, size=12, color=GREY)
    text(s, x + 0.2, 3.3, 3.7, 2.7, lines, size=15, color=WHITE)
text(s, X0, 6.3, W, 0.3, "Where routing pays depends on the task, and on the λ you set", size=13, color=ORANGE, bold=True)

# 22 — cascade
s = new("Title Only", "Keep deciding: the cascade", notes=(
    "docs/DESIGN-eval-driven-cascade.md, implemented in demo/live_cascade.py. Tier 1 GPT-6 Luna (none), check by "
    "DeepSeek V3.2 (another family; it sees request + answer, never the gold), τ1/τ2 tuned on pooled dev150 checks "
    "and frozen (data/live/cascade.frozen.json). Rule: lowest dev cost with dev accuracy ≥ always-Sonnet. "
    "BigCodeBench uses the same check, not the unit tests (they are the gold). Results come from the live run."))
demo_tag(s, 7)
steps = [("Luna", GREEN), ("check", GREY), ("Sonnet", WHITE), ("check", GREY), ("Opus", ORANGE)]
for i, (t, col) in enumerate(steps):
    x = X0 + i * 2.55
    box(s, x, 2.2, 2.1, 0.95, CARD2, line=col, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    text(s, x, 2.45, 2.1, 0.5, t, size=20, bold=True, color=col, align=PP_ALIGN.CENTER)
    if i < 4:
        a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + 2.15), Inches(2.5), Inches(0.35), Inches(0.35))
        a.fill.solid()
        a.fill.fore_color.rgb = MUTED
        a.line.fill.background()
text(s, X0, 3.3, W, 0.4, "release when the check is confident (≥ τ) · escalate upward only · an empty or truncated answer escalates without a check",
     size=13, color=GREY)
card(s, X0, 3.95, 6.15, 2.2, "Why it can pay", ["Most requests never leave the cheapest model.",
                                                "The check is cheap and independent: another model family."], head_size=16)
card(s, 6.81, 3.95, 6.15, 2.2, "What it costs", ["Every request pays a check; escalated ones pay twice.",
                                                 "Checking is sequential: slower than one call."],
     head_size=16, accent=RED)

def _cascade_extra(s):
    for cx in (X0 + 1.4 + 0.5 + 2.15, X0 + 1.4 + 0.5 + 3 * 2.15):
        text(s, cx - 0.2, 4.08, 2.2, 0.35, "≥ τ → release", size=12, bold=True, color=GREEN, align=PP_ALIGN.CENTER)


board_slide("cascade", [("Luna", "answers first"), ("check ≥ τ1?", "DeepSeek V3.2"), ("Sonnet", "fresh answer"),
                        ("check ≥ τ2?", "DeepSeek V3.2")], ["Opus"],
            [("dev150 answers", "Luna + Sonnet, cached"), ("dev checks", "DeepSeek sees request + answer"),
             ("pick τ1, τ2", "cheapest with acc ≥ always-Sonnet"), ("freeze + hash", "before held-out")],
            "Draw: request → Luna → check; confident (≥ τ1) → release Luna's answer; else → Sonnet → check; ≥ τ2 → release; "
            "else → Opus (last tier, no check). Escalation only goes up; an empty or truncated answer escalates without a check.",
            extra=_cascade_extra, dw=1.75, step=2.15, rw=1.4, mw=1.9, loop="τ1 / τ2")

# 22b — close the loop
s = new("Title Only", "Close the loop with the eval set", notes=(
    "Applies to the cascade (τ1, τ2) and v3 (λ policy). A is the method: offline, closed on the eval set, held-out "
    "never feeds back (demo/src/routing_demo/harness/live_loop.py retune; on dev150 it reproduces frozen v3 exactly). "
    "B is a measured variant: every answer judged by Opus and Sol; agreement is the signal; disagreement goes to "
    "Astra / Fable or a human. Earlier attempt at B in this repo (dynamic router, Nova Micro / Opus, cheap judge): "
    "70.9% vs 85.6% for the static rule on held-out, because confidently wrong requests were never judged "
    "(docs/notebook/DISCUSSION.md §8). Live results for cascade_online and v3_online: pending."))
demo_tag(s, 8)
card(s, X0, 2.0, 6.15, 3.55, "A · offline, on the eval set (the method)", [
    "Judged production samples grow the eval set.",
    "On a trigger (new items, new model or price, drift): re-tune τ / λ, freeze a new version with its parent hash.",
    "Check it once on a sealed held-out set, then deploy. Held-out never feeds back."], head_size=17, accent=GREEN)
card(s, 6.81, 2.0, 6.15, 3.55, "B · online, during traffic (measured variant)", [
    "Opus and Sol judge every answer. Agree: a learning signal. Disagree: Astra / Fable or a human.",
    "Cascade: τ moves ±0.05 per dataset. v3: a failing category moves one model up, never down.",
    "Earlier attempt here: 70.9% vs 85.6% for the static rule."], head_size=17, accent=ORANGE)
text(s, X0, 5.85, W, 0.5, [[("The loop costs money too: ", {"bold": True}),
                            ("judging every answer adds ≈ $13–20 per 2,697 items, and it counts in total cost.", {})]],
     size=15, color=WHITE)

# 23 — the scoreboard
s = new("Title Only", "No version wins: you pick the point", notes=(
    "Held-out, nine datasets, 2,697 items; x = answer cost, reversed ($30 on the left, $0 on the right), y = unweighted mean pass rate (BENCHMARK.md 'Held-out, "
    "nine datasets'). The line joins the points nothing beats on both cost and accuracy. v1 is the only point beaten on "
    "both axes, by static Sonnet. Grey points are the static single-model choices; Opus is the baseline. Cascade added after the live run."))
pts = [("Luna", 0.19, 73.9), ("Sonnet", 8.81, 86.3), ("v3 L50", 14.93, 90.3), ("v2", 22.84, 91.4), ("v3 L80", 22.91, 92.5),
       ("Opus (baseline)", 26.50, 93.1), ("v1", 13.20, 86.3), ("hindsight", 24.17, 92.8)]
FRONT = ["Luna", "Sonnet", "v3 L50", "v2", "v3 L80", "Opus (baseline)"]
xy = XyChartData()
fr = xy.add_series("frontier")
for n, x, y in pts:
    if n in FRONT:
        fr.add_data_point(x, y)
for n, x, y in pts:
    xy.add_series(n).add_data_point(x, y)
gf = s.shapes.add_chart(XL_CHART_TYPE.XY_SCATTER_LINES_NO_MARKERS, Inches(X0), Inches(2.0), Inches(9.0), Inches(4.5), xy)
ch = gf.chart
style_chart(ch)
sers = list(ch.plots[0].series)
sers[0].format.line.color.rgb = MUTED
sers[0].format.line.width = Pt(1.5)
sers[0].format.line.dash_style = 4
sers[0].smooth = False
POS = {"hindsight": XL_LABEL_POSITION.ABOVE, "Opus (baseline)": XL_LABEL_POSITION.BELOW, "v3 L80": XL_LABEL_POSITION.RIGHT, "v2": XL_LABEL_POSITION.BELOW,
       "v1": XL_LABEL_POSITION.BELOW}
for ser, (n, _, _) in zip(sers[1:], pts):
    ser.format.line.fill.background()
    ser.marker.style = 8
    ser.marker.size = 12
    col = {"v1": RED, "Luna": GREY, "Sonnet": GREY, "Opus (baseline)": GREY}.get(n, ORANGE)
    if n == "hindsight":
        ser.marker.format.fill.background()
        ser.marker.format.line.color.rgb = GREY
        ser.marker.format.line.width = Pt(1.5)
    else:
        ser.marker.format.fill.solid()
        ser.marker.format.fill.fore_color.rgb = col
        ser.marker.format.line.color.rgb = col
    pt = ser.points[0]
    pt.data_label.has_text_frame = True
    pt.data_label.text_frame.text = n
    pt.data_label.position = POS.get(n, XL_LABEL_POSITION.LEFT)
    for para in pt.data_label.text_frame.paragraphs:  # rich-text labels: colour the runs, or PowerPoint draws them black
        for run in para.runs:
            run.font.size = Pt(12)
            run.font.color.rgb = WHITE
va, ca = ch.value_axis, ch.category_axis
va.minimum_scale, va.maximum_scale = 70, 95
ca.minimum_scale, ca.maximum_scale = 0, 30
ca.reverse_order = True
from pptx.enum.chart import XL_AXIS_CROSSES
ca.crosses = XL_AXIS_CROSSES.MAXIMUM  # y axis stays on the left, at $30
for ax in (va, ca):
    ax.has_major_gridlines = False
    ax.tick_labels.font.color.rgb = GREY
    ax.tick_labels.font.size = Pt(11)
    ax.format.line.color.rgb = MUTED
ca.tick_labels.number_format = '"$"0'
ca.tick_labels.number_format_is_linked = False
va.tick_labels.number_format = '0"%"'
va.tick_labels.number_format_is_linked = False
text(s, 9.7, 2.1, 3.26, 4.3, [[("Up and to the right is better.", {"bold": True})],
                              [("Grey: one model for everything (static).", {"color": GREY})],
                              [("v1: ", {"bold": True, "color": RED}), ("same accuracy as static Sonnet, 50% more cost.", {})],
                              [("v3 L50 and L80: ", {"bold": True, "color": ORANGE}), ("two points on the line, not one winner.", {})],
                              [("Hollow: per-dataset hindsight, not reachable live.", {"color": GREY, "size": 13})],
                              ], size=15)

# 24 — judge
s = new("Title Only", "Who judges the judge?", notes=(
    "Board d7b-judge. Two judges from different providers on the 360-item dev set: agree 86.3% (κ 0.69), out-of-scope "
    "only 63.4% (κ 0.27); OOS answers passed: Sol 49.9%, Opus 13.3%. Protocol (Luca, 30 Nov): if Opus and Sol agree, "
    "done; if they disagree, escalate to Astra and Fable, or to a human. Judging adds ≈ $10.7 per arm on the mixed run."))
box(s, X0, 2.05, 2.8, 1.0, CARD2, line=WHITE, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, X0, 2.35, 2.8, 0.5, "Opus 5.5", size=20, bold=True, align=PP_ALIGN.CENTER)
box(s, 3.4, 2.05, 2.8, 1.0, CARD2, line=WHITE, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 3.4, 2.35, 2.8, 0.5, "GPT-5.6 Sol", size=20, bold=True, align=PP_ALIGN.CENTER)
text(s, X0, 3.3, 5.8, 1.5, [[("agree → done", {"bold": True, "color": GREEN})],
                            [("disagree → Astra and Fable, or a human", {"bold": True, "color": ORANGE})]], size=18)
stat(s, 6.8, 2.0, 3.0, "86.3%", "agreement, κ 0.69", color=GREEN)
stat(s, 9.9, 2.0, 3.0, "63.4%", "on out-of-scope, κ 0.27", color=RED)
card(s, X0, 4.6, 6.15, 1.55, "Where judges disagree is where routing is hardest", ["Out-of-scope answers passed: Sol 49.9%, Opus 13.3%."],
     head_size=15, accent=WHITE)
card(s, 6.81, 4.6, 6.15, 1.55, "Judge cost counts in total cost", ["Mixed run: judging adds ≈ $10.7 per arm on top of the answers."],
     head_size=15, accent=RED)

# 25 — the question back to the room
s = new("Quote", "Is X% less quality acceptable for Y% less cost and latency? Where would you stop?", notes=(
    "Back to b2 and the room's answers. The numbers express the trade-off; whether it's acceptable is the user's call."))
s.placeholders[14].text = "A HUMAN PICKS THE POINT"
s.placeholders[15].text = "You choose the margin"

# 26 — takeaways
s = new("Title Only", "The router is easy; the eval is the hard part", notes=(
    "Board b10. Monday: turn on invocation logging, sample one request type, label it, validate one judge."))
TK = ["“Always the best model” is a flat-plan habit, not a decision",
      "Measure quality, cost and latency on your own tasks",
      "Tune on dev, freeze with a hash, test once on held-out",
      "The router puts the trade-off in front of you: a human picks the point",
      "Router, cascade, fallback: every switch passes an eval"]
for i, t in enumerate(TK):
    y = 2.3 + i * 0.78
    c = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(X0), Inches(y), Inches(0.5), Inches(0.5))
    c.fill.solid()
    c.fill.fore_color.rgb = ORANGE
    c.line.fill.background()
    text(s, X0, y + 0.08, 0.5, 0.4, str(i + 1), size=16, bold=True, color=RGBColor(0, 0, 0), align=PP_ALIGN.CENTER)
    text(s, X0 + 0.75, y + 0.07, 11.5, 0.45, t, size=18, color=WHITE)
text(s, X0, 6.3, W, 0.3, "Monday: turn on invocation logging, sample one request type, label it, validate one judge", size=13, color=GREY)

end_slide.notes_slide.notes_text_frame.text = "Real ending. Repo and questions."

# =================================================================== order: keep title + end, drop old content slides
sld = p.slides._sldIdLst
ids = list(sld)
old_title, old_end = ids[0], ids[6]
old_mid = ids[1:6]
new_ids = ids[7:]
for e in old_mid:
    rid = e.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
    p.part.drop_rel(rid)
    sld.remove(e)
sld.remove(old_end)
sld.append(old_end)

# =================================================================== animation: fade "…maybe, not so fast." in on click
spid = maybe.shape_id
NS = 'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
timing = f'''<p:timing {NS}><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>
<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst><p:par><p:cTn id="3" fill="hold">
<p:stCondLst><p:cond delay="indefinite"/></p:stCondLst><p:childTnLst><p:par><p:cTn id="4" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst>
<p:childTnLst><p:par><p:cTn id="5" presetID="10" presetClass="entr" presetSubtype="0" fill="hold" grpId="0" nodeType="clickEffect">
<p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst><p:set><p:cBhvr><p:cTn id="6" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>
<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl><p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr><p:to><p:strVal val="visible"/></p:to></p:set>
<p:animEffect transition="in" filter="fade"><p:cBhvr><p:cTn id="7" dur="600"/><p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cBhvr></p:animEffect>
</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn>
<p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>
<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>
</p:childTnLst></p:cTn></p:par></p:tnLst><p:bldLst><p:bldP spid="{spid}" grpId="0"/></p:bldLst></p:timing>'''.replace("\n", "")
el = etree.fromstring(timing)
root = FAKE_THANKS._element
ext = root.find("{http://schemas.openxmlformats.org/presentationml/2006/main}extLst")
if ext is not None:
    ext.addprevious(el)
else:
    root.append(el)

_ = (copy, Emu)
p.save(OUT)
print("slides:", len(p.slides))
