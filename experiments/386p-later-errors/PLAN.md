# 386p plan: does the dip repeat at Lean's later error lines?

**Status: pre-registration, written before any weight is read.** CPU only over the saved 359/365
per-token arrays; nothing is generated, verified or trained. No threshold, usability bar or verdict
is declared.

## Question

The [386](../386-failure-map/README.md) map and [390](../390-own-lines/README.md) read the model's
per-token probability at the **first** error Lean prints; a failed attempt's messages usually report
more than one. If the distribution dips at every line Lean refuses, the mark is a **per-line
response**; if it dips only at the first, that error is a **one-off derailment** and the later ones
are downstream. This read separates the two inside one attempt. It needs no passing sibling, so it
reaches the never-solved majority: 2,837 of the 5,289 failed attempts report two distinct error
sites.

## Population

The four 144 banks (`goedel-minif2f`, `goedel-minif2f-test`, `deepseek-minif2f`,
`deepseek-minif2f-test`). An attempt is one loaded failed attempt (finish `stop`, restorable code
whose sha256 matches the verifier row, not passed). It enters if its saved `messages` are
untruncated (< 3,990 characters, the cap rule); the first header Lean printed is inside the proof
body (after `:= by`, `lemma_extract.theorem_header_end`), as in the map, a statement error not being
read; its headers form at least **two distinct error sites**, a site being a maximal cluster of
headers whose code lines lie within 2 of each other (so sites are at least 3 code lines apart) and
named by its first-printed header, with the first site's line asserted equal to
`error_localisation.first_error_line`; and every site maps to a non-empty token span of a complete
saved `logprob` array (length equal to the attempt's token count) in `failure_map.line_records`'
grid.

The population phase reads **no signal value** (only each array's length) and writes the sites,
words, reference sets and controls. Realised:

| | attempts |
| --- | ---: |
| loaded failed attempts | 5,289 |
| excluded: messages at the 4,000-character cap | 624 |
| excluded: no `Candidate.lean:L:C: error` header | 105 |
| excluded: first header outside the proof body | 5 |
| excluded: one error site | 1,665 |
| excluded: first site unalignable | 30 |
| excluded: fewer than two aligned sites | 23 |
| **eligible** | **2,837** |

| bank | failed | eligible | sites | later sites |
| --- | ---: | ---: | ---: | ---: |
| Goedel valid | 1,051 | 533 | 1,822 | 1,289 |
| Goedel sealed | 1,398 | 714 | 2,539 | 1,825 |
| DeepSeek valid | 1,234 | 701 | 2,247 | 1,546 |
| DeepSeek sealed | 1,606 | 889 | 2,867 | 1,978 |

9,475 sites, 6,638 later. Later by class: `tactic-failed` 2,539, `unsolved-goals` 1,904, `other`
1,588, `type-mismatch` 410, `unknown-name` 187, `parse` 10. First sites: `tactic-failed` 1,741,
`unsolved-goals` 373, `other` 458, `type-mismatch` 172, `unknown-name` 69, `parse` 24. `k` is a
site's print-order index in its attempt.

## Reference rule

`delta` = the mean per-token `logprob` over the site's first-word tokens minus the mean of the same
over its **reference lines**: the attempt's earlier lines that (i) write a byte-identical first
whitespace-delimited word (the 386i window: a token straddling the word's edge is in it), (ii) have
a whole-line token count within 2 tokens of the site's, and (iii) **that Lean reported no error
at**. 390's rule is (i) and (ii) and could rely on "every reference precedes the first printed
error", which cannot hold for later sites; a refused line is not an accepted baseline, so it is
removed here (2,862 otherwise-matching lines). References are never chosen or weighted on a signal
value; a site with no reference has no delta (counted, never imputed). Windows: **word** (primary,
390's) and **line** (secondary).

## Positional control

A position trend could masquerade as a mark, so 390's pseudo-target is reused: the latest reference
within ±2% of the site's position (the 386 plant band) that has a reference set of its own; `D` =
the site's `delta` minus the control's own `delta`, holding position, word and length fixed. If none
lies in the band the **nearest** reference is used and the site is flagged `band=False`; no control
comes from another attempt. The control lines' own deltas are the **accepted-line control** cell.
Realised: 649 first and 901 later primary sites carry a delta, 406 and 636 a control; over all sites
3,298 carry a control, 1,900 band-matched, 1,398 nearest.

## Primary population and pre-registered tests

The primary population is the 1,047 attempts whose **first site is a refused tactic step
(`tactic-failed`)** and that have **a later one**: the class the map's step mark and 390 read.
Pooling classes would mix a marked population with the `unsolved-goals` summaries the map found
unmarked at their line ([386c](../386c-class-gap/README.md)), making "equal" uninterpretable. 1,794
later refused steps; 278 attempts carry a paired delta, 148 a paired control.

Tests, each a mean with a 95% theorem-clustered bootstrap (2,000 replicates, seed **3861**, theorem
= bank + theorem name) and the realised 80% minimum detectable effect (2.8 × clustered standard
error):

1. **F** — the first sites' mean `delta`.
2. **L** — the later sites' mean `delta`.
3. **P** — the mean over attempts of (the first site's `delta` − the mean of its later sites'
   `delta`): negative when the first line is more marked, and paired within the attempt.
4. **A** — the accepted control lines' mean `delta`.
5. **F_D, L_D, P_D** — the same with `D` in place of `delta`.

The word window carries the decision; the line window repeats all four. Sensitivities, declared now:
later sites and paired contrast excluding cascades; per bank; one value per attempt for L.
Descriptive: the `k` cells over all classes and over the primary population, the later-site class
split, the cascade split.

## Cascades

A later site is a **cascade** of an earlier error line if it is the `unsolved goals` header of a
block containing one (`encloses`), lies inside a block whose header Lean flagged (`inside`), or
shares an innermost block below the `:= by` line with an earlier error line (`same-block`);
otherwise **independent** (sharing only the proof's top level is not a cascade: every body line
does). Realised over the 6,638 later sites: 1,433 enclose, 115 inside, 426 same-block, 4,664
independent; 163 of the 1,794 later refused steps are cascades. The classification is syntactic
(Lean's layout indentation), reported, never assumed.

## Decision rule (fixed before the read)

The primary question is whether the first line's `delta` is **below** the later ones (P) or
**equal** to them. On the word window, in this order:

- **all-error-lines** iff `L`'s interval excludes 0 below **and** `P`'s includes 0 — unless
  `L_D`'s excludes 0 **above**, in which case the reading is **not resolved** (a position effect);
- **first-only** iff `P`'s interval excludes 0 below **and** `L`'s includes 0 **and** `F`'s
  excludes 0 below (the mark is reproduced at the first line in this population);
- **not resolved** otherwise, naming the failing condition: no anchor at the first line; both
  marked with the first below the later; equal but no resolvable later dip; or the position veto.

The line window's label is reported beside it; a disagreement is stated, not picked away. No
multiplicity correction: the other cells are descriptive and named as such in advance.

## Power and what would count

Under no local mark `L` and `P` are 0. A per-line response gives `L ≈ F < 0`, `P ≈ 0`; a one-off
derailment `L ≈ 0`, `P = F < 0`; a graded response (both marked, first deeper) `L < 0`, `P < 0`,
which this rule calls **not resolved**. 390's within-attempt mark on refused steps is −0.19 nats
(word; −0.11 line). At 278 paired attempts the paired word cell resolves about 0.12 nats, at 901
later sites the later word cell about 0.07, the line window about half that. A later mark of 390's
size would resolve; one below ~0.07 nats (word) would not — power, not absence. A thin matched
population is reported as such; no null closes a line.

## What this does not cover

Hidden state, entropy and attention (the token distribution only); provers, scales and benchmarks
outside the four banks; sites whose tactic word does not recur earlier in their own proof and sites
without a positional control; whether a reference line was a *useful* step; causality — nothing is
intervened on and the model never sees Lean's answer, so the reading is of the written proof, not of
the model predicting failure; and whether an independent later error is causally downstream of the
first beyond the reported syntactic relations.

## Freeze

[freeze.json](freeze.json) pins this plan, the module, the four banks' generation and verification
inputs, the 2,837 attempts' saved arrays and the population file. `read` refuses a mismatch; `check`
re-runs the frozen read into a temporary folder and compares byte for byte. No design change after
the read; an amendment, if ever needed, is a new dated file and the read repeats from the frozen
revision.