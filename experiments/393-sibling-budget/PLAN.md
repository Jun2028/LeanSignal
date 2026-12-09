# 393: does checking in sibling-agreement order certify more theorems than generation order at equal check budget?

**Pre-registered 2026-11-27, frozen before any first-attempt or budget number is computed.**
340 established that agreement order beats a *uniform* pick on the sealed banks and
`strategy.md` still leaves "gain over the first attempt" as not established. The first attempt
(sample 0) is what a naive loop checks first, so it, not the uniform pick, is the decision
baseline. This read computes both baselines at budgets m = 1, 2, 4, 8 on 340's exact
population and features. CPU only; no GPU, Lean, generation or new data.

## Why

- **Uniform is not the baseline a loop compares against.** 340's policy gain (+5.3 pp Goedel,
  +10.7 pp DeepSeek, pooled +7.7 pp) subtracts each theorem's own pass rate — the expectation of
  a uniform pick. A loop that samples 16 proofs and checks them in generation order starts at
  sample 0. Exchangeability makes sample 0's expectation equal the uniform expectation, but the
  realised sample 0 can sit above or below it, and the decision "should I reorder by agreement
  or just check in generation order" needs the realised comparison with its interval.
- **Budget matters.** Agreement order only pays if the top of the order concentrates passes.
  At m = 16 both orders certify every mixed theorem. The curve over m shows whether the gain is
  a one-check effect or survives at wider budgets, which is how a loop would spend checks.

## Population and features

340's sealed miniF2F-test banks, identical loader (`attempt_shape.load_sealed`, the 144
population, mixed theorems only): Goedel-ProVer-V2-8B (`002-rollouts-v2-20261114`, split test)
and DeepSeek-ProVer-V2-7B (`054-second-prover-test-20261114`, split test). The read reports the
mixed-theorem counts; they must reproduce 340's 121 and 94.

- **Agreement order**: descending `text5` (mean Jaccard of 5-word proof-body shingles with each
  sibling's, body after `:= by`); ties broken by earlier sample position (`position`, the
  sample index), so the order is total and deterministic.
- **Generation order**: ascending `position` (sample 0 first). Every loaded attempt carries its
  position; `load_sealed` returns rows in string-sorted sample order, so this read re-sorts
  numerically and never trusts row order.
- **Feature**: `text5` only. No other signal is read here.

## Reads and decision rule (per bank, separately; banks never pooled)

For each mixed theorem with `n` loaded attempts (`k` passes) and budget `m` (capped at `n`):

- `certified_agreement(m)` = 1 iff any of the top-`m` attempts in agreement order passed.
- `certified_first(m)` = 1 iff any of the first `m` attempts in generation order passed.
- `uniform(m)` = 1 − C(`n−k`, `m`)/C(`n`, `m`), the exact probability a uniform `m`-subset
  contains a pass; at `m = 1` this is `k/n`, reproducing 340's expected.

- **Primary (m = 1)**: `gain_first` = mean over theorems of
  (`certified_agreement(1)` − `certified_first(1)`), theorem-clustered bootstrap 95% interval
  (2,000 replicates, seed 392). **CONFIRMED** iff the 95% lower bound > 0 **and** the `text5`
  within-theorem AUROC point ≥ 0.60 with 95% lower bound > 0.55 (the 340 AUROC bar, imported
  unchanged). Otherwise **NOT CONFIRMED**.
- **Reference (m = 1)**: `gain_uniform` = `certified_agreement(1)` minus `uniform(1)`, same
  bootstrap. This must reproduce 340's policy gain; a mismatch stops the read as a loader bug.
- **Curve (m = 2, 4, 8)**: both gains reported with intervals, descriptive, no verdict. The
  curve does not change the m = 1 verdict.

DeepSeek is a replication under the same rule, reported separately. No subgroup selection, no
re-read, no threshold tuning after seeing numbers.

## What it cannot say

- One pool size (16 requested samples), two 7–8B provers, one benchmark family (miniF2F-test).
  Nothing about scale, other provers, or pools formed adaptively.
- Agreement order consumes the whole pool's text before any check; it is a check-ordering rule
  for a fixed pool, not an early-abort rule, and it does not price the pool's 16 generations
  against fewer samples.
- A win does not say *why* agreement concentrates passes (shared idioms, memorised templates,
  or correct reasoning — 340b's clean-72 subgroup is the place to ask, not this read).
- A loss at m = 1 does not kill agreement ordering at wider budgets; the curve is reported so
  that case stays visible.

## Frozen files and commands

- Module: `leansignal/analysis/sibling_budget.py` (self-test registered in
  `tests/test_self_tests.py`); it imports `load_sealed`, `BANKS`, `interval` and the AUROC
  from `attempt_shape` and re-derives no feature.
- Freeze: `experiments/393-sibling-budget/freeze.json` — this module, this plan, the imported
  `attempt_shape` module, both banks' manifest and protocol, and a digest over every
  `gen/test` and `verify/test` file read.
- Read: `python3 -m leansignal.analysis.sibling_budget analyse --freeze experiments/393-sibling-budget/freeze.json --out experiments/393-sibling-budget/analysis.json`
- Compute: CPU only; no GPU reservation, no Lean verification, no generation, no model or API
  call. Bank trees under `data/` are read-only inputs.
