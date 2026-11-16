## Policy per type: 5-fold x 5 stratified CV on dev (source: recorded, $0)

Rule: cheapest policy per Decider type with quality >= 1.00 x always-Opus on that type; judge-dependent policies only where the agreement gate passes (reasoning).

| policy | quality, held-out folds (mean +- sd, range) | cost per 360 requests (mean +- sd, range) |
|---|---|---|
| composite | 82.8% +- 3.8% (72.2%-88.9%) | $3.047 +- 0.228 (2.630-3.395) |
| static | 83.3% +- 3.3% (76.4%-90.3%) | $3.544 +- 0.188 (3.183-3.949) |
| always_opus | 83.3% +- 3.1% (77.8%-88.9%) | $3.582 +- 0.184 (3.235-3.975) |

Arms (cheap model:level + small judge), scope global: nova-micro:none+ministral-3-14b:none (gate open: reasoning)

Wins across the 25 fold selections:

- cheap_model: nova-micro 100%
- cheap_level: nova-micro:none 100%
- judge: ministral-3-14b:none 100%
- combo: faq=static:0.65; extraction=always_large; reasoning=static:0.85; out_of_scope=static 48%, faq=static:0.45; extraction=always_large; reasoning=static:0.85; out_of_scope=static 28%, faq=static:0.65; extraction=always_large; reasoning=static:0.85; out_of_scope=always_large 16%, faq=always_small; extraction=always_large; reasoning=static:0.85; out_of_scope=static 8%

Composite - static per fold: quality -0.5% +- 1.6%; cost $-0.497 +- 0.183 per 360; composite cheaper in 25/25 folds.

Pick stability (share of the 25 fold selections):

- faq: static:0.65 64%, static:0.45 28%, always_small 8%
- extraction: always_large 100%
- reasoning: static:0.85 100%
- out_of_scope: static 84%, always_large 16%

Paired bootstrap (10,000 resamples of items), composite - static:

- in-sample (full-dev pick): quality +0.3% [95% CI -0.6%, +1.1%]; cost per 360 $-0.378 [95% CI $-0.508, $-0.258]
- out-of-fold (repeat 0, each item served by the pick made without its fold): quality -0.3% [95% CI -1.4%, +0.8%]; cost per 360 $-0.516 [95% CI $-0.668, $-0.375]

Composite - always Opus:

- in-sample: quality +0.3% [95% CI -0.8%, +1.4%]; cost per 360 $-0.417 [95% CI $-0.550, $-0.292]
- out-of-fold: quality -0.3% [95% CI -1.7%, +1.1%]; cost per 360 $-0.554 [95% CI $-0.708, $-0.412]
- per fold: composite cheaper than always Opus in 25/25 folds; quality -0.5% +- 1.8%

Full-dev pick (frozen with --freeze): arm nova-micro:none+ministral-3-14b:none; policy {'faq': 'static:0.65', 'extraction': 'always_large', 'reasoning': 'static:0.85', 'out_of_scope': 'static'}

- DEV only. Held-out has not been opened; the frozen pick goes there once.
- Dynamic policies' per-item outcomes come from one full-stream replay (controller state learned on all dev items): a small leakage. Static, always and cascade outcomes are per item and leak-free.
- The 85% agreement gate is measured on all dev items (not re-measured per fold); for a judge in Sol's family it is min(agreement vs Sol, agreement vs DeepSeek V3.2).
- Cost is the running cost (candidate answers + learning judge), scaled to 360 requests; the Sol final vote is harness-only and not counted.
- Quality is Sol's verdict; for an OpenAI-family cheap answerer Sol grades its own family (DeepSeek verdicts are stored with the pass for a cross-check, not used in the score).
