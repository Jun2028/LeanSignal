# 386c: the failure-line mark splits by what Lean rejects

**Status: exploratory, descriptive, read on the corrected first-printed alignment
(old values in [AMENDMENT](AMENDMENT.md)).
No threshold, usability bar or verdict is declared.** The read asks whether the
failure-minus-plant gap depends on what Lean's error says: at the aligned line it does, and the
two main classes carry it at different positions — but the second mode is weaker than the
withdrawn alignment made it look.

## What it shows

386 aligned both provers' saved token signals on the line Lean rejects and found failing
attempts less confident there than a matched passing sibling ("plant"), pooled over every
failure. This read splits the map's 1,969 failures by the class of the `error:` header at the
**line the map reads**, in the six-class vocabulary of
[360](../360-error-localisation-strata/README.md):

- **`tactic-failed`** — Lean refuses a tactic step (`linarith failed…`, `simp made no
  progress`, …). 231-393 failures per bank, 1,234 in all (63%).
- **`unsolved-goals`** — the tactic block closes with goals still open. 42-103 per bank, 268
  in all (14%).
- `type-mismatch` 147, `unknown-name` 61, `parse` 10, `other` 249.

The class is the first header Lean **printed**, because that is the header 379 and 386 align on.
Under the withdrawn earliest-position rule the same table would class the 364 rows that move
from `unsolved-goals` to `tactic-failed` by the `unsolved goals` summary pinned at their
declaration — not by the body line whose tokens are read — so the class convention follows the
table's own map and both are in `class-gap.csv`.

The gap is in nats: the failure's mean log-probability minus its up-to-two plants' mean,
averaged over failures; **negative** means the failing attempt is less confident. The line's
own tokens:

| bank | `tactic-failed` line gap (95% CI) | `unsolved-goals` line gap (95% CI) |
| --- | --- | --- |
| Goedel valid | **-0.134** (-0.180 to -0.090), n=231 | +0.005 (-0.022 to +0.031), n=56 |
| Goedel sealed | **-0.101** (-0.125 to -0.078), n=393 | +0.010 (-0.016 to +0.036), n=103 |
| DeepSeek valid | **-0.096** (-0.136 to -0.059), n=257 | **+0.018** (+0.002 to +0.035), n=42 |
| DeepSeek sealed | **-0.095** (-0.129 to -0.066), n=353 | **+0.021** (+0.001 to +0.040), n=67 |

