**The retry's gain is monotone in the prefix charge in every curve F1 has (3 banks + the Goedel pool,
2 budgets), and pooled it reaches zero at a charge of 0.61 (95% 0.36–0.86) at four attempts but not
reliably at sixteen (point 0.87, interval 0.22–0.99, 33% of replicates still positive at full
re-prefill). The sealed ProofNet# bank's own curve never reaches zero in the measured range, and the
banks agree at every operating point except full re-prefill at four attempts (Q = 7.42, p = 0.024),
where the two miniF2F banks turn negative and the sealed bank stays near zero. The frozen 16/0.3
primary is resolved in the sealed bank alone; the four-attempt charge-≤0.1 corner is the only part of
the curve resolved positive in all three banks, and the sealed–read gap at 16/0.3 (+2.58, −0.44 to
+5.98) is not resolved — so the bank split locates the point estimate, not a difference.**

# Experiment 335 (Q): the charge curve's shape — where the retry stops paying, and whether the banks agree

- **Question.** Does the four-point charge curve of 166/176 have one shape, where does it reach
  zero, and are the sealed (+2.93 pp) and read (+0.35 pp) banks at 16/0.3 one effect or two?
- **Status.** Done. PLAN, `extract.py`, `leansignal/analysis/charge_curve.py` and `freeze.json`
  committed before the recorded analysis (the freeze commit on `exp/335-charge-curve`;
  two code fixes in dev_log.md); one recorded analysis
  ([analysis.json](analysis.json)); `check_freeze.py` re-hashes the module, the extractor, the plan,
  the three per-theorem files and the 176 reference: **FREEZE OK**. Post hoc and descriptive: F1's
  sealed split is already open, so this record states contrasts and carries no new confirmatory gate.
- **Data.** Nothing is generated or re-verified: F1's per-theorem replay values are recomputed from
  its retained rows (`work/f1/{blocks,work}`) with F1's frozen replay code and ordering
  seeds, 200 orderings, at budgets 4 and 16 and charges 0, 0.1, 0.3, 1.0, stored as **exact counts of
  the 200 orderings** (`per-theorem.json`, 50 kB; `halves-*.json`). The extraction
  reproduces every published `U-fresh` cell exactly — **32 cells, points and intervals to < 1e-15 pp**
  (`analysis.json` `gate`).
- **What it cannot be.** A new draw, a new bank or a confirmatory test: the crossing interpolates the
  four charges actually drawn, and no charge between 0.3 and 1.0 exists in the data.

## The curve

Paired U − Fresh in pp of theorems, one joint draw shared by all four charges; `+`/`−` = the
theorem-clustered 95% interval excludes 0, `0` = it crosses 0. Per-cell intervals are in
[analysis.json](analysis.json); no resolved cell changes sign (`all_differences`).

| label | budget | charge 0 | 0.1 | 0.3 | 1.0 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Goedel pool (400) | 4 | **+2.43**+ | **+1.90**+ | **+0.87**+ | **−1.10**− |
| Goedel pool (400) | 16 | **+2.21**+ | **+2.00**+ | **+1.36**0 | −0.31 0 |
| ProofNet#-test sealed (156) | 4 | +2.49+ | +2.04+ | +1.25+ | +0.09 0 |
| ProofNet#-test sealed (156) | 16 | +3.93+ | +3.77+ | +2.93+ | +0.98 0 |
| Goedel miniF2F-test read (244) | 4 | +2.39+ | +1.81+ | +0.63 0 | −1.87− |
| Goedel miniF2F-test read (244) | 16 | +1.11 0 | +0.87 0 | +0.35 0 | −1.14 0 |
| DeepSeek miniF2F-test (244) | 4 | +2.27+ | +1.77+ | +0.66 0 | **−1.40**− |
| DeepSeek miniF2F-test (244) | 16 | +1.57 0 | +1.45 0 | +1.02 0 | −0.27 0 |

**The curve is monotone in all eight label×budget curves (8/8): the gain falls, or stays, as the
charge rises — nowhere does a dearer prefix buy a bigger retry.**

## Where it reaches zero

Piecewise-linear crossing between the adjacent points that bracket zero; the interval is the
bootstrap distribution of that crossing from the same joint draws, and replicates that never reach
zero are reported, not dropped.

| label | budget | crossing | 95% | replicates crossing in range | still positive at charge 1.0 |
| --- | ---: | ---: | --- | ---: | ---: |
| Goedel pool | 4 | **0.61** | 0.36–0.86 | 99.8% | 0.3% |
| Goedel pool | 16 | 0.87 | 0.22–0.99 | 65.6% | 33.5% |
| ProofNet#-test sealed | 4 | none | (0.34–0.99 if it crosses) | 44.2% | 55.9% |
| ProofNet#-test sealed | 16 | none | (0.30–0.99) | 14.4% | 85.6% |
| Goedel miniF2F-test read | 4 | 0.48 | 0.24–0.75 | 100.0% | 0.1% |
| DeepSeek miniF2F-test | 4 | 0.52 | 0.25–0.87 | 99.3% | 0.7% |

