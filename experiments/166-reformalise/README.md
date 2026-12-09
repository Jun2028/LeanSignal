**Descriptive (neither GO nor KILL) on development banks.** Resampling only the final Lean block of a theorem's own attempts beats fresh sampling at equal generated tokens for Goedel-Prover-V2-8B: +2.46 pp of theorems at 16 fresh-sample equivalents (95% +1.17 to +4.02; 9.8 of 398 theorems), and +1.82 pp when the prefix is charged at 0.3. GO fails on two of five conditions. DeepSeek-Prover-V2-7B's interval includes 0 (+1.10 pp, −0.45 to +2.79). And re-formalising the attempt that just failed is no better than re-formalising a random own attempt (R − U −0.01 pp; at 4 equivalents −0.70 pp). The whole gain comes from 11 never-solved Goedel theorems. It is compression, cheaper Lean draws, not plan reuse.

# Experiment 166 (R1): re-formalise, don't resample

- **Question.** Is a failed attempt's own reasoning worth re-formalising? Each attempt is branched at its reasoning→code boundary and only the final Lean block resampled, with no error feedback, against fresh sampling at equal generated tokens, an outcome-blind prefix control (U) and a variance split. Record 166.
- **Status.** Done. The plan was frozen before any block was generated ([PLAN.md](PLAN.md)); the rule was applied once ([analysis.json](analysis.json)). Log: dev_log.md.

## What ran

