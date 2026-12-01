"""Run a real command in a pseudo-terminal and save its timed output.

    .venv/bin/python capture_term.py NAME "uv run python -m routing_demo.stage.demo act1"  [--cwd DIR] [--cols 100] [--rows 32]

Writes casts/NAME.cast.json (tracked in git, so Part 7 rebuilds from a fresh clone): {cols, rows, cmd, events: [[seconds, "text chunk"], ...]}.
Only the program's OUTPUT is captured; the on-screen typing of the command is added later by the renderer.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import pty
import select
import struct
import subprocess
import termios
import time

import config


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("cmd")
    ap.add_argument("--cwd", default=str(config.ROOT.parent / "demo"))
    ap.add_argument("--cols", type=int, default=100)
    ap.add_argument("--rows", type=int, default=32)
    ap.add_argument("--timeout", type=float, default=420)
    a = ap.parse_args()

    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", a.rows, a.cols, 0, 0))
    env = dict(os.environ, TERM="xterm-256color", COLORTERM="truecolor", COLUMNS=str(a.cols), LINES=str(a.rows),
               PATH=os.environ.get("PATH", "") + ":" + os.path.expanduser("~/.local/bin"), PYTHONUNBUFFERED="1")
    env.pop("NO_COLOR", None)
    t0 = time.perf_counter()
    p = subprocess.Popen(a.cmd, shell=True, cwd=a.cwd, stdin=slave, stdout=slave, stderr=slave, env=env, close_fds=True)
    os.close(slave)
    events, dec = [], __import__("codecs").getincrementaldecoder("utf-8")("replace")
    while True:
        r, _, _ = select.select([master], [], [], 0.2)
        if r:
            try:
                data = os.read(master, 65536)
            except OSError:
                break
            if not data:
                break
            events.append([round(time.perf_counter() - t0, 3), dec.decode(data)])
        elif p.poll() is not None:
            break
        if time.perf_counter() - t0 > a.timeout:
            p.kill()
            raise SystemExit("timeout")
    rc = p.wait()
    out = config.CASTS / f"{a.name}.cast.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(dict(cols=a.cols, rows=a.rows, cmd=a.cmd, rc=rc, seconds=events[-1][0] if events else 0,
                                   events=events)))
    print(f"{a.name}: rc={rc}, {len(events)} chunks, {events[-1][0] if events else 0:.1f}s -> {out}")


if __name__ == "__main__":
    main()
