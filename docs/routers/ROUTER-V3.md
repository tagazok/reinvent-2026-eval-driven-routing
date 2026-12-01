# Router v3: Decider as judge + cost-per-point (λ) rule over Luna / Sonnet / Opus
(pre-registration, 16 Nov 2026, written before any judge score is read; rubric frozen in 24a80c8)

Why: Luca (16 Nov 2026): "could you implement it?" for the design agreed in the 1:1 (Decider as free local judge on
the dev answers, audit against ground truth, categories, delta quality and delta cost per category, cheapest model
unless a pricier one's quality gain is worth its price at λ, sweep λ, freeze, held-out once with cached answers).
Expected Bedrock spend: **$0** (every dev and held-out answer of the three models already exists). If a paid call is
ever needed the job stops and reports an estimate.

## The framework (automated, offline)
1. Answer the dev set with every candidate model (done in v2: 150 items per dataset, Luna / Sonnet / Opus).
2. The Decider judges every dev answer (frozen rubric `demo/data/judge_rubric.v3.json`): five 5-level scores
   (correctness, completeness, relevancy, recall, hallucination-free), and two pairwise verdicts with margin
   (Luna vs Opus, Luna vs Sonnet; order randomised per item to control position bias). The judge never sees gold.
3. Audit the judge against ground truth where it exists (all nine datasets here): AUC of each score for separating
   gold-pass from gold-fail answers, agreement at correctness >= "partly correct", and pairwise winner agreement on
   items where gold separates the two models. A dataset is flagged POOR if AUC(correctness) < 0.65, or winner
   agreement < 60% on at least 10 decisive pairs. No paid judge is called (Luca approves any paid call).
4. Categories: the v2 Decider categories and labels are reused unchanged (dev and held-out labels already exist from
   the frozen v2 criteria round). No re-derivation.
5. Per category c on dev, for each model m: Δq_m(c) = quality gain over Luna in accuracy points, Δc_m(c) = extra cost
   per item over Luna (measured dev answer cost).
   - **Primary quality source: ground truth overrides the judge** (all nine datasets have exact gold or unit tests,
     so the primary router uses gold pass/fail). Δq_m = 100 x (pass_m - pass_Luna), mean over the category.
   - **Judge-only variant** (what the method would do with no gold), reported as a secondary result:
     Δq_m = 100 x mean pairwise margin of m over Luna, margin in [-1, 1] (much better = 1, better = 0.5, tie = 0,
     probability-weighted).
6. **λ rule** (λ in USD per 1,000 answers per accuracy point): choose the m that maximises
   `Δq_m(c) - 1000 * Δc_m(c) / λ` (Luna has 0, 0). So the cheapest model is kept unless a pricier one buys points at
   no more than λ per point; ties go to the cheaper model. Categories with fewer than 5 dev items use the
   dataset-level choice at the same λ. A Decider label outside the policy goes to Opus (as v2).
7. Sweep λ on a geometric grid (0.001 to 1,000, 61 values, plus λ = infinity) for the dev tradeoff curve.
   **Frozen operating points (5 λ values), chosen on dev only, gold source, pooled over the nine datasets:** the
   smallest grid λ whose pooled dev answer cost reaches 50%, 60%, 70%, 80% and 86% of always-Opus. 50% and 86% are
   the v1-like and v2-like operating points (v1 / v2 held-out cost was 50% / 86% of Opus; this uses only those two
   published headline ratios, no item-level held-out data). The judge-only routers use the same 5 λ values.
8. Cross-validation on dev (5-fold, 10 repeats, folds stratified by category): CV quality / cost vs in-sample, and
   how often each category's choice in a fold matches the full-dev choice.
9. Freeze all routers (`demo/data/frozen_router.<ds>.router_v3.json`, one per dataset holding every λ and both
   sources, sha256) and commit + push BEFORE any held-out label or answer is read by the v3 code. Then held-out once
   per λ, assembled from the cached held-out Luna / Sonnet / Opus answers. Stats: Wilson 95% CI, paired bootstrap
   (2,000) vs Luna, Sonnet, Opus; v1 and v2 shown alongside.

## Honest limits, stated now
- The held-out items, their v2 labels and the always-arm held-out results were already seen when v2 was reported.
  v3 does not tune on them, but the analyst is not blind to them; the λ grid and selection rule above are fixed now.
- Re-tune when prices or models change: rerun steps 1-9 on dev (only step 1 costs money).
