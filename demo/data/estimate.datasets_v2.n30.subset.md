# Datasets v2: dev cost estimate (no calls; `uv run --group data python estimate_datasets_v2.py --per-type 30 --cells 'Opus' 'Sonnet'`)

Prices from config.json only. Missing prices: none. Opus judge at models.large $4.4/$22.0 per 1M. MATH L5 official solutions are 3.03x GSM8K's (866 vs 286 chars), used to scale math output. Typical = assumptions in the module docstring; worst = every answer at its max_tokens cap and every verdict at 1,200 tokens.

| cell | math_hard (n=30) | code (n=30) | long_doc_qa (n=30) | multi_turn (n=30) | summarization (n=30) | translation (n=30) | answers $ | Opus judge $ | total $ | worst $ |
|---|---|---|---|---|---|---|---|---|---|---|
| always Opus 5.5 medium (reference) | 0.32 | 0.26 | 1.20 | 0.74 | 1.40 | 0.66 | 3.31 | 1.26 | 4.57 | 24.25 |
| always Sonnet 5.5 medium (baseline) | 0.13 | 0.08 | 0.53 | 0.47 | 0.84 | 0.37 | 1.24 | 1.18 | 2.42 | 14.36 |

Per-type cells = answers + Opus judge for that cell. Judge only on summarization, translation, multi_turn and 30% of math (local metrics elsewhere).

Mean tokens per item (input fit / assumed output):

| cell | math_hard | code | long_doc_qa | multi_turn | summarization | translation |
|---|---|---|---|---|---|---|
| always Opus 5.5 medium (reference) | 222 / 377 | 283 / 331 | 8429 / 125 | 436 / 533 | 2601 / 690 | 458 / 477 |
| always Sonnet 5.5 medium (baseline) | 222 / 269 | 283 / 196 | 8429 / 89 | 436 / 416 | 2601 / 409 | 458 / 283 |
