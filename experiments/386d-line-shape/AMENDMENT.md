# 386d AMENDMENT: the shape split on the first-printed line

**2026-11-26 21:40 SGT.** The record was read on the withdrawn earliest-position alignment:
the targeting line was the error header at the smallest `(line, column)`, the class was that
header's text, shape and first word came from that line's bytes, and the population was the
old 1,819-failure map. 379 corrected the picker to the first **printed** header (a nested
`have ... := by` body's specific error is printed before the `unsolved goals` summary pinned
at the declaration's `:= by`) and 386 rebuilt the map: 1,969 failures, 3,579 plants, 423
lines moved, 150 failures enter, none lost. On the corrected map the aligned line is the body
tactic Lean printed first, not the declaration-pinned summary, so both the population and the
kind of line the shape split sees change: 364 rows leave `unsolved-goals` for
`tactic-failed`, and their new line is a flat body tactic rather than a block opener. This
amendment re-derives the read on the corrected pairs and token table; the class convention
follows the table's own map (earliest source position for the withdrawn table, first printed
for the corrected one). Every guard is kept: table sha256, pairs canonical digest, pinned
population, the 5,548-instance line-span/text cross-check, and the three-level cell counts.

## Old -> corrected, headline cells

95% theorem-clustered intervals and full counts are in `shape.csv`. Banks are Goedel valid /
Goedel sealed / DeepSeek valid / DeepSeek sealed; `logprob` in nats, negative = the failure is
less confident. "Same-shape" keeps only plants whose own line has the failure line's shape.

| cell | withdrawn | corrected |
| --- | ---: | ---: |
| matched failures / plants | 1,819 / 3,320 | 1,969 / 3,579 |
| `tactic-failed` block-opener share | 2.5 / 4.5 / 1.8 / 0.9% | 1.3 / 4.1 / 2.3 / 4.2% |
| `unsolved-goals` block-opener share | 74 / 80 / 75 / 87% | 75 / 72 / 64 / 82% |
| `tactic-failed`, flat, at line | -0.149 / -0.116 / -0.098 / -0.054 | -0.134 / -0.107 / -0.095 / -0.097 |
| same shape, at line | -0.124 / -0.106 / -0.093 / -0.045 (n=133/212/136/178) | -0.115 / -0.101 / -0.081 / -0.083 (n=189/310/202/286) |
| `unsolved-goals`, block, at line | +0.012 / +0.017 / +0.016 / +0.022 | +0.017 / +0.012 / +0.013 / +0.028 |
| `unsolved-goals`, block, at +3 | -0.347 / -0.152 / -0.227 / -0.179 | -0.299 / -0.122 / -0.094 / -0.065 |
| same shape, at +3 | -0.333 / -0.111 / -0.125 / -0.147 (n=63/103/38/89) | -0.231 / -0.143 / -0.151 / -0.130 (n=26/45/10/29) |
| `tactic-failed`, flat, before | -0.018 / -0.022 / -0.001 / -0.029 | -0.031 / -0.030 / -0.012 / -0.035 |

## Why the correction was needed

- **The line kind moved with the alignment.** The old `unsolved-goals` failure line was often
  the `have ... := by` opener whose summary Lean printed last; the corrected line is the
  refused tactic inside the body. So `tactic-failed` now contains 1,234 failures, almost all
  flat refused lines (96-99%), and `unsolved-goals` is the smaller summary-first subset
  (268 failures). The old shape table described the wrong line for those 364 rows.
- **The at-line finding survives and is cleaner.** A refused flat line is marked at the line
  on all four banks (-0.095 to -0.134, every interval excludes zero) and the same-shape plant
  control keeps it on all four (-0.081 to -0.115). The old DeepSeek-sealed cell was -0.054; it
  is now -0.097.
- **The block-opener +3 finding weakens.** All four corrected point estimates are negative
  (-0.065 to -0.299), but only Goedel valid ([-0.617, -0.038]) and Goedel sealed ([-0.252,
  -0.016]) exclude zero; the two DeepSeek intervals include it. Under the same-shape control
  the n drops to 26/45/10/29 and only Goedel sealed excludes zero (old: two of four). The
  record's old claim that the opener's mark is "one line later" is now a point estimate with
  one resolvable bank at 95%, not a four-bank pattern.
- **The line is not strictly local.** The before window of a refused flat line is -0.012 to
  -0.031, and three intervals exclude zero (old: -0.001 to -0.029, three excluded). The at-line
  gap is still 3-10x the before gap, but the README no longer calls the before window flat.

## Re-run

```bash
python3 -m leansignal.analysis.failure_line_shape --self-test
python3 -m leansignal.analysis.failure_line_shape run \
  --table work/leansignal-386-printed/token-table.csv \
  --pairs work/leansignal-380/data/pairs.json \
  --record experiments/386d-line-shape
python3 -m leansignal.analysis.failure_line_shape check --record experiments/386d-line-shape
```

The old table and pairs still reproduce the withdrawn `shape.csv` byte for byte; `shape.json`
differs only in its rewritten definition sentence.

## Compute

CPU only on the login node: one pass over the 62,941,774-byte table, 5,548 line-span
decodings, 45 level/window/signal cells over four banks and 2,000-replicate bootstraps:
3 m 34 s wall, 3 m 18 s user, 4 s system (concurrent with other CPU reads). No GPU, Lean,
generation, model or API call.
