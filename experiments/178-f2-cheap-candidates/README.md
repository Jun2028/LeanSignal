**DeepSeek: CHEAP CANDIDATES; Goedel: NOT RESOLVED (development banks, exploratory).** At 16 fresh-sample equivalents with the prefix charged at 0.3, DeepSeek-Prover-V2-7B's native non-CoT mode, drawn 64 times and then followed by fresh attempts, beats re-formalising the full reasoning (U) by +3.00 pp (95% +1.15 to +5.28) on miniF2F-valid. It beats fresh sampling by +3.42 (+1.23 to +6.04). DeepSeek's reasoning cut at a half or a quarter does at least as well as the full reasoning on the same attempts (+1.01 and +0.82 pp against U4; intervals include 0). For Goedel-Prover-V2-8B, which has no native non-CoT mode, the cut arms trail U4 by −0.71 and −0.73 pp (intervals −2.0 to +0.5). They gain only +0.4 pp over fresh sampling, against U4's +1.13. The DeepSeek result is on a bank DeepSeek trained on, and is not confirmed on a sealed bank.

# Experiment 178 (F2): reasoning reuse or cheaper Lean candidates?

- **Question.** R1 (166) and F1 (176) found that re-formalising an
  attempt's final Lean block after its full reasoning (U) beats fresh
  sampling at equal generated tokens. Is the full reasoning trace what pays,
  or would any cheap Lean candidate do as well?
- **Status.** Done.
  - The plan was frozen before any F2 candidate was generated
    ([PLAN.md](PLAN.md); [freeze.json](freeze.json)).
  - Verification order was changed on throughput alone (dev log).
  - The reading was applied once ([analysis.json](analysis.json)), with every
    candidate generated and verified: nothing dropped, m = 2, D = 64.
- **Disclosure.**
  - These are development banks, already used by 166.
  - While measuring Lean throughput, the verdict kinds of the first 286
    non-CoT rows were seen; no contrast was computed then (dev log).
  - DeepSeek-Prover-V2 trained on miniF2F-valid problems (curriculum learning,
    with non-CoT expert iteration; its bank's protocol).

## What ran

- **Sample.** 166's: every theorem not always solved.
  - Goedel miniF2F-valid: 139 theorems.
  - Goedel ProofNet# valid: 153.
  - DeepSeek miniF2F-valid: 144.
- **Cut arms (c50, c25).**
  - **Attempts:** the first 4 in-scope attempts per theorem (556, 610 and 576).
  - **Cut:** at the sentence end nearest 0.5 / 0.25 of the reasoning tokens
    (realised quartiles 0.497-0.504 and 0.248-0.256), then the provers' own
    `### Complete Lean 4 Proof` header is forced.
  - **Blocks:** 2 per attempt and fraction.
  - **Comparator:** U4, 166's blocks k = 0, 1 of the same attempts and slots.
- **N.** DeepSeek's non-CoT prompt (paper A.1: the bank's prompt without its
  plan instruction), 64 draws per theorem. Mean 503 output tokens per draw,
  against 4,458 for a CoT attempt.
- **Replay.** 166's, with 200 orderings and a theorem-clustered paired
  bootstrap. Fresh, R and U reproduce 166's totals exactly.

## Result (budget 16 equivalents, prefix charge 0.3; pp of theorems, 95% interval)

| | Goedel pooled (398) | Goedel miniF2F (244) | Goedel ProofNet# (154) | DeepSeek miniF2F (244) |
| --- | --- | --- | --- | --- |
| U − Fresh | +1.96 (+0.74, +3.34) | +1.98 | +1.92 | +0.42 (−1.17, +2.01) |
| U4 − Fresh | +1.13 (+0.12, +2.37) | +1.62 | +0.35 | +0.07 |
| c50 − Fresh | +0.42 (−0.17, +1.26) | +0.41 | +0.43 | +1.08 (−0.15, +2.59) |
| c25 − Fresh | +0.40 (−0.15, +1.19) | +0.35 | +0.48 | +0.89 (−0.44, +2.46) |
| N − Fresh | | | | **+3.42 (+1.23, +6.04)** |
| **c50 − U4** | **−0.71 (−1.99, +0.52)** | −1.21 | +0.08 | **+1.01 (−0.50, +2.79)** |
| **c25 − U4** | **−0.73 (−2.04, +0.55)** | −1.27 | +0.13 | **+0.82 (−0.87, +2.59)** |
| c50 − U | −1.54 (−3.23, −0.10) | −1.57 | −1.49 | +0.65 |
| **N − U** | | | | **+3.00 (+1.15, +5.28)** |