- **Sample.** Every theorem not always solved in its bank, first 8 attempts: Goedel miniF2F-valid 139, ProofNet# valid 153, DeepSeek miniF2F-valid 144. 3,299 attempts in scope (stopped, ≥ two Lean blocks), only truncated excluded ([sample-counts.json](sample-counts.json)); boundaries exact ([boundary-summary.json](boundary-summary.json)).
- **Generation.** 4 final blocks per in-scope attempt, 13,196 in all, bank protocol (T = 1, top-p 0.95, no prefix caching or preemption, remaining context as cap), by `scripts/reformalise.py` (both provers). Mean block: Goedel 1,813 / 2,611 (miniF2F / ProofNet#), DeepSeek 1,117, a quarter of a fresh attempt (6,796 / 11,213 / 4,458).
- **Verification and analysis.** 016 policy via `lean_slots` on login-2, 300 s watchdog; Fresh, R and U replayed over 200 seeded orderings per theorem, then a theorem-clustered paired bootstrap (2,000 replicates).

## Result (budget 16 fresh equivalents, prefix charge 0 unless stated)

| | Goedel pooled (398) | Goedel miniF2F (244) | Goedel ProofNet# (154) | DeepSeek miniF2F (244) |
| --- | --- | --- | --- | --- |
| Fresh = pass@16 (theorems) | 230 | 202 | 28 | 193 |
| R (expected theorems) | 239.79 | 207.53 | 32.26 | 195.69 |
| **R − Fresh, pp (95%)** | **+2.46 (+1.17, +4.02)** | +2.27 (+0.68, +4.18) | +2.77 (+0.57, +5.53) | **+1.10 (−0.45, +2.79)** |
| R − Fresh at charge 0.3 | +1.82 (+0.53, +3.33) | +1.87 | +1.74 (−0.21, +4.31) | +0.32 (−1.22, +1.90) |
| U − Fresh | +2.47 (+1.15, +4.02) | +2.27 | +2.79 | +1.20 (−0.36, +3.07) |
| **R − U** | **−0.01 (−0.06, +0.03)** | −0.01 | −0.02 | −0.09 (−0.25, 0.00) |
| At budget 4: R − U | −0.70 (−1.01, −0.39) | −0.75 | −0.62 | −0.44 (−0.76, −0.15) |

**Frozen rule.**

| Condition | Value | Holds? |
| --- | --- | --- |
| (a) Goedel ≥ +1.5 pp, lower bound > 0 | +2.46, lower bound +1.17 | yes |
| (b) DeepSeek > 0, lower bound > 0 | lower bound −0.45 | **no** |
| (c) charge 0.3 keeps at least half | 1.82 ≥ 1.23 | yes |
| (d) R ≥ U | −0.013 pp, i.e. −0.05 theorems | **no** |
| (e) near-copies < 50% | 1.4% | yes |

No kill line holds: Goedel is above +0.5 pp with its interval above 0, DeepSeek's point estimate above 0, the charge-0.3 gain above 0, near-copies at 1.4%, and the mixed-theorem median per-block ratio 0.75 (169 theorems), above the 0.25 line. The verdict is **descriptive**.

## Where the gain comes from

- **By stratum (budget 16).** All of R's gain is on never-solved theorems: 5.61 of 42 (Goedel miniF2F), 4.38 of 126 (ProofNet#), 3.81 of 51 (DeepSeek); on mixed theorems R loses slightly, blocks using budget before the passing fresh attempt: −0.08, −0.12, −1.11.
- **Never-solved theorems with a passing block:** 6 / 5 / 4 by bank, so the effect rests on about 11 Goedel theorems, against S1's 7 of 305 by splicing.
- **Block pass rate**, by the attempt's verdict: 0.33 / 0.20 / 0.31 (mixed, failed), 0.86 / 0.78 / 0.87 (mixed, passed), 0.008 / 0.002 / 0.004 (never-solved). A failed plan re-formalises far worse, yet a third of failed mixed plans' blocks pass.
- **Variance split.** Within-theorem ANOVA on mixed theorems puts 29-33% of block-success variance between plans and 67-71% within a plan (formalisation); on never-solved theorems, near zero.
- **R ≈ U.** On never-solved theorems every own prefix is failed, so both draw from one pool; on mixed theorems Fresh solves everything at 16. At budget 4, U (which also re-formalises passing plans) beats R by 0.4-0.75 pp: the gain is cheap formalisation draws, not the failed plan.
- **Near-copies.** 118 of 8,428 failed-attempt blocks (1.4%) are within 0.9 normalised edit similarity of the failed block, 25 exact copies, 5 passing; 152 blocks were truncated (Goedel only).

## Salvageability (descriptive; the 0.65 line is applied outside this record)

A failed attempt is salvageable if any block passes: 140 of 533 (Goedel miniF2F), 39 of 952 (ProofNet#), 112 of 622 (DeepSeek). Within-theorem AUROC, on only 194 / 84 / 177 pairs, so noisy:

| Feature | Goedel miniF2F | Goedel ProofNet# | DeepSeek |
| --- | --- | --- | --- |
| Prefix mean confidence | 0.46 | 0.29 | 0.61 |
| Prefix lowest-window confidence | 0.51 | 0.33 | 0.56 |
| Post-boundary mean log-probability | 0.55 | 0.54 | 0.45 |
| Post-boundary mean confidence | 0.51 | 0.46 | 0.50 |
| Hidden-state ridge probe (`end`, layer 27/27/23) | 0.54 | 0.61 | 0.55 |

165's sketch features, joined afterwards by [salvage_sketch.py](salvage_sketch.py) ([salvage-sketch.json](salvage-sketch.json)), add nothing: best is s3 (share of the sketch's `have`s that 144 proved), 0.57 / 0.59 / 0.49; s1 0.51 / 0.45 / 0.51, s2 constant 0.50 — a deviation: the plan required the join, the frozen script omitted it.

No predictor reaches 0.65, and none is consistent across banks; the highest is 0.61 (DeepSeek prefix confidence; ProofNet# hidden probe), on under 200 pairs.

## Interpretation

- **What it shows, and does not.** With a perfect verifier and the prover's own reasoning fixed, more final blocks find proofs fresh pass@16 misses: on Goedel about 10 theorems at equal tokens, surviving a 0.3 charge, because a block is a quarter of an attempt — a cheaper verifier draw. It does not show the failed plan is reusable (R − U zero at 16, negative at 4), that it holds on DeepSeek (interval includes 0), anything about sealed tests, or that it beats other cheap verifier draws such as shorter fresh attempts (untested); it rests on about 11 never-solved Goedel theorems.
- **For the paper.** A ledger section: "re-formalisation is a compute-compression gain of about +2.5 pp at pass@16-equal tokens on Goedel; the failed plan is not special". No GO-only confirmation on 145 is opened.

## Compute

- **GPU** (queue small, H200, one at a time): Goedel job XXXXXX, 08:37:46; DeepSeek job XXXXXX, 02:31:31; total **11.15 GPU-h**, against a cap of 20.
- **Model tokens:** 58,691,536 input (prompt + prefix, no prefix caching), 24,130,823 output: Goedel 41,892,856 / 18,982,009; DeepSeek 16,798,680 / 5,148,814.
- **Lean** (login-2, five `lean_slots` workers, unit `r1-verify`): 2026-11-17 23:59 to 2026-11-18 13:28 (13.5 h), 12,746 compiles, 142,335 CPU s (39.5 CPU-h), 149,929 s compile wall, against the banks' 87,812 CPU s. 33 compiles fell silent twice (failures), 38 hit the CPU limit; pre-freeze mocks 12 compiles, 3 CPU-min.
- **CPU** (not metered beyond this): sample 2 min; token boundaries 34.8 + 12.4 min wall (1.5 CPU-min); analysis 3 min 51 s wall.
- **Storage.** Lean cache `/var/tmp/leansignal-lean49-bhn_3evg` (3,413,281,177 bytes) removed 2026-11-18 13:35; work folder `work/r1/work` (96,597,156 bytes, generated text) to be reduced to text-free rows by [reduce.py](reduce.py) after merge; mock folder (5.5 MB) removed.
- **API:** none.

## Next

- **Next.** R is a compression result; a follow-up could turn it into a method by matching it against other compressions at equal tokens — shorter-budget fresh sampling, or block-only sampling from a generic plan. It needs no new plan idea, and its expected value is small: the gain rests on 11 theorems.

## Addendum (2026-11-18 13:42 SGT): generated text deleted

`reduce.py` wrote 13,196 text-free per-block rows to `work/r1/blocks/` (tokens, finish reason, verdict, CPU, near-copy similarity; 3 min 11 s), then the three `gen-*.jsonl` files (94 MB) were deleted; `work/r1` now holds 25,870,600 bytes of sample, boundaries, verdicts, job records and logs.
