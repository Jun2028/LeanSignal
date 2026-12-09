# 376: refute the four statements the current audit calls false

**Status: read complete.** The frozen `analyse` ran on all 64 verify rows
The numbers are in `analysis.json` and below.

Record 375 found four statements the ProofNet# audit's current taxonomy calls
false that the pinned label table (197) calls true: `Axler_exercise_5_24`,
`Munkres_exercise_13_6`, `Munkres_exercise_21_6b`, `Munkres_exercise_24_3a`.
This study runs 323's frozen cued negation protocol on exactly those four rows,
16 attempts each, and reports how many are refuted. A verified disproof proves the
formal statement false as written, so a hit is a new Lean label whatever the
audits say. The four rows were selected by the later labels, so the read is
descriptive for these four, not a recall estimate.

## Compute

- Bank build and `sorry` compile gate (4 negations, Lean CPU): 4/4 passed
  (sums of per-check wall 56.2 s, CPU 29.7 s).
- Generation: two free-queue GPU jobs (valid + test splits, 64 draws), queued
  after 386b's `XXXXXX`; no paid slot is taken.
- Verification (64 Lean checks, CPU) and the frozen `analyse`: pending.
- The Lean cache is the disposable pinned-archive cache, removed after the gate
  and the verify. Model input/output token counts are read from the run folder's
  generate records by the frozen `analyse`'s cost block; until then they are
  unavailable, not zero.

## The read

**0 of 4 refuted at 16 attempts** (0.0%, 95% 0.0-60.2), 64 of 64 verify rows.
- `proofnet_Axler_exercise_5_24` (test): no verified disproof
- `proofnet_Munkres_exercise_13_6` (valid): no verified disproof
- `proofnet_Munkres_exercise_21_6b` (test): no verified disproof
- `proofnet_Munkres_exercise_24_3a` (test): no verified disproof
