# Experiment 240 (Q): the joint token × Lean price curve

Status: **frozen** by the commit that adds this file and `freeze.json`, before the analysis is
run. Record 240, related to 224, 176 and 215. The replay, arms, seeds, orderings and
prefix charge are C's (224); the only change is that both arms pay one composite budget.

## Question

C (224) re-prices F1's frozen replay in three separate currencies and the ranking flips:

| currency (sealed ProofNet# test, 156) | U − Fresh (pp) |
| --- | ---: |
| generated tokens, 16 equivalents, charge 0.3 | +2.98 (+0.52, +5.82) |
| 16 Lean checks | +0.81 (−0.72, +2.49) |
| Lean CPU, 16 fresh-attempt CPU | +0.49 (−1.29, +2.34) |

A deployment pays both resources at once. At what exchange rate — generated tokens per Lean
CPU-second, and generated tokens per Lean check — does the re-formalisation advantage change
sign? C named the gap and stopped: "a deployment that values a kernel call at some number of
generated tokens must pick the crossing itself from the spend columns" (224 PLAN).

## Design

- **Inputs and replay are C's, unchanged**: three banks (sealed ProofNet# test 156, Goedel
  miniF2F-test 244, DeepSeek miniF2F-test 244), each theorem's 16 attempts, F1's `sequences`,
  `seed_of("f1-replay", bank, theorem)`, 200 orderings, prefix charge 0.3. C's frozen
  `theorem_data` loader and its `sequences` are imported, not re-implemented; its input manifests
  are re-checked before the run.
- **Composite price family.** For a price r, item cost
  `cost_r = generated + 0.3*prefix + r*resource`, where `resource` is
  - **primary (cpu):** the candidate's measured compile `cpu_seconds`;
  - **secondary (calls):** 1 if the candidate produced a checkable block, else 0.
- **Budget.** `B(r) = 16 * mean_generated + r * BASE_RES`, where `BASE_RES` is C's resource
  budget for the same bank: `sum(attempt cpu_seconds)` for the CPU axis, `16` for the checks
  axis. This is C's token budget plus C's resource budget at the same price, so
  - `r = 0` is exactly C's token row;
  - `r → ∞` is exactly C's CPU-16 (or checks-16) row.
- **Grid.** `r ∈ {0} ∪ geomspace(1, 1e7, 40)` in each axis (generated tokens per Lean CPU-second;
  generated tokens per Lean check). Covers the physical region by two orders of magnitude on each
  side.
- **Walk.** F1's: the seeded order, stop before the first item that would exceed `B(r)`, score 1
  iff a passing item is reached. Implementation is vectorised over the grid; it is checked
  element-for-element against C's own `walk` in the self-test.
- **Interval.** Theorem-clustered paired bootstrap, 2,000 replicates, 95% percentile, stratified
  by bank; the resample is shared across r, so each replicate is one curve. Seeds
  `seed_of("price-boot", axis, label)`.
- **Readings.** For each axis × label (`goedel` = both Goedel banks pooled, `sealed`, `minif2f`,
  `deepseek`):
  - **break-even price** `r*`: the first grid price at or above which the point estimate is ≤ 0
    and stays ≤ 0 for every larger grid price (a stable crossing, not a noise dip);
  - **evidence price** `r_sig`: the same for the 95% lower bound;
  - if no stable crossing: report `> 1e7` and the endpoint value, plus the share of bootstrap
    replicates that cross inside the grid.
  - `r*` carries a bootstrap interval from the replicate crossings; `r_sig` is reported as a
    point (its interval would be nested).
- **Spend.** Mean generated tokens, Lean checks and Lean CPU per theorem at `r = 0`, at `r*`,
  and at `r = 1e7`, to show the crossing is not a budget-starvation artefact.
- **Anchor.** The local exchange rate implied by C's equal-token spend table:
  `(Fresh tokens − U tokens) / (U resource − Fresh resource)`; it should sit near `r*`.

## Frozen reading

`JOINT-PRICE CURVE` for every axis × label, with `r*`, `r_sig`, endpoint values and the crossing
interval. This is a re-pricing, not a confirmatory test: no GO/KILL threshold and no new label.
The only pass/fail is the **join**:

1. `r = 0` reproduces C's token-row point estimate to 1e-9 pp on every label;
2. `r = 1e7` reproduces C's resource-row point estimate to 0.01 pp on every label;
3. the `r = 0` spend columns reproduce C's published token spend.

Any join failure stops the analysis and the record says which one failed.

## What this cannot say

- No new generation, no Lean compile, no label read: the price is a re-pricing of two measured
  resources over F1's realised rows, not a deployment measurement. Queue time, cache hits and
  prefill cost are outside the rows (C prices cache misses at the bank mean; the CPU axis
  inherits that).
- The checks axis prices a check at 1 per checkable candidate; it does not price a check by its
  CPU. The two axes are separate; they are not combined into one four-resource price.
- The budget is C's token budget plus C's resource budget; other budget conventions change the
  curve and are a sensitivity, not a replication.
- The sealed bank's verdicts were opened by F1; this record is post hoc and descriptive.
- 156 sealed theorems; the curve is a point of the population, not a deployment.

## Compute

CPU only, login node, system Python 3.9.25 + numpy 1.23.5; no GPU, no Lean, no API, no new
generation. Estimated ≤ 10 min wall (200 orderings × 400 theorems × 41 prices, vectorised over
prices). Output `price.json`, well under 1 MiB.

## One command

```
python3 experiments/240-joint-price/price.py run --out experiments/240-joint-price/price.json
```

## Amendment 2026-11-24 — re-run on C revision 2

C (224) revision 2 corrected two implementation defects in `currency.py`: a Lean call and CPU are
now paid only when a compile actually ran, and the replay consumes F1's exact draw stream. This
record imports C's loader and `sequences`, so the curve moves: the sealed token row starts at
+2.93 pp (was +2.98), the calls and CPU endpoints are +0.88 / +0.59 (was +0.81 / +0.49), the sealed
evidence boundary is 761 generated tokens per Lean CPU-second (was 564) and the checks-axis
equivalent is 723 (was 668), and the pooled break-even is 1,581 (was 1,334).

The design, axes, price grid, bootstrap, joins and frozen reading are unchanged; the endpoints now
join C revision 2 exactly. `freeze.json` pins C revision 2's code and `currency.json` hashes and
records this amendment.
