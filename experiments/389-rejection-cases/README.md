# 389: what the failure mark looks like pair by pair, and whether the channels coincide

**Status: post-hoc descriptive re-read of the [386 map](../386-failure-map/README.md), written
after the map and its class split. No threshold, usability bar or verdict.** The map reports
means over 1,969 paired failures; a mean can read as if every failure showed it. This record
reads the same frozen pairs one at a time: a token-logprob difference and a within-attempt state
spike per pair, their distributions, their co-occurrence, and one worked case per bank chosen by
the distributions, not by how convincing it looks.

## The question

The map has two step-level channels at the line Lean rejects: the probability of the line's own
tokens, and the movement of the hidden state across the line
([386](../386-failure-map/README.md), [386n](../386n-state-within/README.md)). A mean does not
say **how often a single pair shows each mark**, or **whether the two marks are the same
phenomenon**. If a line can be marked in confidence and unmarked in the state, there is no single
internal failure state to describe.

## Design

- **Population.** The corrected first-printed map (digest `6f0b673e…`): 1,969 failures and
  3,579 passing siblings over four miniF2F banks (Goedel-ProVer-V2-8B, DeepSeek-ProVer-V2-7B;
  valid and sealed). Headline cells are the `tactic-failed` class; all-class cells are in
  `cases.json`.
- **Token mark.** Δ = mean log-probability of the failure's target-line tokens minus the
  sibling's aligned line, from the map's own line rows (`region='line'`, `pair_sample` = failure
  sample). Negative means the failing line is less likely.
- **State mark.** S = log hs_shift(+1) − mean(log hs_shift(0), log hs_shift(−1),
  log hs_shift(−2)), the [386n](../386n-state-within/README.md) within-attempt contrast at the
  deepest layer; D = S_failure − S_sibling. Positive means the rejected line's movement is above
  the attempt's own preceding lines more than the sibling's aligned line is.
- **Co-occurrence.** The share of pairs with both marks (Δ < 0 and D > 0) against the product of
  the two marginal shares, the share expected if the marks were independent across pairs; Pearson
  r; 95% intervals resample theorems (2,000 replicates, seed 386). The state columns (`D>0`,
  `both`, `expected`, `excess`, `r`) use the pairs with all four boundaries — a measurable `D` —
  not the full `n`; the product uses those marginals.
- **Case.** Per bank, the refused-step pair closest to both marginal medians in robust sigmas
  (IQR/1.349 per axis), the Δ median over the pairs with a measurable spike; ties broken on the
  theorem and sample ids. Its percentile on each axis is in `cases.json`, so the reader can see it
  is typical, not the best case.

## What the pair-level read shows

| bank | n | Δ<0 | median Δ | mean Δ | q10 Δ | q90 Δ | D>0 | median D | both | expected | excess [95%] | r [95%] |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| DeepSeek valid | 444 | 71% | −0.040 | −0.092 | −0.363 | +0.085 | 62% | +0.127 | 44% | 43% | +0.009 [−0.011, +0.027] | +0.029 [−0.071, +0.122] |
| DeepSeek sealed | 647 | 75% | −0.049 | −0.093 | −0.263 | +0.068 | 64% | +0.194 | 46% | 46% | +0.004 [−0.016, +0.025] | +0.057 [−0.035, +0.140] |
| Goedel valid | 439 | 76% | −0.066 | −0.127 | −0.425 | +0.072 | 64% | +0.238 | 49% | 47% | +0.024 [+0.003, +0.046] | −0.095 [−0.229, +0.035] |
| Goedel sealed | 718 | 76% | −0.065 | −0.106 | −0.353 | +0.080 | 68% | +0.249 | 50% | 50% | +0.001 [−0.017, +0.018] | +0.034 [−0.067, +0.137] |

