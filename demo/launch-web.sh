#!/usr/bin/env bash
# Configuration 1: web UI, Recorded answers.            Cost: $0 (Live mode is paid and stays off until you arm it in the browser).
# Needs: Python 3.10+ or uv. No AWS credentials, no Decider, no torch.
# Expected: serves http://127.0.0.1:8780 and opens the page, already set up as your answers chose.
#
# On a terminal with no flags it asks four questions (data source, classification, router version, version parameter);
# any of --mode --decider --version --point --mapping --source --yes --no-prompt skips them. It is the same as:
#   ./demo/run web [--port 9000] [--no-open] [--mode recorded|live] [--decider recorded|live] [--version v1|v2|v3|static] [--point L80]
# For the paid Live configuration use ./demo/app. Works from any current directory.
set -euo pipefail
CDPATH= cd "$(dirname "$0")"
exec ./run web "$@"
