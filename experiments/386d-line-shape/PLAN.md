# 386d plan: is the map's dip about the line, and is it local to it?

**Status: exploratory, descriptive, written after the 386 aggregate read and beside the
`exp/386c-class-gap` class read.** It declares no threshold, usability bar, decision rule or
verdict, adds and drops no sample, and reports every cell it computes.

## Question

386 aligned both provers' saved token signals on the line Lean rejects and reported one
failure-minus-plant gap pooled over every failed attempt. Two things that pooled mean cannot
say:

1. **Which line did Lean name?** On a failed proof Lean's first error points at a line; the
   line's own shape decides what follows it. A line that opens a tactic block (`... := by`,
   `<;>` or `·`) is followed by the block's first tactic; a refuted tactic line (`rw ...`,
   `linarith`) is followed by the next line of the same script. The pooled plant mix averages
   over both kinds of line, so a gap could come entirely from one kind.
2. **Is the gap at the line, or in the attempt?** A failing attempt could simply be less
   confident everywhere. The 20 generated tokens before the line give each attempt a local
   baseline: a gap already there before the line is an attempt-level difference; a gap that
   appears at the line is local to it.

The read also asks whether the gap survives a *same-shape* and *same-word* plant: a plant is
kept only when its own line carries the failure line's label. That is the narrower comparison
the pooled plant mix cannot make, and it is reported with its own (smaller) counts.

## Population and inputs

The frozen 386 pair map, unchanged: 1,819 failing attempts and 3,320 matched plants over
2,743 unique attempts on the four miniF2F banks (Goedel-ProVer-V2-8B and DeepSeek-ProVer-V2-7B,
valid and sealed kept separate). The read consumes the committed tidy table
`work/leansignal-386/token-table.csv` (59,668,834 bytes, sha256
`a0d5813b25e8f4875abe38610e2f96d792cb93218fa1143b89e8fe58983a7c33`), whose sha256 and pairs
digest are verified against its own `token-table-meta.json` before any value is read. No token
array, model, Lean call or GPU is touched.

## Labels

- **Class** — the text of the earliest-source-position `Candidate.lean:L:C: error:` header, the
  same header `first_error_line` selects and 386 aligns on, in 360's six-class vocabulary
  (`tactic-failed`, `unsolved-goals`, `type-mismatch`, `unknown-name`, `parse`, `other`). This
  is not 360's own rule: 360 read the first *printed* header and Lean's message is not in
  source order (374).
- **Shape** — `block` when the targeting line's last whitespace token is `by`, `<;>` or `·`,
  else `flat`.
- **First word** — the line's first whitespace token after stripping `():,`.
- The line text is the bytes of the targeting token span (the tokens after the token containing
  the newline before the line, for the line's own token count). An independent path — the
  rank-th non-empty line of the raw fenced block, `386`'s own line-grid order — must agree on
  its stripped text for every one of the 5,139 role instances or `run` refuses. This guard
  exists because the table's `line_tokens` field is overridden on the `line_boundary` rows with a
  neighbouring line's length; reading the last row of an instance silently reads the wrong span
  and mislabels every line's shape.

## Windows and statistic

Three windows per attempt, one value each: the mean over the 20 generated tokens before the
line (`before`), the mean over the line's own tokens (`line`, 386's figure position 0), and the
raw token at +3 (`after3`, 386's post-line peak; on token bytes it is the first content token
after the newline and indent). Signals: `logprob`, `entropy`, `mass_above`; each is the same
quantity 386 plotted.

Statistic: for every failure, `value(failure) - mean(value(its up-to-two plants))`; the mean of
those differences over failures; 95% interval from 2,000 theorem-clustered bootstrap replicates
(theorems resampled, all of a theorem's failures kept together), seed 386. The `same_shape` and
`same_word` controls use only plants whose targeting line carries the failure's label; a failure
with no such plant is excluded from that control and the exclusion is visible in
`n_failures`/`n_plants`.

## Complete read set

Five level/control pairs × three windows × three signals × four banks:

| level | control | label |
| --- | --- | --- |
| `class` | `all` | error class |
| `class_shape` | `all` | class × shape |
| `class_shape` | `same_shape` | class × shape, plants of the same shape only |
| `class_word` | `all` | class × first word |
| `class_word` | `same_word` | class × first word, plants of the same word only |

Every cell computed is written to `shape.csv`; no cell is selected on its value. Cells with
fewer than 20 failures are kept and marked by their counts, not hidden.

## What this read does not cover

- **Causality.** The windows are read after generation; the outcome (which line Lean names)
  selects the position, so the dip is a correlate of the failure, not a predictor of it.
- **Content.** The same-shape and same-word controls match line *kind*, not the line's
  difficulty, length or the goals behind it; a remaining gap may be harder tactics on the same
  kind of line, which is a description of the failure, not a separate signal.
- **The map's own aggregate.** 386 reports unpaired, attempt-weighted means over all failures
  and plants; this read's paired mean weights each failure once against its own plants and is a
  different summary. Its `class`/`all` cells need not equal `figure-data.csv`, and the record
  says so where they differ.
- **Attention and hidden state.** Items 2 and 3 of the signal map; separate tracks.

## Commands and provenance

```
python3 -m leansignal.analysis.failure_line_shape --self-test
python3 -m leansignal.analysis.failure_line_shape run \
  --table work/leansignal-386/token-table.csv \
  --record experiments/386d-line-shape
```

The run verifies the table sha256, the pairs digest recomputed from the loaded content, and the
pinned population, then writes `shape.csv` (the full
read) and `shape.json` (definition, population, provenance: table sha256, pairs sha256, 2,000
replicates, seed 386). CPU only on the login node; no GPU, Lean, model or API call.

## Compute

- CPU (login node, measured): the read is one pass over the 59,668,834-byte table, one decoding
  of 5,139 role-instance line spans per bank, and the 45 level/window/signal combinations over
  four banks, each with a theorem-clustered bootstrap of 2,000 replicates. Wall time is recorded with the run in the README. No GPU
  hours, Lean calls, generated tokens or API calls.
