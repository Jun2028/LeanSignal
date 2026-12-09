# 360: where does 359's trace live?

**MARKED, concentrated by error class.** 359's corrected read is +0.132
(0.108-0.156). This read stratifies that trace on development banks and confirms one
dev-selected stratum on the sealed banks. On development (valid) banks the corrected rule
reads tactic-failed **+0.171 (0.142-0.201, n=510, 94 theorems)** while unsolved-goals is
-0.026 (-0.085 to +0.026, n=109); tactic-failed remains the only class meeting n >= 200 and
a +0.10 gap, so the frozen primary is unchanged. On the sealed miniF2F-test banks the
primary stratum, tactic-failed errors, reads **+0.175 (0.146-0.204, n=791, 183 theorems)**:
Goedel +0.177 (0.133-0.217), DeepSeek +0.172 (0.134-0.209). Above the pooled bar, so the
corrected verdict is MARKED. The shape holds and strengthens: the excess sits
where Lean refuses a step the model took, and is still absent or negative where the proof
ends with goals open (sealed unsolved-goals -0.133 DeepSeek, -0.029 Goedel). Proof length is
graded but all positive (Goedel short/mid/long +0.162/+0.095/+0.147; DeepSeek
+0.178/+0.157/+0.070), and late position reads +0.138/+0.130.

| sealed bank | tactic-failed failures | theorems | gap (95% CI, 363 bootstrap) |
| --- | ---: | ---: | --- |
| Goedel-ProVer-V2-8B | 424 | 100 | +0.177 (0.133-0.217) |
| DeepSeek-ProVer-V2-7B | 367 | 83 | +0.172 (0.134-0.209) |
| **Pooled** | **791** | **183** | **+0.175 (0.146-0.204)** |

## Correction (2026-11-26): first-printed alignment and a bank-qualified pool

The withdrawn read aligned nested declarations to the earliest source header, the
`unsolved goals` summary at the declaration's `:= by`, and read pooled primary **+0.094
(0.066-0.120) over 747 failures / 176 theorems** (Goedel +0.112, DeepSeek +0.073), verdict
TRACE. 379 fixed the shared first-error rule; this page re-freezes and re-runs on the same
saved arrays. The moved rows are 359's: 140 of the old read's 644 Goedel rows and 143 of its
487 DeepSeek rows changed alignment, and 50/66 rows the old header check excluded now enter
(22 each classed tactic-failed). The corrected dev pilot still selects tactic-failed, so the
frozen primary and the sealed read were not re-chosen after seeing the result.

This revision also fixes the pooling defect in the frozen `analyse`: rows were keyed by
theorem name, so the two sealed banks' same-named theorems collided (538/122 instead of
747/176). The pool is now keyed by `bank/theorem`, and
[corrected_read.py](corrected_read.py) re-pools the same rows and reproduces `analysis.json`'s
per-bank gaps and pooled primary exactly. `analysis.json` holds the corrected read; the
withdrawn numbers are kept only in the git history and the line above. Intervals: the frozen
`gap_bootstrap` understates them by reusing one pooled sibling array (363); the primary's
corrected interval is 0.146-0.204, and the table uses that.

## Why this read

The question asks for signal from the model's own emitted quantities at the Lean failure, not
another difficulty table. 359 answered "a trace exists". The natural follow-up: is the trace
the same everywhere, or does it sit at a particular kind of refusal a repair loop could act
on? Development and the corrected sealed read both say the second: a refused tactic step is
where the model was uncertain; an unsolved goal has no refused step and carries no mark.
That is a step-level score, not a pointer to the edit — 359's global argmin is still about
half the proof from the error — so a repair loop that edits around the mark still has to
show it beats Lean-message guidance.

## Population and yield

359's population and quantity, restricted to the dev-selected stratum. Sealed yield for the
primary: 791 of 1,247 359-population failures (63.4%; withdrawn 747 of 1,131, 66.0%) are
tactic-failed first errors. One frozen sealed read; the dev selection (tactic-failed, dev
+0.171 on n=510) was recorded before any sealed verdict was joined to a per-token feature.

**Plan:** [PLAN.md](PLAN.md) **Result:** [analysis.json](analysis.json) (corrected read)
**Correction:** [corrected_read.py](corrected_read.py) / [corrected_read.json](corrected_read.json)
**Freeze:** [freeze-printed.json](freeze-printed.json) produced `analysis.json`;
[freeze.json](freeze.json) is the withdrawn read's freeze, kept as history.
**Module:** `leansignal/analysis/error_localisation_strata.py`

## Compute

CPU only; no GPU reservation, no new generation, no new Lean verification, no API use.
The corrected development pilot took 44 s wall / 34 s user; the corrected sealed read 59 s
wall / 48 s user; the bank-qualified reproduction check 48 s; the corrected primary interval
(the 363 bootstrap) 50 s. Storage is the freeze, analysis and record files only.
