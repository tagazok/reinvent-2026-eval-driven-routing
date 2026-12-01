#!/usr/bin/env bash
# PAID. Live held-out run: one fresh Bedrock answer per item, per router version, nine datasets (2,697 items each).
# Go-ahead: Luca, 2026-11-30 13:38 PT ($150 cap), raised to $250 at 15:02 PT to include the online loops. Runbook: demo/LIVE-RUNS.md.
#
#   DEMO_AWS_PROFILE=<profile> ./demo/live_all.sh          # run, or resume after any stop
#   CAP=180 DEMO_AWS_PROFILE=<profile> ./demo/live_all.sh  # resume with a higher cap (only with Luca's OK)
#   STATIC_MAP=arc=luna,drop=sonnet ./demo/live_all.sh     # static router: your dataset -> model mapping ('all=sonnet' for one model)
#   ONLINE=0 ./demo/live_all.sh                            # skip the online loops (cascade_online, v3_online, ~$50-105)
#
# Safe to stop (Ctrl-C) and restart at any time: a router version already complete in data/live/$RUN/ is skipped
# at $0, a frozen cascade is not re-tuned, and inside a version every item that already has a record is never paid
# for again. Exit code 3 = the next item could pass the cap: ask Luca, then rerun with a higher CAP.
set -uo pipefail
CDPATH= cd "$(dirname "$0")"
RUN=${RUN:-heldout-2026-11-30}
CAP=${CAP:-250}
WORKERS=${WORKERS:-6}
ROUTERS=${ROUTERS:-"static v1 v2 v3_L50 v3_L80 cascade"}
LOG=data/live/$RUN/run.log
mkdir -p "data/live/$RUN"
PY=(uv run --group dev --group data --group ifeval --group drop python)
step() { "${PY[@]}" -m routing_demo.harness.live_run "$@"; }
{
  echo "=== start $(date) · run $RUN · cap \$$CAP · profile ${DEMO_AWS_PROFILE:-<config/default chain>}"
  if [[ " $ROUTERS " == *" cascade "* ]]; then
    step tune-cascade --confirm-paid --cap-usd 10 || exit $?
  fi
  # two judges on the mixed held-out answers (Sol next to the recorded Opus verdicts), ~$11
  "${PY[@]}" -m routing_demo.harness.rejudge run --run "$RUN" --run-cap "$CAP" --confirm-paid || exit $?
  for R in $ROUTERS; do
    echo "=== $R $(date)"
    EXTRA=()
    if [[ "$R" == "static" && -n "${STATIC_MAP:-}" ]]; then EXTRA=(--static-map "$STATIC_MAP"); fi
    step run --router "$R" --run "$RUN" --run-cap "$CAP" --confirm-paid --workers "$WORKERS" "${EXTRA[@]}" || exit $?
  done
  if [[ "${ONLINE:-1}" == "1" ]]; then   # B: online feedback loops, every answer judged by Opus + Sol (paid)
    for R in cascade_online v3_online; do
      echo "=== $R $(date)"
      "${PY[@]}" -m routing_demo.harness.live_loop run --router "$R" --run "$RUN" --run-cap "$CAP" --confirm-paid --workers "$WORKERS" || exit $?
    done
    "${PY[@]}" -m routing_demo.harness.live_loop report --run "$RUN"
  fi
  step rescore --run "$RUN" || echo "note: BigCodeBench scores still pending; run 'python -m routing_demo.harness.live_run rescore' on Linux with BCB_PYTHON + bwrap"
  step summary --run "$RUN"
  step status --run "$RUN"
  echo "=== done $(date)"
} 2>&1 | tee -a "$LOG"
exit "${PIPESTATUS[0]}"
