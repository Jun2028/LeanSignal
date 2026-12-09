# Amendment 1 — post-freeze controls and a two-factor reading

**Date.** 2026-11-24, after the frozen run (`analysis-frozen.json`) and an independent
critic review of the frozen design (record 265). The amendment is **exploratory**:
the record was already descriptive (a pre-freeze pilot saw the headline), and nothing here rescues a
confirmatory claim. The frozen numbers are unchanged and kept in `analysis-frozen.json`; the amended
analysis is `analysis.json`, produced by the same module at the amended hash in `freeze.json`
(`code_amended`).

## What the review changed

1. **The reading is two-factor, not "scarcity, not currency".** At a fixed budget fraction `b` a
   token budget with uniform costs *is* the check budget, so the token-vs-check difference at
   matched `b` is by construction the interaction of cost heterogeneity with the ordering. D1 can
   only refute the literal "the ranking only pays in the check currency"; it cannot establish that
   the budget fraction rather than the unit is operative. The defensible statement is: **`b` sets
   the sign** (both currencies pay below one attempt per theorem and neither pays above), and **the
   unit's price heterogeneity sets the size** (the check price is the uniform-price special case and
   therefore the conservative measure). The record, 236 and `strategy.md` now say this.
2. **A length-only / cheap-first control was missing.** The score's Spearman with mean generated
   tokens is about −0.81, and the replay charges realised lengths, so the token-currency gain could
   be "cheap-first" rather than "the difficulty signal". Added:
   - `S_len`: round-robin over prompt length (observable before generation, difficulty-blind);
   - `CHEAP`: round-robin over a theorem's realised mean generated tokens (a clairvoyant upper bound
     on any cheap-first policy);
   - a **predicted-cost budget**: every attempt is charged the out-of-fold mean cost predicted from
     ex-ante observables (log prompt length + the out-of-fold prompt score), removing the
     realised-length clairvoyance.
3. **The stop rule was not neutral under non-uniform prices.** `unused` is now reported per policy
   and per contrast, and the skip sensitivity covers `b ∈ {0.25, 0.5, 0.75}` at `r ∈ {0, 750, 3000}`.
4. **The bootstrap interval was not centred on the reported point.** RR in the replicates uses 20
   seeded orders while the reported point uses 200; `contrast()` now reports the percentile interval,
   a basic-bootstrap interval centred on the point, and the bootstrap mean.
5. **The 236 reproduction was not an exact gate.** The check-currency point must equal the merged
   pooled primary (+71.42) to 1e-6; the run refuses otherwise.
6. **The label cache was not stale-checked.** `check_inputs` now re-reads every `gen/` and `verify/`
   row, asserts the theorem order and the per-file sha256 map equal the cache's, and pins the fresh
   report (`label_cache_verified: true`).
7. **The decomposition** is labelled accounting, reports its residual and now carries a pooled row.
8. **The truncated / zero-CPU rows** (88 / 313 / 16) are reported: the check convention charges one
   check for a truncated generation that never reached Lean (inherited from 236), while the
   composite charges zero CPU; the ProofNet token-vs-check contrast is partly that difference.

Nothing above changes D1 or the pre-amendment numbers. The amended run adds the controls and the
pooled accounting.

## Why this is not a new design search

The added policies were proposed by the critic *before* the amended run, and the issue's original
design already named a statement-only baseline. The predicted-cost fit is fixed at the same five
folds and the same three features; no threshold or headline number is selected by the amendment.
The amended result is reported with the same 2,000-replicate bootstrap and 40-draw placebos; the
`S_len`/`CHEAP` contrasts get intervals from the same paired draws.
