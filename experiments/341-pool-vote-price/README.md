# 341: how many samples does the proof-consensus vote need, and what does it buy?

**Eight samples, one Lean check.** On the sealed miniF2F-test banks, keeping the attempt whose proof
text agrees most with its siblings starts paying at **3 samples**, is at its best around **6-8**, and
is no better at the full 16 than at 8: the 8-sample vote solves **82.1 of 121** Goedel mixed
theorems (vs **73.6** for a uniform pick, +7.1 pp, 95% 4.0-10.3) and **66.3 of 94** DeepSeek ones
(vs 57.0, +9.9 pp, 6.4-13.6). The two-sample vote is exactly chance. The 16-sample row reproduces
340 to the digit (80.0/121 and 67.0/94), which was the frozen check.

- **Question.** 340/340b showed the vote ranks and pays at the full 16-sample pool. A loop pays for
  every sample and for the one Lean check it spends, so the practical question is the price curve:
  how much of the gain arrives at k = 2, 3, 4, 5, 6, 8, 12, 16?
- **Design and freeze.** [PLAN.md](PLAN.md) frozen before the curve was computed; [freeze.json](freeze.json)
  pins the module, the plan, the `k` grid, the subset count and both sealed banks' manifests and
  gen/verify digests. [analysis-before-fix.json](analysis-before-fix.json) is the one discarded run:
  a theorem with fewer than `k` loaded attempts was dropped instead of using its whole pool, so the
  k = 16 row read 87 theorems instead of 94 — the frozen reproduction check caught it, the row now
  uses `min(k, pool)`, and no conclusion was drawn from the discarded run.
- **Read.** For each mixed theorem, the pairwise 5-word-shingle Jaccard matrix of its proof bodies;
  for each `k`, every `k`-subset (all when at most 5,000, otherwise 5,000 drawn without replacement)
  scores each member by its mean Jaccard to the others, keeps the arg-max (first on a tie), and
  counts the theorem solved if that attempt passed. The report averages over subsets within a
  theorem and over theorems; the uniform-pick reference is the theorem's own pass rate. Intervals:
  theorem-clustered bootstrap, 2,000 replicates.

## The curve (one Lean check at every point)

| k | Goedel solved / 121 (expected 73.6) | gain (95%) | DeepSeek solved / 94 (expected 57.0) | gain (95%) |
| ---: | ---: | --- | ---: | --- |
| 2 | 73.4 | -0.1 pp (-1.1, +0.9) | 56.4 | -0.6 pp (-2.1, +0.8) |
| 3 | 77.2 | +3.0 pp (1.9, 4.1) | 60.6 | +3.8 pp (2.6, 5.1) |
| 4 | 79.0 | +4.5 pp (2.9, 6.2) | 62.8 | +6.2 pp (4.4, 8.1) |
| 5 | 80.3 | +5.5 pp (3.4, 7.7) | 64.2 | +7.7 pp (5.4, 10.2) |
| 6 | 81.2 | +6.3 pp (3.8, 8.9) | 65.1 | +8.7 pp (5.9, 11.7) |
| **8** | **82.1** | **+7.1 pp (4.0, 10.3)** | **66.3** | **+9.9 pp (6.4, 13.6)** |
| 12 | 81.9 | +6.9 pp (2.3, 11.5) | 66.7 | +10.4 pp (5.6, 15.4) |
| 16 | 80.0 | +5.3 pp (-1.5, +12.5) | 67.0 | +10.7 pp (3.9, 17.4) |

The 16-sample row is 340's read exactly, so the two records are consistent. The 8-versus-16
comparison is not a pre-declared contrast; the descriptive point is that the gain is no larger at 16
on either bank, so the extra eight generations buy nothing for this vote. The uniform-pick reference
does not move with `k` (a random pick from any subset has the theorem's pass rate), so the curve is
the vote's whole contribution at each price.

## What it means for the paper's "price the ticket"

The completed-pool vote is not a free lunch and not an expensive one: **eight generations plus a
single Lean check** recover most of the consensus gain on the theorems where a failure is possible,
and the two-sample vote is worthless — the signal needs at least a handful of siblings before
agreement means anything. That is a practical recipe the paper can state, and it keeps the paper's
currency: one check, a handful of generations, no model-internal score.

## What it cannot say

- The feature is fixed at the 340 5-word statistic; cheaper statistics at small `k` are not compared.
- Lean CPU-seconds are not re-measured: the price shown is generations and checks, not CPU. The
  subset reads at k = 6, 8, 12 are Monte Carlo over 5,000 subsets (negligible error at this count).
- Two 7-8B provers, miniF2F-test only; no statement about other banks, provers or larger pools.
- The k = 8 row is the best descriptive point, not a pre-declared optimum; a different bank may
  prefer a different k.

## Compute

CPU only; no GPU, Lean, API, generation or model call. Two sealed banks re-read and re-hashed from
`data/` (976 files): one full `analyse` run about 7 min wall and
45 CPU-min on the GPU cluster's login node, plus one discarded run stopped by the reproduction check.
Storage: [analysis.json](analysis.json) (about 6 KB), the discarded run, and this record.
