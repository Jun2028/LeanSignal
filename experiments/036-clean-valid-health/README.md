Accepted but not primary: the clean miniF2F-valid bank (244 theorems x 16 samples, Goedel-Prover-V2-8B, vLLM without prefix caching or preemption, frozen 016 labels) passes the corruption screen and acceptance with pass@16 0.83. Under the rule frozen before outcomes, though, it cannot be the primary bank. A perfect aborter at 4,096 tokens saves only 8% over the best length cap, so no planted within-theorem AUROC up to 0.95 reaches the 0.15 practical floor. ProofNet# valid becomes primary if it passes the same rule. Sixteen samples per theorem suffice on miniF2F-valid.

# 036: clean miniF2F-valid bank health and the primary bank

Record 036. Status: **done**. Record: [plan](PLAN.md) (rules frozen before any clean verdict), dev log,
[screen](screen.json), [report](report.json), [truncated](truncated.json),
[simulation](../025-internal-signals/simulation-clean-valid.json).

## Question

Is the regenerated valid bank free of the first bank's corruption
([005](../005-valid-bank/README.md))? Which bank is primary for the 006 gate
and the 025 claims? Are 16 samples per theorem enough?

## What was done

The rules were committed first.
The steps then ran in this order:

1. The text-only corruption screen, on `gen/valid` once generation ended
   (07:01 +08). It was posted on 036 before test generation.
2. `internal_signals.py simulate`, unchanged, on the full labels (complete at
   07:23 +08).
3. `health.py report`.
4. 026's `truncated.py` count, verify and report, unchanged, with the snapshot
   outside Git.

Run directory: `data/002-rollouts-v2-20261114`,
valid only. Test was not opened. Commands are in [PLAN.md](PLAN.md).

## Results

**Screen (text only): pass.**

| measure | value | threshold |
| --- | ---: | ---: |
| truncated | 2.25% | <= 10% |
| loop | 3.9% | <= 5% |
| garbage window | 2.2% | <= 5% |
| exact duplicates | 0 | <= 5% |
| theorems with >= 8 of 16 flagged | 4 of 244 | <= 5% |

**Acceptance: accepted.**

| | value |
| --- | --- |
| verdicts | 2,765 verified, 1,043 Lean error, 88 truncated, 8 CPU limit |
| pass@1 / pass@4 / pass@16 | 0.708 / 0.801 / **0.828** (threshold 0.70; ~85% pass@32 reported on test) |
| first bank's trivial 0/16 theorems | 16, 16, 13 and 16 of 16 (threshold: 3 of 4 solved) |
| theorems never / strictly between / always solved | 42 / 97 / 105 |
| output tokens, verified: p10 / median / p90 | 901 / 1,627 / 4,178 |
| output tokens, failed not truncated: p10 / median / p90 | 2,427 / 7,039 / 16,023 |
| verified samples that loop or have a garbage window | 29 of 2,765 |

**Primary bank: miniF2F-valid is not primary.** At 4,096 tokens, 1,174
samples are at risk, 293 of them succeed, and 49 theorems are mixed at risk.
The best length cap is 11,264 tokens. The oracle headroom over it is **0.080**.
Results by condition:

| condition | value | needed | holds |
| --- | --- | --- | --- |
| bank accepted | yes | yes | yes |
| practical floor `F` | none (planted AUROC 0.95 gives mean headroom 0.029) | `F <= 0.90` | **no** |
| power at the floor | undefined | >= 0.80 | **no** |
| power at AUROC 0.70, 49 mixed (size 50) | 1.00 | >= 0.80 | yes |

Mean realized headroom of a planted signal (tau 1) runs from -0.027 at AUROC
0.50 to 0.029 at 0.95. Signal + cap is identical to signal alone. Detection
power is high: AUROC 0.60 gives 0.84 at 50 mixed theorems, and 0.70 gives 0.97
already at 18.

**Samples per theorem: 16 suffice.**

