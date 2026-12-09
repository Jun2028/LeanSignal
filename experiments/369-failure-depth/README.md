# 369: does the depth of a failure decide which question to ask next?

**On the audited ProofNet# bank, the false share of the survivors of `k` failed checks moves
only 16.4% → 19.1% across the first eight failures, while the 8-check resample rate on true
survivors falls 18.0% → 0.8%. The equal-budget margin for searching the negation instead of
resampling the original is -1.6 pp at three failures, first positive at five, and +1.9 pp at
eight (95% +0.3 to +3.8; positive in 98.15% of 2,000 theorem-bootstrap replicates). The switch
is driven by the collapse of resampling, not by rising falsity: the disproof rate on false
survivors stays at 13.3-13.6% across the whole range.** The frozen plan's switch rule is the
first depth with a positive point margin (5); the resolved depth of eight is a reporting
definition added after the first read (98.15% bootstrap sign share), not the pre-registered
rule — [AMENDMENT.md](AMENDMENT.md) §1. The curve is
measured from saved samples; the frozen design is [PLAN.md](PLAN.md), the one read is
[analysis.json](analysis.json), the hashes are [freeze.json](freeze.json), and this README is
the current state.

## Question

A loop that has spent `k` checks on one statement can spend the next eight on the original
(resample) or on its negation (the 323 disproof search; 362's B arm). 362 compares the two at
`k = 16` only, on 60 audited-false and 60 audited-true strata drawn from 197's audited 16-check
failure stream (60 false among 308): the 19.5% false share is that stream's own prevalence, not
a foreign base rate. What it does not do is resolve the decision by failure depth. This record
measures the same equal-budget decision on the stream's own survivors, at every depth where the
saved samples allow a direct window. (The frozen `PLAN.md` still calls the 19.5% imported; corrected here and in
[AMENDMENT.md](AMENDMENT.md) §2.3.)

## Design in one paragraph

Population: the audited ProofNet# statements with 16 saved Goedel-ProVer-V2-8B samples under
the frozen protocol (T=1.0, top-p 0.95, seed `sha256(name/sample)[:8]`, 40,960 context) — 60
audited-false rows from 197's false bank and 305 audited-true rows from the merged 038/145
runs; the negation arm is 323's `cued-false` first eight samples. At depth `k`, survivors have
no verified sample in indices `0..k-1`. Measured on the survivors: the false share `p_k`; the
8-check resample rate on true survivors `q_t(k)` and on false survivors `a_f(k)`; and the
8-check disproof rate on false survivors `b_f(k)`. At equal check budget the negation arm's
expected verified results per statement are `p_k*b_f(k)`, the resample arm's are
`p_k*a_f(k) + (1-p_k)*q_t(k)` (a true statement cannot be disproved by Lean soundness, so no
`b_t` is needed), and the decision margin is `D_k = p_k*(b_f(k)-a_f(k)) - (1-p_k)*q_t(k)`.
`k = 0..8` are direct because `k+8 <= 16`; intervals are a theorem-level bootstrap (2,000
replicates, resampling the 60 false and 305 true statements with replacement, seed 369).

## Result

| `k` | survivors (false/true) | `p_k` | `q_t(k)` | `b_f(k)` | `D_k` (pp) | 95% |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 0 | 60 / 305 | 16.4% | 18.0% | 13.3% | -13.2 | -17.3 to -9.6 |
| 1 | 59 / 279 | 17.5% | 10.4% | 13.6% | -6.2 | -9.6 to -3.0 |
| 2 | 59 / 272 | 17.8% | 8.1% | 13.6% | -4.2 | -7.3 to -1.2 |
| 3 | 59 / 263 | 18.3% | 4.9% | 13.6% | -1.6 | -4.3 to +1.2 |
| 4 | 59 / 257 | 18.7% | 3.1% | 13.6% | 0.0 | -2.3 to +2.3 |
| 5 | 59 / 256 | 18.7% | 2.7% | 13.6% | +0.3 | -1.9 to +2.5 |
| 6 | 59 / 253 | 18.9% | 2.0% | 13.6% | +1.0 | -1.0 to +3.1 |
| 7 | 59 / 251 | 19.0% | 1.2% | 13.6% | +1.6 | -0.3 to +3.6 |
| 8 | 59 / 250 | 19.1% | 0.8% | 13.6% | +1.9 | +0.3 to +3.8 |

The frozen plan's rule gives a point switch at **5**; only 57% of bootstrap replicates are
positive there. The reporting amendment's resolved depth is **8**, where 98.15% of replicates are
positive and the 2.5% quantile is +0.3 pp. At eight failures the negation arm's expected yield is
2.6 and the resample arm's 0.6 verified statements per 100 surviving statements, because almost
every remaining true statement is one the prover has not solved in 16 tries, while the disproof
rate on the false ones does not decay. The ratio of the two yields is fragile (bootstrap
1.17-12.0), so the margin and the two absolute yields are the reported numbers.

**What moves and what does not.** `p_k` rises 2.7 pp and `b_f(k)` is flat (the eight disproofs
are already on the hard false rows, so the coefficient moves from 8/60 to 8/59). The decision is
made by `q_t(k)`: the easy true statements leave the survivor set early (10.4% at one failure,
4.9% at three), and by eight failures the 8-check resample rate is 0.8% (2 of 250 — those two
are solved rows that pass only in samples 9-15). That is the mechanism behind "check the
statement": not that failures become much more likely false, but that the retry option dies
faster than the disproof option.

## Secondaries, pre-declared

- **Split.** Valid: the first point switch is 4, resolved positive at 6 (+3.2 pp, 95% 0.0 to
  +6.5; 6 of the 30 false survivors at depth 6, 6 of the 31 valid false statements over all
  depths). Test: the first point switch is 8 (+0.6 pp, 95% -1.3 to +3.2; 62.9% of replicates;
  2/29 negation hits), so the test half alone does not resolve a switch through eight failures.
  The halves differ in negation rate (19.4% vs 6.9%, Fisher p ≈ 0.26); the pooled result
  inherits the valid half's higher rate.
- **Known audit-label error excluded.** The row `proofnet_Ireland_Rosen_exercise_2_21` (10/16
  original samples verify, so the audit's false label is wrong) is included as labelled in the
  primary and dropped here. It leaves the survivor set at depth 1, so every `k >= 1` row is
  unchanged; at `k = 0` the margin moves from -13.2 to -12.9 pp and the switch is still 5. 362's
  stream counts this row as a false 16-check failure, so that 19.5% and this curve's 19.1% at
  eight failures differ partly by that one row.
- **Extrapolated `k = 9..15`** (model-based, `q8 = 1-(1-r)^8` from the `16-k` remaining draws,
  not a direct window): `q_t` goes 0.6% to 0.0% and the margin to +2.1..+2.6 pp; the same
  bootstrap is positive throughout. The direction is consistent; the magnitudes are not a
  second measurement.
- **`k = 16` is not computed here.** 362's 8 fresh draws after 16 failures (extended to 188
  statements by 368) are that measurement; this curve supplies the depth-resolved rates beside
  the break-even, not the fresh rate.

## What this does and does not say

- **Does:** measure the stream's false share, the resample rate and the disproof rate at each
  failure depth on one audited bank; locate the equal-budget switch and show that it is option
  decay, not rising falsity; give the decision a depth dimension that the fixed-depth
  comparison does not have.
- **Does not:** replicate on a second prover or a second bank; price the arms in tokens, GPU or
  Lean CPU (equal *checks*, not equal cost — that comparison is 362's secondary); estimate a
  live queue's stream (the population is the audited ProofNet# bank, at fixed sizes, and the
  curve is the bank's, not a queue's); or measure the fresh 16-check rate, which is 362/368.
- The test-half result is a genuine limitation: the pooled switch is resolved by the valid
  half's higher disproof rate, and a reader should not read the test half as a confirmation.

## Files

| File | Role |
| --- | --- |
| [PLAN.md](PLAN.md) | The frozen question, estimands, reading rule and what would change the view. |
| [analysis.json](analysis.json) | The one read: the curve, bootstrap intervals, splits and sensitivity. |
| [freeze.json](freeze.json) | Module, plan, label table and content manifests of all 431 verify files. |
| [AMENDMENT.md](AMENDMENT.md) | The reporting additions and the post-verification corrections; the primary block is checked identical. |
| dev_log.md | The dated run trail. |

## Compute

CPU only: the frozen analysis was run three times on the login host, hashing 431 saved verify
files each time. The first read (no split or secondary bootstraps) took 6.4 s wall; the
reporting-added read 26.9 s wall; the post-verification re-run measured **22.5 s wall and 21.6 s CPU** in the module's window (`/usr/bin/time`: 21.77
user + 0.21 sys, 23.61 s wall). The bootstrap is 2,000 replicates for the pool, 2,000 for each
split and 2,000 for the sensitivity. No GPU, Lean, generation, vLLM engine, API or model call.

