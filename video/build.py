"""Build one part of the chalk-talk video.

    .venv/bin/python build.py part4            # full build -> build/part4/part4.mp4
    .venv/bin/python build.py part4 --audio    # only synthesize + report timeline (no video)
    .venv/bin/python build.py part4 --stills   # also save a few stills for a quick visual check
"""
from __future__ import annotations

import argparse
import importlib
import json
import subprocess
import sys

import config
import term
import tts


# ---------------------------------------------------------------------- timeline
def find_sentence(sentences, key):
    if isinstance(key, int):
        return key
    for i, sn in enumerate(sentences):
        if key in sn:
            return i
    raise SystemExit(f"anchor {key!r} not found in: {sentences}")


def build_timeline(part):
    """Return (board, replays, events, schedule, runs, total_seconds).

    events:   list of {t0, t1, kind: 'speech'|'room', speaker, text}
    schedule: list of {step, t0, t1, elems: [(id, e0, e1)]}   (board drawing)
    runs:     list of {name, t0, t1}                          (terminal replays)
    """
    board = part.board()
    replays = {n: term.TermReplay(n) for n in getattr(part, "TERM", [])}
    events, anchors, runs = [], [], []
    t = config.TITLE_CARD
    prev_speaker = None
    for item in part.ITEMS:
        if "pause" in item or "wait_term" in item:
            if "wait_term" in item:
                run = next(r for r in runs if r["name"] == item["wait_term"])
                dur = max(0.5, run["t1"] - t)
            else:
                dur = item["pause"]
            for name in item.get("term", []):
                runs.append(dict(name=name, t0=t, t1=t + replays[name].duration))
            events.append(dict(t0=t, t1=t + dur, kind="room", speaker=None, text=item["caption"]))
            t += dur + config.GAP_PARAGRAPH
            prev_speaker = None
            continue
        sp = item["say"]
        if prev_speaker is not None:
            t += config.GAP_SPEAKER if sp != prev_speaker else config.GAP_PARAGRAPH - config.GAP_SENTENCE
        sentences = tts.split_sentences(item["text"])
        draws = {find_sentence(sentences, k): v for k, v in item.get("draw", {}).items()}
        terms = {find_sentence(sentences, k): v for k, v in item.get("term", {}).items()}
        for i, sentence in enumerate(sentences):
            mp3 = tts.synth(sp, sentence)
            d = tts.duration(mp3)
            events.append(dict(t0=t, t1=t + d, kind="speech", speaker=sp, text=sentence, audio=str(mp3)))
            for step in draws.get(i, []):
                anchors.append((t + 0.1, step))
            for name in terms.get(i, []):
                runs.append(dict(name=name, t0=t + 0.1, t1=t + 0.1 + replays[name].duration))
            t += d + config.GAP_SENTENCE
        prev_speaker = sp

    # steps draw one after another, never before their anchor
    schedule, cursor = [], 0.0
    schedule_steps = board.steps if board else []
    by_step = {s: [e for e in board.elems if e["step"] == s] for s in schedule_steps}
    placed = set(board.static) if board else set()
    for at, step in sorted(anchors, key=lambda a: (a[0], schedule_steps.index(a[1]))):
        if step in (board.static if board else ()):
            raise SystemExit(f"step {step} is static but has a draw cue")
        t0 = max(at, cursor)
        elems, c = [], t0
        for e in by_step[step]:
            elems.append((e["id"], c, c + e["seconds"]))
            c += e["seconds"]
        schedule.append(dict(step=step, t0=t0, t1=c, elems=elems))
        cursor = c + config.STEP_GAP
        placed.add(step)
    missing = [s for s in schedule_steps if s not in placed]
    if missing:
        raise SystemExit(f"steps never scheduled: {missing}")
    runs.sort(key=lambda r: r["t0"])
    for r1, r2 in zip(runs, runs[1:]):
        if r2["t0"] < r1["t1"]:
            raise SystemExit(f"terminal runs overlap: {r1['name']} / {r2['name']}")
    end = max([t, cursor] + [r["t1"] for r in runs])
    return board, replays, events, schedule, runs, end + config.END_HOLD


# ---------------------------------------------------------------------- frame states
def state_at(t, board, replays, events, schedule, runs):
    p, pen = {}, None
    if board:
        for e in board.elems:
            if e["step"] in board.static:
                p[e["id"]] = 1.0
    for st in schedule:
        for eid, e0, e1 in st["elems"]:
            if t >= e1:
                p[eid] = 1.0
            elif t > e0:
                p[eid] = (t - e0) / (e1 - e0)
                pen = eid
    caption, room, speaker = "", False, None
    for ev in events:                      # the latest event that has started wins
        if ev["t0"] > t:
            break
        if ev["kind"] == "room":
            caption, room, speaker = (ev["text"], True, None) if t < ev["t1"] else ("", False, None)
        else:                              # captions stay up until the next sentence; the speaker card lights only while talking
            caption, room = ev["text"], False
            speaker = ev["speaker"] if t < ev["t1"] + config.GAP_SENTENCE else None
    # title card fades out after TITLE_CARD - 0.5
    fade_start = config.TITLE_CARD - 0.5
    title = 1.0 if t < fade_start else max(0.0, 1 - (t - fade_start) / 0.5)
    cards = {k: (k == speaker and not room) for k in config.SPEAKERS}
    term_html = None
    if replays:
        started = [r for r in runs if r["t0"] <= t]
        if started:
            r = started[-1]
            term_html = replays[r["name"]].html_at(t - r["t0"])
        else:
            any_r = next(iter(replays.values()))
            term_html = term.TermReplay.idle_html(any_r.cols, any_r.rows)
    return dict(p=p, pen=pen, caption=caption, room=room, cards=cards, title=title, term=term_html)


