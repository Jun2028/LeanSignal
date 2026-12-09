# 386f: what the map covers — the failures the prover could recover

**Status: descriptive, exploratory, no verdict.** This read re-derives the
[386](../386-failure-map/README.md) map's population from the same four saved banks (withdrawn
alignment; corrected map: [AMENDMENT-2](../386-failure-map/AMENDMENT-2.md)) and asks which
failures it contains. No threshold, usability bar, decision rule or verdict is declared;
no sample is added, dropped or selected on a signal value, and no token signal is read.

## Why this read

The map's headline — a failing attempt is less confident at the line Lean refuses than a matched
passing sibling — is a mean over the 1,819 failed attempts that enter it. An attempt enters only
if the **same theorem** has a passing attempt by the same prover at the same relative position in
the proof (a "plant"). That condition is about whether the prover could solve the theorem at all,
not about the kind of error. This read asks how much of the failure stream the condition selects,
and what the selected failures look like. The map's own population section counts its exclusions
per bank; this record says what they are made of.

## What the read shows

**The map is a map of recoverable failures.** 1,819 of 5,289 failed attempts (34.4%) enter it,
and every one is on a theorem the same prover solved at least once. 3,069 failures (58.0%) sit on
the 203 of 607 theorem rows (33.4%) the prover never solved (593/653/804/1,019 per bank), so no
plant exists: the paired reads — this map and the ones it builds on
([359](../359-error-localisation/README.md), [360](../360-error-localisation-strata/README.md),
[361](../361-step-states/README.md), [365](../365-body-confidence/README.md)) — contain none of
them. Of those 3,069, 2,213 reach the plant check and are counted `no_plant:theorem_never_passed`
(41.8% of the stream); the other 856 are excluded before it (528 messages capped, 190 statement
errors, 81 with no error header, 57 with the error line not in the raw block). Only 111 failures
(2.1%) are lost to the plant's ±2% band. The map's own "no line-matched plant" row (441/828 on the sealed
banks) is 95% solvability, not plant geometry.

| bank | failed attempts | in the map | no plant: never solved (status) | no plant: out of band (status) | no usable first error | error line not in raw block |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Goedel valid | 1,051 | 393 | 393 | 19 | 235 | 11 |
| Goedel sealed | 1,398 | 593 | 390 | 51 | 343 | 21 |
| DeepSeek valid | 1,234 | 364 | 620 | 23 | 204 | 23 |
| DeepSeek sealed | 1,606 | 469 | 810 | 18 | 291 | 18 |
| **pooled** | **5,289** | **1,819** | **2,213** | **111** | **1,073** | **73** |

"Failed attempt" is one the verifier did not pass among the 144 loaded attempts (the run stopped,
a restorable code block, and the verifier's hash matching the restored code). "Theorem row" is a
(bank, theorem) pair: the two provers' banks are counted separately.

**The map's class mix is shifted toward refused tactic steps.** The map's at-line mark sits on
`tactic-failed` lines and is absent on `unsolved-goals` ones ([386c](../386c-class-gap/README.md)).
Among failures whose earliest error header is readable, refused tactic steps are 44.7% of the
map's population but 30.6% of the readable failures on never-solved theorems and 35.0% of the whole
readable stream; proofs that end with goals open are 36.9%, 45.9% and 41.5%. The map's split is
therefore drawn from a population weighted toward the class that carries the mark, and the failures it
cannot see lean toward the class that does not.

| class | in the map (n=1,819) | never-solved, readable (n=2,460) | all readable (n=4,560) |
| --- | ---: | ---: | ---: |
| `tactic-failed` | 44.7% | 30.6% | 35.0% |
| `unsolved-goals` | 36.9% | 45.9% | 41.5% |
| `type-mismatch` | 7.3% | 4.5% | 5.6% |
| `unknown-name` | 2.4% | 1.1% | 1.7% |
| `parse` | 0 | 0.1% | 0.1% |
| `other` | 8.7% | 17.8% | 16.1% |

"Readable" means the saved Lean message is complete — not the verifier's 4,000-character tail —
and carries an `error:` header. The class is the earliest-source-position header in 360's six
classes; the tail cells are reported in `scope.csv` but not interpreted.

**One failure in five has no usable first error.** 1,073 (20.3%): 624 saved messages are refused at the frozen bound
(621 exactly at 4,000 characters, 3 just under it), so the first error may be cut off; 344 name an error at or before the
statement's `:= by`; 105 carry no error header. A plant would not help these; the read cannot
align them even in principle.

**At the theorem unit the map covers 392 of the 607 theorem rows that fail.** 203 never passed,
and 12 passed but no failure of theirs could be paired at a non-empty line within the band
(4 lost to the band, 8 excluded earlier).

## What this does not change

The map's numbers stand for the population they are computed over. What this read fixes is the
sentence they belong to: the at-line dip is a statement about failures on theorems the prover can
solve, weighted toward refused tactic steps — not a statement about the failure stream.

## The design question it names

The 3,069 failures on never-solved theorems have no passing sibling (2,213 of them reach the
plant check), so every paired read is blind to them. A within-attempt read — the refused line
against the same attempt's own before and after windows, which
[386d](../386d-line-shape/README.md) already computes for the included
failures — is the design that could cover them without a plant. It is not run here, and this
record makes no claim about what it would show.

## Population, statuses and guards

Every failed attempt gets exactly one status, naming the first condition that kept it out: `included`;
`no_error_line` (`messages_capped`, `statement_error`, `no_error_header`); `no_raw_line`;
`edge`; `no_arrays`; `no_plant` (`theorem_never_passed`, `no_plant_in_band`). The definition is
in [PLAN.md](PLAN.md) and each cell is in `scope.csv` with its attempt and theorem counts.

The read aborts unless it reproduces the frozen pair map exactly: the included failure set must
equal `pairs.json`'s failure set, every per-bank `yield_` exclusion counter must match, and the statuses
must sum to each bank's failed count. All three guards pass; the pairs digest is
`1e47ffaa…b480573e`. The 5,289 failed attempts exclude 181 attempts that did not stop and 43
whose code or verifier hash did not match — not failures of the proving stream.

`run` takes 1 m 21 s and `check` re-runs the read and compares both files byte for byte.

## Compute

- CPU only on the login node: the read 1 m 21 s wall / 1 m 2 s user / 6 s sys; `check` the same.
  No GPU, Lean, generation, model or API call.
- Storage: `scope.csv` 9 KB and `scope.json` 6 KB tracked; the bank JSON is read in place and
  nothing is written outside Git.

**Plan:** [PLAN.md](PLAN.md) **Tables:** `scope.csv`, `scope.json`
**Module:** `leansignal/analysis/failure_map_scope.py`
