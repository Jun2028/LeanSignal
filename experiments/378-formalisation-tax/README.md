# 378: is the formalisation tax a wall or a tax on the refutation search?

**A TAX, NOT A WALL.** 374 read the failed checks of the frozen 323 refutation arm and found
83.1% of them dying first at elaboration, before Lean judges a goal, which invites the reading
that the disproof search mostly never starts. In the unit the recall is reported in — the
statement — that reading is not what the rows show. **32 of the 50 statements never refuted had at
least one check whose first error was at a goal**, 18 of them at least one that got past a fifth of
the proof, and **all 76 of those goal-reaching checks failed**: no verified disproof in a population
whose rate is at most **3.87% per check** (exact 95% one-sided) or **8.94% per statement** (0 of
32). The certificates come from the other ten statements, where 43 of 79 goal-reaching checks
verified (54.4%). So the elaboration share is a per-check cost — 7.8 checks per goal-reaching check
on the never-refuted statements — not a statement-level barrier between the prover and search.

| group | statements | draws | known failures | first elaboration | goal-reaching checks | verified | verified per goal-reaching check |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| refuted | 10 | 160 | 98 | 63.3% | 79 | 43 | **54.4%** (43.5-65.0) |
| never refuted | 50 | 800 | 595 | 86.4% | 76 | 0 | **0** (≤3.87% per check, ≤8.94% per statement) |
| whole arm | 60 | 960 | 693 | 83.1% | 155 | 43 | 27.7% (21.3-35.3) |

A *goal-reaching check* is a check Lean returned a verdict on whose first error is at a goal, or
one that verified: the 43 verified draws reached their goals too. The 693 *classified failures*
exclude the 224 draws whose first error is not usable: 153 truncated at the generation cap, 66
whose saved message is the verifier's 4,000-character tail (Lean did return a verdict and 64 of the
66 tails still carry an error header, but the first one may be outside the cut), and 5 silent.
With that denominator the elaboration and goal shares match 374's. The group split is the
verification outcome itself, so the two success rates are not a test of a difference; they locate
the recall.

Statement-level counts, primary arm:

- **Goal reach per never-refuted statement.** 32 of 50 had ≥1 goal-reaching check; 18 had one past
  20% of the proof (32 checks), 10 past half (15 checks). Median 1 goal-reaching check per
  statement, mean 1.5, out of 16. The 18 statements with no goal-reaching check spent every check
  on elaboration, truncation, silence, a timeout or a message cut at the 4,000-character cap.
- **The tax.** Across the whole arm, 736 checks carry a verdict and 155 reach a goal: 4.7 checks
  per goal-reaching check. On the never-refuted statements it is 7.8 (595 known failures over 76
  goal-reaching checks, plus the zero verified).
- **Where the recall lives.** All 43 verified checks come from ten statements; the other 50 carry
  76 goal-reaching checks and none. The never-refuted statements also reach a goal less often per
  draw (9.5% of their 800 draws) than the refuted ones (49.4% of 160).

Controls, same reading rule. The cue-free replicate (8 checks per statement) has 29 of its 51
never-refuted statements with a goal-reaching check and 0 verified in 50 goal-reaching checks
(≤5.8%). The guard — the 60 audited-true statements asked for their negation, 8 checks each — has
35 of 60 statements with a goal-reaching check and 0 verified in 94 (≤3.1%); zero is what its
soundness reading expects, and the point of quoting it is that reaching a goal is a property of
the prover's script, not of a false statement.

## Why this read

374's closing line is a hypothesis for the next arm: "with 83% first elaboration and 16% first
goal failure, the form of the negation attempt (a state-the-witness decomposition, or a
syntax/type repair step) and a stronger search are both first-order levers." The critic's 22nd pass
 leaned on the same inference to place a repair or witness-form arm before the queued cost
routers. Both move from a per-check share to a per-statement claim, and the per-statement rows do
not support it: at 16 checks the tax almost never stops the search from starting. What it does is
cut the number of verdict checks that can search to about a fifth (155 of 736), and on the
statements that were never refuted those checks fail anyway.

The consequence is a narrower next cell, not a decision rule. For the 18 statements that already had
a goal-reaching check past a fifth of the proof, a form or repair arm's expected certificates are
that subset's own rate applied to however many checks it repairs, *if* a repaired check behaves like
the goal-reaching checks the statement already produced; on the observed rows that estimate is zero.
The subset carries 32 goal-reaching checks past the cut, so the zero bounds the per-check rate at
8.9% (exact 95% one-sided) there; over all 50 never-refuted statements the same zero over 76 checks
gives 3.9%. For the 14 statements whose goal-reaching checks were all shallow (reach ≤0.2) and the
18 with no goal-reaching check, the lever is untested: nothing here says a repaired attempt would
look like the shallow ones or start reaching goals where none did.
The 0.2 and 0.5 cuts are post hoc descriptive choices, reported together, not a pre-registered bar.

## Population and reading rule

The three run directories are 323's frozen banks and generations, outside Git at
`work/leansignal-323/` (`cued-false` for the primary, `plain-false` for the cue-free arm, `cued-true` for
the guard). Every draw's status and error class come from
`leansignal.analysis.refutation_census.load_arm`, which now also returns the per-draw rows, so the
class split here is byte-identical to 374's; `reach` comes from
`leansignal.analysis.refutation_reach.reach_of`. No draw is re-verified, no model, GPU or Lean call
is made. The read is exploratory and comes after the primary: it changes no count in 323 and no
record's verdict.

Limits. The refuted/never-refuted split is the outcome, so the two success rates describe where the
certificates are, not what causes them. A goal-reaching check that fails may be a tactic failing on
the main goal within a line or two — reach is the severity cut for exactly that reason — and a reach
is a first-error position, not a distance to a counterexample (372). The exact bound assumes
independent checks while checks are clustered by statement, which is why the statement-level bound
is quoted beside it. One 8B prover, one bank of 60 audited-false ProofNet# statements.

**Module:** `leansignal/analysis/formalisation_tax.py` — `run --out F`, `check F`, `--self-test`.
**Result:** [analysis.json](analysis.json) (regenerable; `check` fails if it moves).

Related: 374 (the per-check census), 372 (reach and where the recall concentrates) (the
critic's reading this record tests).

## Compute

CPU only: no GPU reservation, no Lean verification, no generation, no API or model call. 1,920 saved
draws (1,920 verifier rows and 1,920 generation rows) are re-read in about 20 seconds of wall time on
the login node; storage
is this page and `analysis.json` (60 statements plus the three arms, under 100 KiB). The generation
that produced the draws is priced in 323.
