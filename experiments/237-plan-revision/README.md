# 237: does the diagnostic's provenance change the next PLAN?

**Result: NO DETECTABLE EFFECT.** Across 788 paired failed attempts (210 theorems, both
development banks, 1,576 blocks, 100% coverage), showing the model its **own** failed attempt's
diagnostic before it writes a new plan is no detectably better than showing it a **same-theorem
sibling's**: D − G = **+0.13 points** (95% −0.71 to +1.03), with the prospective 80%-power minimum
detectable effect **1.30 points** on 210 theorem clusters. The pre-declared secondary, the
theorem-solved replay, reads −0.57 points (−2.70 to +1.52, MDE 3.03). The cross-run reproduction of
213b's fixed-plan cell on the same blocks is +0.38 points (−0.57 to +1.34) against the merged +0.38
(−0.56 to +1.27); it is read on the same rows, so the two cells can be compared descriptively, not
as a plan-freedom interaction. This is the first decision read of the loop: on this population,
Lean's diagnostic text does not make the next plan pass more often by 1.3 points or more.

**Question.** After a failed Lean check, if the model may write a new plan, does showing it the
failed attempt's own diagnostic change the next attempt more than a same-theorem sibling's? The
failed final block is never shown: the own diagnostic describes a *hidden* block, so the arms
separate provenance, not correctness. The population and sibling draw are the fixed-plan
experiment's (788 attempts over 210 theorems, development banks); this record adds the free-plan
cell on the same population.

**Arms and reading.** B is the bare failure cue, D is B plus the attempt's own diagnostic, G is B
plus a class-matched same-theorem sibling's (213b's rule); two blocks per attempt, 4,728 blocks.
The primary is D − G, the per-candidate pass rate paired by theorem/sample/k and theorem-clustered;
the pre-declared secondary is the theorem-solved replay, and every cross-run contrast is
descriptive. A null is NO DETECTABLE EFFECT at the realised smallest detectable effect, never "no
effect".

## The reading

| quantity | point | 95% interval | power / n |
| --- | ---: | --- | --- |
| **D − G per-candidate pass rate** (decides) | **+0.13 pp** | −0.71 to +1.03 | MDE80 1.30 pp, 210 theorems |
| D − G, blocks where D or G had no checkable block dropped | +0.29 pp | −0.74 to +1.39 | 1,377 blocks |
| D − G, the frozen code's cue cell: all 11 attempts of the three pre-declared warning theorems dropped | +0.13 pp | −0.83 to +1.02 | 1,554 blocks |
| D − G, the pre-declared 3 attempts / 6 blocks dropped (post hoc) | +0.13 pp | −0.77 to +1.09 | 1,570 blocks |
| theorem-solved replay (pre-declared secondary) | −0.57 pp | −2.70 to +1.52 | MDE80 3.03 pp |
| 213b fixed-plan cell on the same blocks (descriptive) | +0.38 pp | −0.57 to +1.34 | 1,576 blocks |

