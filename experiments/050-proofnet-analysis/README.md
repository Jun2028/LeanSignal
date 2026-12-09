ProofNet# valid replicates miniF2F-valid's negatives but cannot test them well: under the frozen rules (Goedel-Prover-V2-8B, 154 x 16 samples, 016 labels), it has pass@16 0.18 with only 7 mixed theorems at risk at 4,096 tokens, so miniF2F-valid stays the primary bank. The 006 gate is **WEAK** (oracle saves 21% over the best length cap, interval −0.1% to 47%). C4 and C5 are **not supported** (underpowered: power 0.50 at AUROC 0.70). Allocation is **DESCRIPTIVE** (no planted MDE exists at n = 154). The loop-detector gate is **NOT SUPPORTED** (saves 16.4% over the best cap, but its lower bound is 0.000).

# 050: ProofNet# valid analysis suite (result). Branch
`exp/81-proofnet-050`. Status: **done**. [Plan](PLAN.md) · dev log.

## Question and inputs

Do the frozen miniF2F-valid analyses (036 primary rule, 006 gate, 025
C4/C5, 045 allocation) replicate on the harder ProofNet# valid bank? Does
a loop detector save tokens against the best length cap? Everything ran as
frozen: the six scripts (`early_abort.py`, `internal_signals.py`,
`allocation.py`, `loop_abort.py`, `primary.py`, 038's `screen.py`) are
byte-identical between the freeze and the run.

- **No amendment.** 052's other-block check flipped 0 of 2,231 failed
  samples ([052](../052-other-blocks/README.md)), so it prescribes
  none; it closed before any label was read here.
- **Run** `038-proofnet-valid-20261114`: 154 theorems x 16 samples, none
  excluded, all labelled under 016: 233 verified, 1,908 lean_error, 313
  truncated, 10 cpu_limit, 0 timeouts.
- **Features** `038-features-20261114/bank/valid`: job XXXXXX, `prefill-v1`,
  hash `3b05d7f2f5a4…`, index sha256 `01f7d9e9…`, all 154 theorems; the
  consistency gate uses that run's `compare-valid.json` and passes.
- `G` = 49,197 GPU-s (the three generation jobs in
  [038](../038-proofnet-valid/README.md)) / 27,591,730 output tokens =
  0.001783 GPU-s per token.

## Results, each against its frozen rule

**Bank, descriptive.** 126 theorems are never solved, 27 mixed and 1
always solved: pass@16 0.182 (28/154) and pass@1 0.095, far harder than
miniF2F-valid (0.83 / 0.71).

| analysis (frozen rule) | result | verdict |
| --- | --- | --- |
| 1. Primary bank (036 §3: floor `F <= 0.90`, `P(F, M)` and `P(0.70, M)` >= 0.80, 038's screen) | screen passes (7.4% garbage, none all-degenerate); M = 7 mixed at risk, no floor, P(0.70, 6) = 0.495 | **miniF2F-valid stays primary**; both fail, miniF2F's P(0.70, M) 1.00 larger; C4 underpowered on both |
| 2. Early-abort gate (006: GO `H >= 0.30` and lower bound >= 0.15, NO-GO if < 0.15) | `H(4096)` = 0.210 (−0.001 to 0.470) at S* = 27 of S_max = 28; best cap 11,264 | **WEAK** |
| 3. C4 (025: lower bound > 0.5 and point at or above the floor) | DeepConf 0.632 (lower 0.500); L27 probe 0.575 (0.273); 7 mixed, 87 pairs; no floor | **not supported**; underpowered (power 0.50 at 0.70) |
| 3. C5 (025: both paired lower bounds > 0) | probe − DeepConf −0.057 (−0.500 to 0.121); probe − text+Lean −0.023 (−0.149 to 0.135) | **not supported** |
| 4. Allocation (test iff `O − U` > MDE; GO by >= 3 over U and S+L, lower bound > 0) | `O − U` = 6.9 (20%) and 5.0 (30%); no MDE at either budget, even r = 1.0 has power 0.765 / 0.51 | **DESCRIPTIVE** |
| 5. Loop-detector gate (`D >= 0.10`, lower bound > 0) | D = 0.164 at 0.95 (0.000 to 0.166); 0.025 at 0.90, 0.002 at 1.00 | **NOT SUPPORTED** |

**Details.**

- **006.** The oracle's saving at 4,096 comes almost entirely from
  never-solved theorems: they hold 4.21M of the best cap's 4.44M tokens,
  cut to 3.31M, against 0.23M to 0.19M on mixed. Secondary cost
  models give `H(4096)` 0.194 in GPU-s and 0.299 in GPU-s + Lean CPU-s,
  both with lower bound 0.000. One in-sample threshold, text at 1,024,
  is 21% under the best cap — a development figure, not evidence.
- **025.** No secondary survives the permutation max-test. The smallest
  adjusted p is 0.18, for the demeaned layer-9 probe at 4,096 (within
  0.793); every confidence secondary has adjusted p 1.0. No replayed policy
  saves tokens over the best cap (best in-sample: probe −46%).
- **Allocation** (descriptive; solved theorems at 20% / 30% of the all-16
  cost; U = 21.1 / 23.0, O = 28 / 28):

  | policy | − U at 20% | − U at 30% | − S+L at 20% | − S+L at 30% |
  | --- | ---: | ---: | ---: | ---: |
  | S (log prompt length) | −1.4 | −0.5 | | |
  | S+L (failed-draw lengths) | +4.0 (1.3 to 7.3) | +3.5 (0.8 to 6.7) | | |
  | M1 prompt L27 | +0.3 | +0.0 | −3.8 | −3.5 |
  | M3 DeepConf 4,096 | +3.4 | +2.2 | −0.6 | −1.4 |
  | M3:alone | +3.3 | +2.6 | −0.8 | −1.0 |
  | M5 probe 4,096 | +2.2 | +1.0 | −1.9 | −2.6 |
  | M2:alone DeepConf 512 | +1.6 | +1.1 | −2.5 | −2.5 |
  | M4:alone probe 512 | +1.1 | +1.4 | −3.0 | −2.2 |

  No model-signal policy beats S+L; every Bonferroni-20 lower bound
  against U is below 0. 045's amended rule gives KILL; its original gives
  "GO" (M4 saves 35% over S, Bonferroni lower 0.037) but ignores the
  failed-draw comparator (`beats_trace_length` false). Prompt-only
  never-vs-solvable AUROC (M1, out of fold) is 0.748 (0.621 to 0.855)
  against 0.634 for log prompt length; on miniF2F-valid 0.94.
- **Loop detector.** It fires on 301 samples (12.2%): 237 of the 313
  truncated and 2 verified proofs. 28% of output tokens come after it
  fires. At 0.95 the best cap alone (11,264) costs 4.44M tokens and loop
  plus the same cap 3.71M. The bootstrap's lower bound is exactly 0 and its
  upper bound (0.166) sits at the point estimate; envelopes tie in many
  resamples, so the saving is fragile.

## Interpretation

- ProofNet# is the harder bank the bets hoped for, but too hard to test
  within-theorem claims: 82% of theorems are never solved and 7 are mixed
  at 4,096 tokens. The C4/C5 negative adds no power to miniF2F-valid's
  null; the estimates (0.63, 0.57) are not evidence against
  it.
- Early-abort headroom is larger (21% vs 8%) but WEAK, not GO:
  nearly all the saving is on never-solved theorems — difficulty, not trace
  state — an interval that reaches zero.
- The loop detector comes closest: a 16% point saving at 95% of solvable
  theorems, from a detector chosen on miniF2F-valid; its interval touches
  zero, so NOT SUPPORTED, and only a sealed bank under a new freeze could
  confirm it.
- Allocation: headroom (6.9 theorems at 20%) is below detection, so no
  claim either way; the free failed-draw lengths do best and every model
  signal falls short.

**What this does not show.** One prover and 16 samples per theorem. The
detector window and every frozen rule were chosen on miniF2F-valid. The
bank is ordered by chapter; never-solved theorems dominate.
Goedel-Prover-V2's exposure to ProofNet is unknown.

## Next

- The paper reports ProofNet# valid as a replication of the negatives,
  underpowered for C4, not as a primary bank.
- A sealed loop-detector confirmation would need a freeze on
  ProofNet# test (156 theorems, likely as few mixed), since the saving
  rests on fragile tie-breaks.
- The prompt state's weaker between-theorem AUROC here (0.75 vs
  0.94) bears on C12; a frozen B1-style check needs its own plan.

## Compute

CPU only, login-2, units `ls-050-nofeat` and
`ls-050-feat`; no GPU, Lean, API or model tokens.

| step | wall | CPU (user+sys) | peak RSS |
| --- | ---: | ---: | ---: |
| screen | 23 s | 23 s | 46 MB |
| 025 simulate | 2:06 | 125 s | 70 MB |
| 006 gate | 52 s | 51 s | 1.0 GB |
| loop screen + gate | 13 s | 13 s | 0.9 GB |
| allocation simulate | 17:10 | 1,627 s | 189 MB |
| 025 analyze | 6:15 | 581 s | 2.2 GB |
| allocation run | 2:05 | 152 s | 1.8 GB |

Total: about 43 CPU-min and 29 min wall. A first launch was void (progress
lines broke `screen-final.json`; 148 CPU-s, no verdict) and reran unchanged.
Storage: 0.9 MB of JSON; `work/tmp81` (under 1 MB) was deleted
at close.
