# 377: what does a check cost? The price side of retry-or-refute

**Pre-registration, written 2026-11-26 before the frozen read.** The equal-budget comparison
between retrying a failed statement and searching its negation (record 369) compares **eight
checks against eight checks**. The two checks are different tasks, so they need not cost the same
tokens or the same Lean time. This record prices both actions on the same saved draws and asks how
much of the +1.9-per-100 margin at eight failures survives at equal token cost and at equal Lean
CPU cost. It adds no generation, no Lean run and no model call; the write-up must not present it
as a new sample.

The plan was written after a first look at raw per-check means while locating the data, but
before any cost-matched margin, break-even ratio or interval was computed.

## Question

At the reporting depth of eight failures, the retry action buys `q_t(8) = 0.8%` more solved
statements per surviving true statement and the refutation action buys `b_f(8) = 13.6%` disproofs
per surviving false statement, with a false share `p_8 = 19.1%`; the count margin is
`D_8 = p_8*(b_f(8) - a_f(8)) - (1-p_8)*q_t(8) = +1.9` verified statements per 100 survivors.
That comparison spends the same **number** of checks on both actions. Three questions:

1. **Price.** What does one retry check and one refutation check cost in output tokens and in Lean
   CPU-seconds, on the same statements and the same elimination of failing samples?
2. **Equal cost.** If the same token budget is spent on both actions, how far does `D_8` move, and
   how large a price ratio would erase it?
3. **Price of a certificate.** At eight failures, how many tokens does one machine-checked
   disproof cost against one retried proof?

## Population and data

Exactly record 369's population and saved draws, no additions:

- **365 statements** from the audited ProofNet# bank: 60 audited-false from 197's false bank and
  305 audited-true from the merged 038/145 runs, 16 saved Goedel-ProVer-V2-8B samples each
  under the frozen protocol. The 16-check pass bits are record 369's `build_sources()` output, so
  the survivors, `p_k`, `q_t(k)`, `a_f(k)` and `b_f(k)` are that record's numbers, not re-derived
  from a different join.
- **Negation arm**: 323's first eight `cued-false` samples on the 60 false statements, the same
  eight checks record 369 prices. A refutation check here means one of those eight.
- **Negation price on a true statement**: 323's `cued-true` soundness guard, 60 audited-true-hard
  statements × 8 saved negation samples. Nothing in the decision lets the loop ask for a negation
  only when the statement is false, so the action's cost includes the true survivors; the guard is
  the only saved measurement of what a negation attempt on a true statement costs. The 60 guard
  statements are a hash sample of the 248 hard-true rows, which is most of the true survivors at
  depth eight. This is a **price proxy**, stated as one.
- Tokens come from each draw's `output_tokens` (decode) and `prompt_tokens` (prefill) in the
  saved generation record, first row per `(statement, sample)`. Lean CPU comes from `cpu_seconds`
  on the saved verify row; a draw that never reached Lean (no code, truncated output) counts
  **zero** Lean seconds, so the per-check Lean price is a per-check price and not a per-run price
  (both are reported).

## Prices

For a set of saved draws, a **per-check price** is the mean over those draws of output tokens
(`T`), prompt+output tokens (`T+`), and Lean CPU-seconds (`L`). Draws are selected by the action
and the depth, never by outcome:

| cell | statements | draws |
| --- | --- | --- |
| retry on false survivors | false statements with no pass in `0..k-1` | samples `k..k+7` |
| retry on true survivors | true statements with no pass in `0..k-1` | samples `k..k+7` |
| refutation on false | all 60 false statements | `cued-false` samples `0..7` |
| refutation on true | the 60 guard statements | `cued-true` samples `0..7` |

The refutation cells do not change with `k`: record 369 spends the first eight saved negation
checks at every depth, and this record re-prices exactly that budget.

At depth `k` with false share `p_k`, the action prices per survivor are

- retry: `C_r(k) = p_k*T_rf(k) + (1-p_k)*T_rt(k)`
- refutation: `C_n(k) = p_k*T_nf + (1-p_k)*T_nt`

and `rho(k) = C_r(k)/C_n(k)` is the **price ratio** (retry per check over refutation per check).
The same definitions with `L` give the Lean-CPU ratio.

## Estimands

**Primary (k = 8, the depth record 369 reports as resolved).**

