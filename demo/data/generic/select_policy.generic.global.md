## Policy per type: 5-fold x 5 stratified CV on dev (source: generic (global), $0)

Rule: cheapest policy per Decider type with quality >= 1.00 x always-Opus on that type; judge-dependent policies only where the agreement gate passes (none).

| policy | quality, held-out folds (mean +- sd, range) | cost per 360 requests (mean +- sd, range) |
|---|---|---|
| composite | 72.4% +- 2.8% (66.7%-77.8%) | $1.885 +- 0.161 (1.513-2.202) |
| static | 72.8% +- 3.5% (63.9%-81.9%) | $3.735 +- 0.186 (3.386-4.089) |
| always_opus | 72.5% +- 3.6% (63.9%-81.9%) | $3.811 +- 0.188 (3.423-4.154) |

Arms (cheap model:level + small judge), scope global: nova-micro:none+ministral-3-14b:none (gate open: none); gpt-5.6-luna:high+ministral-3-14b:none (gate open: none); gpt-5.6-luna:low+ministral-3-14b:none (gate open: none); gpt-5.6-luna:medium+ministral-3-14b:none (gate open: none); gpt-5.6-luna:none+ministral-3-14b:none (gate open: none); gpt-5.6-sol:high+ministral-3-14b:none (gate open: none); gpt-5.6-sol:low+ministral-3-14b:none (gate open: none); gpt-5.6-sol:medium+ministral-3-14b:none (gate open: none); gpt-5.6-sol:none+ministral-3-14b:none (gate open: none); gpt-5.6-terra:high+ministral-3-14b:none (gate open: none); gpt-5.6-terra:low+ministral-3-14b:none (gate open: none); gpt-5.6-terra:medium+ministral-3-14b:none (gate open: none); gpt-5.6-terra:none+ministral-3-14b:none (gate open: none); gpt-6-luna:high+ministral-3-14b:none (gate open: none); gpt-6-luna:low+ministral-3-14b:none (gate open: none); gpt-6-luna:medium+ministral-3-14b:none (gate open: none); gpt-6-luna:none+ministral-3-14b:none (gate open: none); haiku-4.5:budget_1024+ministral-3-14b:none (gate open: reasoning); haiku-4.5:budget_4096+ministral-3-14b:none (gate open: reasoning); haiku-4.5:off+ministral-3-14b:none (gate open: reasoning); opus-5.5:high+ministral-3-14b:none (gate open: reasoning); opus-5.5:low+ministral-3-14b:none (gate open: reasoning); sonnet-5.5:high+ministral-3-14b:none (gate open: reasoning); sonnet-5.5:low+ministral-3-14b:none (gate open: none); sonnet-5.5:medium+ministral-3-14b:none (gate open: reasoning)

Wins across the 25 fold selections:

- cheap_model: gpt-5.6-luna 84%, sonnet-5.5 16%
- cheap_level: gpt-5.6-luna:medium 60%, gpt-5.6-luna:high 24%, sonnet-5.5:high 12%, sonnet-5.5:low 4%
- judge: ministral-3-14b:none 100%
- combo: faq=gpt-5.6-luna:medium+ministral-3-14b:none|always_large; extraction=gpt-5.6-luna:medium+ministral-3-14b:none|static:0.9; reasoning=gpt-5.6-luna:medium+ministral-3-14b:none|always_small; out_of_scope=gpt-5.6-luna:medium+ministral-3-14b:none|always_small 40%, faq=gpt-5.6-luna:high+ministral-3-14b:none|always_large; extraction=gpt-5.6-luna:high+ministral-3-14b:none|static:0.9; reasoning=gpt-5.6-luna:high+ministral-3-14b:none|always_small; out_of_scope=gpt-5.6-luna:high+ministral-3-14b:none|always_small 16%, faq=gpt-5.6-luna:medium+ministral-3-14b:none|static:0.85; extraction=gpt-5.6-luna:medium+ministral-3-14b:none|static:0.9; reasoning=gpt-5.6-luna:medium+ministral-3-14b:none|always_small; out_of_scope=gpt-5.6-luna:medium+ministral-3-14b:none|always_small 12%, faq=gpt-5.6-luna:medium+ministral-3-14b:none|always_large; extraction=gpt-5.6-luna:medium+ministral-3-14b:none|always_large; reasoning=gpt-5.6-luna:medium+ministral-3-14b:none|always_small; out_of_scope=gpt-5.6-luna:medium+ministral-3-14b:none|always_small 8%, faq=gpt-5.6-luna:high+ministral-3-14b:none|static:0.65; extraction=gpt-5.6-luna:high+ministral-3-14b:none|always_large; reasoning=gpt-5.6-luna:high+ministral-3-14b:none|always_small; out_of_scope=gpt-5.6-luna:high+ministral-3-14b:none|always_small 4%, faq=sonnet-5.5:low+ministral-3-14b:none|always_small; extraction=sonnet-5.5:low+ministral-3-14b:none|static:0.75; reasoning=sonnet-5.5:low+ministral-3-14b:none|static:0.8; out_of_scope=sonnet-5.5:low+ministral-3-14b:none|always_small 4%