| condition | value | needed |
| --- | --- | --- |
| headroom at 4,096, 95% theorem bootstrap | 0.007 to 0.254 (half-width 0.124) | half-width <= 0.15 |
| mixed at risk, 2.5% bootstrap quantile | 37 (point 49), power at 0.70 = 1.00 (size 50) | >= 0.80 |

**Truncated traces.**

- 88 samples (2.3%) are truncated. They hold 19.3% of output tokens.
- 69 of them (78%) end in a loop, and 16 contain a garbage window.
- 79 of the 88 lie in never-solved theorems and 9 in mixed ones.
- 46 close a Lean block, and 43 yield a candidate (35 unique). 40 of these
  contain `sorry`.
- All 35 unique candidates fail under the 016 flags (Lean error), so no
  theorem is newly solved and truncation still means failure.

## Interpretation

- **The engine fix worked.** The first bank's signature is gone: digit soup,
  0-or-16 damage, and trivial theorems at 0/16. pass@16 rose from 0.49 to
  0.83, near the published figure. 29 verified samples still trip the loop or
  garbage measure, which shows those measures have some false positives on
  clean text.
- **miniF2F-valid is saturated for compute savings, not for detection.**
  70% of samples finish before 4,096 tokens, and the best length cap already
  removes most of the waste. So even a perfect aborter saves 8%, and no
  signal can reach a practical floor at the frozen decision point. That
  agrees with the 006 gate (NO-GO, H = 0.080, same interval, computed
  independently by 006's script). Within-theorem detection is still well
  powered: 49 mixed theorems at risk. So on miniF2F, C4 can at best be
  "detected, below practical floor".
- **Next step for the rule:** ProofNet# valid (038) is primary if its own
  screen passes, a floor exists at `F <= 0.90`, and its power at the floor
  and at 0.70 is at least 0.80. If it fails, the bank with the larger power
  at 0.70 is primary, and C4 is reported as underpowered on both. miniF2F
  would then win on its 1.00.
- **16 samples:** the precision conditions hold, so no extension of
  miniF2F-valid is needed for these analyses. More samples cannot fix
  saturation: 105 theorems are always solved.
- **Truncated traces** are rarer than on the corrupted bank (2.3% against
  40%) but still hold 19% of tokens, and most of them loop. A loop detector
  would act only on never-solved theorems. Its saving is bounded by those
  tokens beyond the best cap, which the replay already counts, so it does
  not change the gate. It remains a possible secondary arm and is not
  frozen.

What this does not show: anything about test (sealed), about real signals
(the simulation plants synthetic ones), or about other decision points
(4,096 stays frozen; 2,048 and 8,192 are 025's secondary prefixes).

## Cost

| item | amount |
| --- | --- |
| GPU | 0 (generation is accounted by its own jobs) |
| CPU | screen 19 s and report 23 s wall (login-1); simulate 87 s wall / 86 s CPU, 63 MB peak (login-2); truncated count 10 s |
| Lean | 35 truncated candidates, 3 workers via `lean_slots.py` on login-2: 36 s wall, 81 s CPU |
| labels | from the existing `ls-verify-valid` unit; no extra Lean pass on bank samples |
| tokens / API | no model inference; no paid API |
| storage | Git: about 170 KB JSON. Outside Git: `work/leansignal-agents/036-truncated` 1.8 MB (keep with the run directory; delete with it) |
| agent wall time | 05:50-08:10 +08, 2026-11-14 |

## Next

- Apply the same rule to ProofNet# valid when 038's labels are complete:
  run `internal_signals.py simulate` and its screen. `health.py`'s acceptance
  section is miniF2F-specific (pass@16 threshold, trivial theorems). Only
  conditions 2-4 apply to ProofNet#.
- The 025 join on miniF2F-valid is still worth running: detection is
  powered, so a within-theorem result is reportable, below the floor.
- Before any repetition-detector arm, measure loop-onset positions in the 69
  looping truncated traces against the 11,264 best cap.