1. `rho(8)` with a 95% theorem-level bootstrap interval.
2. **Equal-token margin.** A token budget of eight retry checks buys `m = 8*rho(8)` refutation
   checks. The equal-token margin is
   `D_8^cost = p_8*(b_f(m) - a_f(8)) - (1-p_8)*q_t(8)`,
   where `b_f(m)` is the fraction of false survivors with a negation pass in the first `m` checks
   and `a_f(8)`, `q_t(8)` are the eight-check retry rates of record 369. Because `m` is real,
   `b_f` is linearly interpolated between the yields at `floor(m)` and `ceil(m)`; the integer
   bracket is also reported. If `rho(8) > 1`, `m > 8` and only eight refutation checks are saved;
   then `m` is capped at 8 and the equal-check margin is reported as conservative for the
   refutation action.
3. **Break-even price ratio.** `rho*` is the price ratio at which `D_8^cost` reaches zero, found by
   solving on the interpolated `b_f` over `m` in `0..8`. The interpretation reported is the
   **price tolerance**: a refutation check may cost up to `1/rho*` times a retry check before the
   eight-failure margin vanishes. If no zero exists in `m <= 8`, report `>1` with the largest
   computed tolerance.

**Secondary.**

4. The same three quantities at `k = 5` (the frozen point switch) and the full curve `k = 0..8`.
5. The Lean-CPU version of (1)-(3).
6. **Price of a certificate.** At `k = 8`, tokens per verified refutation
   `8*C_n(8) / (p_8*b_f(8))` against tokens per retried proof
   `8*C_r(8) / ((1-p_8)*q_t(8))`, per 100 survivors, with the ratio and its bootstrap interval.
   This is a descriptive price, not a value: a disproof and a proof are counted equal here, as in
   369, and the paper's `w` (what one disproof is worth in proofs) is not measured.
7. Split (valid/test) and label-error sensitivity (excluding
   `proofnet_Ireland_Rosen_exercise_2_21`), price ratio only.
8. Prompt+output tokens and A40-equivalent GPU minutes (output tokens at the measured 81.5
   aggregate tokens/s) as alternative currencies, so a reader can see the choice does not drive
   the answer.

## Reading rule, fixed in advance

- The price correction **matters** if `|D_8^cost - D_8| >= 0.5` verified statements per 100; the
  direction is reported either way.
- The eight-failure margin is **cost-robust** if the measured `rho(8)` interval lies entirely below
  `rho*` (the refutation check would have to be more expensive than any measured value to erase
  it). Otherwise it is **cost-sensitive at this depth** and the text must say which price flips
  it.
- No category closes the decision. The record reports a price, not a new verdict on the switch;
  the equal-budget read (362) is still pending and 369's test half still does not resolve a
  switch.

## Bootstrap and integrity checks

2,000 theorem-level replicates, seed 377: resample the 60 false statements, the 305 true
statements and the 60 guard statements independently with replacement, and recompute every
quantity on the resampled survivors. Quantiles 2.5/50/97.5. Before writing anything, the frozen
read must reproduce record 369's direct table (`p_k`, `q_t(k)`, `a_f(k)`, `b_f(k)`, `margin`) for
`k = 0..8` from the same `build_sources()` call, within 1e-9; a mismatch stops the read as a
population/bit drift rather than a result. It must also check 60 guard files × 8 samples, 16
generation rows and 16 verify rows for every statement, finite positive prices, and a synthetic
end-to-end self-test.

## What this read does not say

One prover, one audited bank, one decoding configuration. Tokens are the decode price, not
wall-clock engine time; the A40 conversion is an estimate from another job. Lean CPU-seconds are
from the saved runs under the frozen 016 policy, not re-timed here. The prices include the cost of
a failed disproof check, which is the point of a per-check price. A disproof is not a proof of the
intended theorem, so this record prices the two verified results equally and cannot choose `w`. It
does not re-estimate the failure-depth curve, certify a switch, or price a stronger prover, a
larger bank or a live queue.

## Compute

CPU only: JSON/JSONL reads of saved rows, one 2,000-replicate bootstrap, and SHA-256 manifests of
the source directories. No GPU, Lean, generation, API or model call.

## Freeze

`freeze.json` (written before the read) hashes this plan, the analysis module
`leansignal/analysis/check_cost.py`, record 369's `leansignal/analysis/depth_curve.py` (whose
`build_sources()` defines the population), and the manifests of every generation and verify
directory the read touches: 197 false, 038 valid, 145 test, 323 `cued-false`, 323
`cued-true`. `check-freeze` re-hashes them against the live paths.