def frame_times(events, schedule, runs, replays, total):
    """Static intervals get one frame; intervals where a stroke is animating or the title fades get ANIM_FPS."""
    cps = {0.0, total, config.TITLE_CARD - 0.5, config.TITLE_CARD}
    for ev in events:
        cps.update([ev["t0"], ev["t1"], ev["t1"] + config.GAP_SENTENCE])
    for st in schedule:
        for _, e0, e1 in st["elems"]:
            cps.update([e0, e1])
    for r in runs:
        cps.add(r["t0"])
        cps.update(r["t0"] + x for x in replays[r["name"]].times)
    cps = sorted(c for c in cps if 0 <= c <= total)
    anim = [(e0, e1) for st in schedule for _, e0, e1 in st["elems"]] + [(config.TITLE_CARD - 0.5, config.TITLE_CARD)]
    dt = 1.0 / config.ANIM_FPS
    times = []
    for a, b in zip(cps, cps[1:]):
        if b - a < 1e-6:
            continue
        if any(e0 < b - 1e-6 and e1 > a + 1e-6 for e0, e1 in anim):
            x = a
            while x < b - 1e-6:
                times.append(x)
                x += dt
        else:
            times.append(a)
    return times


# ---------------------------------------------------------------------- audio
def build_audio(events, total, out):
    speech = [e for e in events if e["kind"] == "speech"]
    lines, labels = [], []
    for i, e in enumerate(speech):
        g = config.SPEAKERS[e["speaker"]]["gain_db"]
        ms = int(e["t0"] * 1000)
        lines.append(f"[{i}:a]aresample=44100,aformat=channel_layouts=mono,volume={g}dB,adelay={ms}|{ms}[a{i}]")
        labels.append(f"[a{i}]")
    lines.append("".join(labels) + f"amix=inputs={len(speech)}:normalize=0:dropout_transition=0,"
                 f"alimiter=limit=0.9,apad=whole_dur={total:.3f},atrim=0:{total:.3f}[out]")
    script = config.BUILD / "audio_filter.txt"
    script.write_text(";\n".join(lines))
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for e in speech:
        cmd += ["-i", e["audio"]]
    cmd += ["-filter_complex_script", str(script), "-map", "[out]", "-c:a", "aac", "-b:a", "160k", str(out)]
    subprocess.run(cmd, check=True)


# ---------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("part")
    ap.add_argument("--audio", action="store_true", help="synthesize speech and print the timeline only")
    ap.add_argument("--stills", action="store_true", help="keep a few stills for visual checks")
    args = ap.parse_args()

    storyboard = (config.ROOT / "storyboard-v7.md").read_text(encoding="utf-8")
    needle = f"video/parts/{args.part}.py"
    if needle not in storyboard:
        raise SystemExit(f"{needle} is not named in storyboard-v7.md")

    sys.path.insert(0, str(config.ROOT / "parts"))
    part = importlib.import_module(args.part)
    work = config.BUILD / args.part
    (work / "frames").mkdir(parents=True, exist_ok=True)

    board, replays, events, schedule, runs, total = build_timeline(part)
    if replays:
        r0 = next(iter(replays.values()))
        part.META = dict(part.META, term=(r0.cols, r0.rows))
    print(f"timeline: {total:.1f}s ({total / 60:.1f} min), {len(events)} events, {len(schedule)} drawing steps, {len(runs)} terminal runs")
    for r in runs:
        print(f"  term {r['name']:<10} {r['t0']:7.1f} -> {r['t1']:7.1f}")
    for st in schedule:
        print(f"  draw {st['step']:<11} {st['t0']:7.1f} -> {st['t1']:7.1f}")
    (work / "timeline.json").write_text(json.dumps(dict(total=total, events=events, schedule=schedule, runs=runs), indent=1))
    if args.audio:
        return

    audio = work / "audio.m4a"
    build_audio(events, total, audio)

    from render import Renderer
    times = frame_times(events, schedule, runs, replays, total)
    print(f"rendering {len(times)} frames…")
    r = Renderer(board, part.META)
    listing = []
    try:
        for i, t in enumerate(times):
            path = work / "frames" / f"f{i:05d}.png"
            r.frame(state_at(t, board, replays, events, schedule, runs), path)
            nxt = times[i + 1] if i + 1 < len(times) else total
            listing.append((path, max(nxt - t, 1.0 / config.OUT_FPS)))
            if i % 100 == 0:
                print(f"  {i}/{len(times)}", flush=True)
    finally:
        r.close()

    concat = work / "frames.txt"
    with concat.open("w") as f:
        for path, d in listing:
            f.write(f"file '{path}'\nduration {d:.4f}\n")
        f.write(f"file '{listing[-1][0]}'\n")
    out = work / f"{part.META['id']}.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat), "-i", str(audio),
         "-vf", f"fps={config.OUT_FPS},format=yuv420p", "-c:v", "libx264", "-crf", "18", "-preset", "medium",
         "-c:a", "copy", "-t", f"{total:.3f}", "-movflags", "+faststart", str(out)], check=True)
    print(f"done: {out}")


if __name__ == "__main__":
    main()
