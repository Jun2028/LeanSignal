# 237: after a failed check, does the diagnostic's provenance change the next PLAN?

**Status: design frozen; the first generation run was aborted by its own extraction pilot and the
design amended and re-frozen before any contrast.** The `exp237` turn that owned this line exited
untracked on 2026-11-24 04:49 UTC without a commit; this plan was written from the raw records, not
from that turn's notes. The 2026-11-24 22:22 SGT run produced 310 of 4,728 blocks before the pilot
stopped it; those rows are retained as evidence and are not read by the amended run (see
dev_log.md and [AMENDMENT.md](AMENDMENT.md)). A design critic's findings
(2026-11-24 13:40 SGT, 237) were applied before the first freeze.

## Question, and the exact cell it fills

E (213) holds a failed attempt's reasoning **prefix fixed** and re-draws only the final Lean block.
Its answer: the attempt's own diagnostic is not detectably better than a bare cue (E4 − F4 −0.28 pp)
or than a *same-theorem sibling's* diagnostic (213b: E4 − G4P **+0.38 pp, −0.56 to +1.27**, NO
DETECTABLE EFFECT). That leaves the cell "the model may write a new plan, and is shown the
diagnostic" untested. 166's R (re-formalise the old plan) ≈ a random own attempt, but R is never
*given* the diagnostic.

This experiment fills that cell on 213b's exact population and sibling draw. The arms measure
**own-attempt vs same-theorem sibling provenance**, not "correctness": the own diagnostic refers to
the hidden failed block, and the sibling's may fit the rewritten plan just as well.

| | own attempt's diagnostic | same-theorem sibling's diagnostic |
| --- | --- | --- |
| **plan fixed** (213b, merged) | E4 | G4P |
| **plan free** (this experiment) | **D** | **G** |

- **Primary:** D − G, the per-candidate pass rate on the fixed 788 attempts × 2 blocks (213b's
  estimand, paired by theorem/sample/k). Within-run and prompt-matched: it decides the verdict.
- **Pre-declared secondary:** the theorem-solved replay at E's 8-candidate policy (D − G), with its
  own interval and prospective MDE. It can only qualify the primary; if the two disagree, both are
  reported and the secondary is not headlined.
- **Cross-run reference, descriptive only:** 213b's fixed-plan cell (E4 − G4P) recomputed on the same
  1,576 blocks, and B against E's F4/U4. These are *not* a causal plan-freedom interaction: the free
  cell changes the prompt format, extraction rule and run as well as plan permission. The 2×2 is a
  reference table, never a factorial claim; no interaction interval is computed.

## Population (213b's, not E's 833)

The control needs a second failed attempt of the same theorem with a non-empty capture, so the
population is the **788 pooled attempts over 210 theorems** of 213b (246 attempts / 69 theorems
goedel-miniF2F, 542 / 141 goedel-proofnet). The 45 excluded attempts (7 empty captures, 38
single-capture theorems) are listed individually in `population.json`; nothing is silently shrunk.

The population is rebuilt from re-captured diagnostics and must reproduce 213b's committed
`population_digest`, matching counts (522 same-class / 266 fallback) and `sibling_sha256`; any
mismatch stops the run before a GPU is requested. Own diagnostics are re-captured with E's
`diagnose` compile path because E's work folder was reduced to text-free rows after its record
merged (`TEXT-FREE.json`); the diagnose path is unchanged from the committed module that started the
re-capture (see `dev_log.md`).

## Arms and prompts

All three arms are **free generation**: the model writes a new proof plan and then the proof, as the
bank's own prompt already asks. The failed block is never shown; the prefix ends where E's cut ends
(just before the final-block heading). The arms differ only in the diagnostic text.

- **B**: `\n\nYour previous complete Lean 4 proof failed to compile.\n\nProvide a new detailed proof
  plan, then the complete corrected Lean 4 code.`
- **D**: B with `\n\nThe Lean 4 compiler reported:\n\n` + the attempt's own capture in between.
- **G**: B with the same label and a **same-theorem sibling's** capture (different sample,
  class-matched where possible, closest truncated length, seed tie-break — 213b's frozen rule).
- All three arms end with the instruction plus the heading `### New Proof Plan`, so the model has a
  determinate first token (the amendment after the extraction pilot; see AMENDMENT.md). The heading
  asks for the new plan first; the code block follows it.

The capture is normalised and truncated by E's frozen rule (first 6 Lean messages, 1,200 chars).
B is kept because D − B is the plan-free analogue of E's E4 − F4 (the paper's A16 own-vs-cue
contrast); B's cross-run contrasts (B − F4, B − U4) are descriptive and carry the format confound.

## Generation and verification

- **Protocol** unchanged from 038/145: Goedel-ProVer-V2-8B, vLLM 0.8.5, T=1.0, top-p 0.95,
  40,960-token context, `max_tokens = context − prompt`, seed `sha256(bank/theorem/sample/arm/k)[:8]`,
  2 blocks per attempt, attempt-major label-independent order.
- **4,728 blocks** (788 × 3 arms × 2 blocks), one resumable GPU job per bank under the two-GPU cap;
  wall reserve 8 h per job, `--max-seconds` 25,000 s.
