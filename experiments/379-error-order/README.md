# 379: the first Lean error is the first printed header

**Status: correction read, finished. It re-parses saved Lean messages only — no new
generation, no GPU, no re-verification.** The rule it corrects is the one the census
(374, 378) and the failure map (386 and its follow-ups) aligned on since.
**Module:** `leansignal/analysis/error_order.py` (`run`, `check`, `--self-test`).
**Analysis:** [analysis.json](analysis.json) **Fixtures:** [fixtures/](fixtures/).

## What was wrong

A `have h : P := by` (or `suffices`, `show`) whose body fails makes Lean report two
errors: the specific error inside the body, and an `unsolved goals` summary pinned at
the declaration's `:= by`. The summary is emitted when the block closes, so it is
printed **after** the error that caused it, while its source position is **before** it.
 Lean's message is not in source order, and the census rule was changed to
the smallest (line, column) position. That reads the consequence as the cause.

On these rows the **first printed header is the error raised first**: a block's summary is
emitted when the block closes, so it cannot precede an error raised inside it; conversely a
`by` block that runs to completion with goals open prints its summary before a later error
downstream of it. The order is not a general law for every Lean message — an independent
verifier built two nested siblings where a later eager tactic-parser error prints before an
earlier block's deferred summary — but no frozen row in this read has that pattern: for every
row whose pinned summary sits at an earlier source line than the first printed header, that
header is inside the summary's declaration body. Three fixtures in [fixtures/](fixtures/) show
both directions on Lean 4.36.0, and the third the counterexample:

```
specific-then-summary.lean
  3:5 error: unknown tactic
  2:28 error: unsolved goals <- the declaration's summary, printed second
  1:20 error: unsolved goals
summary-first.lean
  2:28 error: unsolved goals <- the summary is the first error raised
  4:2 error: Type mismatch
nested-siblings.lean
  5:5 error: unknown tactic <- a later line's parse-phase error, printed first
  2:20 error: unsolved goals <- the earlier block's summary, printed second
  4:29 error: unsolved goals
  1:20 error: unsolved goals
```

The three rules this record compares are `printed` (the causal rule), `earliest`
(374's rule), and `specific` (drop declaration-pinned summaries when another header
exists — the half-correction this record supersedes). `specific` and `printed` agree on
all but 21 cued-false and 41 map rows, and every one of those is a row where the
summary is the *first printed* header, so the substitute is downstream. That is why the
correct rule is the simpler one.

## The corrected read

**Census (374's population: 693 known cued-false failures).** Under `printed`, 83.1%
of known failures die first at elaboration and 16.2% at a goal; under the earliest
rule the split was 64.5% / 32.2%.

| rule | type | unknown | syntax | goals | timeout |
| --- | ---: | ---: | ---: | ---: | ---: |
| `printed` (causal) | 383 (55.3%) | 99 (14.3%) | 94 (13.6%) | 112 (16.2%) | 5 (0.7%) |
| `earliest` (withdrawn) | 285 (41.1%) | 68 (9.8%) | 94 (13.6%) | 223 (32.2%) | 23 (3.3%) |

The two other arms move the same way: the plain-false arm reads 70 of 346 goal failures
(20.2%, earliest 125/346 = 36.1%) and the audited-true guard 94 of 335 (28.1%, earliest
134/335 = 40.0%). The negation channel's low recall is more a formalisation limit than
the earlier rule said.

**378's statement read (the same 50 never-refuted statements).** Under `printed`, 32 of
the 50 had at least one check that reached a goal, not 49; those 76 goal-reaching checks
verified none, and 18 statements had a check past 20% of the proof. The exact one-sided
95% upper bound on the per-check verification rate is 3.87% (earliest: 1.67% on 178
checks; `specific`: 4.72% on 62), and on the per-statement rate 8.94% (earliest 5.93%;
`specific` 10.50%). Zero of the 76 verified; the bound is the statement.

**The 386 map population (1,819 included failures).** Under `printed` the class mix is
tactic-failed 1,170 (64.3%), unsolved-goals 258 (14.2%), type-mismatch 144 (7.9%),
unknown-name 60 (3.3%), other 187 (10.3%). Under the map's own earliest rule it was
813 / 671 / 133 / 44 / 158: that rule breaks a tie on position by message text, not print
order, so it differs from this module's `pick` on ten tied rows. **423 of the 1,819 aligned
lines move** (429 header positions; 6 move only within a line) and **430 change class**, 364
of them unsolved-goals -> tactic-failed. Rebuilding the map on the corrected line was the follow-up (
AMENDMENT-2), not part of this read.

The picker changes the populations too, not only the positions: on the 693 cued-false rows 137
were refused by the old picker and are accepted by the new one, and 130 keep a row but move
line (426 are unchanged). The 359/360/363 reads inherit both changes (status bullet below).

## What it changes

- The merged census (374) and formalisation-tax (378) numbers on `main` are the
  withdrawn earliest rule's; both pages carry a dated correction pointing here.
- The map and its figure were rebuilt on the printed rule (AMENDMENT-2);
  the map's per-class cells (386c, 386d), the refused-line analysis (386e) and
  the within-attempt read (386g) were re-derived on that rule.
- The localisation reads (359, 360, 363) were re-derived on the corrected rule
 and the attention population (386b) rebuilt in the step
  hidden-state read (361) was re-extracted on it, and its corrected read is
  CONFIRMED at 0.612 against a 0.560 token baseline, though level with proof
  length alone ([361](../361-step-states/README.md)). Their saved extractions
  are not wrong as *measurements*, but the positions they read before the
  correction are the earliest rule's for the moved rows.
- The root fix is `leansignal/analysis/error_localisation.py`'s `first_error_line`
  (first printed header) and `refutation_census.classify`; both carry self-tests with
  the two fixture cases. Every dependent read inherits the correction.

## What it does not do

- It does not rebuild the map, the figure or the localisation reads; those are separate
  records.
- It does not re-verify a draw, read a token signal, or declare a threshold, decision
  rule or usability bar.
- It does not claim every downstream read's *qualitative* conclusion flips: the map's
  refused-tactic mark is measured on lines that are already the specific error for most
  rows; what changes is the class composition and the 429 moved alignments, which the
  rebuild measures.

## Compute

CPU only on the login node: one `run` 24 s wall / 17 s user (the three arms, the
statement read and the map population), `check` the same; the two Lean fixtures were
run by hand (`lean --version` 4.36.0) and are not part of the analysis. No GPU, no Lean
verification of saved draws, no model or API call. Storage: `analysis.json`
about 7 KB; the saved banks are read in place.

**Related:** 374, 378, 386.
