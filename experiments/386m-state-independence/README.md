# 386m: the hidden-state shift survives equal token surprise

**Status: post-hoc descriptive control on the [386](../386-failure-map/README.md) map's joined
table, written after the primary read. No threshold, bar or verdict.** The read asks whether the
fifth signal is a second reading of the line or the first four read again: the shift's excess
survives equal token surprise, while the token signals' own gaps shrink to a residue (`entropy`)
or vanish (`mass_above`).

## The question

[386](../386-failure-map/README.md) reads five signals at the line Lean rejects. Four —
`logprob`, `entropy`, `mass_above`, `top20_mean_logprob` — are functions of one next-token
distribution; the fifth, `hs_shift`, is the representation movement across the same line. The
26th critic pass (finding 2) names the
missing control: the shift spans the same tokens whose probabilities produce the confidence mark,
so the map may be one confidence distribution read five ways rather than five signals.

This read prices that confound. If the failed attempt's excess movement were carried by the
surprise of the tokens it wrote, then conditioning on the failure-versus-plant surprise gap must
remove the movement excess.

## Design

- **Population.** The map's frozen paired population (1,969 failures, 3,579 plants). The joined
  table supplies each attempt's mean token signals at the line and the boundary shift across it
  (`hs_shift_l1..l4` at `line_index` +1). **3,527 pairs over 1,950 failures** have both; 52 pair
  rows lie at the stored grid's edge and have no +1 boundary row. The drop is the state join's,
  not a selection on signal values.
- **Per pair.** `d_lp` is the failure's mean line log-probability minus its plant's; `d_hs` is
  the failure's shift minus the plant's. Positive `d_hs` is more movement, negative `d_lp` is
  less confidence.
- **Conditioning.** Keep the pairs with `|d_lp|` ≤ 0.05 nats (a 0.10 sensitivity) and recompute
  the failure/plant mean-shift ratio on them. Estimator and replay convention are the length
  control's estimand: paired ratio of means, 2,000 theorem-clustered replays, seed 386.
- **Positive control.** The same conditioning on the other token signals. `entropy` and
  `mass_above` are functions of the same distribution as `logprob`, so the conditioning must
  remove their gaps; if it cannot, the method is blind and the shift's survival means nothing.
- **Class split.** The map's first printed class ([386c](../386c-class-gap/README.md)); reported
  for `tactic-failed`, the class the token mark and the shift both mark, and pooled.

The pooled check recomputes all 32 hidden-state cells of the map's `figure-data.csv` from the
same table (largest mean difference 2.8e-08), the unconditional `tactic-failed` ratios agree
with [386l](../386l-state-class/README.md)'s class cells to 0.01 (this read needs both sides of
a pair, so it drops a few more rows), and the population digest, freeze and table sha256 are
checked before the read.

## What it shows

`tactic-failed`, deepest layer, 95% theorem-clustered interval; "matched" is `|d_lp|` ≤ 0.05.

| bank | pairs / matched | shift ratio, all pairs | shift ratio, matched | entropy gap, all | matched | `mass_above` gap, all | matched | `top20_mean` gap, all | matched |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| DeepSeek valid | 438 / 164 | 1.104 (1.038–1.169) | **1.127** (1.027–1.237) | +0.081 | +0.030 | +0.026 | +0.000 | +1.654 | +0.999 |
| DeepSeek sealed | 635 / 245 | 1.125 (1.075–1.173) | **1.130** (1.051–1.198) | +0.080 | +0.020 | +0.023 | −0.000 | +0.808 | +0.077 |
| Goedel valid | 427 / 144 | 1.177 (1.073–1.279) | 1.071 (0.966–1.199) | +0.113 | +0.025 | +0.037 | −0.002 | +2.545 | +1.890 |
| Goedel sealed | 710 / 231 | 1.207 (1.123–1.297) | **1.137** (1.056–1.219) | +0.099 | +0.023 | +0.033 | −0.002 | +1.955 | +0.624 |

1. **The shift's excess survives equal token surprise.** Within the marked class the ratio is
   1.10–1.21 over all pairs and 1.07–1.14 on the matched subset; three of the four matched
   intervals exclude 1, the fourth is level with wide bounds. The shallowest layer behaves the
   same (1.07–1.14 → 1.10–1.14 on all four banks). So the movement is not carried by the line's
   mean token probability.
2. **The conditioning is not blind.** On the same matched subset the token gaps collapse:
   `mass_above` +0.023–0.037 → −0.002–0.000 (removed entirely, as a function of the same
   distribution must be), and `entropy` +0.080–0.113 → +0.020–0.030 (63–78% removed; the
   residue, whose interval stays above zero, is the two signals' imperfect coupling and the
   matched subset's remaining −0.006 to −0.008-nat `logprob` gap). The top-20 proxy
   (`top20_mean_logprob`) shrinks less, 26–90%, and keeps a large residue in three banks: it is
   the token signal least coupled to the mean log-probability, and the conditioning removes what
   the token signals share with that mean, not each signal's own content. The shift's ratio, by
   contrast, is unchanged within its intervals: the conditioning that removes most of the token
   family's gaps does not remove the movement excess.
3. **The two gaps are not coupled pair-by-pair.** Within `tactic-failed` the Spearman
   correlation between `d_lp` and `d_hs` is +0.066, +0.064, −0.072, −0.069 (all intervals span
   zero); at theorem level it is −0.087, +0.030, −0.212, −0.064, none excluding zero. Two
   measures can both mark a class without agreeing on which attempt.
4. **Pooled over classes** the same holds with a smaller margin: 1.083–1.157 over all pairs →
   1.028–1.121 matched. The pooled ratio is diluted by the class the token mark does not touch
   ([386d](../386d-line-shape/README.md)); that class is the subject of the class split of
   the shift ([386l](../386l-state-class/README.md)), not this control's.

## What it does not say

- It conditions on the **mean** line log-probability, the map's own token signal. A per-token
  surprise pattern that leaves the mean unchanged is not conditioned, and could still drive the
  shift.
- The matched subsets are 33–39% of the class's pairs, so their intervals are wide; Goedel
  valid's deepest-layer cell is not separated.
- A ratio above 1 is a descriptive excess, not a usable signal: no bar, no per-attempt
  prediction, no decision rule (the map's stop rule still holds).
- The pair-level correlation is attenuated by both measures' noise; the theorem-level read is
  the coarser aggregation, and it is not stable across banks, which is why this record states no
  coupling rather than a small one.

## Compute

CPU only on the login node: one streaming pass over the 68 MB joined table, 36 cells (four
banks × three classes × all-pairs plus two tolerances) and 324 theorem-clustered bootstrap loops,
65 s wall, about 110 MB peak. No GPU, PBS, Lean, generation, model
or API call.

## Reproduction

```bash
python3 experiments/386m-state-independence/read.py self-test
python3 experiments/386m-state-independence/read.py analyse \
  --out experiments/386m-state-independence/analysis.json # byte-identical on re-run
python3 -m unittest tests.test_repository tests.test_structure
python3 agent-rules/checks/garden.py --check
```

The table (`work/leansignal-386-printed/table.csv`) and the frozen pairs are outside
Git; the script checks both digests before reading and refuses on mismatch.

Related to
[386](../386-failure-map/README.md); the length control is in 386, the class split of the shift is 386l
the pre-error state read is [361](../361-step-states/README.md).