**Frozen reading** (bold contrasts):
- **Goedel: NOT RESOLVED.** The best contrast is −0.71, below −0.5, but no
  upper bound is below 0.
- **DeepSeek: CHEAP CANDIDATES.** The best contrast is N − U at +3.00.

Coverage is 100% (no drops).

**Other conditions.**
- **N − U at other settings:** +2.23 (+0.35, +4.37) at charge 0; +4.21 at full
  re-prefill (1.0); +5.01 (+2.29, +7.79) at budget 4 and charge 0.3.
- **Goedel at full re-prefill (charge 1.0):** the cut arms beat U, c50 − U
  +0.72 (+0.02, +1.45). A cut prefix is cheap to re-prefill.
- **R − U** is ≤ 0 everywhere, as in 166.

## Where it comes from

- **By stratum** (expected theorems solved at 16, charge 0.3).
  - **Never-solved theorems:**
    - Goedel miniF2F (42): U 5.11, U4 4.00, c50 1.00, c25 1.00.
    - ProofNet# (126): U 3.67, U4 1.00, c50 1.00, c25 1.00.
    - DeepSeek (51): U 3.16, U4 1.00, c50 3.00, c25 3.00, **N 9.00**.
  - **Mixed theorems** (all policies cost a little, because candidates use
    budget before a passing fresh attempt is reached):
    - DeepSeek: Fresh 93.00, U 90.88, N 92.36.
  - So N − U, +7.3 theorems, is +5.8 from never-solved theorems and +1.5 from
    mixed ones.
- **Non-CoT draws.** On never-solved DeepSeek theorems, 435 of 3,264 draws
  pass, concentrated on 9 theorems that 16 CoT attempts never solved. That
  fits memorisation of a trained-on bank as well as a real mode difference.
- **Per-block pass rates, cut vs. 166's U.** Where the original attempt
  failed (mixed theorems), the rates are about the same:
  - Goedel miniF2F: c50 0.36, c25 0.39, U 0.33;
  - ProofNet#: 0.24, 0.27, 0.20;
  - DeepSeek: 0.30, 0.35, 0.31.

  Where it passed, the cut arms are lower: Goedel miniF2F c50 0.82, c25 0.74,
  U 0.86. On Goedel's never-solved theorems both are rare (3-4 of 336 blocks
  on miniF2F; 1 of 1,004 on ProofNet#). Goedel's U4 advantage there rests on
  a few blocks.
- **Cost of a cut block.** Cut blocks are longer than U blocks:
  - Goedel miniF2F 2,141 / 2,154 tokens (c50 / c25), against U's 1,813;
  - ProofNet# 2,863 / 3,187, against 2,611;
  - DeepSeek 1,333 / 1,545, against 1,117.

  The model writes more Lean, or rebuilds reasoning inside it, when the plan
  is cut.
- **Parse failures after the forced header:**
  - no closed block after it: 1-9 per arm of 1,112-1,220;
  - truncated: Goedel 15-48 per arm, DeepSeek 0;
  - near-copies of the attempt's own final block: 5-19 per arm.
- **Generator GPU-seconds per solved theorem** (16, charge 0.3; fresh at the
  bank's rate, new candidates at F2's job rate):
  - DeepSeek: Fresh 47, U 31, c50 40, **N 23**;
  - Goedel miniF2F: Fresh 89, U 61, U4 71, c50 78;
  - ProofNet#: Fresh 1,630, U 1,094, c50 1,424.
  - 166's U blocks are charged at the cut rate, an approximation.
  - N's draws reach 8 units for 37% of theorems (the rest fit:
    `noncot_draws_within_8_units` 0.63). On always-solved theorems N is
    scored as Fresh; the plan names this an upper bound only at budget 4.

## Interpretation

