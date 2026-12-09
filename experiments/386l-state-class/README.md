# 386l: the hidden-state shift splits by what Lean rejects

**Status: post-hoc descriptive split of the hidden-state read of
[386](../386-failure-map/README.md); no threshold, usability bar or verdict is
declared.** The map read the shift pooled over Lean's error classes. This record asks of
the fifth signal the question [386c](../386c-class-gap/README.md) asked of the token
mark: is the shift carried by the refused tactic step, or does it hold for the
block-closing `unsolved goals` summary too?

## Read

On the rejected line's own interval (position +1) the shift is carried by **refused
tactic steps**: at every bank and every layer the failed attempt's shift is 5.9-20.0%
above its matched plant's, and the two roles' intervals do not overlap in 15 of the 16
cells. On `unsolved goals` summary lines the line-level shift is **not separated** (1 of
16 cells, ratios 0.94-1.13). Before the line both classes are level and mixed (refused:
3-5 of 16 cells above, at most 2 separated; summary: 7-14 above, at most 1 separated).
One line after the summary the open-goal class separates instead: position +2 is above
the plant in 15 of 16 cells and separated in 11 (ratios up to 1.20).

| bank | class | failures at +1 | ratio at the line, L1 / L2 / L3 / L4 | separated |
| --- | --- | ---: | --- | ---: |
| Goedel valid | `tactic-failed` | 231 | 1.075 / 1.059 / 1.076 / 1.167 | 3/4 |
| Goedel sealed | `tactic-failed` | 393 | 1.147 / 1.119 / 1.127 / 1.200 | 4/4 |
| DeepSeek valid | `tactic-failed` | 257 | 1.114 / 1.095 / 1.092 / 1.104 | 4/4 |
| DeepSeek sealed | `tactic-failed` | 352 | 1.135 / 1.112 / 1.095 / 1.126 | 4/4 |
| Goedel valid | `unsolved-goals` | 56 | 0.940 / 0.962 / 0.986 / 1.085 | 0/4 |
| Goedel sealed | `unsolved-goals` | 103 | 1.024 / 1.032 / 1.096 / 1.134 | 1/4 |
| DeepSeek valid | `unsolved-goals` | 42 | 1.108 / 1.057 / 1.088 / 1.089 | 0/4 |
| DeepSeek sealed | `unsolved-goals` | 67 | 1.081 / 1.038 / 1.025 / 1.021 | 0/4 |

Ratios are failure mean over plant mean; a cell is separated when the two roles'
95% theorem-clustered intervals do not overlap. Class counts reproduce 386c's printed
table exactly (1,234 / 268 / 249 / 147 / 61 / 10); this split's two main classes are
231-393 failures per bank for `tactic-failed` and 42-103 for `unsolved-goals`, and the
column counts the failures with a +1 value (the class totals are 231/393/257/353 and
56/103/42/67, so one DeepSeek-sealed refused-step failure has no +1 row). The other
classes clear the 20-failure gate in all four banks (`other` 49-80, `type-mismatch`
21-54), only on Goedel valid (`unknown-name`), or nowhere (`parse`); they are in
`analysis.json` and no reading is made of them.

**Length control (secondary, written after the read).** Refused lines are short and a
shorter line carries a larger shift (within refused-step pairs the deepest-layer Spearman
between the target line's token count and its shift is -0.07 to -0.18 on the failed
side), so the class excess could be a length effect. Matching each failure to its plant
within **±2 tokens** leaves the refused-step excess on both Goedel banks and leaves
DeepSeek unresolved (deepest layer; pair-level ratio, theorem-clustered interval, 2,000
replicates, seed 386):

| bank | all pairs | ±2 tokens | matched pairs |
| --- | --- | --- | ---: |
| DeepSeek valid | 1.104 (1.038-1.169) | **1.016 (0.914-1.117)** | 72 |
| DeepSeek sealed | 1.125 (1.075-1.173) | **1.050 (0.971-1.139)** | 89 |
| Goedel valid | 1.177 (1.073-1.279) | **1.180 (1.048-1.345)** | 61 |
| Goedel sealed | 1.207 (1.123-1.297) | **1.260 (1.102-1.428)** | 118 |

