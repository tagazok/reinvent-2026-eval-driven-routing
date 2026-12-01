#!/usr/bin/env bash
# ONE-TIME SETUP on the demo laptop. Safe to re-run: steps already done are skipped quickly.
#   ./setup.sh
# What it does: Python environment, Decider model download (~4.5 GB), AWS + Bedrock access check, price check.
# Cost: one Nova Micro call + one judge call (well under $0.01).
set -euo pipefail
cd "$(dirname "$0")"

step() { printf "\n\033[1m== %s\033[0m\n" "$*"; }
fail() { printf "\033[31mSETUP FAILED: %s\033[0m\n" "$*"; exit 1; }
cfg()  { python3 -c "import json; print(json.load(open('config.json'))$1)"; }

step "1/6 Tools"
command -v uv  >/dev/null || fail "uv is not installed. Install it from https://docs.astral.sh/uv/ then re-run ./setup.sh"
command -v aws >/dev/null || fail "the AWS CLI is not installed. Install it from https://aws.amazon.com/cli/ then re-run ./setup.sh"
echo "uv and aws CLI found"

step "2/6 Python environment (uv sync)"
uv sync

step "3/6 Strands Decider model (~4.5 GB, skipped if already downloaded)"
free_gb=$(df -g . | awk 'NR==2 {print $4}')
echo "free disk: ${free_gb} GB"
# Plain HTTPS instead of Xet: the Xet download stalled on this laptop.
HF_HUB_DISABLE_XET=1 uv run hf download Qwen/Qwen3.5-2B-Base > /dev/null || fail "base model download failed (re-run to resume)"
HF_HUB_DISABLE_XET=1 uv run hf download StrandsAgents/strands-decider-2B-qwen3.5-v1-2610 > /dev/null || fail "Decider download failed (re-run to resume)"
echo "models downloaded"

# Profile: DEMO_AWS_PROFILE, else config.json aws_profile if it exists locally, else the default credential chain.
PROFILE="${DEMO_AWS_PROFILE:-$(cfg "['aws_profile']")}"
if [ "$PROFILE" = "default-chain" ] || { [ -z "${DEMO_AWS_PROFILE:-}" ] && ! aws configure list-profiles 2>/dev/null | grep -qx "$PROFILE"; }; then
  PROFILE=""
fi
REGION="${DEMO_AWS_REGION:-$(cfg "['region']")}"
step "4/6 AWS credentials (profile: ${PROFILE:-default credential chain}, region: $REGION)"
# --region from config.json: a stray AWS_REGION / AWS_DEFAULT_REGION in the shell must not break the check.
aws sts get-caller-identity ${PROFILE:+--profile "$PROFILE"} --region "$REGION" --query Arn --output text > /dev/null \
  || fail "AWS credentials don't work. Run 'aws configure list-profiles', then log in (e.g. 'aws sso login --profile <name>') and re-run with DEMO_AWS_PROFILE=<name>, or set AWS_PROFILE or AWS keys and DEMO_AWS_PROFILE=default-chain"
echo "credentials OK"

step "5/6 Bedrock model access (one Nova Micro answer + its judge verdict)"
uv run python -m routing_demo.core.models || fail "a Bedrock call failed: check model access for these models in $(cfg "['region']")"

step "6/6 Prices vs the official AWS Price List API"
uv run python -m routing_demo.tools.check_prices || echo "Prices differ: ./preflight.sh fixes them automatically, or run: uv run python -m routing_demo.tools.check_prices --fix"

printf "\n\033[32mSETUP DONE.\033[0m Next, before each rehearsal and before the talk: ./preflight.sh\n"
