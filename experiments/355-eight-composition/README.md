# 355: does the two-level loop compose at the deployed eight samples?

**At the eight samples its recipe recommends, the two-level loop solves 223 of 488 theorems at 122
Lean checks per bank, against 148.6 for the plain loop (+74.4 solved, 95% 61.8-85.1). Almost all of
that is the allocation: ordering the theorems by the prompt score adds +71.4 (60.8-79.8). The pool's
own addition on top of the allocation, against the practical default of checking the first generated
attempt, is +3.0 solved (-7.0 to +13.0, smallest detectable effect 14.0): not detected at this size.
The pool alone, with no allocation, adds +5.8 (-0.9 to +12.9).**

This is the missing read behind the submission's composed-loop sentence: 346's `+14.0` "the pool
adds on top of the ordering" is measured against `SEQ`, a seeded random attempt, not the attempt a
loop checks by default, and its 16-sample support (113 and 109 of 244 against 74.88 and 69.615 for
`RR+SEQ`) is not generation-matched to the eight-sample, one-check recipe (341). Against the
first-attempt default the pool's term is **+2 at 16 samples** (derived below, no interval) and
**+3.0 at eight**, while the first attempt is **11 solved better** than a random attempt on the
allocated 122 theorems (after the skip-truncated check below). The resolved gain at the deployed size
is the allocation; the pool's selection signal — real in ranking (340) and against a uniform pick
(341/344) — has no detected loop-level increment over the first attempt on these two banks. The
curve reaches +12 at 0.75 and 1.0 checks per theorem (not detected, MDE 19.0); 349 read the
eight-sample composition only on the synthetic Lean Workbook bank (pool term `+4.0`, -5 to +12,
PARTIAL).

## Design (frozen in [PLAN.md](PLAN.md) before the read)

- **Population.** The sealed miniF2F-test banks of 340 — Goedel-ProVer-V2-8B
  (`002-rollouts-v2-20261114`) and DeepSeek-ProVer-V2-7B (`054-second-prover-test-20261114`), 244
  theorems and 16 saved attempts each. Of the first eight, **1,905** load on Goedel and **1,936** on
  DeepSeek under 144's rule; 33 and 10 theorems have fewer than eight loaded (minimum 3 and 4), so
  the vote uses the loaded subset.
- **Pool.** The first eight generations (sample ids 0-7); `text5` is recomputed **within the eight**
  (mean 5-word-shingle Jaccard of the proof body with the other loaded attempts), not inherited from
  the 16-sample order.
- **Policies.** A 2 x 2 at `b` checks per theorem: allocation `RR` (200 seeded theorem orders) vs
  `RANK` (268's transfer prompt score); attempt `FIRST` (sample 0) vs `VOTE8` (the most-agreeing
  attempt in the eight). Primary `b = 0.5` (122 checks per bank); every cell at
  `b` in {0.1, 0.25, 0.5, 0.75, 1}.
- **Estimands.** `C8` = `RANK+VOTE8` - `RANK+FIRST`; `T8` = `RANK+VOTE8` - `RR+FIRST`; `A8` =
  `RANK+FIRST` - `RR+FIRST`; `S8` = `RR+VOTE8` - `RR+FIRST`; `I8` = `C8` - `S8`.
  Theorem/statement-clustered paired bootstrap, 2,000 replicates, one shared draw of the 244 unique
  statement names.

The composed cells need **eight generations per theorem** (1,952 per bank); the `FIRST` cells one;
equal Lean checks, not equal generation. No GPU second is charged.

## Gate: the full-16 cells reproduce 346 before any eight-sample number

The full-16 cells reproduced 346 first: `RANK+VOTE16` 113.0 and 109.0 at 122 checks (want 113 and
109), `RR+SEQ16` 74.880 and 69.615 (want 74.88 and 69.615), and the vote order matched the committed
`orders-test.json` on 244/244 theorems per bank. The gate caught one real bug before any outcome — a
different peer-summation order — now matched to 346 bit for bit, `np.argsort` tie-break included
(dev log).

## Result at the primary budget (b = 0.5, 122 checks per bank)

| policy | Goedel solved / 244 | DeepSeek solved / 244 | pooled / 488 |
| --- | ---: | ---: | ---: |
| `RR+FIRST` (plain loop) | 77.9 | 70.7 | 148.6 |
| `RR+VOTE8` (pool alone) | 79.7 | 74.7 | 154.4 |
| `RANK+FIRST` (allocation, first attempt) | 112.0 | 108.0 | 220.0 |
| `RANK+VOTE8` (two-level loop) | 116.0 | 107.0 | 223.0 |

