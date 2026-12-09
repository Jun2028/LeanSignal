# 367: the frozen resample arm, forecast from the 16-check outcomes

**The audited 16-check pass counts predict the frozen equal-budget read's true-hard resample rate at
q8 = 1.70% (95% credible 1.21-2.26; Beta-binomial on 305 audited-true ProofNet# statements), a
zero-inflated sensitivity at 0.97%, and split-wise fits at 1.77% / 1.63%. All sit below the audited
break-even 3.23%, so the model's point estimate favours the negation search at the 19.5% false
share (implied break-even false share 8.3-14.5%). Two design facts blunt that: the read's own point
estimate is knife-edge — 1 of 60 = 1.7% keeps the negation-favouring break-even, 2 of 60 = 3.3%
already flips it to 20.0%, just above the audited 19.5% — and P(A ≥ 9 of 60), the threshold at which
resampling is certified, is 1.7 × 10⁻⁶. The read is the measurement; this is the forecast it will be
scored against.**

This is a pre-registered, model-based forecast written before any fresh sample of 362 existed
(verified: the read's work folder held 0 of 960 fresh draws at freeze time). It is not a
measurement and it replaces no read.

## Question

362 measures one missing number: after 16 failed original checks, what share of audited-true-hard
ProofNet# statements get at least one verified proof in 8 fresh samples? The negation rate on the
false class is already measured (b_f = 8/60 = 13.3% at 8 checks). The false share is measured too
(60 of 308 audited 16-check failures, 19.5%). q8 is the last input to the pre-declared decision
rule p* = q8/(b_f + q8) in [362](../362-resample-vs-refute/DECISION.md): negation beats resampling
at the audited share iff q8 < 3.23%.

The 60 guard statements are a hash sample of the 248 audited-true statements that failed all 16
existing draws — and the other 57 audited-true statements' 16-draw pass counts are known. The full
histogram over the 305 audited-true statements is therefore already in hand:

| passes of 16 | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| statements | 248 | 8 | 3 | 4 | 5 | 2 | 1 | 2 | 5 | 2 | 2 | 5 | 2 | 3 | 2 | 6 | 5 |

305 statements, 470 of 4,880 verified draws, pass@16 = 18.7%.

## Model and forecast

Each statement has a latent per-draw pass probability q; its 16 draws are independent Bernoulli(q);
across statements q ~ Beta(a, b). The Beta-binomial MLE on the histogram gives a = 0.042,
b = 0.438 (negative log-likelihood 304.03; the fit puts 81.15% of its mass on 0 of 16, against the
observed 81.31%), and

> q8 = 1 − E[(1−q)⁸ | 0 of 16] = 1 − B(a, b+24)/B(a, b+16) = **1.70%**.

The 60 guards are an exchangeable sample of the 0/16 group, so their hit count is Binomial(60, q8)
conditional on (a, b); integrating that binomial over a flat-in-log-space posterior of (a, b) on a
241 × 241 grid gives the predictive count. The forecast table:

| read | q8 |
| --- | ---: |
| Beta-binomial, pooled (primary) | 1.70% |
| posterior mean (95% credible) | 1.70% (1.21-2.26) |
| zero-inflated Beta sensitivity | 0.97% |
| valid split | 1.77% |
| test split | 1.63% |

The predictive A (hits out of the 60 guards): mean 1.02, 95% interval **0-3**, P(A = 0) = 36.3%,
P(A ≤ 2) = 91.5%, P(A ≥ 9) = **1.7 × 10⁻⁶**.

## What that means for the decision

The module re-derives the constants of 362's decision rule from the frozen inputs rather than
copying them, and reproduces them exactly: b_f = 13.3% (exact 95% 5.9-24.6), audited false share
19.5% (15.2-24.4), break-even q8 = 3.23%, conservative break-even 5.95%, resampling certified at
A ≥ 9 of 60, and about 255 zero-hit statements needed to certify the negation default.

- At the forecast q8, the break-even false share p* = q8/(b_f+q8) is **8.3-14.5%** across the q8
  credible interval — below the audited 19.5%. So on the point estimate the negation search returns
  more statements with a verified result per 8 checks than resampling does.
- The read cannot certify that. A = 0 of 60 has an exact upper bound of 6.0%, above the conservative
  break-even, and certifying negation would need about 255 zero-hit statements; the pre-declared
  outcome of any A ≤ 8 is *unresolved*. Only A ≥ 9 would certify resampling, and the forecast puts
  that at 1.7 × 10⁻⁶.

The read's own point estimate is also too coarse to carry the direction: P(A ≤ 1) = 72.9% (A = 1
is 1.7%, still negation-favouring), P(A = 2) = 18.6% (3.3%, already resampling-favouring), so the
direction flips between two adjacent counts. The expected read is 0-3 hits of 60, inside a design
whose expected region cannot certify either action, and even a two-hit result must be reported with
its exact interval (0.4-11.5%) rather than as a direction. The paper should put the measured rate
and this pre-read forecast side by side and state the conditional rule, not call the question
settled.

## Validation (declared before the read)

When 362's `analysis.json` lands, `validate` reads the true-hard A-arm hit count and reports the
observed rate with its exact interval, the two-sided predictive p-value (2 × the smaller tail,
capped at 1), whether A is inside the 0-3 interval, the pre-declared decision outcome, and whether
the point estimate favours negation or resampling. It writes `validation.json`; the forecast file
stays frozen. An observation outside the predictive interval rejects the exchangeable-Beta model —
a statement about this model and the 16-check data, not about the routing policy.

## What this does not say and what it rests on

- It is a forecast, not a measurement; the fresh read is the measurement. A model-based q8 cannot
  stand in for it in the paper.
- The q8 functional depends on the low-q tail, which the histogram constrains through the 0/16 bulk
  and the 1-4 hit bins; hence the zero-inflated sensitivity and the split-wise fits, and hence the
  claim is the direction and the power statement, not a precise rate. If the sensitivity had
  crossed the break-even the direction would be reported as model-dependent; it does not.
- It does not transport to another prover, bank, sample budget or proof queue, and it uses the
  audit-enriched false class only as frozen.
- The 16-check draws are assumed exchangeable with the fresh 8 given the statement. That assumption
  is exactly what the validation tests.

## Files

[PLAN.md](PLAN.md) pre-registers the model, the predictions and the validation; [freeze.json](freeze.json)
pins the module, the plan, 362's DECISION.md and the label table hashes, and [analysis.json](analysis.json)
is the one forecast read. Validation writes `validation.json` later. The module is
`leansignal/analysis/resample_forecast.py` (`freeze`, `analyse`, `validate`, `self-test`).

## Compute

CPU only: 18.4 s wall, 2m18s user on the login node (multi-threaded BLAS) for the global Beta fit,
the 241 × 241 posterior and the predictive binomial; self-test under 2 s. No GPU, Lean, generation,
model or API call.
