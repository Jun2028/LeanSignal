# Amendment (post-read, reporting only)

**2026-11-25, written after the first `analyse` run.** The primary read had already been computed
when this bug was found, so this note records it rather than hiding it. The module and plan are
re-frozen with this amendment named; the first run is kept verbatim as
analysis-before-amendment.json.

## Bug

`orient()` flipped a baseline's scores in the direction its data favoured but returned the
*unoriented* AUROC, and `analyse()` picked the "best" baseline by that unoriented number. That
systematically preferred a baseline whose raw AUROC was just above 0.5 over a baseline that was
stronger in the flipped direction: the first run named `position` (raw 0.503) as the best baseline
with a gain of **+0.060**, while the real best baseline is `n_lemmas` (raw 0.433, oriented **0.567**).

## Fix

`orient()` now returns the oriented point `max(p, 1 - p)`, the best baseline is chosen on that, and
the baseline AUROCs in the output carry an `oriented` field. Nothing else changed.

## What did not change

The primary (`support`), its interval, the primary decision rule, the feature definitions, the
population, and the verdict are computed on the same code path as before and are identical:

- first run: `support` 0.5688, 95% [0.5329, 0.6055], 90% [0.5379, 0.6001], verdict **UNDECIDED**;
- amended run: the same to the printed precision.

The only number that moves is the reported gain over the best baseline: **+0.0603** (over
`position`, wrong selection) becomes **+0.0022** (over `n_lemmas`, 95% −0.041 to +0.046). The verdict
stays UNDECIDED because the primary misses the frozen GO point bar (0.60) either way. The honest
reading of the primary is therefore: a small association with attempt success (~0.57), but it adds
nothing to a count of how many lemmas the attempt states.

## Second correction: deterministic ties (same date, same reason)

The first comparison used unrounded floats, and `support`/`jacc` are sums over Python `set`s whose
iteration order varies between processes (`PYTHONHASHSEED`). Three runs of the unchanged primary
gave 0.56875, 0.56855 and 0.56907: a handful of near-identical scores crossed the tie boundary.
Comparisons now round scores to 12 decimal places, which makes every tie exact and the read
reproducible. The design and rule are unchanged; the point may move by up to about 5e-4.

The correction matters for the verdict because the pre-declared equivalence call sits at the margin.
The deterministic read gives 90% **[0.5379, 0.60008]**: the upper bound is **0.00008 outside** the
(0.40, 0.60) margin, so the frozen rule returns **UNDECIDED**. That is a boundary call, not a
finding either way. What the data support: a small association with attempt success (~0.57, 95%
0.533-0.606) that adds nothing to a count of the attempt's lemmas (gain +0.002, 95% -0.053 to
+0.054) and is below the frozen usable bar. What they do not support: that agreement ranks attempts
usefully, or that it is absent. The DeepSeek replication (0.574, 90% upper 0.616) is outside the
margin on the other side, so the two provers do not licence one crisp equivalence call.
