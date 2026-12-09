# 354: the eight-sample interval, re-priced as a single run

**Declared descriptive re-analysis. Not a new sealed read and no GO.** The banks
were already read by 340/341; this record asks a variance question about the
same saved attempts and makes no new outcome-bearing measurement on unread data.
Every read below is fixed in this file before the module is run, and `freeze`
hashes this plan, the module, its helpers, 341's analysis and the bank inputs.

## Why

A critic pass (finding 2): 341's k-curve intervals bootstrap over theorems only,
so they are intervals for the **subset-averaged expectation** — the mean over
5,000 k-subsets per theorem — not for a single deployed run of the recipe, which
draws **one** k-subset per theorem. The subset draw contributes its own
variance (the critic's analytic estimate: single-run SE ~4.2 pp on the Goedel
bank at k=8, against the ~1.6 pp the shipped (4.0, 10.3) interval implies), and
"resolved at 8 / unresolved at 16" compares a smoothed expectation against a
single draw. The paper's recommendation ("eight samples and one Lean check
capture the gain") is priced in the expectation currency; a loop deploys in the
single-run currency. This record prices the same curve in both.

## Read (per sealed miniF2F-test bank x k in 2, 3, 4, 5, 6, 8, 12, 16)

Replace 341's 5,000-subset Monte Carlo with **exact enumeration of all C(n, k)
subsets** per theorem (n ≤ 16, so ≤ 12,870 subsets per theorem). For each
subset, score by mean within-subset Jaccard (first-argmax on ties, 341's rule)
and record two indicators: the **vote** pick passing, and the **first** member
of the subset (generation order) passing. Per theorem: the vote solved
probability p_i, the first-pick probability q_i, their joint distribution over
subsets (π11, π10, π01, π00), and the theorem's pass rate r_i.

1. **Expectation (reproduction).** Gain g = mean(p_i − r_i) with the
   theorem-clustered bootstrap (4,000 replicates, seed 354). **Hard gate:** the
   enumerated Σ p_i must match 341's `solved` per bank × k within 0.5 theorems
   (exact at k=16: 80 of 121 Goedel, 67 of 94 DeepSeek), and Σ r_i must match
   341's `expected` within 0.05. A gate failure stops the read.
2. **Single run (primary).** Hierarchical bootstrap: resample theorems, then
   draw **one fresh subset per resampled copy** (Bernoulli(p_i) draws;
   Binomial(W_i, p_i) per cell, so copies of one theorem draw independently).
   Report the 95% percentile interval of the single-run gain, P(single-run
   gain ≤ 0), and the fixed-population run SD sqrt(Σ p_i(1−p_i))/n in pp —
   the variance component 341 omits. Also report the theorem-level SD
   component (sd(D)/√n) so the two components are visible.
3. **Vote vs first (secondary).** Paired contrast d = mean(p_i − q_i):
   expectation with the theorem bootstrap, and a single-run interval from the
   joint (vote, first) subset distribution drawn per resampled copy
   (conditional-binomial construction, exact from the enumerated π's).
   P(single-run d ≤ 0) as well. This is finding 5's generation-order baseline
   in k-curve form; 350's full-pool pooled version reads +5.6 pp unresolved.

The k=8 single-run interval is the cell the paper's "resolved at eight" reading
must survive; the whole curve is reported so it is not cherry-picked. No k is
declared "the" answer and no paper line is gated here.

## What this read cannot say

- Post hoc on already-read banks: no verdict is confirmatory and none may be
  quoted as a frozen result.
- The single-run variance is over the subset draw **given the saved 16-sample
  pools**; the variance of regenerating the pools themselves (a fresh 8-sample
  generation, not a subset of 16) is not priced.
- The uniform-pick reference r_i is a fixed constant of the saved pool; a
  deployed uniform pick has its own draw variance, excluded by design (the
  contrast is vote against expectation, as in 341).
