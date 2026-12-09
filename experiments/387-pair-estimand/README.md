# 387: which paired summary of the hidden-state shift is evidence of an excess?

**Status: read.** The hidden-state result has been summarised three ways. This record prices
all three on the same frozen pairs, so the choice of summary stops being a matter of taste.

## The question

The hidden-state read is **paired**: a failing attempt is compared with the same theorem's
passing attempt at the same relative position, and the result is "the failure moves X% more
across the rejected line than its plant does across its matched line". Three summaries have
carried that sentence:

- **ratio of means** (`mean(f) / mean(s)`) — the 386 map, 386l, 386m and 386o;
- **geometric pair ratio** (`exp(mean(log f - log s))`) — the typical pair's fold change;
- **mean of per-pair ratios** (`mean(f / s)`) — quoted on the strategy page while the length
  control was argued (9–18% for DeepSeek against 2–5% as a ratio of means).

They disagree exactly where the argument is live: on DeepSeek's sealed bank the third
summary's interval excludes 1 and the first two do not.

## Why the third summary has no null at 1

For positive values, `E[f/s] * E[s/f] >= 1` by Cauchy–Schwarz, with equality only when every
pair carries the same ratio. So when the roles hold no information at all, the mean of pair
ratios still sits above 1 — by about `exp(sigma^2)`, the read's pooled log-scale variance,
with pairs whose plant value is small pushing it hardest. Its interval is therefore read
against its own **no-effect level**, measured from the same pairs as
`sqrt(mpr(f,s) * mpr(s,f))`: the geometric mean of the two directions of the identical read.
That is 1 exactly when a summary is free of the bias, and it is above 1 here by 5.0–15.7%.
Dividing it out of the mean of pair ratios lands on the geometric pair ratio, which is also
exactly antisymmetric under swapping the roles and so is read against 1.

`leansignal/analysis/paired_estimand.py` implements all three, and its self-test pins the
property: on pure-noise lognormal pairs with a 0.30 log-scale spread the mean of pair ratios
sits at 1.096 against `exp(0.09) = 1.094` and its interval excludes 1 in 49 of 80 no-effect
reads, while the other two do so in 2 and 3 of 80.

## The read

Refused-tactic failures, target lines matched within ±2 tokens, layer 4, position +1 — the
cells 386l's class length control turns on. `rom` is the ratio of means, `gpr` the geometric pair
ratio, `mpr` the mean of pair ratios and `level` its no-effect level; the last column divides
`mpr` by `level`.

| bank | pairs | theorems | rom | gpr | mpr | level | mpr / level |
| --- | ---: | ---: | --- | --- | --- | ---: | ---: |
| DeepSeek valid | 72 | 32 | 1.016 | 1.040 [0.943, 1.143] | 1.091 [0.988, 1.199] | 1.050 | 1.040 |
| DeepSeek sealed | 89 | 47 | 1.050 | 1.079 [0.989, 1.184] | 1.181 [1.056, 1.331] | 1.083 | 1.091 |
| Goedel valid | 61 | 30 | 1.180 | 1.213 [1.070, 1.397] | 1.395 [1.198, 1.630] | 1.145 | 1.219 |
| Goedel sealed | 118 | 54 | 1.260 | 1.327 [1.172, 1.486] | 1.539 [1.333, 1.743] | 1.157 | 1.330 |

The ratio of means reproduces 386l's committed matched cells to the last digit (64 of the
68, largest difference 0.0; the four omitted are n=1 cells, which carry no interval), so this
is the same pair population. The gate counts every classified failure of a bank, paired or
not, as 386l's does. The analysis also holds the all-classes cells, and there the mean of
pair ratios reproduces the map's length-control numbers (1.097/1.140 and 1.335/1.535,
quoted in 386 as 1.10/1.14 and 1.33/1.54).

**What it shows.**

1. The 1.181 for DeepSeek sealed is the level times a residual: its own no-effect level on
   those pairs is 1.083, so the corrected mean of pair ratios (1.181 / 1.083 = 1.091) sits
   beside the geometric summary (1.079), both consistent with 1. On these pairs its interval
   excluding 1 does not separate a failure from its plant — the level must be compared, or
   an antisymmetric summary read against 1. (Exclusion of 1 is not worthless in general: a
   constant fold change gives all three summaries the same value with level 1, and an
   interval excluding 1 then does separate; it is not by itself evidence.)
2. Read against 1, neither DeepSeek bank separates: 1.040 (interval to +14%) valid and 1.079
   (+18%) sealed, so an excess up to about a fifth is compatible with the data.
3. Goedel separates under both: 1.213 (+21%) and 1.327 (+33%) as pair-level summaries,
   larger than its 1.180 and 1.260 ratio of means. The pair-level summary is the one that
   matches the sentence "more than its matched plant".

The strategy page's hidden-state bullet now says this range instead of quoting the biased
summary as support. The whole read is in `analysis.json` (172 cells: every bank, every class
with at least 20 classified failures in the bank, four layers, all pairs and matched pairs).

## What a null would bound

This prices three summaries of the same layer-4 cells. It does not extend to the other
layers, positions or populations, and it does not revisit the pairing: the pairs are the map's
frozen ones, matched as 386l matched them, and a class enters on its failure count as in
386l. A read that wants the arithmetic mean of pair ratios reports its no-effect level
beside it.

## Reproduction

```
python3 -m leansignal.analysis.paired_estimand self-test
python3 experiments/387-pair-estimand/read.py
```

Inputs are the map's frozen `pairs.json` (digest `6f0b673e…`) and joined table
(`work/leansignal-386-printed/table.csv`, sha256 pinned in the map's
`map.json`); the read refuses a population that does not match either.

## Compute

CPU only on the login node, about 6 s wall (population rebuild, 172 cells and 3 × 2,000
theorem-clustered replays); no GPU, PBS, Lean, generation or model call.
