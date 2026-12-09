# 370: spend refutation checks breadth-first, not eight on one statement

**Breadth beats depth: on 323's 60 audited-false ProofNet# statements, one refutation check on
each of eight failures is expected to certify 0.358 statements, against 0.136 for eight checks
spent on one statement — 2.63x (95% 1.54-3.84, statement-clustered bootstrap). The channel is heavy-tailed:
10 of the 60 statements carry all 43 verified disproofs, and the three most-refuted carry 27 of
them (largest 13 of 16 draws). The first check on a statement returns a disproof 4.48% of the
time (95% 1.46-8.23%); the eighth adds 0.66%.** The pre-declared secondary read prices one
refutation check against one resample at the audited false share and is **pending** 362/368's
fresh verified rows; the design is in [PLAN.md](PLAN.md), the frozen input hashes in
[freeze.json](freeze.json), the read in [analysis.json](analysis.json).

## Question

After a Lean check fails, a loop can spend a *refutation check*: ask the prover for a proof of
the statement's negation. A Lean-verified disproof is a sound certificate that the statement is
false. [323](../323-negation/README.md) measured this channel at 16 samples on each of the 60
audited-false ProofNet# statements: 43 verified disproofs over 10 statements. The frozen
equal-budget comparison ([362](../362-resample-vs-refute/DECISION.md)) spends **8 checks on one
failed statement** and compares 8 refutations with 8 resamples. That holds the statement fixed
and varies the action.

This record asks the allocation question instead: with a fixed number of checks and a queue of
failed statements, is it better to spend them on one statement (depth-first) or one check on
each of several failures (breadth-first)? If per-statement refutability is heterogeneous, depth
re-buys the same easy certificates while breadth certifies more statements per check. That is a
statement about the *shape* of the rate distribution, which no existing record reports.

## Data and estimator

The population is 323's frozen `cued-false` arm: 60 audited-false statements (31 valid, 29
test), 16 verified draws each (960 rows, 43 `passed`), final and read. The label table has 61
rows with `false = true`; the 60 here are 323's bank, and `proofnet_Rudin_exercise_4_8a` is the
one false row 323 did not generate. Samples are seeded iid
draws, so a statement with `h` hits in `n` draws is certified by a uniformly random `k`-subset
with probability `1 - C(n-h,k)/C(n,k)` (the estimator of
[323's budget read](../323-negation/budget_read.py)). `b_k` is the average of that probability
over the 60 statements; the marginal yield `m_k = b_k - b_{k-1}` is what the k-th check on the
same statement buys. The bootstrap resamples statements (2,000 resamples of 60 statements), so
the ten refutable statements' clustering is carried in the interval. A zero-order check: the
per-sample hit counts are `1,5,2,2,2,3,4,6,3,1,4,1,1,1,5,2`; the first eight draws carry 25 of
the 43 hits against 21.5 expected, an exact two-sided binomial p of 0.36, so there is no order
trend to explain the curve.

## Result

| checks on one statement `k` | 1 | 2 | 4 | 8 | 16 |
| --- | ---: | ---: | ---: | ---: | ---: |
| expected statements certified, `b_k` | 4.48% | 7.06% | 10.20% | 13.64% | 16.67% |
| average yield per check at depth `k`, `b_k/k` | 4.48% | 3.53% | 2.55% | 1.70% | 1.04% |

`b_16` is exactly 323's 10 of 60; `b_8` = 13.64% is the exchangeable version of 362's
first-eight rate of 8 of 60 (13.33%).

- **Breadth against depth at 8 checks.** Eight checks spent one each on eight failures certify
  `8*b_1` = 0.358 statements; eight checks on one failure certify `b_8` = 0.136. The ratio is
  2.63 (95% 1.54-3.84): the bootstrap interval lies above 1, so on this population spreading
  certifies more, and 2.63x is the point estimate. In checks per certified statement: 22.3 breadth against 58.7 at depth 8.
- **Concentration.** Hit counts over the 60 statements are
  `13, 8, 6, 5, 3, 2, 2, 2, 1, 1` and zero for the other 50. Ten statements carry all 43
  disproofs; three carry 27 (63%). The largest single statement supplied 13 of its 16 draws.
- **Per split.** Valid 21 of 496 draws (4.23%, 95% 1.41-7.86); test 22 of 464 (4.74%, 0.00-12.28).
  The direction is the same in both halves; the test interval is wide because three statements
  carry its hits.

## Why the allocation matters for the decision

The pre-registered 362 comparison is in checks *per statement*, so it measures the depth curve
at `k = 8`. A queue that spends one check per failure is on the same channel at `k = 1`, which is
2.63x the per-check yield of `k = 8` on the false class (`b_1` 4.48% against `b_8/8` 1.70%
— the same ratio, because eight breadth-first checks are eight `k = 1` checks). The
secondary read in [PLAN.md](PLAN.md) fixes, before any fresh sample is verified, how that changes
the decision rule: one refutation check on a random failure yields `p*b_1`, one resample yields
`(1-p)*q_1`, so the break-even false share becomes `p* = q_1/(b_1+q_1)` instead of
`q_8/(b_8+q_8)`. With 367's model forecast per-draw rate (0.256%, a forecast, not a
measurement) the two break-evens are 5.4% (breadth) and 11.3% (depth, with 362's `b_f` = 8/60);
at the audited 19.5% false share the point estimate sits further above the breadth break-even.
The measurement, not the forecast, is what the secondary read will report.

## What this does not say

- It does not replace 362's frozen 8-check comparison; it prices a different allocation of the
  same budget and reports both.
- It is a census of one audited bank under one prover and one prompt (`cued-false`); it does not
  transport to another queue, bank, prover or prompt, and the 60 statements are a case-control
  population, not a false share of a live queue.
- The population is the **16/16-failure end**: every statement here already exhausted 16
  original checks, so this prices a refutation check after the retries are spent, not at the
  first failure. The depth axis — how the same retry-versus-check margin moves as failures
  accumulate — is measured by the companion record 369:
  resampling is much stronger at
  shallow depth (18% per 8 checks on fresh survivors) and collapses by the eighth failure, which
  is consistent with the deep-end allocation measured here.
- It counts one verified disproof and one verified proof as one certified statement; it does not
  price GPU or Lean CPU time per check (both arms' costs are recorded by 362 and 368).
- The breadth/depth ratio's interval is over the 60 statements as a sample; it is a descriptive
  claim about this population, not a sealed out-of-sample read.

## Files

[PLAN.md](PLAN.md) is the pre-registration; [freeze.json](freeze.json) pins the module, plan,
label table, negation bank and the 60 verify files; [analysis.json](analysis.json) is the primary
read. `decision.json` is written by the pre-declared secondary once the fresh rows are complete
(the 248-statement population, or the declared 188-statement fallback if 362 has not run).
The work folder is outside Git.

**Reproduce.**

```
python3 -m leansignal.analysis.refutation_allocation self-test
python3 -m leansignal.analysis.refutation_allocation analyse \
        --freeze experiments/370-refutation-allocation/freeze.json \
        --out /var/tmp/370-analysis.json
```

## Compute

CPU only: JSON/JSONL reads of saved rows, 2,000 x 60 bootstrap statements; seconds of a login
node, no GPU, Lean, generation, API or model call. The primary read consumed no scheduler or
accelerator time; no other compute is attached to this record.
