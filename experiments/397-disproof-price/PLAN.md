# 397: price of a disproof — plan (written before the run)

CPU-only arithmetic over saved records. No GPU, generation, Lean run or paid
queue. This plan fixes the cost model, frontier definition and stopping-rule
evaluation before `leansignal.analysis.disproof_price` is run.

## Question

After a statement fails 16/16 checks, a loop can spend the next `k` checks
searching its negation or resampling the original. At what false share `p`
does each action return the same verified yield, and at what cost per
certified statement, for `k` in 1..16? Separately, if the first `m` negation
draws never reach a goal, what does stopping save and what recall does it lose?

## Inputs, each traced to a committed record

- Negation recall `b_f(k)`: `experiments/323-negation/analysis.json`, field
  `curve` — statements with a verified disproof in the first `k` cued-false
  samples, out of 60 audited-false: 1, 5, 5, 5, 6, 7, 8, 8, 8, 8, 9, 9, 9, 9,
  10, 10 for `k` = 1..16. Guard 0/60 true controls at 8 samples.
- Resample recall `q(k)`: `experiments/368-resample-population/analysis.json`
  gives `q8` = 1/188 on audited-true-hard statements after 16 failures, and
  its README names the one hit at sample 20. The per-draw verify rows in
  `work/leansignal-368/verify` (188 statements x samples 16-23,
  1504 rows) contain exactly one `passed` row, that statement at sample 20,
  the 5th fresh draw. Hence, derived only from those rows, `q(k)` = 0/188
  for `k` = 1..4 and 1/188 for `k` = 5..8. No fresh draws beyond sample 23
  exist in any saved record, so `q(k)` for `k` = 9..16 is unavailable; the
  frontier will not extrapolate it. The audited false share, for one
  reference point only, is 60/308 = 19.5% (`362` DECISION, `368` primary).
- Per-check prices, exactly the `362` accounting as implemented in `377`:
  tokens, A40-equivalent GPU-minutes and Lean CPU-seconds per check, mean
  over the saved draws in the stated range with no-Lean-verdict draws
  counting zero Lean time, as in the source cost functions. Tokens and Lean
  CPU are `experiments/377-check-cost/analysis.json` `prices.tokens_per_check`
  and `primary.lean_cpu` (refutation false/true, retry false/true).
  GPU-minutes are tokens / 81.5 / 60, the `377` measured A40 rate from the
  `323` cued-false test job. A class with no verified result reports no
  cost per certified, not infinity.
- Lean wall: mean `wall_seconds` over the same saved verify rows
  (`323` cued-false samples 0-7 and cued-true samples 0-7; `368` fresh
  samples 16-23 for the true resample class). No fresh false resample draws
  exist, so that wall cell is unavailable. Lean CPU above stays the primary
  Lean cost; wall is secondary.
- Sensitivity, not primary: `368` fresh resample totals give 12,820.8 tokens,
  2.511 GPU-min and 10.812 Lean CPU-s per check on true statements. Tokens
  and GPU agree with the `377` retry-true prices within 4% and 1%; Lean CPU
  is higher on the fresh draws. The primary frontier keeps one consistent
  `377` price set for both arms and both classes; the sensitivity reports
  how the Lean breakeven moves under the fresh price.

## Frontier definition

Following `362` DECISION, a true statement has no disproof and a false
statement has no proof by the audit labels, so per failed statement entering
an arm, at budget `k` and false share `p`:

- negation yield `p * b_f(k)`, resample yield `(1-p) * q(k)`;
- yield breakeven `p* = q / (b_f + q)`, with `p* = 0` when `q = 0 < b_f`,
  `p* = 1` when `b_f = 0 < q`, and undefined when both are zero;
- cost per certified under full-`k` spending (the `362`/`377` convention, no
  early exit on success): `k * c(p) / yield`, where `c(p)` weights the two
  class prices by `p` and `1-p`, reported in tokens, GPU-min and Lean
  CPU-s (and Lean wall where available);
- cost breakeven solves `c_N(p)/(p*b_f) = c_R(p)/((1-p)*q)` for `p` by
  bisection, separately for token/GPU and Lean CPU prices. The per-check
  price is applied uniformly to every check, as `362`/`377` do at budget 8;
  no per-sample price curve is committed in those records.

Edge cases are part of the definition: `p = 0` gives no negation yield,
`p = 1` gives no resample yield, `k = 1` and `k = 16` use the curve ends,
and a zero yield gives no cost per certified.

## Stopping rule

Goal-reaching is the `378` definition: a draw whose status is `verified` or
`goals` (first-printed goal error), read per draw in sample order by
`leansignal.analysis.refutation_census.load_arm` on the saved `323` rows.
For budget `K` and probe `m` (1..K, plus `m = 0` as an edge case in tests),
a statement with zero goal-reaching draws among its first `m` is stopped;
saved checks are `(K-m)` per stopped statement. Recall lost is the count of
statements certified within `K` that are stopped. Arms: cued-false at
`K = 16` (primary, 960 draws) and `K = 8`; cued-true at `K = 8` and
plain-false at `K = 8` as sensitivities. Saved GPU, token and Lean cost use
the negation class prices above. A secondary exchangeable calculation for
`K = 16` uses only the per-statement goal counts in
`experiments/378-formalisation-tax/analysis.json`: under a random draw
order, the chance a statement shows no goal in the first `m` is the
hypergeometric ratio from its goal count. It is labelled as that
calculation, not as the seed-order read.

## Reproduction and tests

`python3 -m leansignal.analysis.disproof_price run --out
experiments/397-disproof-price/analysis.json` reads the committed records
and the two work folders above, cross-checks the derived `q8`, `b_f(8)` and
`378` goal totals against the committed values, and writes `analysis.json`.
`check` re-derives and fails if it moves. `--self-test` and
`test_disproof_price.py` in this folder cover the frontier, breakeven,
cost-per-certified and stopping arithmetic on synthetic cases, including
`p = 0/1`, `k = 1/16`, `m = 0/K`, zero yields and both-zero breakeven.