The class contrast itself (refused-step lines median 8-20 tokens, summary lines 15-26)
is length-confounded, so it is a description of where the shift sits, not an estimate of
a class effect. The summary class's matched cells are small (11-30 pairs) and mostly not
separated: 12 of 16 ratios are above 1, and Goedel sealed separates at L2-L3 (1.127,
1.050-1.213; 1.147, 1.060-1.244), so the class contrast is not resolved either way.

## What it shows

The map's pooled shift is not a property of every rejected line: at the line it is the
**refused tactic step** that separates, and the token channel shows the same selectivity.
386c reads the refused step 0.095-0.134 nats below the plant's line while the open-goal
summary is +0.005 to +0.021; here the refused step moves 5.9-20% more across the line
while the summary line does not separate. For the open-goal mode the state does move, but
one line later; that is the block's continuation, not the summary that reports it.

How much of this is length: on Goedel the refused-step excess survives a ±2-token match
(1.18-1.26), so it is not a line-length artefact there. On DeepSeek the same match leaves
1.02-1.05 with intervals that include 1: the raw excess is not resolved once length is
controlled, and no independent DeepSeek statement is made. The two-provider pattern is
therefore a Goedel pattern plus an unresolved DeepSeek one, not a claim that holds
uniformly across provers. These cells are ratios of means; the three paired
summaries, and the no-effect level that the mean of per-pair ratios must be read
against, are priced in [387-pair-estimand](../387-pair-estimand/README.md).

This is consistent with the reading the map already states: the shift is on the line the
prover wrote and Lean rejected, not a level shift of the attempt (before the line both
classes are level), and not the end-of-block summary.

## Design and scope

- **Population.** The [386](../386-failure-map/README.md) first-printed pair map
  (digest `6f0b673e`): 1,969 failures / 3,579 plants over the four miniF2F banks, each
  failure with one or two same-theorem passing plants at ±2% relative position. The
  joined table is the map's own (365,327 rows, `map.json` provenance `4ca042a9`); the
  script refuses a pair file or table that does not match those pins.
- **Class.** The first header Lean printed at the aligned line, in 360's six-class
  vocabulary — 386c's convention and classifier, applied to the same population.
- **Cells.** Per bank × class × layer × position, one failure and one plant role cell:
  mean and 95% theorem-clustered bootstrap interval (2,000 replicates, seed 386),
  theorems resampled, never attempts. Banks are never pooled. A class enters a bank at
  20 failures (386b/386c's gate).
- **Length control.** Pair-level: each failure and each matched plant contribute one
  value, the ratio is of their means, and the interval resamples (bank, theorem)
  clusters; matched pairs are those whose target lines agree within 2 tokens. Same
  2,000-replicate, seed-386 convention as the class cells.
- **Post-hoc.** The map's PLAN pre-registered the pooled read only; this split and its
  length control were specified after the map and the token class split were read, so
  they are exploratory and descriptive. They change no frozen verdict.
- **Limits.** Plants are passing attempts and their matched lines' own class is not
  read, so the cells compare line kinds through the failure's class, not same-class
  pairs. The +2 open-goal separation is a next-line observation; the plant's matched line
  need not be the same line kind, so the +2 cell does not isolate a summary-versus-tactic
  difference, and nothing here intervenes on generation. Matched cells are 5-8 times
  smaller than the full ones, so the DeepSeek "not resolved" is a power statement, not
  evidence of absence. The 2,420 never-solved failures read in 386h/386g are not in this
  paired map, and no ProofNet# bank is read.

## Reproduce

`python3 experiments/386l-state-class/read.py` ([read.py](read.py), from the repository
root) over the frozen pairs and the joined table outside Git, both named in the script.
It writes [analysis.json](analysis.json) with provenance, the class counts, the line
lengths, the length control and all 680 class cells, and checks that the unfiltered +1
cells reproduce the map's own `figure-data.csv` (32 cells, largest mean difference
2.8e-08).

## Compute

- CPU only on the login node: one pass over the 68 MB joined table and the frozen pair
  file, about 20 s wall (the class cells plus the length-control bootstraps), well under
  500 MB; class labels are re-read from the saved verifier rows. No GPU, Lean
  verification, generation, model or API call.
- The underlying hidden-state extraction is the map's: PBS `XXXXXX`, one free-queue
  A40, 44 GPU-minutes of 2 h requested, priced in [386](../386-failure-map/README.md).

