#!/usr/bin/env bash
# Configuration 3: stage demo, offline replay.          Cost: $0.
# Needs: uv (https://docs.astral.sh/uv/). No AWS credentials, no Decider, no torch: uv builds a throwaway environment with
#        boto3, httpx and rich (the stage module imports them); the project dependencies are not installed.
#        The first run needs the network for that. Reads no environment variables and never calls AWS.
# Expected: exit 0 after about a minute; the table title contains "OFFLINE REPLAY of run recorded 2026-10-27 08:11".
# Same as: ./demo/run stage act2 --offline
# Works from any current directory. macOS (zsh or bash) and Linux. For the paid stage run use ./demo/launch-stage-live.sh.
set -euo pipefail
CDPATH= cd "$(dirname "$0")"
exec ./run stage act2 --offline "$@"
