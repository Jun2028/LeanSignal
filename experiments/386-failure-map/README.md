# 386: a descriptive map of the token-level signals around Lean's failure

**Status: read in full: the four token signals and the hidden-state shift, both provers and
both splits (PBS `XXXXXX`). Attention is a separate read
([386b](../386b-failure-attention/README.md), read). No threshold, usability judgement or
verdict is declared here.**

This record is a map, not verdicts: the saved signals
(359/365) aligned on the rejected line, before, at and after it.

## What the token map shows

Aligned on Lean's first error line (failure) and on a line-boundary plant at the same relative
position (the theorem's passing attempt), the four saved signals move together at the line. In
every bank the failing attempts are **less confident at the line** than their plants on
`logprob`, `entropy`, `mass_above` and the top-k margin proxy:

| signal | Goedel valid | Goedel sealed | DeepSeek valid | DeepSeek sealed |
| --- | --- | --- | --- | --- |
| `logprob` failure / plant | -0.155 / -0.052 | -0.134 / -0.055 | -0.141 / -0.061 | -0.130 / -0.052 |
| `entropy` failure / plant | 0.150 / 0.059 | 0.132 / 0.060 | 0.133 / 0.068 | 0.130 / 0.062 |
| `mass_above` failure / plant | 0.045 / 0.015 | 0.041 / 0.017 | 0.040 / 0.016 | 0.035 / 0.013 |
| `top20_mean_logprob` failure / plant | -20.46 / -22.90 | -21.14 / -22.80 | -20.33 / -21.66 | -20.55 / -21.33 |

Means at the line, one per attempt; intervals in `figure-data.csv`.

1. **The mark is at the line, not after it.** Before the line both curves are quiet (failure
   `logprob` -0.066 to -0.075, plants -0.039 to -0.057). The failure curve is deepest at +3 on
   all four banks (-0.140 to -0.200), but plants dip there too: the gap at +3 is 0.002-0.021
   nats against 0.078-0.103 at the line.
2. **The provers agree in direction on all four signals.** The `logprob` gap is -0.103/-0.079
   (Goedel/DeepSeek valid) and -0.079/-0.078 (sealed).
3. **The top-k margin proxy points the same way.** `top20_mean_logprob` is the mean
   log-probability of the 20 likeliest tokens, so **higher is flatter**, i.e. less confident; a
   true top-1-minus-top-2 margin is not recoverable (the runner-up is not saved), so this is the
   declared proxy and the figure labels it so.

### The mark has two modes

Two line kinds. A **refused tactic step**
(`tactic-failed`, 1,234 failures, 63%) is marked *on the step*: 0.095-0.134 nats below the
matched plant's line on all four banks, and on the first word, the tactic chosen — 0.34-0.80 nats
further from the plant for `rw` and `omega`, absent for `nlinarith` and reversed for `<;>`
([386e](../386e-choice-mark/README.md)). It is not word identity: on the 208 failures whose plant
wrote the same first word, the word is still -0.147 nats below the plant's (-0.224 to -0.070;
[386i](../386i-same-word/README.md)). A **proof that ends with goals open** (`unsolved-goals`,
268 failures, 14%) is *not* marked at its line (+0.005 to +0.021 nats;
[386c](../386c-class-gap/README.md), [386d](../386d-line-shape/README.md)). The 2,420
never-solved failures the paired map cannot read carry the same profile: on the sealed banks
(1,317 read) the line ranks at the 60th percentile of the attempt's own +/-10% band against 49th
for plants (`tactic-failed` 0.654, `unsolved-goals` 0.422;
[386h](../386h-band-unpaired/README.md)), and the within-attempt line-vs-before gap is -0.129 to
-0.086 nats on `tactic-failed` against about zero ([386g](../386g-within/README.md)).

Follow-ups: [386c](../386c-class-gap/README.md) class, [386d](../386d-line-shape/README.md) line
shape, [386e](../386e-choice-mark/README.md) choice word, [386f](../386f-scope/README.md) scope,
[386g](../386g-within/README.md) within-attempt, [386h](../386h-band-unpaired/README.md)
unpaired, [386i](../386i-same-word/README.md) same-word, [386j](../386j-clean-subset/README.md)
clean subset.

The map was frozen on the earliest-source-position header, which reads a nested
`have ... := by`'s consequence; [AMENDMENT-2.md](AMENDMENT-2.md) rebuilds it on the first
**printed** header: 423 lines move, 150 failures enter, none leave (1,819 -> 1,969).
[figure.pdf](figure.pdf): page 1 token signals, page 2 hidden-state
shift, page 3 from-first secondary ([figure-token.png](figure-token.png),
[figure-state-shift.png](figure-state-shift.png),
[figure-state-from-first.png](figure-state-from-first.png)).

## Table and figure

`figure-data.csv` aggregates the table to one row per signal/bank/role/axis/position with n,
mean and 95% theorem-clustered lo/hi (2,000 replicates, seed 386); `map.json` carries population
and provenance; [plot_map.py](plot_map.py) draws the figure and declares no threshold.
The tables stay outside Git (1 MiB rule) in `work/leansignal-386-printed/`:
`token-table.csv` (365,327 rows, 62.9 MB) and the joined `table.csv` (67.6 MB, 30 columns);
`join-state` appends the state rows to a token-only `figure-data.csv`, so re-running on the
joined record duplicates them.