- **Verification** under the frozen 016 policy (`--heartbeats 400000 --cpu-limit 300 --timeout 3600
  --silence 300`), six workers, Lean 4.9.0/Mathlib f0957a7 through the host-wide slots.
- **Answer extraction (frozen):** the last Lean code block in the generated text is the candidate; a
  generation that stops on length is `truncated`, one with no code block is `no_code_block`; both
  count as failures. The full theorem statement is restored by the harness's `full_code`.
- **Extraction pilot (frozen abort rule, amended 2026-11-24 23:10 SGT after it fired):** the
  generation writes rows incrementally. The bank's job itself checks the bank's first 100 generated
  rows (the check spans resumes; its verdict is recorded once in `pilot-<bank>.json`): if more than
  5 have no checkable proof under the verify-side rule (`full_code`: `no_code_block`, `no_theorem`,
  `search_tactic`, or a length stop), it writes the shared `pilot-abort.json` and a `verify-stop`
  marker and stops. Every generate job refuses an aborted work folder at startup and checks the
  shared marker in its loop, so the other bank's job stops too; `verify` and `analyse` honour the
  marker, so an aborted run is not verified or analysed further, and the stop does not depend on a
  host-side `qdel`. Before any contrast is read, ten of the first hundred rows are read by hand to
  confirm that the intended final proof is the extracted block and that the arm wrote a new plan;
  this is the analysis-time check, the automatic gate is the run-level stop. If the pilot fires,
  the design returns to amendment before the rest of the budget. This replaces a separate pilot job,
  which the GPU window does not afford.

## Reading (frozen)

1. **Primary — D − G per-candidate pass rate**, paired by (theorem, sample, k), pooled Goedel,
   theorem-clustered bootstrap stratified by bank, 2,000 replicates, 95% percentile. **HELPS** if the
   interval is entirely above 0; **HURTS** if entirely below 0; otherwise **NO DETECTABLE EFFECT**
   (never "no effect"). One primary contrast; every other contrast is descriptive.
2. **Pre-declared sensitivity:** D − G excluding attempts where D or G produced no checkable block;
   and excluding the three cue-misleading warning attempts. If the primary flips sign or significance
   in either, the record says so and no clean claim is made.
3. **Pre-generation MDE bound:** 213b measured a prospective MDE80 of **1.38 pp** on the same 1,576
   blocks at ~4% pass rates. The analysis additionally reports the H0 sign-flip design quantity on
   the realised rows, labelled as an analysis-time design quantity, never as a pre-registered power
   calculation.
4. **Theorem-solved replay** (pre-declared secondary): the same replay over 166's fresh order, a
   2-block slot after each failed fresh attempt that is in the population, 8-candidate policy, 200
   seeded orderings/theorem, theorem-clustered paired bootstrap, and its own prospective MDE.
   D − G, D − B, D − F4, B − F4, D − E4, B − U4; cross-run labels carry the format confound.
5. **Descriptive, pre-declared:** truncation and no-code-block rates; near-copy similarity of the new
   proof block to the original and the plan's share of the generated text; own-vs-sibling diagnostic
   exact-match and token Jaccard; the share of generated blocks whose actual first error class
   matches the class shown; per-arm pass rates; the fixed-plan cell recomputed on the same blocks
   with the **reproduction gate** (213b's exact point +0.38 within 0.05 pp, and the expected
   interval overlapping ours — the endpoints are recomputed with an independent bootstrap seed and
   move by ~0.1 pp; failure means the cross-run table is not read, the primary still stands).

## What this does not say

- Development banks only (`goedel-miniF2F`, `goedel-proofnet`), one prover; no test bank, no sealed
  population.
- The population is conditional on a theorem having two non-empty captures; single-capture theorems
  are outside it, so no claim covers them.
- The failed final block is never shown; the diagnostic is the only feedback. No claim covers a
  model that can inspect the failing code.
- The primary is a charge-free per-candidate rate over 2 blocks; generation cost is reported, not
  optimised, and no deployment saving is claimed.
- A null is a null at the stated MDE, not evidence of exact equality.

## Compute (planned; actual recorded at completion)

| | |
| --- | --- |
| GPU | 4,728 blocks, two 1-GPU jobs × ≤ 8 h wall (≈ 6–10 GPU-h expected of the ~174 remaining) |
| Lean | diagnose 833 compiles ≈ 2.7 CPU-h; verify 4,728 rows ≈ 13–17 CPU-h at 6 workers, ≤ 4 h unit wall |
| CPU | prepare/diagnose/populate/match minutes; analysis minutes; test suite ~2 min |
| storage | work folder outside Git; disposable verifier cache ≈ 3.4 GB staged once and removed |

## Files

| File | Role |
| --- | --- |
| `PLAN.md` | this design |
| `AMENDMENT.md` | the design critic's findings and the decisions taken before the freeze |
| `leansignal/studies/plan_revision.py` | prepare, diagnose, populate, freeze, generate, verify, analyse, self-test |
| `freeze.json` | module/plan/inputs/work-inputs/population/sibling hashes; committed before generation |
| `population.json` | the fixed 788 attempts, the exclusions, 213b cross-check |
| `analysis.json` | one analysis run's distilled numbers |
| `dev_log.md` | what ran, where, raw log paths, cache retention |
