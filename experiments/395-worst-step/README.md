# 395: do worst-step extrema rank attempts, and do they add to pool agreement?

**Status: read (one valid fit, one sealed evaluation, plus a post-hoc sidecar).**
Whole-attempt worst-line log-probability ranks attempts only weakly; the
frozen combination of internal signals with pool agreement improves one-check
selection over pool agreement alone on **neither** sealed bank
(**NOT CONFIRMED** on both). The token-vs-state partial correlations are in
the sidecar for the 753 tracker (Job 2A).

## The coverage fact that shapes everything

The 386 joined table is a **window only**: 20 tokens before Lean's first-error
line, the line, 20 after, and state boundaries at line index -2..+2; the 386b
attention arrays hold the target line's query tokens. A hidden-state or
attention extremum over "the attempt's own lines" cannot be computed without
knowing the error line, because which window exists depends on it. Two inputs
do cover the whole attempt: the saved per-token `logprob` arrays for every
loaded attempt (data features, the 365 loader's arrays), from which the line
grid of any attempt is rebuilt without Lean, and the stored `end` hidden state.
Part A/B use only those; Part C reports the windowed state/attention extrema
separately and keeps them out of the score. No `target_line` or offset is used
as a feature anywhere. The population is the 340/365 loaded attempts, mixed
theorems only; full design in [PLAN.md](PLAN.md).

## Part A: single-feature within-theorem ranks (sealed)

| feature | Goedel test AUROC (95%) | DeepSeek test AUROC (95%) | m=1 solved (Goedel / DeepSeek) |
| --- | --- | --- | --- |
| proof length (shorter passes) | 0.572 (0.524-0.620) | 0.573 (0.526-0.619) | 69 / 54 |
| mean body confidence (365) | 0.535 (0.489-0.576) | 0.553 (0.508-0.593) | 74 / 61 |
| worst-line min log-probability | 0.541 (0.507-0.573) | 0.533 (0.499-0.566) | 82 / 64 |
| worst-line p10 log-probability | 0.520 (0.482-0.558) | 0.546 (0.510-0.583) | 75 / 55 |
| end-state norm (oriented) | 0.491 (0.450-0.534) | 0.513 (0.471-0.554) | 75 / 57 |
| pool agreement `text5` (340) | 0.623 (0.574-0.672) | 0.669 (0.620-0.718) | 80 / 67 |

Orientation: worst-line and confidence values higher = more pass-like,
following the local mark (the refused line is 0.09-0.13 nats below its plant,
386); length and end-state norm signed on valid. Uniform expectation at m=1
is 73.5 (Goedel, 121 mixed theorems) and 57.0 (DeepSeek, 94). The sealed
`text5` AUROCs reproduce 340's 0.623/0.669 within 0.01 (the frozen stop
check), so the loader matches 340/365. Valid-bank ranks point the same way
and sit higher (worst-line min 0.606/0.581 on valid), but the fit never uses
them beyond choosing signs and weights. On ProofNet# (descriptive, 27 valid
and 26 test mixed theorems) worst-line min reads 0.582/0.644, again beside
`text5` (0.614/0.665) and length (0.580/0.605). The oracle-free extremum
carries a weak rank, level with mean confidence, and the end state carries
none at this readout: a local mark at a known line does not become a rank
over the whole attempt.

## Part B: internal plus pool selection (fit on valid, sealed once)

Frozen on miniF2F valid: rank-percentile combination over the 5-feature
simplex in steps of 0.25 (70 combinations), end-state sign on valid
(smaller norm passes more, raw valid AUROC 0.449), weights maximising solved
valid theorems. The argmax is `0.75 * text5 + 0.25 * (minus end-state norm)`
(83/97 Goedel valid, 73/92 DeepSeek valid); worst-line and length weights are
zero. Evaluated once on sealed:

| sealed bank | combined m=1 (expected) | `text5` alone m=1 | gain over `text5` (95%) | combined AUROC | verdict |
| --- | --- | --- | --- | --- | --- |
| Goedel miniF2F-test | 81 (73.5) | 80 | **+0.8pp (-3.3, +5.0)** | 0.614 (0.565-0.662) | NOT CONFIRMED |
| DeepSeek miniF2F-test | 67 (57.0) | 67 | **0.0pp (-4.3, +4.3)** | 0.664 (0.615-0.713) | NOT CONFIRMED |

