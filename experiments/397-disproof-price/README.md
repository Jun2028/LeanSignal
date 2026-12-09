# 397: price of a disproof

**At eight checks, negation and resampling return the same yield at a false
share of 3.8%, the same token/GPU cost per certified statement at 5.3%, and
the same Lean CPU cost at 3.2%. The audited false share, 19.5%, sits well
above all three, where negation returns 2.60 certified statements per 100
failed statements against 0.43 for resampling, at 5.24M tokens, 1,071
GPU-min and 1,647 Lean CPU-s per certified statement against 23.9M tokens,
4,892 GPU-min and 11,536 Lean CPU-s. Stopping a negation search when none
of the first three draws reaches a goal saves 38.5% of checks at eight
checks with no recall lost in sample order, and 50.1% at sixteen checks
with one of ten certified statements lost.**

This record prices the two actions a loop takes after a statement fails
16/16 checks: search the negation (the [323](../323-negation/README.md)
arm) against draw another sample of the original (the
[368](../368-resample-population/README.md) arm), following the
[362](../362-resample-vs-refute/README.md) deployment rule. A true
statement has no disproof and a false statement has no proof under the
audit labels, so at false share `p` and budget `k` the yields per failed
statement are `p * b_f(k)` and `(1-p) * q(k)`. [PLAN.md](PLAN.md) fixes
every input before the run; [analysis.json](analysis.json) is the read.

## Frontier

`b_f(k)` is the [323](../323-negation/README.md) curve on 60 audited-false
statements. `q(k)` is derived only from the saved [368](../368-resample-population/README.md)
verify rows: 188 statements x samples 16-23 hold exactly one passed row,
`proofnet_Rudin_exercise_1_18a` at sample 20, the fifth fresh draw, so
`q(k)` is 0/188 for `k` = 1..4 and 1/188 for `k` = 5..8. No fresh draws
beyond sample 23 exist in any saved record; `q(k)` for `k` = 9..16 is
unavailable and the frontier leaves those cells blank rather than
extrapolating them. Prices are the [377](../377-check-cost/README.md)
per-check tokens and Lean CPU-s, with GPU-minutes at its measured 81.5
tokens/s, applied uniformly per check as in [362](../362-resample-vs-refute/README.md).
Cost per certified uses full-`k` spending, with no early exit on success.

| k | b_f (of 60) | q (of 188) | p* yield | p* tokens/GPU | p* Lean CPU |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 0 | 0% | 0% | 0% |
| 2 | 5 | 0 | 0% | 0% | 0% |
| 3 | 5 | 0 | 0% | 0% | 0% |
| 4 | 5 | 0 | 0% | 0% | 0% |
| 5 | 6 | 1 | 5.1% | 7.0% | 4.2% |
| 6 | 7 | 1 | 4.4% | 6.0% | 3.6% |
| 7 | 8 | 1 | 3.8% | 5.3% | 3.2% |
| 8 | 8 | 1 | 3.8% | 5.3% | 3.2% |
| 9-16 | 8, 8, 9, 9, 9, 9, 10, 10 | unavailable | unavailable | unavailable | unavailable |

At `k` = 1..4 the resample arm certifies nothing on the saved rows, so
negation is ahead for any positive false share. At `k` = 5..8 the
breakevens above apply. The fresh-resample sensitivity in
[analysis.json](analysis.json), pricing the true resample check from the
[368](../368-resample-population/README.md) totals (12,821 tokens, 2.51
GPU-min, 10.81 Lean CPU-s), moves the `k` = 8 token breakeven to 5.2% and
the Lean breakeven to 1.8%; tokens and GPU agree with the primary prices
within 4% and 1%.

Per certified statement at the audited share and `k` = 8, negation costs
5.24M tokens (1,071 GPU-min, 1,647 Lean CPU-s, 3,964 Lean wall-s at the
mix) against resampling at 23.9M tokens (4,892 GPU-min, 11,536 Lean
CPU-s). Conditioned on the class an arm can certify, a false statement
entering the negation arm costs 800k tokens per certified statement and a
true statement entering the resample arm costs 18.6M tokens. The cheapest
negation cost per certified statement is at `k` = 2 (320k tokens per false
statement entering the arm), while total recall keeps rising to `k` = 16;
the frontier at fixed `k` and the cost-efficiency across `k` are different
reads, and both are in [analysis.json](analysis.json) with a `p` grid.

## Stopping rule

Goal-reaching is the [378](../378-formalisation-tax/README.md) definition
(verified, or first error at a goal), read per draw in sample order on the
saved [323](../323-negation/README.md) rows. A statement with zero
goal-reaching draws in its first `m` draws is stopped.

At `K` = 8 and `m` = 3, 37 of 60 false statements stop, saving 185 of 480
checks (38.5%; 2.47M tokens, 505 GPU-min, 1,301 Lean CPU-s, 2,034 Lean
wall-s) with all 8 certified statements retained. The 60 true guard
statements save 180 checks (37.5%) with no certified statement at stake.
At `K` = 16 and `m` = 3, 37 stop, saving 481 of 960 checks (50.1%;
6.41M tokens, 1,312 GPU-min, 3,383 Lean CPU-s, 5,289 Lean wall-s) and
retaining 9 of 10 certified statements: the lost statement,
`proofnet_Munkres_exercise_29_4`, first reaches a goal at sample 14.
Cost per retained certified statement falls from 1.28M to 0.71M tokens
(false arm, `K` = 16). At `m` = 1 the saving is 76.6% but half the recall
goes, and at `m` = 15 the saving is 1.9% with no loss. The exchangeable
calculation from the [378](../378-formalisation-tax/README.md)
per-statement goal counts, for a random draw order at `K` = 16 and `m` = 3,
expects 40.2 stopped, 522 checks saved and 2.05 certified statements lost,
so the seed-order read is the favourable end of that range. Full tables
for every `m`, both budgets and the plain-prompt sensitivity are in
[analysis.json](analysis.json).

## Limits

One prover, one audited ProofNet# bank, one decoding configuration, and
the sample-index order the loop would draw in. The resample arm stops at
eight fresh draws in every saved record, so the frontier beyond `k` = 8
for that arm awaits new draws. Per-check prices are means over the saved
draw ranges in [377](../377-check-cost/README.md); a live queue would
re-price them. The [338](../338-signals-synthesis/README.md) extraction
quotes the same anchors this frontier uses: 8 of 60 for negation at eight
checks against 1 of 188 for resampling.

## Files

[PLAN.md](PLAN.md) (pre-run design), [analysis.json](analysis.json),
`leansignal.analysis.disproof_price` (run, check and self-test),
[test_disproof_price.py](test_disproof_price.py) (unit tests). Reproduce
with `python3 -m leansignal.analysis.disproof_price run --out
experiments/397-disproof-price/analysis.json` and verify with the `check`
phase, which fails if the read moves.

## Compute

CPU only: the run and check read saved JSON/JSONL records and classify
saved verifier rows; no GPU, generation, Lean run, API or paid queue.
The committed run measured 6.5 s wall and 5.9 CPU-s, recorded in
[analysis.json](analysis.json). Model input/output tokens are unavailable,
not zero. Storage is this folder (under 100 KiB besides the module).
