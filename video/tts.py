"""Text-to-speech through Amazon Polly (aws CLI), cached on disk by voice + text.

Spoken lines come from storyboard-v7.md. script.md and storyboard-v6.md are not read.
"""
from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path

import config

STORYBOARD = Path(__file__).resolve().parent / "storyboard-v7.md"


def read_storyboard() -> str:
    """The talk script. Grey boxes in that file are not spoken."""
    if not STORYBOARD.is_file():
        raise SystemExit(f"missing {STORYBOARD}")
    return STORYBOARD.read_text(encoding="utf-8")


def _part_body(part_no: int) -> str:
    text = read_storyboard()
    parts = re.split(r"(?m)^## Part (\d+)\b", text)
    # parts[0] is the preamble; then (number, body) pairs
    for i in range(1, len(parts), 2):
        if int(parts[i]) == part_no:
            return parts[i + 1]
    raise SystemExit(f"storyboard-v7.md has no Part {part_no}")


def spoken_items(part_no: int) -> list[dict]:
    """LUCA / OLIVIER lines for one part, plus a pause for each room prompt.

    Stage directions (lines starting with '>') are not spoken, except a room
    prompt becomes a silent caption.
    """
    items: list[dict] = []
    for raw in _part_body(part_no).splitlines():
        line = raw.strip()
        said = re.match(r"^\*\*(LUCA|OLIVIER):\*\*\s*(.+)$", line)
        if said:
            items.append({"say": said.group(1), "text": said.group(2).strip()})
            continue
        room = re.match(r"^>\s*❓\s*\*\*ROOM\*\*:?\s*(.*)$", line)
        if room:
            caption = room.group(1).strip() or "The room answers."
            items.append({"pause": 3.0, "caption": caption})
    if not any("say" in it for it in items):
        raise SystemExit(f"storyboard-v7.md Part {part_no} has no spoken lines")
    return items

# Words Polly would mispronounce, spelled the way they should be said. Captions keep the original text.
SPOKEN = [
    (r"\bSLA\b", "S L A"),
    (r"\bp95\b", "P 95"),
    (r"\bLLMs?\b", "L L M"),
    (r"\bPII\b", "P I I"),
    (r"\bIBAN\b", "I-ban"),
    (r"\bAWS\b", "A W S"),
    (r"\bp50\b", "P 50"),
    (r"\bEU\b", "E U"),
    (r"\bECS\b", "E C S"),
    (r"\bEKS\b", "E K S"),
    (r"\bKPI\b", "K P I"),
    (r"\bQR\b", "Q R"),
    (r"Apache 2\.0", "Apache two point zero"),
    (r"pass/fail", "pass or fail"),
    (r"\bS3\b", "S 3"),
]


def spoken_text(text: str) -> str:
    for pat, rep in SPOKEN:
        text = re.sub(pat, rep, text)
    return text


def split_sentences(text: str) -> list[str]:
    """Split on sentence ends followed by a capital. A literal '|' forces a break where that rule can't
    (e.g. before a number: "…91 or 95.| 89.4% is…"); the '|' itself is never spoken or shown."""
    out = []
    for chunk in text.split("|"):
        out += re.split(r"(?<=[.?!])\s+(?=[A-Z\"'(])", chunk.strip())
    return [p for p in out if p]


def synth(speaker_key: str, text: str):
    sp = config.SPEAKERS[speaker_key]
    say = spoken_text(text)
    key = hashlib.sha1(f"{sp['voice']}|{sp['engine']}|{say}".encode()).hexdigest()[:16]
    out = config.BUILD / "tts" / f"{sp['voice']}-{key}.mp3"
    if out.exists() and out.stat().st_size > 0:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["aws", "polly", "synthesize-speech", "--region", config.POLLY_REGION,
         "--engine", sp["engine"], "--voice-id", sp["voice"],
         "--output-format", "mp3", "--text", say, str(out)],
        check=True, capture_output=True)
    return out


def duration(path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       check=True, capture_output=True, text=True)
    return float(r.stdout.strip())

