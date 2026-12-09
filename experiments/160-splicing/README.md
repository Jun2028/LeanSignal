**KILL (development banks, frozen rule): splicing kernel-checked `have` proofs between a theorem's existing attempts solves 7 of 305 never-solved Goedel-Prover-V2-8B theorems (frozen bar 24, kill line 10), cross-attempt proofs add 3 over automation fill (bar 10, kill line 5), and splice@8 solves 229.35 theorems against pass@16's 230 on miniF2F-valid + ProofNet# valid (−0.65, 95% −4.09 to 2.81).** It recovers most of the gap between 8 and 16 samples, but not all of it. DeepSeek-Prover-V2-7B gives the same sign (−3.56, −6.56 to −0.67).

# Experiment 160 (S1): zero-generation splicing across attempts

- **Question.** How much of pass@k is hidden in failed sibling attempts? Failing `have` proofs are replaced by proofs of the same statement that Lean already checked elsewhere: in a sibling attempt (X), by 144's automation portfolio (F), or both (FX). No new generation. Does splicing among 8 attempts match 16 fresh attempts?
- **Motivation.** E0's free bound ([154](../154-false-lemma-census/README.md)): for 83 of 305 never-solved Goedel theorems, some failed attempt fails only inside `have`s whose statements are proved elsewhere. The bound ignored contexts and names.
- **Plan.** [PLAN.md](PLAN.md), frozen by merge before any spliced proof was compiled. Hashes in [freeze.json](freeze.json); the run's `scripts/splice.py` hash matched (`5a5d8171…`). Steps are in the dev log. Numbers: [analysis.json](analysis.json).
- **Status.** Done. Record 160.

## Result

**Never-solved theorems** (splice with all attempts as donors):

| bank | never solved | F | X | FX | FX not F |
| --- | --- | --- | --- | --- | --- |
| Goedel miniF2F-valid | 42 | 1 | 2 | 2 | 1 |
| Goedel ProofNet# valid | 126 | 3 | 1 | 4 | 1 |
| Goedel Lean Workbook | 137 | 0 | 1 | 1 | 1 |
| **Goedel total** | **305** | **4** | **4** | **7** | **3** |
| DeepSeek miniF2F-valid | 51 | 1 | 1 | 2 | 1 |

**Equal budget** (200 seeded subsets per theorem; mean theorems solved):

| bank | pass@k | splice@k F | X | FX | pass@2k | FX − pass@2k (95%) | FX − pass@k (95%) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Goedel miniF2F (k = 8) | 199.93 | 200.66 | 200.95 | 201.46 | 202 | −0.54 (−2.43, 1.60) | +1.53 (0.27, 3.35) |
| Goedel ProofNet# (k = 8) | 25.40 | 27.42 | 26.06 | 27.89 | 28 | −0.11 (−2.91, 2.77) | +2.50 (0.58, 4.93) |
| **Goedel pooled** | **225.33** | | | **229.35** | **230** | **−0.65 (−4.09, 2.81)** | |
| Goedel Lean Workbook (k = 4) | 60.65 | 60.85 | 61.06 | 61.26 | 65 | −3.75 (−6.27, −1.45) | +0.61 (0.07, 1.29) |
| DeepSeek miniF2F (k = 8) | 187.87 | 188.56 | 188.85 | 189.45 | 193 | −3.56 (−6.56, −0.67) | +1.58 (0.25, 3.39) |

Intervals: theorem-clustered bootstrap, 2,000 replicates.

**Rule.** (a) 7 < 24 and < 10; (b) 3 < 10 and < 5; (c) 229.35 < 230. Every
KILL condition holds. DeepSeek's sign agrees.

