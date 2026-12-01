"""A public checkout must not point at a machine workspace root outside recorded data."""
from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
NEEDLE = "/" + "workspace"
SKIP_DIR_NAMES = {".git", ".venv", "__pycache__"}


def test_no_workspace_paths_outside_data():
    bad = []
    for path in _files(ROOT):
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if NEEDLE in text:
            bad.append(path.relative_to(ROOT).as_posix())
    assert bad == []


def _files(root: pathlib.Path):
    for path in root.iterdir():
        rel = path.relative_to(ROOT).as_posix()
        if rel == "demo/data" or path.name in SKIP_DIR_NAMES:
            continue
        if path.is_dir():
            yield from _files(path)
        elif path.is_file():
            yield path
