# 361 AMENDMENT: the first extraction stored one target per sample and the read is invalid

**2026-11-26 13:20 SGT.** An independent adversarial check found, and the
code and saved files confirm, that the frozen extraction keys a feature file by
`(bank, theorem, sample)` while one passing sample can be a plant at several
target positions. The npz holds exactly one target position (`h` shape
`[2, 4, H]`), and `load_delta` ignored its `target` argument, so the last-sorted
target won the file and every earlier target of that sample read another
position's state.

## Evidence

- 544 sibling samples carry more than one target (maximum 14); 315 Goedel and
  229 DeepSeek files hold multiple index rows, and all multi-target files end at
  their maximum target.
- On the sealed miniF2F test banks, 1,382 of 1,812 plants (76.3%) are at a
  different position than the pair requested, and 1,170 (64.6%) are outside the
  intended ±2% relative-position band. Valid and third-bank populations are
  affected at the same rate.
- The failure-side features are correct: each failed sample has one target.
- Consequence: the posted primary (0.679) and every length-control number
  compared failed targets against mostly unmatched plant positions. They are
  **not results** and are not cited anywhere after this amendment.

## Fix

- Extraction groups by `(bank, theorem, sample)` with the union of that sample's
  targets and captures all positions in one prefill pass; the npz stores the
  states with a `targets` array and the index row lists them.
- `load_delta` selects the requested target from the stored array (via
  `target_delta`) and refuses a file without `targets` or a target that was not
  stored.
- `freeze` now also pins this amendment, and `analyse` refuses to run unless the
  module, plan and amendment match the freeze (before, it checked only the
  pairs hash, so a modified module would have run against an old freeze).
- `self_test` covers the per-target selection and the refusal.

## Re-run

Same `pairs.json` (hash unchanged), same population and estimand. New feature
folder `work/leansignal-361-fixed/features`; one pass per sample
(2,666 samples, 1,893 failed and 773 passing siblings), free GPU-cluster queue, about
1.5 GPU-hours requested. The frozen `analyse` and the length control are re-run
on the corrected features; `analysis.json`, `length_control.json` and the
record README are replaced by the corrected read, and the result is posted on
The verdict may change: no number above is a prior.

## Compute

- The first extraction (invalid) used PBS `XXXXXX`, A40, 1 h 04 m, free queue;
  its features remain outside Git and are not read again.
- This amendment and the code fix: CPU only, minutes; no GPU, Lean, generation
  or model call.
- Corrected extraction: 1 GPU-cluster A40, free queue, about 1.5 h requested, 2,666
  sequences; storage about 0.6 GB outside Git. CPU analysis: minutes.

## Amendment 2 — 2026-11-26: the pairs are rebuilt on the first-printed error line

**Defect.** The frozen pairs (`a285f1f4`) aligned a failure on
`first_error_line`, the error header with the smallest `(line, column)` source
position. A later fix withdrew that rule: for a nested `have h: P:= by` whose body
fails, Lean prints the specific error inside the body first and the
declaration-pinned `unsolved goals` summary after it, earlier in source. The
withdrawn alignment therefore pointed 421 of 1,893 rows at the summary line
rather than the printed error line, and refused 165 failures that align on the
printed line (none lost; 1,472 rows keep their target).

**Fix and re-run.** is merged, so `bank_pairs` now reads the first printed
header. The pairs were rebuilt with the same `bank_pairs` into
`work/leansignal-361/data-printed` (digest `f4d67659`, before any
hidden state is read under the new population) and refrozen
(`freeze-printed.json`); the estimand, verdict rule and pre-registration are
unchanged. The population is the one the 386b attention read uses
(2,058 failures / 3,610 plants / 2,847 unique attempts, count-checked against
's freeze).

| population | valid (dev) | sealed test | ProofNet (desc.) | unique attempts |
| --- | --- | --- | --- | --- |
| frozen (`a285f1f4`) | 725 / 1,266 | 1,022 / 1,812 over 207 th. | 146 / 245 | 2,666 |
| printed (`f4d67659`) | 772 / 1,348 | 1,133 / 2,008 over 211 th. | 153 / 254 | 2,847 |

The corrected extraction (`XXXXXX`) left the queue without
writing any features — its job dir has no stdout/stderr — so the fixed
extractor has not run yet; the held resubmission `XXXXXX` is cancelled and the
extraction is resubmitted from the rebased revision on the printed pairs into
`work/leansignal-361/features-printed`. The first invalid features
stay at `work/leansignal-361/features` and are not read again.

## Amendment 3 — 2026-11-27: the target was one token before the last token before the line

**Defect.** `line_boundaries` returned `searchsorted(ends, b0 - 1, 'right') - 1`, one
token earlier than the last token before the line, and the failure target was taken as
`error_tokens(...)[0] - 1`, whose span starts at the preceding newline token; both placed
the read at the last token before the error line (the previous line's last token, except for
6 of 2,058 rows where the immediately preceding line is whitespace-only and the read sits at
the last non-blank line's last token, newline included), not at the token whose next-token
prediction is the error line's first token. Evidence: in the 386b pairs, whose `dec` frame
is the token immediately before the line, `dec - target = 1` for all 2,058 failures and
for 3,568 of the 3,610 plants (5,626 of 5,668; the other 42 plants — 7 by 2, 35 by 3 — are
plants whose matched line is not the failure's error line); on the first record (`aimeI_2000_p7`/0) the frozen
target 4318 was the last byte of `h₄` on the previous line, 4319 is the newline, and the
line's first token is 4320. The frozen plan asks for "the state in which the model chooses
the tactic Lean rejects", and the 386 map's boundary `b_T` is that newline token, so the
population builder was one token early and 361's position did not match the attention read
it is meant to sit beside.

**Fix.** The failure and the plant target now both come from `failure_map.align` and
`line_records` — the map's own alignment — and the local `line_boundaries` is deleted: one
alignment implementation, so the two studies cannot drift apart again. `self-test` pins the
convention on a one-character-token text (`target == line start - 1`, the token that
predicts the line's first token).

**Rebuild.** The pairs were rebuilt with the fixed module into
`work/leansignal-361/data-printed` (digest `e928073c`; the superseded
`f4d67659` pairs are kept beside it as `pairs-f4d67659.json`). All 2,058 rows shared with
the old pairs move their target by +1 and keep their sibling set; two rows the old sibling
window had dropped enter, one per Goedel bank. Population: valid 773 / 1,349; sealed
1,134 / 2,009 over 211 theorems; ProofNet 153 / 254 over 25; 2,849 unique attempts.
`freeze-printed.json` is re-made over the rebuilt pairs; the estimand, verdict rule, banks
and length control are unchanged.

**Re-run.** The extraction had not started (PBS `XXXXXX`, `Q` since 00:20). It was held,
the pairs were replaced under it, and it was released; its staged extractor selects the
positions from `pairs.json` and is otherwise unchanged, so it reads the corrected targets
with no extra GPU time. 386b's frozen pairs were built before this fix, but its attention
targets come from its own line grid, so its read is unaffected; a future re-run of its
`pairs` phase would pick up the two extra attempts.