**Where the bound went.**
- **Most failed attempts cannot be spliced.** Of 4,605 failed Goedel attempts, 3,369 have every error inside a typed `have` (once heartbeat cascades are allowed), and only 680 are coverable: every error has some enclosing `have` with a candidate.
- **Few candidates compile in place.** X donor proofs compile in place in 16-34% of tests (Goedel: 866 / 2,582, 494 / 2,321, 122 / 770), so another attempt's context and names usually break them. F tactics compile in 22-62% of tests; the attempt's own proof, rerun once the other failing proofs are gone, in 2 of 132.
- **Verified parts compose.** 747 of 749 Goedel compositions whose parts all passed in isolation pass as whole theorems (DeepSeek 307 / 310).
- **What closes never-solved theorems.** In FX's passing compositions for the 9 never-solved theorems it solves (Goedel 7, DeepSeek 2), 7 of 11 replacements are `aesop` (F) and 4 are sibling proofs (X). Example: ProofNet# `Axler_exercise_1_6`, where `aesop` replaces an `exact hU'` whose equation is the wrong way round.
- **Residual holes.** Among never-solved theorems FX does not solve:
  - 0 holes: 1 (ProofNet#) and 1 (DeepSeek), where the composition failed;
  - 1 hole: 34 / 91 / 121 (Goedel) and 40 (DeepSeek);
  - 2 holes: 4 / 19 / 7 and 6;
  - 3 or more: 2 / 11 / 5 and 2;
  - no attempt with all its errors in typed `have`s: 3 (Lean Workbook).

  "One hole" is weak evidence of "nearly solved". About two thirds of the one-hole attempts have a single error site. The outermost `have` around the hole restates the goal in 25% (miniF2F), 70% (ProofNet#) and 51% (Lean Workbook) of them, and 144 never checked such lemmas.

## Interpretation

- **The splice gain is real but small, and it lands where resampling already works.** Within 8 attempts, splicing recovers 74% of the pass@8 → pass@16 gap on Goedel miniF2F (1.53 of 2.07 theorems) and 96% on ProofNet# (2.50 of 2.60). Its lower bound over pass@8 is above 0 on every bank. But it falls short of pass@16, on two provers.
- **The gain is not a new capability.** It mostly re-solves theorems that some other attempt solves anyway. Only 7 of 305 never-solved Goedel theorems (2.3%) fall, and automation fill does about as much as cross-attempt proofs. E0's 83-theorem bound shrank about twelvefold, because sibling proofs rarely survive the move between contexts.
- **For the paper.** This adds to the "anatomy of failed whole-proof attempts". Already-paid-for generations hold a little more than half a doubling of the sample budget, and only through theorems that are within resampling's reach. The recombination operator itself is Cobblestone's, ProofCompass's and APOLLO's.
- **What this does not show.**
  - Hypothesis renaming was not run; it might lift X's 16-34% compile rate.
  - Trivial lemmas (including goal restatements) had no candidates of their own.
  - Repairs that need new text, and lemma-targeted resampling (APOLLO), are out of scope.
  - The caps cut 206 of 8,674 planned stage-1 tests.
  - All numbers are on development banks. The sealed ProofNet# test bank (145) was not read.

## Next

- If the anatomy paper is still written, this result is its budget-matched section: splice@8 below pass@16 on both provers, never-solved yield 2.3%.
- A renaming variant (match the donor's hypothesis names to the recipient's by type) is the only cheap lever left on X. It would need its own frozen plan. Since the gap to pass@16 is under one theorem pooled, it could change (c) but not (a) or (b).

## Config, commands, machine, cost

- **Commands.** As in [PLAN.md](PLAN.md#commands), run as systemd user units `s160-stage0` and `s160-main` on login-2.
- **Lean.**
  - Lean 4.9.0, Mathlib `f0957a7`, `/var/tmp/leansignal-lean49-ua20c5w0` (3,413,281,177 bytes by `du -sb`), staged 18:25 and removed 22:27 SGT on 2026-11-17.
  - 10,140 compiles through `lean_slots.py` (six slots): 613 in stage 0, 8,468 in stage 1, 1,059 final. No compile hit the CPU limit or the silence watchdog.
  - Lean CPU 21.66 h, summed per compile. Slot-wall 22.64 h.
  - Elapsed: 18:35-22:26 SGT (3 h 51 min), against the 36 h budget.
  - Per bank, stage 0 + 1 + final Lean CPU against the bank's own verification CPU:
    - Goedel miniF2F: 26,678 s against 31,899 s;
    - ProofNet#: 13,901 s against 14,876 s;
    - Lean Workbook: 12,736 s against 47,433 s;
    - DeepSeek: 24,661 s against 42,638 s.

    By kind (Goedel, stage 1): X 31,319 s, F 1,849 s, own 4,292 s.
- **CPU outside Lean.** Planning and analysis: a few CPU-minutes (each `analyse` takes about 40 s). Unit CPU accounting was not recorded (`CPUUsageNSec` not set).
- **GPU:** none. **API:** none paid.
- **Storage.** In Git: `analysis.json` (numbers and theorem-free counts). Outside Git: `work/s160/work` (48,953,079 bytes; plans, per-test rows and final-check messages with proof text). It is kept until this record merges, then reduced to the per-test rows without proof text.
- **Wall time for the task:** about 5 h (2026-11-17 17:40-22:45 SGT).