| contrast | point | 95% | MDE (80%) | reading |
| --- | ---: | --- | ---: | --- |
| `C8` pool on top of the allocation | **+3.0** | -7.0, +13.0 | 14.0 | NOT DETECTED |
| `T8` deployed loop vs plain loop | **+74.4** | 61.8, 85.1 | 16.9 | resolved |
| `A8` allocation alone | **+71.4** | 60.8, 79.8 | 14.0 | resolved |
| `S8` pool alone | +5.8 | -0.9, +12.9 | 9.9 | NOT DETECTED |
| `I8` interaction | -2.8 | -10.8, +5.5 | - | - |

Per bank, `C8` is **+4.0** (-2.0, +10.0) on Goedel and **-1.0** (-8.0, +7.0) on DeepSeek; `T8` is
+38.1 (30.2, 44.9) and +36.3 (27.3, 43.7). The deployed loop's advantage is the allocation on both
banks; the pool's increment is unresolved on each. The other budget cells are in
[analysis.json](analysis.json): `C8` +2.0 (0.0, +5.0) at b = 0.10, 0.0 (-4.0, +5.0) at 0.25, +12.0
(-2.0, +25.0) at 0.75 and +12.0 (-1.0, +26.0) at 1.00, where the allocation cannot act and `T8`
collapses to the pool-alone `S8`.

## The two baselines: why 346's +14.0 is not the default's number

`SEQ` is a seeded permutation of the 16 attempts per theorem, i.e. a random attempt. The first
generated attempt is a stronger default: on the allocated 122 theorems `RANK+FIRST` solves **220**
against **209** for a skip-truncated `RANK+SEQ16` (+11), and on the round-robin set 148.6 against
145.0 (+3.6). Two derived comparisons (arithmetic, no interval):

| comparison | pool term |
| --- | ---: |
| 16-sample pool vs a skip-truncated random attempt (post hoc) | +13.0 (222 vs 209) |
| 16-sample pool vs the first attempt (derived) | +2.0 (113+109 vs 112+108) |

So most of the +14.0 is the weakness of the random-attempt baseline. Some of the rest is the same
artefact: `SEQ` spends two DeepSeek checks of the allocated 122 on truncated attempts that cannot
pass, so the fair random baseline is 209, not 208 ([posthoc.json](posthoc.json)) — the correction
 finding 5 asked for, at the loop unit.

## Subset sensitivity (critic finding 2)

The primary is one deterministic eight (samples 0-7); 15 seeded eight-subsets per theorem and a
hierarchical bootstrap that draws one of the 16 pools per theorem put `C8` at +6.3 mean (range -1.0
to +11.0; run-level 95% -2.0, +16.0) against +3.0 for the first eight, and `T8` at +77.2 (+67.7 to
+83.6; 64.2, 87.8). The deployment gain survives any choice of eight; the pool's increment stays
unresolved; the first eight is a below-average draw for `C8`, reported as primary because it is the
deterministic recipe.

## What it means for the submission

- **The composed-loop sentence needs its baseline named.** "The two levers add" holds against a
  random attempt; against the first-attempt default the pool's increment is +3.0, not detected at
  eight samples (MDE 14.0). The resolved lever is the allocation (+71.4).
- **The pool's selection signal is not withdrawn**: it ranks attempts (340: AUROC 0.623/0.669) and
  pays against a uniform pick (341: +7.1/+9.9 pp; 344: +9.0 pp on the third sealed bank); this
  record bounds only its *loop-level increment over the default* on two banks at eight samples.

## What the read cannot say

It is descriptive — both banks were read by 340/341/346, so no number here is a new sealed
confirmation — and it does not generalise beyond these two banks, their provers and eight samples
(the Lean Workbook composition is 349's, PARTIAL). It does not test more than one check per theorem
beyond the budget curve, other pool sizes, the next check after a failure (350/352), or the 15
random subsets as fresh runs.

## Files

| File | Role |
| --- | --- |
| [PLAN.md](PLAN.md) | Pre-registered design and decision rule. |
| [freeze.json](freeze.json) | Hashes of module, plan, helpers, banks and 346's orders file. |
| [analysis.json](analysis.json) | The one read: gate, cells, contrasts, intervals, subset sensitivity, compute. |
| [posthoc.py](posthoc.py), [posthoc.json](posthoc.json) | Post-hoc: unloaded `SEQ` first picks and the skip-truncated baseline. |
| `leansignal/analysis/eight_pool.py` | `pilot` / `freeze` / `analyse` / `self-test`. |

## Compute

CPU only. Committed read: **54.0 s wall, 50.0 s CPU, 170 MB peak RSS**, one core, gpu-login;
the post-hoc baseline check added 140 s wall / 120 s CPU (two bank loads
plus the skip-truncated replay). Development attempts before the read: three gate-stopped runs
(11 s), a record-shape bug (12 s), a missing initialisation (27 s), a 20 s pilot and a 4 s code-read
timing. No GPU, Lean, generation, API or model call; model input/output tokens: none used. Storage:
`analysis.json` 13 kB, `posthoc.json` 1 kB and `freeze.json` 2 kB; the two sealed banks are read in
place and not copied.