At four attempts the pooled retry pays while a prefix token is charged below ~60% of its own length
(**0.61**, 95% 0.36–0.86). At sixteen the pool is not shown to reach zero, and **on the sealed bank it
never does**, so "full re-prefill reverses it" describes only the two miniF2F banks, where the b4
reversal is resolved (−1.10 pooled, −1.87 and −1.40 by bank).

## Do the banks agree?

Cochran's Q on the per-bank point estimates with their bootstrap standard errors (2 df); sealed−read =
sealed bank minus the read Goedel miniF2F bank. Every cell agrees except full re-prefill at four
attempts (Q = **7.42**, p = **0.024**, I² = 0.73; sealed−read **+1.96, +0.49 to +3.49**); every other
cell has Q ≤ 2.51, p ≥ 0.29 ([analysis.json](analysis.json)).

Two readings:

1. **Where the banks are alike, they are very alike**: at 4/0 and 4/0.1 the three estimates are within
   0.3 pp (Q ≤ 0.11, p ≥ 0.94). The cheap-prefix four-attempt corner is **resolved positive in all
   three banks** — the only part of the curve that is — while F1's frozen 16/0.3 primary is resolved
   in the sealed bank alone. This promotes nothing: the b4 corner was a pre-declared secondary.
2. **The sealed–read gap is not resolved at the primary**: +2.58 (−0.44, +5.98) at 16/0.3. The
   abstract's "the gain rests on the sealed bank (+2.93 …; read bank +0.35)" is true of the *point
   estimate* (4.6 of the 5.4 expected theorems) but does not show the effect differs by bank — "the
   read bank is a null" is a difference the data do not establish.

## Is the shape stable to the redraw's own block noise?

The same curve recomputed from blocks k ∈ {0, 1} and k ∈ {2, 3} (two disjoint pairs of the four
outcome-blind redraws), and the paired difference between the halves:

- **The shape survives.** All 16 half-curves are monotone, and every half keeps a positive cheap-prefix
  contrast wherever the full curve does.
- **The level does not, at the sealed bank.** 29 of 32 per-cell half differences are unresolved; the
  three resolved are its own four-attempt cells (−1.39, −1.30, −1.14 pp), so its cheap-prefix level
  tracks which redraw pair was drawn: 1.1–1.4 pp there (resolved), 2.48 pp at 16/0.3 (−2.48, −5.46 to
  +0.22, unresolved).
- **The pooled curves are stable in level** (b4 ≤ 0.56 pp, b16 1.6 pp, both unresolved), and the
  *crossing* moves with the half (b4 0.65 vs 0.75).

## What this changes in the paper

- **"Full re-prefill reverses it"**: on the pooled sixteen-attempt curve the full-charge point is
  −0.31 with the interval crossing 0, and on the sealed bank it is **+0.98** — nothing is reversed
  there. The reversal is resolved only at four attempts (−1.10, −1.87 to −0.31) and on the two miniF2F
  banks. The rejected frame's T6 already said the sixteen-attempt gain is "gone"; suggested minimal fix
  (no word-count change): "Full re-prefill removes it."
- **"The gain rests on the sealed bank"**: keep as a point-estimate statement; the sealed−read
  difference is unresolved (+2.58, −0.44 to +5.98) and the sealed bank's cheap-prefix level is the
  least block-stable cell in the table.

## Reproduce

```
# extraction (CPU only, study container; ~2 min per half)
singularity exec --cleanenv --bind "$PWD" --env PYTHONNOUSERSITE=1 \
  images/pytorch_2.6.0_cuda_12.8.sif \
  work/vllm/venvs/clean-pytorch_2.6.0_cuda_12.8_vllm_0.8.5/bin/python \
  experiments/335-charge-curve/extract.py --out experiments/335-charge-curve/per-theorem.json
# the recorded analysis (CPU only, 4 s)
python3 -m leansignal.analysis.charge_curve run \
  --per-theorem experiments/335-charge-curve/per-theorem.json \
  --halves 01=experiments/335-charge-curve/halves-01.json 23=experiments/335-charge-curve/halves-23.json \
  --out experiments/335-charge-curve/analysis.json
python3 -m leansignal.analysis.charge_curve --self-test
python3 experiments/335-charge-curve/check_freeze.py # FREEZE OK, or names what moved
```

## Compute

CPU only: no GPU, no Lean, no model call, no API. Extraction: 3 replays over saved rows, 130 + 91 +
119 s wall on login-1 (200 orderings × 644 theorems each, 3 threads, peak RSS 43 MB reported by
the analysis; the extraction's own peak is not instrumented). Recorded analysis: 4.0 s wall, 0.9 s
CPU, 43 MB peak RSS. Inputs: `per-theorem.json` 50 kB + `halves-*.json` 50 kB each (tracked); the
retained F1 rows read are 11 MB work + 4.2 MB blocks outside Git, unchanged. No new storage kept.
