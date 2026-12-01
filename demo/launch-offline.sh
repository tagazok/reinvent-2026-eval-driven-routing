#!/usr/bin/env bash
# Kept so existing instructions keep working: the same as ./demo/launch-stage-offline.sh (stage demo, offline replay, $0,
# no AWS, no Decider). See that file for what it needs and what to expect.
set -euo pipefail
CDPATH= cd "$(dirname "$0")"
exec ./launch-stage-offline.sh "$@"