1. **The token mark is a distribution shift, not a per-case certainty.** It is present in
   71–76% of refused-step pairs. The median pair differs by 0.04–0.07 nats (4–7% less likely);
   the mean is 0.09–0.13 (the map's 9–13%) because the marked tail is larger. A single case is
   weak evidence; the population is the evidence.
2. **The state mark is a majority, not a universal.** D is positive in 62–68% of pairs, median
   +0.13 to +0.25 log units (about +14% to +28% in movement across the line).
3. **No detectable dependence between the marks at this size.** Both are present in 44–50% of
   pairs, within 2.4 points of the 43–50% expected under independence; the excess is +0.001 to
   +0.024 and three of four intervals include zero (Goedel-valid's is slightly positive). Pearson
   r is −0.09 to +0.06. **A line marked in confidence is not consistently more likely to be
   marked in the state** (three of the four banks; Goedel-valid is slightly positive), but this
   does not separate one cause from two: with each mark present in only 62–76% of refused-step
   pairs, one shared cause seen through two noisy detectors would also co-occur near the
   independent rate (394's caveat); controlling for line and prefix length does not change the verdict.

### The four typical cases

| bank | theorem | fail → sibling | rejected line | Lean's first error | Δ | D |
| --- | --- | --- | --- | --- | ---: | ---: |
| Goedel valid | `amc12b_2002_p11` | 0 → 5 | `omega` | omega could not prove the goal | −0.062 | +0.221 |
| Goedel sealed | `mathd_numbertheory_321` | 1 → 2 | `rw [← mul_right_inj' …]` | failed to synthesize | −0.065 | +0.243 |
| DeepSeek valid | `mathd_algebra_144` | 9 → 0 | `omega` | omega could not prove the goal | −0.028 | +0.158 |
| DeepSeek sealed | `amc12_2001_p5` | 1 → 2 | `<;> omega` | omega could not prove the goal | −0.035 | +0.211 |

The Goedel-valid case is the whole mark in one line. The failed attempt wrote a line whose only
content is `omega`; the model gave that word probability 0.70 (log-probability −0.36), while its
sibling's aligned `have` line averaged 0.89 (−0.117), a line-mean gap of −0.062 nats. Lean's
answer is `omega could not prove the goal`. The movement across that line is `hs_shift(+1) = 839`
against 759, 348 and 598 at the attempt's own three preceding boundaries (S = +0.44); the
sibling's aligned line is 697 against 487, 876 and 412 (S = +0.22), so D = +0.22. The mark is
legible in the probability and in the movement, and it is small: a 0.06-nat line gap and a 25%
relative spike (0.22 log units), not a detector. Three of the four typical refused lines are
`omega` calls; the most common refused tactic is `nlinarith` (398 of 1,234 refused-step
failures), so the worked cases are not the most frequent tactic.

## What it means

- **The map's headline is a population claim, and the packet must say so.** "In about
  three-quarters of refused-step pairs" is the honest per-case form of the 9–13% mean.
- **No detectable dependence, not proven separateness.** The token and state channels mark
  different pairs at close to the independent rate; the internals are several weak, largely
  separate-looking traces at the rejection, and none of them locates or ranks the failure. At
  62–76% marginal rates neither one shared cause nor two is excluded.
- **The typical case is still legible**: a failed `omega` line, the probability on the word the
  model chose, Lean's refusal, and the state movement across the line.

## What it does not cover

- **Attention's per-pair overlap.** The [attention read](../386b-failure-attention/README.md)
  and its [per-head follow-up](../388-per-head-attention/README.md) are aggregate cells, not
  crossed with the token/state pairs here.
- **Length and surprise, controlled.** Joint partials (line plus prefix length, tokens
  before the line) stay between −0.12 and +0.04 on the four banks, every refused-cell
  95% interval including zero: no masking. (Prefix-only reaches +0.06; shorter lines carry
  larger state movement ([386n](../386n-state-within/README.md)), verdict unchanged.)
- **Never-solved failures and causality.** The map's paired population is 1,969 of 5,289 failed
  attempts ([386g](../386g-within/README.md), [386h](../386h-band-unpaired/README.md)); nothing
  is intervened on, and other provers, scales and benchmarks are outside.

## Reproduce

From the repository root, with the map's frozen pairs and joined table outside Git:

```
python3 experiments/389-rejection-cases/cases.py self-test
python3 experiments/389-rejection-cases/cases.py analyse
```

`cases.py` reads `work/leansignal-386/data-printed/pairs.json` (refusing any digest
but `6f0b673e…`) and `work/leansignal-386-printed/table.csv`, and writes
[cases.json](cases.json): the distributions, the overlap cells, and the four cases with their
token-level log-probabilities and source lines. It imports the map's classifier
(`failure_class_gap.class_of_printed`) and alignment (`failure_map.align`, `line_records`) rather
than re-deriving them; `self-test` checks the log-ratio spike, the percentile pick and the
empty-shift guard.

## Compute

CPU only on the login node: one streaming pass over the 68 MB joined table (about 7 s) plus the
four case reconstructions (about 2 s each), and the partial-correlation bootstrap;
about 25 s wall and 199 MiB peak (203,948 KiB max RSS,
two runs). No GPU, Lean
verification, generation, model or API call. The underlying extractions are the map's (PBS
`XXXXXX`, 44 GPU-minutes) and the pre-error state's (PBS `XXXXXX`), priced in their records.

