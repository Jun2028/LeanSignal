# 350: after a failed check, does the pool tell the loop where to look next?

**Pre-registered 2026-11-25, frozen before the fail-path statistics are computed.** This is a
**descriptive re-analysis** on banks whose outcomes are already read (340, 344, 347), not a new
sealed confirmation: the `text5` feature and the one-check policy are the frozen ones, but the
two-check and conditional statistics below have never been computed. The record and the paper must
say "descriptive", never "confirmed", for every number here.

## Why

The pool-level signal is the paper's fifth family: keep the completed attempt whose proof text
agrees most with its siblings'. 340 confirmed the ranking on the sealed miniF2F-test banks and
344 replicated it on the sealed Lean Workbook half; 347 generalizes it to ProofNet#. Every
shipped read is **one-shot**: one check, one kept proof. The venue asks what a failed check should
change next, and the top pick fails on about a third of the mixed theorems, leaving 15 unchecked
siblings whose texts were already read. Critic (finding 5) names the missing experiment
exactly this: report the next-check curve, or state that the policy is one-shot and the fail path
is open.

Two pre-declared reads:

- **P1 (conditional second check).** On the mixed theorems whose top-agreement attempt failed, does
  the second-ranked attempt pass more often than a uniformly chosen remaining attempt? Estimand
  `q2 - u2`, where `q2` = pass rate of rank 2 among those theorems and `u2` = the mean of
  `passes / (loaded - 1)` over the same theorems.
- **P2 (two-check value).** At two checks per theorem, does the top-two agreement order solve more
  theorems than two uniform draws without replacement? Estimand `mean(A2 - E2)` per theorem, where
  `A2 = 1` if either of the top two agreement-ranked attempts passed and
  `E2 = 1 - C(n - p, 2) / C(n, 2)`.

**Decision rule.** P1 **RESOLVED** iff its 95% theorem-clustered lower bound is above zero on the
pooled sealed miniF2F banks; P2 likewise. Otherwise the point and interval are reported as
**UNRESOLVED**. The pooled read is descriptive across two provers (340's own pooled row is
post-hoc and descriptive); each bank is also reported separately.

**Reproduction gate (hard).** The `m = 1` row must reproduce the frozen records exactly before any
new statistic is interpreted, using the exact `expected` values stored in each record's
`analysis.json` (the 340 README rounds them to 73.5 and 57.0): Goedel 80 solved / **73.549**
expected (121 mixed), DeepSeek 67 / **56.969** (94), Lean Workbook 52 / **44.339** (85),
ProofNet# 17 / **11.53** (26). A mismatch refuses the read; a rounded reference is corrected here
before the read, not after a statistic.

## Population

144's population, unchanged from 340/344/347: an attempt is loaded when `finish_reason ==
"stop"`, its code restores through `harness.rollouts.full_code`, and its sha256 equals the verifier
row's `code_sha256`. A theorem enters the **mixed** population when at least one loaded attempt
passed and at least one failed. The main read is mixed-only, matching the frozen policy reads; a
secondary computes the same curves over **all** theorems with at least two loaded attempts (mixed,
all-pass and all-fail), which is the population a real loop faces.

| bank | run | split | pool | mixed reference |
| --- | --- | --- | ---: | ---: |
| Goedel miniF2F-test | `002-rollouts-v2-20261114` | test | 16 | 121 |
| DeepSeek miniF2F-test | `054-second-prover-test-20261114` | test | 16 | 94 |
| Lean Workbook sealed | `129-lean-workbook/bank` | test | 8 | 85 |
| ProofNet#-test | `145-proofnet-test` | test | 16 | 26 |

The first two are sealed for this feature; Lean Workbook is sealed; ProofNet# is **not sealed for
`text5`** (its outcomes were read for 176/224/254/268). No subgroup selection, no pooling in the
frozen sense.

## Signals and orders

- **`text5`**: unchanged from 340: mean Jaccard of the attempt proof body's 5-word shingle set with
  each sibling's, statement excluded; computed by `attempt_consensus.theorem_features`.
- **Agreement order**: `text5` descending, ties by sample id ascending in the loader's lexicographic
  row order (this reproduces 340's `max` tie-break exactly). **Generation order**: sample id
  ascending numerically.
- **Uniform reference**: at `m` checks per theorem, `E(m) = 1 - C(n - p, m) / C(n, m)` for
  `m <= n`, and the theorem's own outcome at `m > n`.

## Reads and statistics

1. **P1** at rank 2 (and descriptively ranks 3-8): the conditional pass rate `q_r`, the uniform
   remaining rate `u_r = p / (n - r + 1)`, the denominator, and a theorem-clustered 95% interval for
   `q_r - u_r` (4,000 replicate bootstrap over the conditional theorems, seed 350).
2. **P2**: `A2`, `E2` and their per-theorem difference; theorem-clustered 95% interval.
3. **Curves** for `m` in {1, 2, 3, 4, 5, 6, 8, 12, 16} (to the pool size): solved by agreement
   order, solved by generation order, uniform expectation, and the mean difference with a
   theorem-clustered 95% interval for agreement minus uniform and agreement minus generation.
4. **Conditional marginals** `q_r` and `u_r` for `r = 1..8`, both populations.
5. **Failure-path headroom**: among theorems whose first pick failed, the share eventually solved at
   the full pool, and the solved count reached by checking rank 2.

No subgroup, no second run, no new generation, no new Lean verification.

## What it cannot say

- It cannot re-seal these banks: the outcomes are already read, so every number is descriptive. A
  confirmed claim would need a fresh frozen confirmation, which this record does not provide.
- It does not test a re-scored order. The rank-2 pick is the original full-pool `text5` ranking;
  removing the failed attempt from the sibling set would change the scores slightly and is not
  read here.
- It does not price a check or re-run the allocation; the two-level comparison (346) stays as
  shipped.
- ProofNet# is unsealed for this feature and has 26 mixed theorems; its intervals are wide by
  construction.

## Frozen files and commands

- Module: `leansignal/analysis/fail_path.py` (self-test registered in `tests/test_self_tests.py`).
- Plan: this file.
- Freeze: `freeze.json` -- this module, this plan, the helper modules it imports, and a digest over
  every `gen/test` and `verify/test` file of the four banks.
- Pilot (plumbing, no outcome): `python3 -m leansignal.analysis.fail_path pilot`
- Read: `python3 -m leansignal.analysis.fail_path analyse --freeze experiments/350-fail-path/freeze.json --out experiments/350-fail-path/analysis.json`
- Compute: CPU only; no GPU, Lean, API, generation or model call. Banks are read-only under
  `data/`.
