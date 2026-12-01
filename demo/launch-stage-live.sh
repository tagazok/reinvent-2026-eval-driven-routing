#!/usr/bin/env bash
# Configuration 4: stage demo, live.                    Cost: PAID. act2 is about $0.17 on Bedrock; every call goes to data/spend_ledger.jsonl.
# Needs: AWS credentials (profile in config.json aws_profile, DEMO_AWS_PROFILE, or the default credential chain), uv,
#        and the local Decider running (./demo/run decider start).
# Does: checks AWS (one free STS call) and the Decider, prints the cost warning, and runs only when you pass --yes.
# Expected: the live Act 2 (or Act 1) table on the projector; exit 0.
#   ./demo/launch-stage-live.sh --yes              act2
#   ./demo/launch-stage-live.sh act1 --yes         act1 (needs the Decider)
# Use ./demo/launch-stage-offline.sh for the free replay.
set -euo pipefail
CDPATH= cd "$(dirname "$0")"

act=act2
if [ "${1:-}" = act1 ] || [ "${1:-}" = act2 ]; then act="$1"; shift; fi
yes=0; rest=()
for a in "$@"; do
  if [ "$a" = "--yes" ]; then yes=1; else rest+=("$a"); fi
done

echo "WARNING: stage $act without --offline is PAID: it calls Amazon Bedrock (act2 about \$0.17)."
if [ "$yes" != 1 ]; then
  echo "Refused: add --yes to proceed, or run ./demo/launch-stage-offline.sh for the free replay." >&2
  exit 2
fi

echo "== checks (read-only; the AWS check is one free STS call)"
report="$(./run doctor --aws --json)"
printf '%s' "$report" | python3 -c '
import json, sys
c = json.load(sys.stdin)["checks"]
bad = [(k, c[k]["detail"]) for k in ("aws", "decider_server") if not c[k]["ok"]]
for k in ("aws", "decider_server"):
    print(f"  {k}: {c[k][\"detail\"]}")
sys.exit(1 if bad else 0)
' || { echo "A required check failed. Fix it (./demo/run decider start; aws sso login or set a profile), then run again." >&2; exit 1; }

exec ./run stage "$act" --yes ${rest[@]+"${rest[@]}"}
