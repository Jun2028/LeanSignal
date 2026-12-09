# 367: what the 16-check outcomes predict for the frozen resample arm, before it is read

**Pre-registration, written and frozen before the first fresh sample of 362 exists** (the 960
draws at sample indices 16-23 are queued, none generated). This record forecasts the one number
362 is waiting for — the true-hard resample rate *q*₈ — from data that already exist, and it
commits, in advance, to how the forecast will be scored when the read lands.

## Question and why

362 asks, at an equal budget of 8 further Lean checks, whether a fresh sample of the original
statement or a sample of its negation returns more statements with a verified result. The negation
rate is already measured: *b*_f = 8/60 = 13.3% of audited-false statements get a disproof at 8
checks. The resample rate *q*₈ on the audited-true-hard class is the only missing number, and the
frozen read measures it on 60 statements.

But those same 60 statements are among the 248 audited-true ProofNet# statements that failed all 16
existing Goedel-ProVer-V2-8B checks, and the other 57 audited-true statements solved at least once
in their 16 draws. The full 17-bin pass-count histogram over the 305 audited-true statements is
therefore already known. This record asks what that histogram implies for *q*₈, and hence whether
the frozen 60-statement read can decide the routing question at the audited 19.5% false share.

## Data (frozen)

`experiments/197-misformalisation/labels.json`, rows with audit `q3 = true` and a non-null
`solved16`: 305 statements (151 valid / 154 test), of which 248 have 0 of 16 verified draws and 57
have 1-16. The histogram is in `analysis.json`. The 60 guard statements of 362 are the
`sha256('negation-guard/'+name)` sample of the 248 zero-count rows, so they are an exchangeable
sample of that group by construction.

## Model

Each audited-true statement has a latent per-draw pass probability *q* ∈ [0, 1]; its 16 draws are
independent Bernoulli(*q*); across statements *q* ~ Beta(*a*, *b*), so the pass count is
Beta-binomial(16, *a*, *b*). Two parameters are fit by maximum likelihood to the full histogram
(not to the guards). Then

> *q*₈ = 1 − E[(1−*q*)⁸ | 0 of 16] = 1 − B(*a*, *b*+24) / B(*a*, *b*+16),

and, conditional on (*a*, *b*), the guards' hit count is Binomial(60, *q*₈): the latent *q* of the
60 guards is i.i.d. from the 0/16 conditional, so their Bernoulli draws are exchangeable and the
count is binomial after integrating out *q*. The predictive distribution reported below further
integrates that binomial over a posterior of (*a*, *b*) under a flat prior in log *a*, log *b* on a
241 × 241 grid (1e-5 ≤ *a* ≤ 10, 1e-3 ≤ *b* ≤ 100; the MLE is interior).

**Sensitivity, not a second primary.** A zero-inflated Beta (point mass π at *q* = 0 plus
Beta(*a*, *b*) on (0, 1)) is fit the same way; the split-wise Beta fits are reported beside the
pooled fit. Model selection between the two is not a claim: the q8 functional depends on the
low-*q* tail, which the histogram constrains only through the 1-4-hit bins, so the forecast's
strength is the power statement and its direction, not a precise *q*₈.

**Thresholds are re-derived, not copied.** The module recomputes *b*_f = 8/60 with its exact
Clopper-Pearson interval, the audited false share 60/308 with its interval, the break-even
*q*₈* = *p*/(1−*p*)·*b*_f, the minimum guard hit count at which resampling is certifiable (the
observed *q*₈ lower bound must exceed *p*/(1−*p*)·*b*_f's upper bound), and the number of zero-hit
statements a negation certificate would need. It must reproduce 362's `DECISION.md` values, and
`self-test` pins the interval arithmetic; a mismatch is a failure of this record, not a licence to
change the rule.

## Pre-declared predictions (before any fresh sample)

- **P1.** The Beta forecast *q*₈ is below the audited break-even *q*₈* = 3.23% (point estimate and
  the 95% credible interval's lower end; the record reports the interval whichever way it lands).
  On this forecast the point estimate favours the negation search at the audited 19.5% false share,
  i.e. *p*\* = *q*₈/(*b*_f+*q*₈) < 0.195.
- **P2.** The frozen 60-statement read is underpowered for the pre-declared decision: P(A ≥ 9 of
  60) — the threshold at which resampling is certified — is below 1%. At this base rate no outcome
  certifies the negation default (that needs about 255 zero-hit statements), so the read will
  report *unresolved* unless A ≥ 9.
- **P3.** The observed A will fall inside the 95% predictive interval of the forecast.
- **P4.** The ZIB sensitivity keeps *q*₈ below the break-even; if it does not, the record says the
  direction is model-dependent and only P2 stands.

## Validation (declared now, run when the read lands)

When `experiments/362-resample-vs-refute/analysis.json` exists, `validate` reads the true-hard
A-arm hit count and reports: the observed rate with its exact interval; the two-sided predictive
p-value (2 × the smaller tail of the forecast's A distribution, capped at 1); whether the observed
A is inside the 95% predictive interval; the pre-declared decision outcome (A ≥ 9 → resampling
certified, else unresolved); and whether the point estimate favours negation or resampling. A miss
outside the predictive interval rejects the exchangeable-Beta model — a statement about the model
and the 16-check data, **not** about the routing policy. The forecast file is frozen; validation
writes `validation.json` and never edits it.

## What this record does not say

It is a model-based forecast, not a measurement of *q*₈, and it substitutes for nothing: the fresh
read is the measurement. It does not transport to another prover, bank, sample budget or proof
queue, and it says nothing about the audit-enriched false class's *b*_f beyond using it as frozen.
The 16-check draws are assumed exchangeable with the fresh 8 given the statement; that assumption
is what the validation tests.

## Compute

CPU only: the module fits two small mixtures and integrates a 241 × 241 posterior over a 17-bin
histogram, about 10-20 s wall time on the login node (1 core, < 200 MB). No GPU, Lean, generation,
model or API call.

**Reproduce.**

```
python3 -m leansignal.analysis.resample_forecast freeze --out freeze.json
python3 -m leansignal.analysis.resample_forecast analyse --freeze freeze.json --out analysis.json
python3 -m leansignal.analysis.resample_forecast self-test
# after the read lands:
python3 -m leansignal.analysis.resample_forecast validate --forecast analysis.json \
  --read ../362-resample-vs-refute/analysis.json --out validation.json
```
