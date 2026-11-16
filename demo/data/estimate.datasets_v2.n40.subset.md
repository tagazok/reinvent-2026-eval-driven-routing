# Datasets v2: dev cost estimate (no calls; `uv run --group data python estimate_datasets_v2.py --per-type 40 --cells 'Opus' 'Sonnet'`)

Prices from config.json only. Missing prices: none. Opus judge at models.large $4.4/$22.0 per 1M. MATH L5 official solutions are 3.03x GSM8K's (866 vs 286 chars), used to scale math output. Typical = assumptions in the module docstring; worst = every answer at its max_tokens cap and every verdict at 1,200 tokens.

| cell | math_hard (n=40) | code (n=40) | long_doc_qa (n=40) | multi_turn (n=40) | summarization (n=40) | translation (n=40) | answers $ | Opus judge $ | total $ | worst $ |
|---|---|---|---|---|---|---|---|---|---|---|
| always Opus 5.5 medium (reference) | 0.43 | 0.34 | 1.58 | 1.01 | 1.85 | 0.88 | 4.39 | 1.69 | 6.08 | 32.36 |
| always Sonnet 5.5 medium (baseline) | 0.17 | 0.10 | 0.70 | 0.64 | 1.12 | 0.49 | 1.65 | 1.59 | 3.24 | 19.16 |

Per-type cells = answers + Opus judge for that cell. Judge only on summarization, translation, multi_turn and 30% of math (local metrics elsewhere).

Mean tokens per item (input fit / assumed output):

| cell | math_hard | code | long_doc_qa | multi_turn | summarization | translation |
|---|---|---|---|---|---|---|
| always Opus 5.5 medium (reference) | 224 / 377 | 282 / 327 | 8363 / 125 | 480 / 533 | 2643 / 659 | 456 / 478 |
| always Sonnet 5.5 medium (baseline) | 224 / 269 | 282 / 193 | 8363 / 89 | 480 / 416 | 2643 / 390 | 456 / 283 |