Pass rates: B 4.06% (64/1,576), D 4.63% (73/1,576), G 4.51% (71/1,576). The primary interval is a
theorem-clustered paired bootstrap stratified by bank, 2,000 replicates; the MDE is the
analysis-time null quantity (theorem-level sign-flip), not the observed interval. The manipulation
held: the D and G prompts differ only in whose diagnostic is shown (mean appended 456 vs 467 tokens
on miniF2F, 320 vs 322 on ProofNet#), the sibling draw reproduces its frozen digests row for row
(0 source, 0 text mismatches), and `verify_prompts.py` reconstructs every one of the 4,728 appended
texts with 0 mismatches.

## Deviations found at verification

A later independent check of this record reproduced every number above from the frozen work folder
(byte-identical `analysis.json` apart from its timestamp) and found four places where the frozen
code's labels or gates differ from the PLAN. They are recorded here, not repaired in the frozen
module after the read:

- **The cue-misleading sensitivity is wider than the PLAN says.** The code keys the warning attempts
  by `(bank, theorem)` only, so it drops every attempt of those three theorems — 11 attempts / 22
  blocks — not the three attempts / six blocks the PLAN names (213: `imo_1962_p4/4`,
  `proofnet_Axler_exercise_7_6/1`, `proofnet_Rudin_exercise_3_20/2`). Both cells are null; the
  pre-declared 3-attempt cell is reported post hoc in the table above.
- **The no-code sensitivity excludes blocks, not attempts.** The JSON's `scope` string says
  "attempts where D and G both produced a checkable block", but the filter drops individual block
  rows (1,377 blocks). At attempt level (drop both blocks of an attempt where either arm had a
  no-code block) the cell is +0.24 pp (−0.94 to +1.45) on 1,236 blocks, post hoc and still null.
- **The primary MDE seed differs from the freeze's.** `freeze.json` records `seeds.mde =
  p237-mde/…` (the replay's seed); the primary MDE calls `g4.null_mde`, seeded `e-g4p-mde/…`. The
  committed MDE is reproducible from the code; the freeze line is stale.
- **The cross-run gate checks the expected point inside our interval, not interval overlap.** The
  point is identical by construction (same rows), so the gate is a reproduction check, not an
  independent replication.

## How it ran

The first generation run (2026-11-24 22:22 SGT) was aborted by its own extraction pilot: 310 of
4,728 blocks, 24 of 306 verified rows without checkable code, including 18 empty turn-ends caused by
a prompt that ended at a sentence. The design was amended (append the `### New Proof Plan` heading;
gate on the verify-side `full_code` rule) and re-frozen before generation resumed; the aborted rows
are retained and are not read. Two GPU jobs generated 4,330 blocks and the 398-block proofnet tail
resumed through the same frozen `generate`; the last 204 blocks landed 2026-11-26 20:27 SGT. The
frozen analysis ran once, on 2026-11-27 12:57 SGT, fully covered: no contrast or outcome row was
read before it. (The prompt-construction check had read ten generated rows by hand and
`verify_prompts.py` reads every generated row's prompt, neither of which reads an outcome.)

## What it does not say

- **Not "no effect".** It is a null at a realised 1.3-point MDE: a smaller effect is not excluded.
- **The failed code is never shown.** This bounds the diagnostic-only channel; the next-whole-proof
  cell that also shows the failed proof is 319, still unread.
- **Development banks only**, and conditional on a theorem having two non-empty captures (210 of
  E's 248 pooled theorems); single-capture theorems are outside it.
- **Not E's format.** The B/D/G task is a plan heading with no appended code fence; the cross-run
  contrast to 213b bundles format, extraction and run and is descriptive only — no causal
  plan-freedom interaction is claimed.

**Read first.** [PLAN.md](PLAN.md) (frozen design and reading), [AMENDMENT.md](AMENDMENT.md)
(design-critic must-fixes and the decisions taken), [analysis.json](analysis.json) (the one frozen
reading's numbers), dev_log.md (what ran, raw paths).

**Compute.** Generation: four jobs on the frozen design, 21.21 GPU-h total (H200 4.30 + 7.50 h;
A40 4.00 + 5.41 h), 26,137,290 output and 30,481,106 input tokens, 4,728 blocks; the aborted first
run used 0.79 GPU-h. Verification: Lean 4.9/Mathlib through the host-wide slots, six workers, 185
compiles for the tail (the earlier 4,524 rows were verified alongside their generation). Lean CPU:
**42,425.1 s ≈ 11.78 h**, the sum of the per-row `cpu` field over the 4,417 of 4,728 verify rows
that carry it (the analysis writes it as `compute.lean_cpu_h`, but the value is seconds; the 311
rows without the field are missing, not zero). CPU: the frozen analysis took 2 min 15 s wall; the
prompt reconstruction 29 s in the study container. Storage: the work folder is outside Git; one
disposable 3.4 GB verifier cache was staged and **removed 2026-11-27 13:15:31 SGT**. API cost: none.

