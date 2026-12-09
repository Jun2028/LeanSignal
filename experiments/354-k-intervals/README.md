# 354: the eight-sample interval, re-priced as a single run

**Descriptive re-analysis of already-read banks. Not a new sealed read, no GO.**
Answers critic finding 2. The module enumerates **all**
C(n, k) subsets per theorem exactly (n ≤ 16, at most 12,870 per theorem) instead
of 341's 5,000-subset Monte Carlo, and prices each k in both currencies:
the subset-averaged **expectation** and a **single deployed run**, which draws
one fresh k-subset per theorem.

## Gate

The enumerated solved counts reproduce 341's `solved` per bank × k: exact at
k=16 (**80.0** of 121 Goedel, **67.0** of 94 DeepSeek), within 0.02 theorems at
every k < 16 — e.g. k=8 reads **82.13** and **66.32** against 341's 82.141 and
66.302. The expectation CIs match 341's to 0.1 pp (Goedel k=8: +4.0 to +10.2
vs +4.0 to +10.3). The gate ran before any single-run statistic was read.

## Result: the single-run interval is wider; at k=8 the point survives, the label needs care

Gain in pp over a uniform pick, expectation vs single run (95%):

| bank, k | expectation | single run | P(run ≤ 0) | run SD | theorem SD |
| --- | --- | --- | --- | --- | --- |
| Goedel k=3 | +3.0 (+1.9, +4.1) | +3.0 (−3.7, +9.6) | 0.19 | 3.4 | 0.6 |
| Goedel k=6 | +6.3 (+3.9, +8.8) | +6.3 (−0.1, +12.8) | 0.03 | 3.0 | 1.3 |
| **Goedel k=8** | **+7.1 (+4.0, +10.2)** | **+7.1 (+0.6, +13.3)** | **0.018** | **2.8** | **1.6** |
| Goedel k=12 | +6.9 (+2.5, +11.3) | +6.9 (+0.5, +13.2) | 0.019 | 2.4 | 2.3 |
| Goedel k=16 | +5.3 (−1.3, +12.2) | identical (one subset) | 0.064 | 0.0 | 3.5 |
| DeepSeek k=3 | +3.8 (+2.6, +5.1) | +3.8 (−3.8, +11.1) | 0.16 | 3.8 | 0.6 |
| DeepSeek k=6 | +8.6 (+5.9, +11.5) | +8.6 (+1.4, +15.6) | 0.009 | 3.2 | 1.4 |
| **DeepSeek k=8** | **+9.9 (+6.4, +13.5)** | **+9.9 (+3.3, +16.5)** | **0.003** | **2.9** | **1.8** |
| DeepSeek k=12 | +10.4 (+5.4, +15.3) | +10.4 (+3.5, +16.9) | 0.001 | 2.3 | 2.5 |
| DeepSeek k=16 | +10.7 (+3.7, +17.4) | identical (one subset) | 0.001 | 0.0 | 3.5 |

Full curve in [analysis.json](analysis.json).

- **The critic's arithmetic was directionally right, the exact number smaller
  than feared.** At k=8 the omitted subset draw adds SD 2.8–2.9 pp on a fixed
  population (the critic's analytic ~4.2 pp assumed every theorem at p≈0.68;
  the actual p_i are more spread, most near 0 or 1). The single-run interval
  widens from (+4.0, +10.2) to (+0.6, +13.3) on Goedel and (+6.4, +13.5) to
  (+3.3, +16.5) on DeepSeek. At k=8 both banks still exclude 0 in single-run
  currency (Goedel barely, P=0.018); at k=3–6 the single-run interval includes
  0 on Goedel, so the "gain starts at k=3" reading is an expectation statement.
- **The 8-vs-16 width contrast is now stated honestly.** At k=16 there is one
  subset: run SD is 0 and its interval is a single draw's (Goedel −1.4 to
  +12.1, like 341's −1.5 to +12.5). The k=8 point (+7.1) remains a smoothed
  average over subsets, now labelled so. "Eight is where most of the gain is"
  survives as a descriptive point on a flat 6–12 curve; "resolved at 8" must
  carry the single-run interval.
- **Vote vs generation order (secondary).** Paired against the first member of
  the subset (generation order), the vote reads **+5.8 pp** on Goedel at k=8
  (expectation +1.0 to +10.8; single run −2.5 to +14.9) and **+11.1 pp** on
  DeepSeek (expectation +5.0 to +17.0; single run +1.1 to +21.3). At k=16 the
  Goedel vote-vs-first contrast is only **+0.8 pp** (−8.3, +9.9): on that bank
  the first-loaded attempt is nearly as good as the vote. In single-run
  currency neither bank's vote-vs-first interval excludes 0 at k=8. The claim
  that survives intact is "beats a random sibling"; "beats the generation-order
  default" is unresolved at this power (the pooled full-pool version in 350
  also reads unresolved, +5.6 pp).

## What this changes in the paper

- Talk beat 5 and claims row A13 now quote the **single-run** intervals
  (+0.6 to +13.3; +3.3 to +16.5) beside the point estimates, and the 73.6
  rounding (record: **73.549**) is fixed to 73.5. No abstract number moved.
- Any future "eight samples capture the gain" line must say **on average**,
  with the single-run interval doing the honesty work.

## Honest scope

- **Descriptive, post hoc.** The banks were read by 340/341 before this
  analysis; nothing here is a frozen confirmation.
- **Given the saved pools.** The single-run variance is over the subset draw
  from the saved 16-sample pools, not over re-generating the pools.
- **Against the uniform expectation.** A deployed uniform pick has its own
  draw variance, excluded by design; the contrast is vote against expectation,
  as in 341.
- **Vote-vs-first compares within the subset.** "First" is the earliest member
  of the drawn subset (attempt 0 at k=16), the generation-order pick from the
  pool a k-run would have.

## Files

- Module: `leansignal/analysis/pool_vote_run.py` (self-test registered in
  `tests/test_self_tests.py`).
- [PLAN.md](PLAN.md): the pre-registration; [freeze.json](freeze.json): module,
  plan, 341's analysis, and both bank digests; [analysis.json](analysis.json):
  the read (expectation + single-run intervals, variance decomposition, paired
  vote-vs-first). dev_log.md.

## Compute

CPU only; no GPU, Lean, API, generation or model call. Freeze ~1 s; two
`analyse` runs of about 1 min wall each on the GPU cluster's login node (exact
enumeration over ≤12,870 subsets per theorem dominates); self-test < 1 s.
Storage: `analysis.json` 15 KB in Git; no scratch tree added. Model
input/output tokens not recorded (none used).