The frozen rule requires the 95% lower bound above zero on a bank; neither
bank clears it. The combination's AUROC (0.614/0.664) is beside `text5` alone
(0.623/0.669), and its gain over uniform (+6.2/+10.7pp) reproduces 340's
pool gain. Adding end-state and worst-step ranks to the pool does not move
the one-check outcome on either sealed bank: **the pool's ranking is the
decision, the internal additions ride beside it.**

## Part C: windowed state and attention extrema (not deployable)

Max hidden-state shift and max preamble-attention mass over the saved
windows, failure vs planted sibling per bank (failure-like = higher):

| bank | AUROC max `hs_shift` (fail vs sib) | median fail / sib | AUROC max preamble mass | median fail / sib |
| --- | --- | --- | --- | --- |
| Goedel valid | 0.299 | 1067 / 1542 | 0.268 | 0.600 / 0.630 |
| Goedel test | 0.285 | 1064 / 1460 | 0.229 | 0.595 / 0.626 |
| DeepSeek valid | 0.279 | 297 / 347 | 0.265 | 0.765 / 0.799 |
| DeepSeek test | 0.245 | 299 / 353 | 0.222 | 0.752 / 0.803 |

Sample sizes: 416/787, 635/1158, 385/659, 533/975 (failures/siblings). The
suprema put failures **below** their siblings — the 8-15% state lift (386)
and the +0.008-0.023 preamble lift (386b) are contrasts *at* the line, not
window suprema, and a supremum over five boundaries or over the saved frames
is dominated by other tokens in the window. Placement uses Lean's error line
(plants at the matched relative position), so these AUROCs bound what the
windowed extrema would say if the line were known; they are excluded from
the deployable score by construction.

## Part D (sidecar): token-surprise vs state-shift partial correlations

On the frozen 386 pairs in the `tactic-failed` class, partial Pearson
correlation of the token mark (`delta`) and the within-attempt spike (`D`,
389 definitions), linear residualisation on failure-line token count and
failure prefix token count, theorem-clustered bootstrap intervals (2,000,
seed 395). Raw correlations reproduce 389 within 0.02 per bank (frozen
stop check):

| bank | n | raw r | partial r (95%) |
| --- | --- | --- | --- |
| Goedel valid | 380 | -0.095 | -0.120 (-0.255, +0.009) |
| Goedel test | 617 | +0.034 | +0.021 (-0.078, +0.127) |
| DeepSeek valid | 388 | +0.029 | +0.015 (-0.077, +0.102) |
| DeepSeek test | 546 | +0.057 | +0.035 (-0.054, +0.113) |

Raw r reproduces 389 per bank within 0.02 (its table: -0.095, +0.034, +0.029,
+0.057). Controlling failure-line length and prefix length moves every
correlation by at most 0.027 and every partial interval still covers zero:
length and prefix structure do not create the co-occurrence, and the two
marks stay near-independent once both are held. (All-class partials, in
`analysis.json`, read the same way: -0.102 to +0.036.) This is the 389 gap
from 753 Job 2A, reported here for the tracker.

## Correction after the first read

The first execution keyed the joined table on `position_kind` instead of
`region`, so the Part C windowed shifts and the Part D cells were empty
(`n_fail_hs = 0`). The loader was fixed to 389's `region` keying, the fit
was re-run on valid only (weights and sign bit-identical), and the read was
repeated to populate Parts C/D. Sealed Part A/B numbers are identical between
the two executions (verified by diff of the bank blocks); no weight or
threshold changed, and the [freeze](freeze.json) postdates the fix. The
shipped [analysis.json](analysis.json) is the corrected read.

## What it bounds and what it does not

Two 7-8B provers, miniF2F valid/test plus descriptive ProofNet#, one logged
pool per theorem, m=1 ordering. Worst-step aggregates are log-probability
extrema over rebuilt lines; hidden-state/attention extrema over unknown
lines are not testable from the saved windows and are reported only as
window diagnostics. The end-state feature is a norm, not a trained probe, and
the combination is a rank blend, not a learned classifier. A NOT CONFIRMED
here bounds this blend at this power; it leaves other internal reads and
larger pools open.

**Plan:** [PLAN.md](PLAN.md) **Result:** [analysis.json](analysis.json)
**Freeze:** [freeze.json](freeze.json) **Module:** [worst_step.py](worst_step.py)
(reused loaders from body_confidence, failure_map)

## Compute

CPU only: no GPU, no Lean, no generation, no API call; first read about
45 min wall on the login node (NFS-bound array reads), fit about 5 min,
corrected rerun about 45 min wall. Generations are priced in 054/145.
Storage outside Git: the two record files in this folder, under 1 MB.
