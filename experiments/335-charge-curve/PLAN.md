# Experiment 335 (Q): the charge curve's shape — where the retry stops paying, and whether the banks agree

Status: **frozen** by the commit that adds this file, `extract.py` and
`leansignal/analysis/charge_curve.py`, before the recorded analysis in
[analysis.json](analysis.json) was computed. Record 335. Post hoc and descriptive: F1's sealed
split is already open (268, 291, 293, 325), so this record reports contrasts and states no new
confirmatory gate.

## What was read before this plan

- 166's and 176's records, `analysis.json` and replay code
  (`leansignal/studies/reformalise_f1.py`, `experiments/176-f1-replication/replay_check.py`); 320's
  design memo (the between-theorem variance bound); strategy.md; the paper's
  `claims.md` rows for the charge points.
- **The published aggregates are already public**: the four charge points at both budgets, pooled
  and by bank, are in `experiments/176-f1-replication/analysis.json` and in `paper/abstract.md`.
  Nothing here can be pre-registered in the strict sense; what is frozen before the run is the
  *method* (the readings below) and the code that computes them.
- F1's retained rows (`work/f1/blocks/`, `work/f1/work/`): per-block
  tokens, verdict and compile CPU, plus a rebuildable cache of each bank's own 16 attempts.
- **Not read before the freeze:** any per-theorem replay value, any heterogeneity statistic, any
  zero crossing. F1's published JSON carries only pooled and by-bank contrasts; its per-theorem
  values were computed by `analyse` and discarded.

## Question

166 and 176 report the final-block redraw's gain (U − Fresh) at prefix charges 0, 0.1, 0.3 and
1.0 and call it a *charge curve*. A curve is not four points: it has a shape, a place where it
reaches zero, and — because the two held-out banks disagree (+2.93 pp sealed, +0.35 pp read at
16/0.3) — a question of whether the banks are describing one effect or two. Three questions:

1. **Is the curve monotone in the charge, and where does it reach zero?** The charge is the token
   price of re-prefilling the prefix; at 0 the retry is free to re-prefill, at 1.0 it is not.
2. **Do the banks agree?** The banks are disjoint theorem sets, so their contrasts are independent
   estimates. Is the sealed–read gap resolved, or is the apparent concentration an artefact of
   reading one bank's interval against the other's point?
3. **Is the shape stable to the redraw's own block noise?** 320 sized the U block noise at ~29% of
   Var(d_t) at 16/0.3; an interval that only resamples theorems does not carry it. Recomputing the
   curve from two disjoint pairs of block draws is the cheap stability check.

## Data and method (frozen)

- **Per-theorem replay values**, recomputed from the retained rows by `extract.py` with F1's frozen
  replay code and F1's own ordering seed (`seed_of('f1-replay', bank, name)`), 200 orderings:
  `U − Fresh` for every theorem of the three test banks at budgets 4 and 16 and charges 0, 0.1, 0.3,
  1.0. The values are stored as **exact counts of the 200 orderings** (`per-theorem.json`, 1 MB →
  integers, lossless), so nothing is rounded into the gate.
- **Gate (before any new number is read).** Re-running F1's own bootstrap (same seeds
  `seed_of('f1-boot', label, budget, charge, 'U', 'fresh')`, same 2,000 replicates, same stratified
  draw order) from the extracted values must reproduce every published `all_differences`
  `U-fresh|<label>|b<budget>|c<charge>` cell: 32 cells, points to < 1e-9 pp, intervals to < 1e-6 pp.
  A failure aborts the run (`charge_curve.run` raises).
- **Curves.** Per label (`goedel` pooled 400 theorems; each bank alone) and budget: the paired
  contrast at each charge with a theorem-clustered percentile interval (2,000 replicates) from
  **one theorem draw per bank shared by all four charges**, so the four points are correlated as the
  data are.
- **Monotone**: the contrast never rises as the charge rises.
- **Heterogeneity.** At each operating point over the three disjoint banks: Cochran's Q on the
  per-bank estimates with the bootstrap standard errors, I², p (χ² with 2 df), and the sealed bank
  minus the read bank's contrast with its own paired-bootstrap interval.
- **Crossing.** The charge where a piecewise-linear curve through the adjacent reported points
  reaches zero. Its distribution comes from the same joint theorem draws; replicates that never
  reach zero are censored and reported as shares (`share_still_positive_at_last`,
  `share_never_positive`), never silently dropped.
- **Halves.** The same per-theorem extraction on blocks k ∈ {0, 1} and k ∈ {2, 3} separately (two
  disjoint pairs of the four outcome-blind redraws), then the curve from each half and the paired
  theorem-clustered difference between the halves at each operating point.

## Readings (declared before the run)

- The curve's monotonicity in every label and budget; the pooled crossing per budget with its
  bootstrap distribution, and the per-bank crossings.
- Which cells are resolved positive / negative / unresolved, per bank: in particular whether the
  cheap-prefix four-attempt corner is positive in every bank, and whether the 16/0.3 primary is.
- Q, I² and p at each operating point; the sealed-minus-read interval at 16/0.3 and at 4/0.1.
- Whether the two block halves agree at each charge (difference interval covering 0) and whether
  they preserve the curve's sign pattern.

## What this cannot show

- **No new data, no new drawing.** The estimate is the frozen 166 recipe on the three test banks;
  a crossing describes these rows, not a fresh population.
- **Three banks** make Q a weak test (2 df, k = 3); a non-significant Q does not prove homogeneity.
- **The crossing is an interpolation**, not a measured point: no charge between 0.3 and 1.0 was
  drawn. It is reported with the replicate shares that bracket it, and the per-bank differences are
  kept visible rather than pooled away.
- **Block noise is not in the interval.** The halves check shows whether the shape survives a
  redraw-pool split; it is not a correction to the theorem-clustered interval.
- **The charge is a token convention.** λ prices the prefix's re-prefill in generated tokens; a
  serving stack with a prefix cache sits near 0 and a stack without one near 1.0, but the mapping
  from a real cache hit rate to λ is not measured here.

## Compute

CPU only: no GPU, no Lean, no model call, no API. Readings: the extraction is a replay over saved
rows (≈200 orderings × 400 theorems; single container, 3 threads); the analysis is one `numpy`
pass. Wall, CPU and peak RSS are recorded in `analysis.json` `compute` and in
dev_log.md.
