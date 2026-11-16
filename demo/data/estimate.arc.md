# ARC cost estimate (no Bedrock calls)

ESTIMATE ($0): actual ARC prompts x v1-dev input-token fit x plan D heldout_v2 reasoning output-token distributions; NOT RUN. No judge.

- Items: 40 dev + 300 held-out = 340, plus 10 warmup calls per arm.
- Arms: always-Opus 5.5 medium, always-Sonnet 5.5 medium, routed (`201743fe…`, frozen plan D config).
- Metric: multiple-choice exact match; no judge.
- Ledger now: $226.03 / $500.00 remaining $273.97.
- Expected $2.63 is under the $50 flag.

| total (dev + held-out, three arms, warmups) | USD |
|---|---|
| low (analogue p25 output tokens) | 2.1116 |
| expected (analogue mean output tokens, routed = all Sonnet) | 2.6338 |
| high (analogue p95 / ×1.3, routed mixes in plan D Opus share) | 4.5323 |
| high if routed stays all Sonnet | 4.1908 |
| worst (every output at the 6000-token cap) | 88.9965 |

Per arm, expected:

| arm | calls (items+warmup) | mean input tok | output tok | USD |
|---|---|---|---|---|
| always-Opus 5.5 medium | 350 | 270.9 | 150.5 | 1.5762 |
| always-Sonnet 5.5 medium | 350 | 270.9 | 96.9 | 0.5288 |
| routed (all Sonnet, frozen always_small assumption) | sonnet 350 + opus 0 | 270.9 / 270.9 | 96.9 / 150.5 | 0.5288 |

Cross-check: plan D measured mean USD per reasoning item, times the same item counts (no prompt-length refit): **$2.5653** for the three arms.

Assumptions:
- Output tokens taken from plan D heldout_v2 reasoning (GSM8K) answers of the same cell; ARC is also a short question with a short answer, under the same generic prompt and medium effort.
- Routed expected: frozen policy always_small for faq / reasoning / out_of_scope, so all Sonnet. ARC science QA is expected to be classified as reasoning or out_of_scope, not extraction.
- Routed high sensitivity uses the plan D overall Opus share (0.1881), measured on heldout_v2 (driven by the extraction rule), not on ARC.
- High output tokens = max(p95, mean x 1.3) of the analogue slice, same 1.3 multiplier as plan D headline estimates.
- Worst case (every output at the frozen 6000-token cap) is reported but is not the high estimate.
- 10 discarded warmup calls per arm are included (same as heldout_headline.py).
- No Opus judge: ARC is scored by exact-match letter.
