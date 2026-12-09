**Re-priced in one joint budget, re-formalisation's sealed-bank advantage never changes sign
(+2.93 pp at a free Lean check, +0.59 pp when a Lean CPU-second costs 10^7 generated tokens), but
its statistical evidence ends once a Lean CPU-second is priced above ~761 generated tokens —
~4,390 tokens per check, 42% of a fresh attempt. The measured Goedel generation rate, 573–702
tokens per GPU-second (038), sits just below that boundary: at equal per-second pricing the
sealed lower bound is
+0.03 to +0.12, and a 3% higher effective CPU price erases it. The pooled Goedel population's
point estimate does change sign, at ~1,581 tokens per CPU-second.**

# Experiment 240 (Q): the joint token × Lean price curve

- **Question.** C (224) re-prices F1's (176) frozen replay in three separate currencies and the
  ranking flips on the sealed ProofNet# test. At what exchange rate between the two currencies does
  the advantage change sign? C named the gap and stopped: "a deployment that values a kernel call
  at some number of generated tokens must pick the crossing itself" (224 PLAN).
- **Status.** Done, **revision 2** (2026-11-24). [PLAN.md](PLAN.md) and [freeze.json](freeze.json)
  were committed before the first analysis ran; revision 2 re-runs the unchanged design on C
  revision 2, whose corrected call/CPU pricing and exact F1 draw stream change the curve's
  position, not its shape or reading. One analysis: [price.json](price.json); log in
  dev_log.md.
- **What is new.** One composite budget between C's currencies: each candidate costs
  `generated + 0.3*prefix + r*resource`, and the budget is `16*mean_generated + r*C's resource
  budget`, so `r = 0` is exactly C's token row and `r → ∞` is exactly C's CPU-16 (or checks-16)
  row. The output is the curve, the price where the sign or evidence changes, and a join to C at
  both ends.

## What ran

- **Inputs and replay.** C revision 2's frozen inputs and replay: three test banks (sealed
  ProofNet# 156, Goedel miniF2F-test 244, DeepSeek miniF2F-test 244), 16 attempts per theorem,
  F1's exact draw stream, 200 orderings, prefix charge 0.3. C's frozen `theorem_data` loader and
  `sequences` are imported, and its input manifests plus the C code and currency hashes are
  re-checked before the run (`freeze.json`).
- **Two price axes.** `cpu`: measured compile `cpu_seconds` per candidate (primary); `calls`: one
  Lean check per candidate whose compile ran (secondary). Prices `r` are swept over
  `{0} ∪ geomspace(1, 1e7, 40)` generated tokens per resource unit.
- **Interval.** Theorem-clustered paired bootstrap, 2,000 replicates, 95% percentile, resample
  shared across `r` (one curve per replicate). Seeds `seed_of("price-boot", axis, label)`.
- **Joins.** `r = 0` reproduces C's token-row point estimate exactly on all eight label × axis
  cells (delta 0.0); `r = 1e7` reproduces C's resource-row point estimate to ≤ 0.010 pp; `r = 0`
  spend matches C's published token spend. Its `r = 0` interval differs only through the
  bootstrap seed.

## Result: U − Fresh (pp) against the price of one Lean CPU-second

| price r (generated tokens per CPU-second) | sealed ProofNet# test (156) | pooled Goedel (400) |
| ---: | --- | --- |
| 0 (free check) | **+2.93** (+0.71, +5.70) | +1.36 (−0.18, +2.93) |
| 573–702 (measured rate, equal per-second price) | +1.97 … +1.86 (+0.12, +4.20 … +0.03, +4.05) | +0.47 … +0.38 (−1.00, +1.88 … −1.08, +1.77) |
| 761 (sealed evidence boundary) | +1.81 (+0.00, +3.98) | +0.34 (−1.11, +1.73) |

| reading | sealed | pooled Goedel | Goedel miniF2F-test (244) | DeepSeek miniF2F-test (244) |
| --- | ---: | ---: | ---: | ---: |
| break-even price, CPU axis (tokens/CPU-s) | no sign change; 26% of reps cross | **1,581** [0, 28,455] | 139 [0, 8,746] | 893 [0, 11,190] |
| evidence price, CPU axis | **761** | 0 (CI already crosses at r = 0) | 0 | 0 |
| break-even price, checks axis (tokens/check) | no sign change; 14% of reps cross | **18,092** [0, 86,981] | 1,581 [0, 48,196] | 24,701 [0, 47,616] |
| evidence price, checks axis | **4,170** | 0 | 0 | 0 |
| CPU-budget endpoint (pp) | +0.59 | −0.71 | −1.54 | −0.49 |

