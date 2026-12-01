#!/usr/bin/env bash
# BEFORE EACH REHEARSAL AND BEFORE THE TALK (~5 min). Leaves everything ready for the stage.
#   ./preflight.sh                  normal run
#   ./preflight.sh --rebench        also re-run the benchmark (~150 Bedrock calls + judge, ~$1; only if data/prompts/models changed)
#   ./preflight.sh --recalibrate    also re-choose the router confidence threshold
# Cost of a normal run: one full Act 2 on Bedrock (~$0.17).
# At the end the Decider server is LEFT RUNNING for the talk. Stop it afterwards with ./decider.sh stop
set -euo pipefail
cd "$(dirname "$0")"

REBENCH=0; RECAL=0
for a in "$@"; do
  case "$a" in
    --rebench) REBENCH=1 ;;
    --recalibrate) RECAL=1 ;;
    *) echo "unknown option: $a"; exit 2 ;;
  esac
done

step() { printf "\n\033[1m== %s\033[0m\n" "$*"; }
fail() { printf "\033[31mPREFLIGHT FAILED: %s\033[0m\n" "$*"; exit 1; }
cfg()  { python3 -c "import json; print(json.load(open('config.json'))$1)"; }
PROFILE="${DEMO_AWS_PROFILE:-$(cfg "['aws_profile']")}"
# default-chain, or a config.json profile that does not exist on this machine: use boto/AWS CLI default credentials
if [ "$PROFILE" = "default-chain" ] || { [ -z "${DEMO_AWS_PROFILE:-}" ] && ! aws configure list-profiles 2>/dev/null | grep -qx "$PROFILE"; }; then
  PROFILE=""
fi
ACCOUNT="${DEMO_AWS_ACCOUNT_ID:-}"
REGION="$(cfg "['region']")"

step "1/7 AWS credentials (profile: ${PROFILE:-default credential chain})"
# --region from config.json: a stray AWS_REGION / AWS_DEFAULT_REGION in the shell must not break the check.
GOT="$(aws sts get-caller-identity ${PROFILE:+--profile "$PROFILE"} --region "$REGION" --query Account --output text)" \
  || fail "AWS credentials don't work. Run 'aws configure list-profiles', log in (e.g. 'aws sso login --profile <name>') and re-run with DEMO_AWS_PROFILE=<name>"
if [ -n "$ACCOUNT" ]; then
  [ "$GOT" = "$ACCOUNT" ] || fail "profile $PROFILE does not match DEMO_AWS_ACCOUNT_ID"
fi
echo "credentials OK"

step "2/7 Prices (updated automatically if AWS changed them)"
uv run python -m routing_demo.tools.check_prices --fix || fail "price check failed"

step "3/7 Decider server"
./decider.sh start || fail "the Decider server did not start (see logs/decider.log)"

step "4/7 Router warm-up + smoke test (first call is slow, ~6 s)"
uv run python -m routing_demo.core.router "warm-up" > /dev/null || fail "router warm-up failed"
uv run python -m routing_demo.core.router "What are your opening hours on Sunday?" || fail "router smoke test failed"

if [ "$REBENCH" = 1 ]; then
  step "   Benchmark (--rebench)"
  uv run python -m routing_demo.harness.benchmark
  uv run python -m routing_demo.harness.benchmark --report
fi
if [ "$RECAL" = 1 ]; then
  step "   Calibrate the confidence threshold (--recalibrate)"
  uv run python -m routing_demo.harness.calibrate
fi
echo "confidence threshold T = $(cfg "['policy']['confidence_threshold']")"

step "5/7 Act 1 dry run"
uv run python -m routing_demo.stage.demo act1 || fail "Act 1 failed"

step "6/7 Act 2 dry run (live Bedrock; records the offline backup)"
before=$(stat -f %m data/recorded_run.json 2>/dev/null || echo 0)
uv run python -m routing_demo.stage.demo act2 || fail "Act 2 failed"
after=$(stat -f %m data/recorded_run.json 2>/dev/null || echo 0)
[ "$after" != "$before" ] || fail "Act 2 had failed requests, so no new backup was recorded (the previous one is kept). Check the error above and re-run"

step "7/7 Backup image of the final table"
uv run python -m routing_demo.stage.snapshot > /dev/null
echo "data/act2-final.png updated"

cat <<'EOF'

PREFLIGHT DONE. The Decider server is running and warm.

Before going on stage, by hand:
  - terminal font >= 24 pt, light theme, window ~110 columns wide
  - Do Not Disturb ON, close other apps and notifications
  - don't close or sleep the laptop: the Decider server must keep running

On stage (from this folder):
  uv run python -m routing_demo.core.router warm-up        # during the Part 6 -> 7 handoff
  uv run python -m routing_demo.stage.demo act1
  uv run python -m routing_demo.stage.demo act2

If something breaks:
  uv run python -m routing_demo.stage.demo act2 --offline          # no network: replay of this rehearsal
  uv run python -m routing_demo.stage.demo act2 --router labels    # Decider down: route on known labels, skip Act 1
  open data/act2-final.png                      # everything down

After the talk: ./decider.sh stop
EOF
