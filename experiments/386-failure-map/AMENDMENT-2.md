# 386 AMENDMENT-2: the map is rebuilt on the first-printed error line

**2026-11-26 21:00 SGT.** The frozen map aligned every failed attempt on `first_error_line`,
which took the error header with the smallest `(line, column)`. That rule reads the
consequence. When a nested `have h : P := by` body fails, Lean prints the specific error
inside the body first and an `unsolved goals` summary pinned at the declaration's `:= by`
after it, earlier in source. The root fix is (the first Lean error is the first
**printed** header; Lean 4.36 fixtures in `experiments/379-error-order/`). This amendment
rebuilds the map's pairs, freeze, token table and figure on the corrected rule; the old
`pairs.json`, `freeze.json`, `map.json` and figure are kept and remain reproduced from the
commit that cites them.

## What the rebuild found

| | withdrawn rule | corrected rule |
| --- | ---: | ---: |
| matched failures | 1,819 | 1,969 |
| plants | 3,320 | 3,579 |
| pairs digest | `1e47ffaa…` | `6f0b673e…` |
| per bank (Goedel sealed / DeepSeek sealed / Goedel valid / DeepSeek valid), failures | 593/469/393/364 | 635/533/416/385 |

The stage-1 control (`python3 -m leansignal.analysis.map_realign fidelity`,
`fidelity.json`) compares the two pair maps row by row: **1,396 rows keep the same rule line and are byte-identical** (target token, line rank,
relative position, length); **423 rows keep their failure but move to a different line**
(429 header positions; the 6 same-line ones move only within the line); **no
row is lost**; **150 failures enter** that the earliest rule refused. In 135 of them the
statement-line header the withdrawn rule picked was not the body error Lean printed first: 114
are `(deterministic) timeout ... maximum number of heartbeats` headers pinned at the theorem's
`:= by`, 20 are `unsolved goals` summaries at that line, and 1 is a maximum-recursion-depth
header in the statement; the other 15 entered because their earlier target failed the raw-line
grid or sibling test and the moved line passes it. `fidelity.json` carries the split
(`gained_statement_header`). No row disagrees between the two maps where both rules read the
same header line.

The class labels move with the alignment. The old map's own rule (`failure_class_gap.class_of`,
smallest `(line, column, text)`, so a position tie is broken by message text) reads on its 1,819
rows `tactic-failed` 813 / `unsolved-goals` 671 / `type-mismatch` 133 / `unknown-name` 44 /
`other` 158; the first-printed mix on the same rows is 1,170 / 258 / 144 / 60 / 187, so 430 rows
change class. That count decomposes into 414 line moves, 6 same-line column moves and 10
same-position text-tie flips (`class_changes` in `fidelity.json`); the same control also reports
the position tie left in print order (809 / 671 / 133 / 51 / 155, 420 changes: 414 line moves
and 6 column moves), which is not the
map's rule and is kept only so the two baselines cannot be confused. Over the rebuilt 1,969-row
population the printed mix is 1,234 / 268 / 147 / 61 / 249 (and 10 `parse`). 413 old rows leave
`unsolved-goals`, 364 of them for `tactic-failed`.

## What this changes in the read

The qualitative story survives and sharpens. On all four banks the failures are still less
confident at the line than their plants: the `logprob` gap is now 0.078-0.103 nats (the old
alignment read 0.026-0.078: -0.078/-0.057/-0.057/-0.025), `entropy` and
`mass_above` point the same way, and the top-k margin proxy that was level on DeepSeek-sealed
now points with the others. The failure curve is still lowest at +3 (the next proof line's
first substantive token), but the plants dip there too: the failure/plant gap at +3 is
0.002-0.021 nats on all four banks, so the post-line dip is shared and the **at-line gap is
the localisation**. The old alignment attributed part of the plant's own post-line dip to the
failure.

## Follow-ups on the corrected population

The four follow-up reads ([386c](../386c-class-gap/README.md),
[386d](../386d-line-shape/README.md), [386e](../386e-choice-mark/README.md),
[386g](../386g-within/README.md)) were re-derived on the corrected pairs and token table in
and their pages carry the corrected
numbers. The population scope ([386f](../386f-scope/README.md)) still reads the withdrawn
1,819-row population, as its page states. The corrected pairs and token table are frozen here
(`freeze-printed.json`, `pairs.json` under `work/leansignal-386/data-printed`,
table under `work/leansignal-386-printed/token-table.csv`).

## Re-run

- Pairs: `python3 -m leansignal.analysis.map_realign pairs --data work/leansignal-386/data-printed`, 1 m 39 s
  CPU / 844 MB peak.
- Freeze: `python3 -m leansignal.analysis.map_realign freeze --data …/data-printed --out
  experiments/386-failure-map/freeze-printed.json` (`6f0b673e…` pairs, 2,897 feature files).
- Table: `python3 -m leansignal.analysis.failure_map map-tokens --data …/data-printed --run
  work/leansignal-386-printed --record …/record --freeze
  experiments/386-failure-map/freeze-printed.json`, 365,327 rows, 62.9 MB, under 2 min CPU.
- Figure: `plot_map.py` in the study container, from the corrected `figure-data.csv`.
- Fidelity: `python3 -m leansignal.analysis.map_realign fidelity --data …/data-printed --frozen
  work/leansignal-386/data/pairs.json --out …/fidelity.json`.

## Compute

- CPU only on the login node: pairs 1 m 39 s, freeze about 1 min, table under 2 min, figure
  under 1 min in the study container; no GPU, Lean, generation, model or API call.
- The full token table (62.9 MB) stays outside Git; the full fidelity row list (166 KB) is
  tracked, and the record keeps `figure-data.csv` (188 KB) and `map.json` (9 KB).
