# 402: repair-parent selection and tactic-search allocation

**Status: read (same assortment as the synthesis, Attempt and Search-decision rows).** Every
number below was re-checked against the data files listed in [analysis.json](analysis.json),
which carries their hashes. Development banks only: miniF2F validation theorems previously
exposed, final test unopened. Intervals resample theorems, keeping repetitions together.

## What was tested

Two search decisions, kept apart from whole-attempt ranking. *Repair-parent selection* chooses
one already-failed proof for a fixed repair action; its utility is the selected parents' mean
fresh repair success, theorems weighted equally, uniform selection the reference. *Tactic-search
allocation* chooses which open state receives a fixed extra-sample quota inside one search
procedure; its outcome is verified solve rate. A score that separates correct proofs from
failures need not rank failures by repair prospects, so neither cell estimates the other's value.

## Attempt side: variants and a trace audit

Concentration is defined on the reported top-20 head as `C(k,t) = -(1/k) sum log p(t,j)`,
distinct from the sampled token's log-probability. With `Z` the head mass and `q` the head
renormalised, `C = log k + KL(uniform || q) - log Z`: head shape plus mass outside the head.
Sequences are summarised by the mean, the minimum 64-token window mean, the mean of the lowest
decile of window means, and the final-window mean. Censored entries (a sentinel value for an
unreported log-probability) are excluded by requiring exactly `k` finite, nonpositive,
non-sentinel values; missing positions stay missing.

A historical trace audit motivates that rule without testing the score: in 1,356 copied rows
every stored normalised confidence equals one, and 25,202,475 of 29,252,260 reported head
entries (86.16%) are sentinels. A constant score supplies no ranking, and the rows are an
observation check, not a rerun.

On already-generated initial responses (180 validation theorems, 714 scored candidates,
48 mixed-outcome groups), within-theorem concordance is near chance: mean concentration 0.460,
sampled likelihood 0.552, lower head entropy 0.556, fewer proof tokens 0.554. Selecting one
response per theorem moves strict success by -0.83 pp (concentration), +1.39 pp (likelihood),
+1.94 pp (entropy) and +1.39 pp (length) against uniform 36.39%. Pooled AUROC pools across
theorems and answers a different question; the within-theorem figures are the Attempt-row claim.

## Search decision 1: which failed proof to repair

Predictors fitted on 123 failed parents from 64 validation theorems were frozen before fresh
repairs on the other 180. Of those, 67 theorems stayed unsolved with at least two eligible
parents; 304 parents received three fresh repairs each (912 requests, all outcomes known).

| rule (vs uniform 6.38%) | selected success | difference (pp, 95%) |
| --- | --- | --- |
| higher mean concentration | 7.46% | **+1.08 (-2.74, 4.93)** |
| higher sampled likelihood | 9.95% | +3.57 (-0.33, 7.96) |
| fewer compiler errors | 7.84% | +1.45 (-1.29, 4.81) |
| shorter proof | 8.46% | +2.07 (-1.49, 6.51) |

No interval excludes zero, so no rule establishes an allocation gain on this bank. Adding
attention heads over matched probability rescoring changes utility by **-1.99 pp (-4.98, 0.0)**
for one local scorer and **-0.50 pp (-1.49, 0.0)** for the other. The two scorers read the same
bank and repairs, so they are two scorers, not two replications. An earlier development cohort
(27 complete groups, five fresh repairs per parent) reads the same way: concentration -1.67 pp
(-6.67, 3.52).

A fixed replication under a second repair recipe (1,824 requests, three new repairs per parent
per recipe on the same 180 theorems) gives Pro-recipe concentration minus uniform **+2.53 pp**
(marginal 95% -2.82 to 8.04; family-adjusted -3.52 to 8.79) and a Pro-minus-Flash difference in
concentration benefit of **+2.61 pp** (family-adjusted -4.64 to 9.99). The declared decision is
inconclusive: the intervals allow useful effects and zero, with no further repetitions run.

## Search decision 2: where to spend the next tactic samples

Four policies shared one likelihood-ordered frontier, the same 4-sample extra quota per round,
and the same caps (64 calls, 4,096 output tokens, depth eight): give extras to the higher- or
lower-scoring state, randomly, or split uniformly. State score is the maximum mean tactic-body
logprob over first observations of distinct tactic bodies. All 1,888 searches finished
(236 theorems x 4 policies x 2 repetitions).

| extra-sample policy | verified / 472 | solve | vs random (pp, family 97.5%) |
| --- | --- | --- | --- |
| random state | 251 | 53.18% | reference |
| uniform split | 249 | 52.75% | -0.42 (secondary) |
| lower likelihood | 242 | 51.27% | **-1.91 (-4.87, 0.85)** |
| higher likelihood | 257 | 54.45% | **+1.27 (-1.69, 4.45)** |

The prospective advancement bar was 5 pp (one more solved theorem per twenty at the same cap).
Both adjusted upper bounds fall below it, so this likelihood-allocation intervention stops in
this setting. That is a bound relative to the chosen bar under the bootstrap assumptions: the
shared frontier itself was never compared against no frontier, and smaller gains stay possible.

## Compute

CPU-only record synthesis from saved data files: no GPU, generation, Lean or API call in this
record. The underlying runs are priced in their source artifacts (52,163 generation calls and
2,970,134 charged output tokens for the tactic batch; 912 fresh repairs in the frozen
validation; 1,824 in the recipe replication). Model tokens for the synthesis: unavailable, not
zero.
