# 386g plan: does the within-attempt profile reach the never-solved failures?

**Status: exploratory and descriptive, frozen before the module reads any token
signal.** No threshold, usability bar, decision rule or verdict; no sample is
added, dropped or selected on a signal value. The read is CPU-only over the
saved 359/365 per-token arrays and verify messages; it generates nothing,
verifies nothing, and trains nothing.

## Question

`386f-scope` (open) showed the frozen 386 map reads
1,819 of 5,289 failed attempts, and 2,213 (41.8%) sit on theorems the prover
never solved, so no matched passing sibling (plant) exists. Its "design
question" names the alternative: read the refused line against the same
attempt's own before/after windows — no plant at all. [386d](../386d-line-shape/README.md)
already computed that statistic's numerator (failure windows) and denominator
(plant windows) for the included failures, but only as a failure-minus-plant
gap. This read computes the **within-attempt** gaps — the line against the
attempt's own 20 tokens before it — on **every** failed attempt whose error
line aligns, whatever its population, and asks whether the same
class-selective profile holds where no plant exists:

- `tactic-failed` lines: already less confident at the line, before level
  (paired read: line gap −0.146/−0.109/−0.102/−0.055, before ≈ −0.02).
- `unsolved-goals` lines: level at the line, large drop at the first tactic
  after it (+3 gap −0.291/−0.121/−0.228/−0.167, before ≈ −0.006).

The expected within-attempt pattern under the paired read is therefore a
negative `logprob` line-vs-before gap on `tactic-failed` and a negative
after3-vs-before gap on `unsolved-goals`. **That expectation is stated here
so a null is readable as a null; it is not a bar.**

## Population and statuses

The 5,289 failed attempts of the four 386 banks (loaded: `finish_reason
"stop"`, restorable code block, verifier hash match), each re-derived with
386's own `align` (first error line via `first_error_line`, line grid via
`line_records`), so no alignment differs from the frozen one. Every failed
attempt gets exactly one status:

- `no-error-line` — `align` found no first error line (saved message capped,
  no error header, or error at/before the statement).
- `no-raw-line` — the error's line is not a non-empty raw-block line.
- `edge` / `empty-span` / `no-arrays` — the aligned line is at the attempt's
  token edge, empty, or the saved `prefill` array is missing or wrong-length.
- `incomplete-window` — the line's own span is fine but its reference windows
  are not: fewer than 20 tokens before the line start, or no token at the
  `+3` position after the line (`inside`, detail).
- `in-map` — in the frozen 386 pair map (control population).
- `never-solved` — no plant because the prover never passed that theorem in
  the loaded attempts of this bank.
- `band` — no plant within the ±2% relative-position band although the
  theorem passed. 111 failures on the scope table of never merged with
  `never-solved`.

The second population is defined exactly as 386f's scope read defines the
first: the same prover's passing set inside the loaded attempts of the bank.
Boundaries freeze here: the three gap populations are set in the population
function and the status of every failed attempt lands in
`statuses.json` before aggregation, so aggregation cannot silently reshape
the population.

## Windows and gaps

Following 386's geometry: the target line's token span is `[start, end)`
(`line_records` boundary semantics; the attempt's token arrays are indexed by
the same generated tokens).

- **before** = the mean over the 20 tokens immediately before `start`
  (`arrays[:, start-20:start]`, all 20 required, see `incomplete-window`).
- **line** = the mean over `[start, end)`.
- **after3** = the single token at index `end+2`, mirroring 386d's
  before/line/+3 windows (`after` offset 3 from `role_rows`).
- Gaps vs the attempt's own before mean: `line - before` and
  `after3 - before`, per attempt, per saved signal, for the three primary
  signals `386d` read: `logprob` (nats; negative = less confident),
  `entropy` and `mass_above` (positive = less confident). The margin proxy
  `top20_mean_logprob` is **not** read: 386 already reports it, and its
  sign convention (higher = flatter head) muddies the headline cells.

## Plants as reference

For the control, each kept plant (at most two per failure, 386's sibs) is
scored with the identical gaps at **its own** target line, in the frozen pair
map's grid. The plant's class label is the paired failure's class: a plant
has no error class of its own, so the plant cells answer "what does the same
statistic look like on successful attempts at that position, for that kind
of failure line". One plant per (failure, plant) pairing, the same accounting
386d used for `n_plants`.

## Statistic

Per (population, bank, class, window, signal): the mean of the per-attempt
gaps over matched attempts, with a 95% theorem-clustered bootstrap (2,000
replicates, seed 386, theorems resampled, never attempts — 386's
`cell_stats`). Banks are never pooled; valid and sealed stay separate. Both
provers, both splits. No aggregation threshold, no interval-exclusion bar,
no AUROC: the table is reported in full.

## Guards

The run aborts unless all of these hold, before any cell is written:

1. Re-derive the frozen pair map and its content hash matches
   `pairs.json`'s `pairs_sha256` (recomputed, never copied from the field).
2. The re-derived per-bank yield counts (`failed`, `ok`, `no_sibling`,
   `no_error_line`, `no_error_line_in_grid`) equal the committed
   `map.json`'s yield counts — so this re-derivation is the population 386 read.
3. The in-map attempts, class mix and aggregate counts equal those of
   386d's read (`class/all` line cells sum to 1,819; class cells sum to the
   paired shift's `n_failures`) — so the same statistic is computed on the
   same failures.
4. Every kept attempt has full reference windows (386's `before` window is
   truncated near the boundary; a truncated baseline is not the baseline).
5. `check` (byte-for-byte re-run into a temp folder) reproduces the table.

## What this can and cannot say

The within-attempt gap removes attempt-level confidence differences but not
two confounds, and the read says so wherever it reports a number. First, the
before window mixes statement-tail and proof tokens whose kinds have
different base confidence, so a dip can be token-kind composition rather than
a failure mark — the window's class selectivity is the check: a uniformly
hard-token explanation would not leave `unsolved-goals` lines at level.
Second, confidence drifts over a proof, so a late-line window can sit below
an early baseline on a successful attempt too — the plant cells are the
drift estimate. This is an **observation** in the map's sense: it
extends the description's coverage from 34.4% of failures to the aligned
never-solved remainder, and it names the baseline (`plant` cells) and the
unread remainder (`band` status), per the map's exploratory-permission grant.
It does not say the signal is usable, early, or causal — selection on the
failed attempt remains (the outcome picks the position).