## Population

The 144 loaded attempts on the four miniF2F banks: first Lean error line in the proof body
(print order) and at least one passing sibling at a non-empty line within 2% of the failure's
position (same theorem, ascending sample id, at most two plants), built and frozen before any
signal is read.

| bank | split | failures | plants | theorems | unique attempts |
| --- | --- | ---: | ---: | ---: | ---: |
| Goedel-ProVer-V2-8B | valid | 416 | 787 | 95 | 646 |
| Goedel-ProVer-V2-8B | sealed | 635 | 1,158 | 120 | 925 |
| DeepSeek-ProVer-V2-7B | valid | 385 | 659 | 90 | 573 |
| DeepSeek-ProVer-V2-7B | sealed | 533 | 975 | 93 | 753 |

Exclusions (reported, never imputed): of the 1,398/1,606 sealed failures (Goedel/DeepSeek),
245/170 have no usable first error, 13/12 none in the raw block and 505/891 no line-matched
plant, almost all never-solved ([386f](../386f-scope/README.md) splits them by reason and
class). Alignment: [PLAN.md](PLAN.md).

## Hidden-state shift

The fifth signal is one prefill per unique attempt. At line index `k = -2..+2` the shift
is `||h(b_{T+k}) - h(b_{T+k-1})||_2` at four quarter-depth layers (Goedel 9/18/27/36, DeepSeek
8/15/23/30); `b_j` is the last token before line `j`; `hs_from_first` is the delta from the
first generated token. The pass is
[`leansignal/features/failure_state_shift.py`](../../leansignal/features/failure_state_shift.py)
and does **not** reuse the invalid first 361 features (plant positions overwritten;
[361 AMENDMENT](../361-step-states/AMENDMENT.md)). The frozen `join-state` joined the cells
(PBS `XXXXXX`).

### What the shift shows

The failed attempt's representation moves **more across the line Lean rejects** than the plant's
moves across its matched line. At index +1 -- the interval spanning the failing line's own tokens
-- the failed shift is above the plant's in all 16 bank-by-layer cells, and the two roles' 95%
intervals do not overlap in 13. At depth it is 8.3-15.2% larger. Before the line (0, -1, -2) the
roles are level and the direction mixed: 4-7 of 16 cells above,
at most one interval separated (in the other direction). At +2 the failure is above in 14 of 16
cells but one interval is separated.

The failed line is shorter on three banks (median 12-13 tokens vs 17-18 for the plant; 21 vs
20 on DeepSeek-sealed), and within the failed attempts a shorter line carries a
larger shift (deepest-layer rank correlation -0.23 to -0.25 on the valid banks, -0.03 to -0.17
on the sealed).
**Length control (secondary, written after the read).** On the 552 pairs whose lines agree
within 2 tokens (114-190 per bank; theorem-clustered intervals), the deepest-layer
failed-versus-plant ratio of means is 1.02 on both DeepSeek banks (intervals include 1) and
1.15 and 1.25 on the two Goedel banks (intervals exclude 1); across the 16 cells 15 point above
1 and 9 intervals exclude it. The mean of pair-level ratios reads 1.10/1.14 on DeepSeek and
1.33/1.54 on Goedel, but its own no-effect level is 1.06/1.08 and 1.13/1.16: divided out it
gives the geometric pair ratio, 1.03/1.05 and 1.17/1.31 (`387-pair-estimand`), leaving DeepSeek
unresolved under summaries read against 1. Matched on length only and short (median 7.5-9 tokens, 6-7x smaller
than the full cells), the pairs keep Goedel's excess; DeepSeek's summaries agree within noise
with the full-cell ratios, so length is neither confirmed nor ruled out there. Of 1,969
failures, 19 contribute none.
[length_control.py](length_control.py) writes
[length_control.json](length_control.json).

The secondary `hs_from_first` does not mark the line (7 of 16 above at +1; four intervals
separated, three the failure below the plant).

## What it does not cover

- Attention weights: item 2, [386b](../386b-failure-attention/README.md), PBS `XXXXXX`, read.
- The shift's class split: the frozen join pools the classes;
  [386l](../386l-state-class/README.md) reads it post-hoc and descriptive.
- Causality: positions are read after generation; nothing is intervened on.
- Goal states: Lean's goals are never shown in whole-proof generation.
- Other provers, scales or benchmarks; the ProofNet# bank of 365 is not part of this map.

## Compute

- CPU on the login node: pairs 1 m 39 s (844 MB peak), freeze ~1 min, token table <2 min
  (365,327 rows, 62.9 MB), figure <1 min, fidelity <2 min; no GPU, Lean, generation, model or
  API call.
- Hidden-state extraction: free `gpu`, one A40 (PBS `XXXXXX`): 1,606 s and 1,021 s of family
  passes for 2,897 attempts / 14.1M tokens (44 GPU-minutes of 2 h requested); `join-state`
  streamed the 365,327-row table in about 7 min. Pre-run smoke test: one attempt per prover and
  a synthetic index through `join-state`.
- Storage: tables outside Git under `work/leansignal-386-printed/`; frozen arrays
  under `data/{002,054}-features-*` and
  `.../leansignal-386-printed/features/`. The record keeps `map.json` (22 KB),
  `figure-data.csv` (232 KB), `fidelity.json` (166 KB), `length_control.json` (24 KB), the
  figure PDF and three PNGs.
