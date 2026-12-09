# 213 amendment (before any contrast was computed)

## 1. Verification extraction bug and its fix (found 2026-11-24 00:10 SGT)

**What was wrong.** `verify_pending` (and the near-copy statistic) found the candidate's Lean block
with `new_block(whole, bound)` = "the last closed block in the whole reconstructed text". The prefix
is fed as the attempt's saved token ids up to the longest token prefix whose decoding is a prefix of
the text at the cut; that decode can be 1–2 characters shorter than the cut. When the attempt's
reasoning ends with a closing code fence immediately before the heading, the dropped character is
the fence's last backtick, so the reconstructed text contains ` `` ` instead of ` ``` `. The
appended prompt's ` ```lean4 ` then becomes the *closing* delimiter of that earlier fence, the
candidate's own block is never matched, and a perfectly valid candidate is recorded as
`no_code_block` (a failure).

**Incidence.** 179 of 282 pooled miniF2F attempts (63.5%) and 406 of 551 ProofNet# attempts
(73.7%) have a prefix that ends with exactly two backticks. In the first 152 verify rows the bug
produced 68 `no_code_block` failures; on the five inspected rows the fixed extraction recovers the
candidate's block in every case (the generated texts all end with a closing fence).

**Fix.** `candidate_block(whole, bound)` parses from the fence that ends the appended text
(`whole[bound - 9:]`) and takes the last closed block in that suffix. The prompts, arms, pool,
freeze inputs and reading are unchanged; the generated rows are valid. `verify` rows with kind
`no_code_block` written by the buggy extraction were deleted and re-verified; every other row was
produced by the same extraction that the fix leaves unchanged.

**Why this is not a post-hoc analysis change.** No contrast had been computed when the bug was
found (the analysis phase has not run), and the fix changes only how a produced continuation is
turned into Lean code, not what any arm was shown. It is disclosed here, in the dev log, on 213 and
in the record.

## 2. Critic report (2026-11-24 00:07 SGT, 213 comment)

A fresh-context critic reviewed the frozen design. Adopted:

- **G4 is own-vs-foreign, not correct-vs-plausible.** The wrong diagnostic is another theorem's
  capture and carries that theorem's goals and hypotheses, so E4 − G4 cannot separate "correct"
  from "target-coherent"; the record calls it the 2610.22698 wrong-diagnostic control and does not
  use "plausible". The PLAN's prior-art sentence is amended accordingly.
- **Power.** The 248-theorem paired design cannot resolve 1 pp; the record reports the prospective
  MDE and the observed interval, and the null branch is "no detectable effect", never "no effect".
- **Equal tokens.** The primary policy equalises *candidate blocks/gen tokens*, not prompt tokens;
  E4/G4 carry the diagnostic in the prompt and the F2 token-policy secondaries charge it.
- **Trigger.** The replay opens a slot after a failed fresh attempt that is itself a pooled attempt;
  the trigger is identical across arms, so the paired contrast is unaffected, and the record states
  the rule precisely.

Not adopted within the 12 GPU-h cap: a **within-theorem** wrong-diagnostic arm (G4′), which would
remove the target-coherence confound. It needs about 1,592 extra blocks (≈2.1–2.5 GPU-h) plus Lean
time, and the four-arm job's measured throughput (162 blocks in the first 16 minutes at 00:11) puts
its own projection at ≈8 h of the 9 h walltime and near the 12 GPU-h cap with a resume. G4′ is
recorded as the next experiment, not silently dropped.

The critic's report of 3 attempts that failed with `sorry`/`axiom` after `rc = 0` **is correct**
(confirmed by the independent verifier): `imo_1962_p4/4`, `proofnet_Axler_exercise_7_6/1`
and `proofnet_Rudin_exercise_3_20/2` compiled with `rc = 0` and failed on the `sorry`/axiom warning
with a **non-empty** capture. Together with the 7 empty captures (5 `cpu_limit` + 2 `silence` by
capture kind; the bank stores 4 + 3 `cpu_limit`), **10 of 833 pooled attempts (1.2%) carry a cue that
says "failed to compile" for something that did not compile to a closed proof**: E4/G4 show a warning
for the 3 (G4 shows the foreign capture instead: a warning for the two ProofNet rows, a foreign error
for `imo_1962_p4/4`), and the cue is false for all 10. All 6 E4 and 6 G4 revision blocks of the 3 warning
attempts failed, so their contribution to the primary contrast is zero and the primary numbers are
unaffected; this is a record correction, not a re-run.
