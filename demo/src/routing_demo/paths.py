"""Where things live. The one place that resolves repository locations.

Everything is anchored on this file, never on the current working directory, so a script gives the same result
from the repo root, from demo/, or from anywhere else.

    <repo>/                REPO_ROOT   docs/, BENCHMARK.md, RESULTS*.md, README.md
      demo/                DEMO_ROOT   config.json, pyproject.toml, uv.lock
        data/              DATA_DIR    recorded results, frozen routers, criteria, spend ledger (never edited by code paths here)
        vendor/            VENDOR_DIR  third-party checkers (IFEval), vendored
        artifacts/         ARTIFACTS_DIR
        src/routing_demo/  PACKAGE_DIR this package

The package is meant to run from a checkout (editable install or PYTHONPATH=demo/src), because the data it reads
is not part of the package.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

PACKAGE_DIR = Path(__file__).resolve().parent
DEMO_ROOT = PACKAGE_DIR.parents[1]
REPO_ROOT = DEMO_ROOT.parent

CONFIG_PATH = DEMO_ROOT / "config.json"
DATA_DIR = DEMO_ROOT / "data"
VENDOR_DIR = DEMO_ROOT / "vendor"
ARTIFACTS_DIR = DEMO_ROOT / "artifacts"
TESTS_DIR = DEMO_ROOT / "tests"
DOCS_DIR = REPO_ROOT / "docs"
BENCHMARK_DOCS_DIR = DOCS_DIR / "benchmark"

WEB_DIR = PACKAGE_DIR / "web"
WEB_STATIC_DIR = WEB_DIR / "static"
DECIDER_BUNDLE_DIR = PACKAGE_DIR / "decider_bundle"   # scripts copied into the bundles that run on the Decider machine

if not CONFIG_PATH.is_file():  # pragma: no cover - only for an installed copy that is not a checkout
    raise RuntimeError(f"routing_demo expects to run from a checkout of the repository (demo/config.json not found at {CONFIG_PATH}). "
                       "Use `uv run` in demo/ or PYTHONPATH=demo/src.")


def load_data_module(name: str) -> ModuleType:
    """Import a standalone builder script from demo/data (for example ``build_datasets_v2``) by file path.

    Those scripts are data tooling, not part of the package, so they are loaded by path instead of through sys.path.
    """
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, DATA_DIR / f"{name}.py")
    assert spec and spec.loader, name
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod
