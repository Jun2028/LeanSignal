# 341: how many samples does the proof-consensus vote need, and what does it buy?

**Pre-registered descriptive curve, frozen before it is computed. No hypothesis test and no GO.**

## Why

340/340b found that keeping the attempt whose proof text agrees most with its siblings ranks
attempt success on both sealed miniF2F-test banks (AUROC 0.623 and 0.669; 0.647 and 0.690 on the 72
theorems with no public near-duplicate) and solves more of the mixed theorems than a uniform pick at
the full 16-sample pool. A loop pays for every sample and for the Lean check of the attempt it keeps.
The obvious question a reader asks is how many samples the vote needs before it pays. This record
answers it with the curve, not with another significance test.

## Read

For each sealed bank (Goedel `002-rollouts-v2-20261114`, DeepSeek `054-second-prover-test-20261114`,
split `test`) and each mixed theorem:

- the pairwise matrix `J` of 5-word-shingle Jaccard between the proof bodies of its loaded attempts
  (statement excluded, the 340 feature);
- for each `k` in **2, 3, 4, 5, 6, 8, 12, 16**: for every `k`-subset of the attempts (all subsets when
  there are at most 5,000, otherwise 5,000 drawn without replacement at seed 341 + k), score each
  member of the subset by its mean `J` to the other `k − 1` members, keep the arg-max (first on a
  tie), and record whether that attempt passed;
- the per-theorem mean over subsets is the solved probability at that `k`; the report averages it
  over mixed theorems. The **uniform-pick reference** is the theorem's own pass rate (the same
  constant at every `k`), so the gain is the solved-count difference at one Lean check and `k`
  generations.

Intervals: theorem-clustered bootstrap over the per-theorem differences (2,000 replicates, seed 341).

## Frozen checks

- `k = 16` has one subset (the whole pool) and must reproduce 340's solved totals on both banks
  (Goedel 80 of 121, DeepSeek 67 of 94). If it does not, the read is a bug and does not move anything.
- The curve is descriptive; no `k` is declared "the" answer and no paper claim is gated on it.

## What it cannot say

- The comparison holds the *feature* fixed at the 340 5-word statistic; a cheaper statistic at small
  `k` is not compared.
- Lean cost per check is not re-measured here (the banks' saved verifier rows carry `cpu_seconds`,
  but the vote changes which attempt is checked, not how the verifier prices it); the price shown is
  the number of generations and checks, not CPU-seconds.
- Subset sampling at `k = 6, 8, 12` reads 5,000 subsets rather than all of them; the per-theorem mean
  is a Monte Carlo estimate with negligible error at this count.
- Two 7-8B provers, miniF2F-test only; no statement about other banks, provers or larger pools.

## Frozen files and commands

- Module: `leansignal/analysis/pool_vote.py` (self-test registered in `tests/test_self_tests.py`).
- Freeze: `freeze.json` — module, plan, the `k` grid, the subset count, and both sealed banks'
  manifests and gen/verify digests.
- Read: `python3 -m leansignal.analysis.pool_vote analyse --freeze experiments/341-pool-vote-price/freeze.json --out experiments/341-pool-vote-price/analysis.json`
- Compute: CPU only; no GPU, Lean, API, generation or model call.

## Pre-read note

The first `analyse` invocation stopped with a shape error before writing anything: theorems with
fewer than `k` loaded attempts drop out of the curve, so the per-`k` solved list and the bootstrap had
different lengths. The module now aligns each `k` to the theorems that have it and bootstraps over
those; the design, the `k` grid and the rule are unchanged, and the freeze was re-issued before any
result existed.

## Second pre-read note

The first complete run exposed the same kind of shape bug as the first note, at the top of the grid:
a theorem with fewer than `k` loaded attempts was **dropped** from the `k` row instead of using its
whole pool. `k = 16` therefore read 87 theorems and 54.75 expected on DeepSeek, not 340's 94 and
57.0 — the frozen reproduction check caught it. Each row now uses `min(k, attempts of the theorem)`;
the fix changes no design choice and the pre-fix output is kept as `analysis-before-fix.json`. No
conclusion was drawn from it.