- **What it shows.**
  - For DeepSeek, cheap Lean candidates win: the model's native non-CoT mode
    beats both fresh CoT sampling and re-formalisation at equal generated
    tokens, by a margin larger than any effect in 166 or 176. Cutting
    DeepSeek's reasoning in half or to a quarter loses nothing against the
    full trace.
  - For Goedel, no cheap candidate tested matches the full trace. The cut
    arms land near fresh sampling (+0.4 pp), while U4 gets +1.1. The
    difference is not resolved (−0.7 pp, interval spans 0) and rests on a
    few never-solved theorems.
- **What it does not show.**
  - That non-CoT wins on held-out theorems. DeepSeek trained on these
    problems, and its gain sits in 9 never-solved theorems.
  - Anything for Goedel's (absent) non-CoT mode.
  - Which currency is right: the token charges remain a convention (G).
- **For the thesis** ("resample the Lean").
  - It survives as "spend tokens on Lean candidates, not on reasoning". The
    strongest form of that is the prover's own non-CoT mode where one exists.
  - DeepSeek-Prover-V2's own tables put non-CoT near CoT. A reviewer will ask
    for N as a baseline next to U on every prover that has it.

## Compute

- **GPU** (H200, queue small, one at a time, scheduler walltime): **7.52 GPU-h** of the 10 allotted.
  - Harness drive `XXXXXX`: 0:05:54.
  - Non-CoT `XXXXXX`: 0:32:08.
  - Goedel cut `XXXXXX`: 5:35:46.
  - DeepSeek cut `XXXXXX`: 1:17:26.
- **Model tokens:** 20,108,908 output and 15,256,560 input (no prefix
  caching).
  - Non-CoT: 4,636,043 out / 2,000,320 in.
  - Goedel cut: 12,157,105 / 9,654,732.
  - DeepSeek cut: 3,315,760 / 3,601,508.
  - Drive: 57,389 out.
- **Lean** (login-2; units `f2-verify`, `-2`, `-3`; 2 workers, then 3 from
  2026-11-20 02:30):
  - 2026-11-19 18:08 → 2026-11-20 16:07, about 22.0 h of wall.
  - 16,184 rows and 14,763 compiles: 178,624 CPU-s (49.6 CPU-h) and 184,507 s
    of per-compile wall.
  - Non-CoT alone: 102,670 CPU-s for 8,051 compiles.
- **CPU.**
  - Cut rows: about 2 min in the container.
  - Analysis: 2 min 28 s.
  - Mock: about 1 min.
  - The rest is not metered.
- **API:** none.
- **Storage** (outside Git):
  - `work/f2/work`: 91,361,786 bytes, with generated text; to
    be reduced by [reduce.py](reduce.py) after this record merges.
  - `jobs/`: 28,831,405 bytes (snapshots and logs).
  - `upstream/`: 1,843,543 bytes (prompt sources, hashed).
  - The Lean cache (3,413,281,177 bytes) and the mock were removed.

## Next

- **Next.**
  - **N needs a held-out check.** DeepSeek non-CoT against U and Fresh on
    DeepSeek miniF2F-test (read before; F1's U rows exist), or on a bank
    DeepSeek did not train on. GPU is cheap (about 0.5 GPU-h per 144
    theorems × 64). Lean is not: non-CoT compiles have a heavy tail, about
    13 CPU-s mean.
  - **Native non-CoT as a baseline.** Where a prover has a non-CoT mode
    (Kimina?), it is a required baseline beside U.
  - **G** should price N too.
- **Not worth more:** cut fractions on Goedel. They sit at fresh-sampling
  level and cost longer blocks.

## Addendum (2026-11-20 16:40 SGT): generated text deleted

- **Rows written.** `reduce.py`, run with `PYTHONPATH=.`,
  wrote 16,184 text-free per-candidate rows to
  `work/f2/candidates/` in 1 min 54 s. Each row has tokens,
  finish reason, verdict kind, CPU and code hash; cut blocks also have
  new-block and near-copy fields.
- **Cut rows.** The 3,484 cut rows were copied there without `prefix_text`
  (it is bank text, recoverable from the bank and `cut_char`).
- **Deleted.** The `gen-*.jsonl` and `boundary-*.jsonl` files of `work/`
  (87,273,491 bytes) and the harness drive's 12 generated samples.
- **What remains.** `work/f2` holds about 41 MB with no
  generated text: verify rows, candidate rows, job records and snapshots,
  logs, and prompt sources.
