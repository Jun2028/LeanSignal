# 386o: the shift's excess under joint length and token-surprise matching

**Status: post-hoc descriptive control on the [failure map](../386-failure-map/README.md)'s
joined table, written after the primary read and after both one-at-a-time controls. No
threshold, bar or verdict.** [386m state-independence](../386m-state-independence/README.md)
matched each failure/plant pair on mean line log-probability gap (token surprise) and the
length control (open) matched on line token counts; neither conditions on the other.
This record crosses the two selections on the same pairs, and adds a no-selection regression
sensitivity that uses all pairs.

## The question

On the DeepSeek half the one-at-a-time controls leave the shift's excess ambiguous: matching
length alone drops the deepest-layer ratio to 1.024/1.023 (intervals include 1), matching
surprise alone leaves 1.127/1.130. Does the excess survive holding **both** fixed on the same
pairs?

## Design

- **Population.** The frozen map population (1,969 failures, 3,579 plants); 3,527 pairs over
  1,950 failures have both sides' token means and shifts (the same drop as the
  [state-independence control](../386m-state-independence/README.md), at the stored grid's edge).
- **Per pair.** Mean token signals at the line, the line token count the shift spans, and the
  boundary shifts at four layers, exactly the state-independence script's construction. The companion [386n state-within record](../386n-state-within/README.md) reads the same question within one attempt (the rejected line is a local spike in 16/16 refused-step cells); the two reads agree that the DeepSeek excess is smaller than the raw 13–15% but survives joint conditioning, and that the hard matched subsets are power statements.
  `read.py` re-derives that population and reproduces the map's 32 figure cells before reading
  (largest mean difference 2.8e-08). Its length-matched cells reproduce the length control's
  ratios to the third decimal (1.024/1.023/1.150/1.248), a check that the table's line counts
  and the frozen pairs' counts are the same quantity.
- **2x2 partition.** Each pair passes or fails the surprise match (|mean log-prob gap| ≤ 0.05
  nats) and the length match (|token count difference| ≤ 2), giving four cells with the same
  paired ratio-of-means estimator, 2,000 theorem-clustered replays, seed 386. Wide tolerances
  (0.10 nats, ±5 tokens) repeat the both-match cell.
- **Regression sensitivity.** `regress.py` regresses each pair's shift gap on both gaps jointly
  (OLS over all pairs, same bootstrap) and reads the intercept at equal surprise and length,
  scaled by the mean plant shift into a controlled ratio. Entropy and `mass_above` gaps are
  positive controls, as in the state-independence control. Linearity is assumed and stated;
  this is a sensitivity, not a test of the match design.

## What it shows

Tactic-failed pairs (the class both channels mark), deepest layer, 95% clustered intervals:

| bank | both-matched n | ratio | both-wide n | ratio | controlled ratio (all pairs) |
| --- | --- | --- | --- | --- | --- |
| DeepSeek valid | 26 | 0.956 (0.814–1.120) | 71 | 1.075 (0.964–1.206) | 1.110 |
| DeepSeek sealed | 29 | 1.089 (0.965–1.230) | 79 | 1.121 (1.031–1.221) | 1.128 |
| Goedel valid | 21 | 0.977 (0.853–1.228) | 66 | 1.029 (0.912–1.185) | 1.156 |
| Goedel sealed | 37 | 1.161 (0.946–1.397) | 119 | 1.146 (1.023–1.291) | 1.169 |

1. **The hard both-match is unresolved, and is a statement of power, leaving absence open.**
Each both-matched cell holds only 21–37 pairs over 13–27 theorems, so an excess of the
 one-at-a-time size (7–25%) sits inside every interval. The wide-tolerance cell separates only
 the two sealed banks. Nothing here separates the excess from zero on the DeepSeek half, and
 nothing here removes it either.
2. **The both-matched pairs are a selected subpopulation.** Their median line lengths are
 7–7/12–14 tokens against bank medians of 12–21, and passing both matches together selects
 short lines, where both roles' shifts are larger. The ratio in such a cell does not estimate
 the bank-level excess under a clean intervention.
3. **The no-selection sensitivity keeps the excess.** The controlled ratio at equal surprise
 and length is 1.110–1.169 on tactic-failed pairs, every intercept interval excluding zero.
 The token signals behave as the positive control requires: `mass_above`'s gap collapses
 (−0.006 to −0.009), entropy keeps a residue (+0.040 to +0.050, as the one-at-a-time control
 also finds). Within the class, the shift gap loads on the surprise gap, not on the length
 difference.
4. **The two analyses agree on the scope, not on the size.** On all classes and on
 unsolved-goals pairs both designs are level or weaker (the open-goal class is carried one line
 later, [state-class split](../386l-state-class/README.md)); the surviving question is the
 tactic-failed excess, whose size the designs bound only between ~1.00 and ~1.17.

## What it does not cover

The both-match's conditioning variables are outcomes of the line the prover wrote, so the
hard intersection is a selected descriptive cell, not a randomised contrast; the regression
assumes a linear, homogeneous form for the same conditioning. Neither control separates an
excess carried by line *content* (the tactic word) from line shape; the word-level control is
the [choice-mark record](../386e-choice-mark/README.md). No attention weight enters this read.

## Reproduction

```bash
python3 experiments/386o-joint-control/read.py self-test
python3 experiments/386o-joint-control/read.py analyse \
  --pairs work/leansignal-386/data-printed/pairs.json \
  --table work/leansignal-386-printed/table.csv \
  --out /tmp/386o.json
python3 experiments/386o-joint-control/regress.py analyse \
  --pairs work/leansignal-386/data-printed/pairs.json \
  --table work/leansignal-386-printed/table.csv \
  --out /tmp/386o-regression.json
```

## Compute

CPU only on the login node: `read.py` analyse reads the 67.9 MB joined table and runs ~100
descriptive cells (40 s), `regress.py` runs 72,000 small OLS fits in the same cluster
bootstrap (10 s). No GPU, PBS, Lean, generation or model call. Storage: this record (`analysis.json` 186 KB, `regression.json` 14 KB, scripts).
