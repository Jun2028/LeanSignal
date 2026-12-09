# 388: the per-head attention read

**Status: read.** The deferred second look at the attention channel of the
internals map: 386b's frozen `analyse` averaged over the 32 heads, and
the record itself says a head-averaged null does not bound a per-head
classifier of Lookback-Lens form. This read keeps that axis. Same pairs, same
arrays, same labels as 386b — only the head axis is un-averaged. Observation
only: no classifier is trained here, no AUROC, no usability bar, no verdict.
The design is in [PLAN.md](PLAN.md); the cells are in
[observations_heads.json](observations_heads.json); the script is
[analyse_heads.py](analyse_heads.py).

## What the heads show

At the deepest layer, on the rejected line's own tokens (`0`), the
failure-minus-plant difference is not one head's work. Most heads resolve:
**19–28 of 32 per bank** (153–609 pairs; 378–609 on miniF2F), with a head-consistent split —
15–20 heads move toward context (Lookback log-ratio above zero), 4–9 move the
other way, medians 0.18–0.28, maxima 0.36–0.69. Across banks, **all 32 heads
separate in at least two banks**: 18 are pure context-ward, 7 pure own-ward,
and 7 (heads 1, 4, 8, 13, 14, 21, 28) split their votes. On the ±10%
length-matched pairs the same cells still separate on 12–27 heads.

The **statement** loses mass that most heads carry: it separates on 7–25 heads
per bank (label `0`, deepest layer), negative for 86 of 88 heads in the four miniF2F banks (ProofNet# is mixed, 3 of 7 negative), by 0.0001–0.008. The
**token before the line** (`dec`) flips the vote: fewer heads (9–21 of 32)
and own-ward dominates in four of five banks (Goedel 2–19, 2–17; ProofNet 2–14;
DeepSeek 4–8, 6–3 mixed), medians 0.14–0.32, maxima 0.27–1.03. So 386b's
head-averaged cells are made of a diffuse, direction-split redistribution
across the head population — and a per-head Lookback-Lens-style read over this
population would have to pick heads on held-out data, not on these cells.

## Why this read is honest

- **Reconciliation first.** For every bank, label, layer and metric, my
  per-head values averaged back over the 32 heads reproduce 386b's published
  head-averaged cells with max absolute difference 7e-6 (float16 arrays read
  as float32; the run's gate was 5e-3). The join is exact before any number
  above was read.
- **No head chosen.** All 32 heads of both provers are in the JSON; the README
  names the split by vote, never by picking individual heads. The full
  five-label × four-layer per-head cells are computed; labels `0`/`dec` hold
  all eleven values, `-2`/`-1`/`+1` hold the Lookback-ratio cells only.
- **Same intervals.** Theorem-clustered bootstrap, BOOT/SEED of the frozen
  module (4,000, seed 386); the Lookback ratio's epsilon sits at 1e-9, five
  orders below any reported mass.

## Question

Does any single head carry the failure-vs-plant attention difference the
head average reports, as a Lookback-Lens per-head pattern (context versus
own-generated)? Answered above: no single head carries it — most heads move,
in both directions. A later usability claim for a per-head classifier still
needs its own baseline (held-out heads), exactly as 386b says.

## Population

Byte-identical to 386b's printed pairs (`data-printed/pairs.json` in the
386b run folder, sha `ce1d0292…`): 2,058 paired failures of 2,847 attempts,
five banks. No new pair, no new array, no new forward pass.

## Module

`experiments/388-per-head-attention/analyse_heads.py`, importing the frozen
`leansignal/features/failure_attention.py` (`b6eb3fb3…`) for
`load_features`, `paired_rows`, `own_length`, `family_of`, `cluster_boot`
semantics, and `check`-equivalent freeze pinned by
[freeze.json](freeze.json) (`4ac424c5…`). The read ran in a worktree with this then-uncommitted script; the script and cells landed later.

## Compute

CPU only, no GPU, no Lean, no generation. The successful read over the 2,847
arrays took about 2 min wall on the login node (five banks, 25 query-set
bootstraps); a first attempt died on an un-chunked 2 GB bootstrap buffer and a
second on a wrong memory shape, both rerun — about 1 min of iteration each.
Model input/output tokens are unavailable on this host, not zero. The arrays
are the 1.3 GB of 386b's PBS `XXXXXX`; nothing here re-extracts them.