Composite - static per fold: quality -0.3% +- 4.3%; cost $-1.851 +- 0.181 per 360; composite cheaper in 25/25 folds.

Pick stability (share of the 25 fold selections):

- faq: gpt-5.6-luna:medium+ministral-3-14b:none | always_large 48%, gpt-5.6-luna:high+ministral-3-14b:none | always_large 20%, gpt-5.6-luna:medium+ministral-3-14b:none | static:0.85 12%, sonnet-5.5:high+ministral-3-14b:none | static:0.4 8%, gpt-5.6-luna:high+ministral-3-14b:none | static:0.65 4%, sonnet-5.5:low+ministral-3-14b:none | always_small 4%, sonnet-5.5:high+ministral-3-14b:none | always_small 4%
- extraction: gpt-5.6-luna:medium+ministral-3-14b:none | static:0.9 52%, gpt-5.6-luna:high+ministral-3-14b:none | static:0.9 16%, gpt-5.6-luna:high+ministral-3-14b:none | always_large 8%, gpt-5.6-luna:medium+ministral-3-14b:none | always_large 8%, sonnet-5.5:high+ministral-3-14b:none | static:0.75 8%, sonnet-5.5:low+ministral-3-14b:none | static:0.75 4%, sonnet-5.5:high+ministral-3-14b:none | always_small 4%
- reasoning: gpt-5.6-luna:medium+ministral-3-14b:none | always_small 60%, gpt-5.6-luna:high+ministral-3-14b:none | always_small 24%, sonnet-5.5:high+ministral-3-14b:none | dynamic(cap .95, fast) 8%, sonnet-5.5:low+ministral-3-14b:none | static:0.8 4%, sonnet-5.5:high+ministral-3-14b:none | always_small 4%
- out_of_scope: gpt-5.6-luna:medium+ministral-3-14b:none | always_small 60%, gpt-5.6-luna:high+ministral-3-14b:none | always_small 24%, sonnet-5.5:high+ministral-3-14b:none | always_small 12%, sonnet-5.5:low+ministral-3-14b:none | always_small 4%

Paired bootstrap (10,000 resamples of items), composite - static:

- in-sample (full-dev pick): quality +0.3% [95% CI -3.3%, +3.9%]; cost per 360 $-1.845 [95% CI $-2.073, $-1.620]
- out-of-fold (repeat 0, each item served by the pick made without its fold): quality -1.9% [95% CI -5.8%, +1.9%]; cost per 360 $-1.859 [95% CI $-2.087, $-1.641]

Composite - always Opus:

- in-sample: quality +0.6% [95% CI -3.1%, +4.2%]; cost per 360 $-1.921 [95% CI $-2.160, $-1.689]
- out-of-fold: quality -1.7% [95% CI -5.6%, +2.2%]; cost per 360 $-1.935 [95% CI $-2.173, $-1.711]
- per fold: composite cheaper than always Opus in 25/25 folds; quality -0.1% +- 4.3%

Full-dev pick (frozen with --freeze): arm gpt-5.6-luna:medium+ministral-3-14b:none; policy {'faq': 'always_large', 'extraction': 'static:0.9', 'reasoning': 'always_small', 'out_of_scope': 'always_small'}

- DEV only. Held-out has not been opened; the frozen pick goes there once.
- Dynamic policies' per-item outcomes come from one full-stream replay (controller state learned on all dev items): a small leakage. Static, always and cascade outcomes are per item and leak-free.
- The 85% agreement gate is measured on all dev items (not re-measured per fold); for a judge in Sol's family it is min(agreement vs Sol, agreement vs DeepSeek V3.2).
- Cost is the running cost (candidate answers + learning judge), scaled to 360 requests; the Sol final vote is harness-only and not counted.
- Quality is Sol's verdict; for an OpenAI-family cheap answerer Sol grades its own family (DeepSeek verdicts are stored with the pass for a cross-check, not used in the score).
- Generic prompt for every model. Strong tier = Opus 5.5 medium (default effort); always Opus = that cell. Judge-dependent policies only on the reasoning type. OpenAI-family answers pass only if Sol AND DeepSeek pass them (lower-value rule).