- **Break-even price** = the first grid price at or above which the point estimate stays ≤ 0;
  **evidence price** = the same for the 95% lower bound. A label whose `r = 0` interval already
  crosses zero has evidence price 0 and no evidence to lose.
- The sealed row's break-even interval is conditional: 74% of the 2,000 bootstrap
  replicates never cross below zero inside the grid, so [143, 87,354] describes the 26% that do.
- **Not budget starvation.** At the pooled break-even price the walk still buys 6.98 checks for
  Fresh and 9.18 for U per theorem (93,174 vs 53,458 generated tokens; 87.2 vs 100.4 Lean CPU-s),
  and both endpoints are C's own budgets.

## The price, calibrated

On this host one Lean check costs 5.77 measured CPU-s (`block_cpu_per_block`), so the sealed
evidence boundary of 761 tokens/CPU-s is **~4,390 generated tokens per check, 42% of a fresh
attempt's 10,555 tokens**. The independent checks axis puts the same boundary at 4,170
tokens/check, i.e. 723 tokens/CPU-s; the two axes bracket it at **723–761 tokens per CPU-second**.

Goedel-8B generated at **573 tok/s** on the ProofNet#-valid job (XXXXXX, 038 README) and
**672–702 tok/s** on the clean miniF2F-valid jobs at 18 sequences (XXXXXX/XXXXXX, 038 PLAN). If a
GPU-second and a Lean CPU-second are valued equally, the price of a CPU-second is the generation
rate, 573–702 tokens: **3–25% below the boundary**. The sealed lower bound there is +0.03 to
+0.12 — positive, but by a hair: a 3% higher effective CPU price, a slower generator, or any Lean
contention (six Lean slots host-wide) erases it. This is a calibration with one stated assumption;
238 measures the generator side directly.

## What this says

- **The sign is robust; the evidence is not.** Even at an absurd check price the sealed point
  estimate stays positive and converges to C's +0.59; C's "does not survive matched checks" is
  about the evidence at a 16-call cap, not a reversal.
- **The pooled population is a different animal.** Its token row was never significant (+1.36,
  −0.18 to +2.93), so it has no evidence to lose at any price; its point estimate crosses zero at
  1,581 tokens/CPU-s. The sealed bank carries the result, as F1 said.
- **"The verifier is the scarce resource" is a price, and the price is close.** The sealed
  evidence survives below ~723–761 generated tokens per Lean CPU-second while the measured
  equal-per-second price is 573–702: at the top of that range the margin is 3%, so relative
  contention — not the arm — decides.

## What this does not say

Not a deployment measurement (no queue time, cache policy, prefill cost or four-resource price;
cache-hit CPU priced at the bank mean, 52 sealed blocks), not a policy — the curve prices
*existing* arms, not new allocators — and the two axes are reported side by side, their
boundaries differing by ~5% (723 vs 761). Post hoc: F1 had already opened the sealed bank's
verdicts; no new label, generation or compile.

## Compute

CPU only, login node; Python 3.9.25 + numpy 1.23.5; no GPU, no Lean, no API, no new generation.
- **Revision 2 recorded run** (on C revision 2): **16 m 40.7 s wall**, 52.0 CPU-s user + 15.4 s
  sys, peak RSS 1.02 GiB, ~6% of one core over the wall time (the shared login node descheduled
  it). `price.json` 63,364 bytes.
- Revision 1 recorded run (on C revision 1): 13 m 55.7 s wall, 45.5 s user + 7.9 s sys, peak RSS
  1.03 GiB, same 63 KB output; kept because its curve is the one the first record published.
- One pre-run invocation of revision 1 crashed at the input-hash check after 17.7 s, reading no
  bank row.
- `self-test` and `check.py` read no bank rows; both pass.

## Reproduce

```
python3 experiments/240-joint-price/price.py self-test
python3 experiments/240-joint-price/price.py run --out experiments/240-joint-price/price.json
python3 experiments/240-joint-price/check.py
```

The run re-checks manifests and the C code/currency hashes against `freeze.json`, stopping on
drift; `check.py` confirms that the bootstrap matches `reformalise.bootstrap` on the same seed
and that a transient dip is not read as a crossing.

## Next

- **Make the price explicit in the paper.** The abstract's currency paragraph can say the sealed
  gain is positive at every price but its evidence ends at ~723–761 tokens per CPU-second.
  Proposal posted.
- **Combine with 236.** A price-aware allocator (spend the next check where expected gain per
  composite cost is highest) needs no new generation: the dev banks' attempts already exist.
- **Measure the generator side.** 238 (238 G2) times prefill and decode; its measured
  GPU-seconds per candidate replace this record's equal-per-second calibration.
