# 386c AMENDMENT: the class split on the first-printed line

**2026-11-26 21:40 SGT.** The record was read on the withdrawn earliest-position alignment. Its
class was the header at the smallest `(line, column)`, deliberately the same header `386`'s
old aligner took, and its population was the frozen 1,819-failure map. 379 corrected the
Lean error picker to the first **printed** header (a nested `have ... := by` body's specific
error is printed before the `unsolved goals` summary pinned at the declaration's `:= by`),
and rebuilt the map on it: 1,969 failures, 3,579 plants, 423 lines moved, 150 failures
enter and none is lost. On the corrected map the header at the aligned line is the first
printed one, so the earliest-position class no longer names the line whose tokens the read
takes. The class changes follow (counted over the withdrawn 1,819 rows): 430 rows change
class, 364 of them out of `unsolved-goals` into `tactic-failed` (413 rows leave
`unsolved-goals` in all), at the body tactic Lean printed first. This
amendment re-derives the read on the corrected pairs and token table, with the class
convention selected by the table's own map (the withdrawn table keeps the earliest-position
class; the corrected table reads the first printed header). No guard was weakened: the table
sha256, the pairs' canonical digest, the pinned population and the class-count sum are all
checked as before, and both conventions are still written for whichever map the table carries.

## Old -> corrected, headline cells

95% theorem-clustered intervals in the README and `class-gap.csv`. Banks are Goedel valid /
Goedel sealed / DeepSeek valid / DeepSeek sealed; a gap is the paired failure-minus-plants
`logprob` in nats (negative = the failure is less confident).

| cell | withdrawn | corrected |
| --- | ---: | ---: |
| matched failures | 1,819 | 1,969 |
| plants | 3,320 | 3,579 |
| `tactic-failed` failures | 813 | 1,234 |
| `unsolved-goals` failures | 671 | 268 |
| at line, `tactic-failed` | -0.146 / -0.109 / -0.102 / -0.055 | -0.134 / -0.101 / -0.096 / -0.095 |
| at line, `unsolved-goals` | +0.011 / +0.021 / +0.016 / +0.024 | +0.005 / +0.010 / +0.018 / +0.021 |
| next line, `tactic-failed` | -0.033 / -0.058 / -0.012 / +0.009 | +0.001 / -0.026 / +0.026 / +0.029 |
| next line, `unsolved-goals` | -0.268 / -0.051 / -0.227 / -0.167 | -0.261 / -0.009 / -0.114 / -0.095 |
| before line, `tactic-failed` | -0.020 / -0.021 / -0.001 / -0.029 | -0.032 / -0.029 / -0.012 / -0.032 |

## Why the correction was needed

- **The class must name the aligned line.** Under the withdrawn rule those 364 rows were
  classed by the `unsolved goals` summary pinned at the declaration's `:= by`, while the
  corrected line whose tokens the read takes is the body tactic Lean printed first. The
  corrected read removes that mismatch; it is the same defect 379 fixed at the root.
- **The first mode survives and evens out.** The refused-tactic line gap is now 0.095-0.134
  nats on all four banks and every interval excludes zero (before: 0.055-0.146, with DeepSeek
  sealed at -0.055). The class also holds more of the population: 1,234 failures, 63%.
- **The second mode weakens.** The unfinished-proof next-line dip is still negative on all
  four banks in point estimate, but only Goedel valid (-0.261, -0.511 to -0.052)
  excludes zero; Goedel sealed is -0.009 and the two DeepSeek banks' intervals include zero.
  The next-line entropy gap is positive on all four banks (+0.080 to +0.253) and only Goedel
  valid excludes zero. The old second mode was partly the moved rows read one line late: their
  old `unsolved-goals` next line was often the body tactic that the corrected rule now reads
  *as the line*, where the mark is at-line. What remains is a smaller summary-first subset
  (268 failures, 14%) with a negative point estimate and a mostly unresolved interval. That
  is a genuine weakening, not a reversal of the at-line split.
- **The line is no longer strictly local.** The 20 tokens before the corrected line are
  slightly negative on all four banks (-0.012 to -0.032, three intervals exclude zero), where
  the old read had -0.001 to -0.029 with three intervals excluding zero. The at-line gap remains
  three to ten times larger than the before window, but "the before window is flat" is no
  longer the right description; the README says so.

## Re-run

```bash
python3 -m leansignal.analysis.failure_class_gap --self-test
python3 -m leansignal.analysis.failure_class_gap run \
  --pairs work/leansignal-380/data/pairs.json \
  --table work/leansignal-386-printed/token-table.csv \
  --record experiments/386c-class-gap
python3 -m leansignal.analysis.failure_class_gap check --record experiments/386c-class-gap
```

The old table path still reproduces the withdrawn `class-gap.csv` byte for byte; the
`observations.json` differs only in its rewritten definition sentence and its own module hash.

## Compute

CPU only on the login node: one read, 2 m 25 s wall (bank token means dominated), no GPU, Lean,
generation, model or API call.