At the **first substantive token of the next line** (the map's +3 excursion) the old split
does not hold up:

| bank | `tactic-failed` next-line gap (95% CI) | `unsolved-goals` next-line gap (95% CI) |
| --- | --- | --- |
| Goedel valid | +0.001 (-0.081 to +0.085) | **-0.261** (-0.511 to -0.052) |
| Goedel sealed | -0.026 (-0.095 to +0.038) | -0.009 (-0.116 to +0.087) |
| DeepSeek valid | +0.026 (-0.065 to +0.112) | -0.114 (-0.309 to +0.053) |
| DeepSeek sealed | +0.029 (-0.038 to +0.091) | -0.095 (-0.254 to +0.061) |

Only one of the four `unsolved-goals` next-line cells excludes zero. The point estimate is still
negative on all four banks, so this is a weakening, not a clean reversal: the old second mode
(-0.268 / -0.051 / -0.227 / -0.167, three intervals excluding zero) was partly the moved rows
read one line late. Their old `unsolved-goals` next line was often the body tactic that the
corrected rule now reads *as the line*, where the mark is at-line. What remains is the smaller
summary-first subset.

**The two modes now.** A refused tactic step is marked *on the step*: 0.095-0.134 nats below a
passing sibling's matched line, on all four banks, both provers. A proof that ends with goals
open is **not** marked at its line (the small positive gaps mean it is, if anything, slightly
more confident there); its next line carries a negative point estimate on all four banks, but
only Goedel valid resolves it at 95%. The second mark is now a candidate, not an established
second mode.

## The second signal agrees where it can

Entropy is the map's other signal, and higher entropy is lower confidence. At the line,
`tactic-failed` gaps are **+0.117, +0.097, +0.084, +0.083** (all four intervals above zero),
while `unsolved-goals` gaps are **-0.003, -0.022, -0.018, -0.024** (lower entropy, i.e. more
confidence; two intervals below zero). At the next line's first token, `unsolved-goals`
gaps are +0.080 to +0.253 (only Goedel valid excludes zero) and `tactic-failed` gaps run -0.021
to +0.040, with every interval through zero. Entropy is a property of the whole distribution,
not of the token written, so the next-line entropy arm is not exposed to the token-rarity
control; the distribution is broader there on all four banks, resolvably on one.

## What the split is not

- **Not purely local.** The 20 tokens *before* the corrected line are -0.032 / -0.029 / -0.012
  / -0.032 on `tactic-failed` (three intervals exclude zero) and -0.005 to +0.017 on
  `unsolved-goals`. That is much smaller than the at-line gap, but it is not zero: part of the
  failure-minus-plant difference is already present before the refused tactic.
- **Not token rarity at the line.** The `logprob_norm` arm subtracts each token's bank-level
  mean log-probability (the 363 control) before the window mean. It keeps the at-line
  `tactic-failed` gap at -0.086 to -0.118 on all four banks; the small positive
  `unsolved-goals` at-line gaps fall to -0.012 to +0.015, i.e. no clear sign. At the next line
  it keeps `unsolved-goals` at -0.214 (Goedel valid) and removes it on the other three.
- **Not one classification convention.** The earliest-position arm is still reported, now over
  the corrected population. It mislabels the moved rows by construction: its `unsolved-goals`
  class shows a *negative* at-line gap (-0.041 to -0.114) because those rows' aligned lines are
  refused body tactics. Both arms are in `class-gap.csv`; only the arm matching the map's own
  alignment is the read.
- **Not a global attempt-level difference.** `tactic-failed` at line is 0.095-0.134 nats while
  the same class's before window is 0.012-0.032; the mark is concentrated at the line.

## Population, class counts and files

The population is the corrected frozen 386 pair map: 1,969 failing attempts with at least one
plant, 3,579 plants, 2,897 unique attempts, four miniF2F banks, both provers, valid and sealed
kept separate. No sample is added or dropped. Classes at the first printed header:

| bank | `tactic-failed` | `unsolved-goals` | `type-mismatch` | `unknown-name` | `parse` | `other` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Goedel valid | 231 | 56 | 54 | 22 | 2 | 51 |
| Goedel sealed | 393 | 103 | 47 | 18 | 5 | 69 |
| DeepSeek valid | 257 | 42 | 21 | 15 | 1 | 49 |
| DeepSeek sealed | 353 | 67 | 25 | 6 | 2 | 80 |

Small classes are reported with their n and are not used to support a pattern. The withdrawn
alignment read 1,819 failures and 813 / 671 `tactic-failed` / `unsolved-goals`; Git and
[AMENDMENT](AMENDMENT.md) keep those numbers.

**Files.** `class-gap.csv` has one row per convention, bank, class, window (`line`, `after3`,
`next`, `before`), signal (`logprob`, `entropy`, `logprob_norm`) with n, theorem count, the
failure and plant means, the gap and its interval. `observations.json` holds the definition,
both class counts, and the same cells. The module is
`leansignal/analysis/failure_class_gap.py`; the design is [PLAN.md](PLAN.md) and the frozen
inputs are the corrected map's `pairs.json` and `token-table.csv`, whose digests the table's
own meta is checked against before the read.

## What it does not cover

- The 3,069 failures (58.0%) on never-solved theorems: none has a passing sibling, so this
  paired read cannot reach them; 386g reads the 2,420 of them the corrected rule aligns.
- Attention (386b) and the hidden-state shift (386's queued join): this read uses two of the
  map's four saved token signals (`logprob` and `entropy`).
- Causality or a mechanism: the classes are observed, not assigned; no position is intervened
  on, and the two classes differ in more than their Lean message.
- A repairable localisation: 359/360's usable-locator bar is not revisited and no class is
  turned into an action.

## Compute

CPU only on the login node, one read: loading the corrected pairs and token table
(hash-checked), the four banks' verification messages and generation rows, and 363's
bank-level token means (about 40 s per bank, dominated by the saved-array reads). The read
itself (2,897 attempts, 528 cells, 2,000-replicate theorem-clustered bootstraps) took
**2 m 25 s wall, 1 m 28 s user, 9 s system**. No GPU, Lean call, model call or API.

**Plan:** [PLAN.md](PLAN.md) **Table:** [class-gap.csv](class-gap.csv) **Read:**
[observations.json](observations.json) **Module:** `leansignal/analysis/failure_class_gap.py`
