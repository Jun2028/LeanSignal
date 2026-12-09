# 386h: the mark on the failures the map cannot pair

**Status: descriptive read, finished. CPU only over the saved 359/365 per-token arrays: no
generation, no GPU, no Lean call, no model.** Pre-registered in [PLAN.md](PLAN.md); two tests
were declared there and both are reported below. **Result:** [analysis.json](analysis.json)
**Freeze:** [freeze.json](freeze.json) **Module:**
`leansignal/analysis/band_unpaired.py` (`run`, `check`, `--self-test`).
**Definition erratum:** [AMENDMENT.md](AMENDMENT.md).

## What the read shows

The 359 mark does not need a passing sibling. On the never-solved failures (the 58% of the failure
stream the paired map cannot read; here read as within-attempt band percentiles, plant reference
0.493, not the map's matched-plant gap) the log-probability at the first printed Lean error line still ranks at the **60th percentile** of the attempt's own
`+-10%` relative-position band, against 0.49 for the matched plants on the same banks. The class split from the paired map is there: `tactic-failed`
lines carry the mark, elaboration errors carry it, and an `unsolved goals` summary line does
not.

| sealed banks, never-solved | failures | theorems | mean percentile (95% CI) | plant reference |
| --- | ---: | ---: | --- | ---: |
| `logprob` (primary) | 1,317 | 109 | **0.604 (0.579, 0.629)** | 0.493 |
| `entropy` | 1,317 | 109 | 0.600 (0.574, 0.625) | 0.492 |
| `mass_above` | 1,317 | 109 | 0.325 (0.297, 0.353) | 0.220 |
| `top20_mean_logprob` | 1,317 | 109 | 0.500 (0.471, 0.529) | 0.497 |

The plant reference is the matched plant of the in-map control read in the same run (1,168
sealed failures, 2,133 plants): a passing sibling planted at the failure's own relative
position. `logprob` and `entropy` read the mark against their plant; `mass_above`'s plant cell
is 0.22, not 0.50, so its level is not read against 0.50 (its paired gap below still
reproduces 359). `top20_mean_logprob` follows 359's direction convention and is not a named
family.

| sealed never-solved, by the first printed header | n | mean percentile (95% CI) | in-map fail / plant |
| --- | ---: | --- | --- |
| `tactic-failed` | 713 | 0.654 (0.625, 0.682) | 0.667 / 0.492 |
| `type-mismatch` | 65 | 0.674 (0.617, 0.729) | 0.701 / 0.504 |
| `unknown-name` | 19 | 0.719 (0.604, 0.824) | 0.722 / 0.450 |
| `parse` | 16 | 0.705 (0.600, 0.784) | 0.658 / 0.322 |
| `other` | 198 | 0.661 (0.613, 0.706) | 0.639 / 0.500 |
| `unsolved-goals` | 306 | **0.422 (0.377, 0.472)** | 0.427 / 0.499 |

The never-solved class means agree with the in-map class means within their intervals (0.654
against 0.667 on `tactic-failed`, 0.422 against 0.427 on `unsolved-goals`), and both sit far
from their class-matched plants. No equivalence test is run; descriptively, the mark is not
visibly weaker on the population the map cannot pair. The one class that does not carry it is
the `unsolved goals` summary, which reads
**below** its band: that line is if anything more confident than its neighbours, consistent
with the paired map's near-level `unsolved-goals` at-line gap.

**The two pre-registered tests.** (1) The pooled sealed never-solved mean is above 0.50:
0.604 (0.579, 0.629). (2) The `tactic-failed` minus `unsolved-goals` contrast is above 0:
**+0.231 (0.174, 0.288)**. Both intervals exclude their null; no multiplicity correction is
claimed for the pair. The valid banks reproduce both: mean 0.628 (0.603, 0.650), contrast
+0.187 (0.138, 0.237).

## Why this read

359's headline is a matched-position excess. It ranks the error line inside the attempt's own
band, but it also needs a plant, so it is computed only on the 1,969 of 5,289 failures (37.2%) on
theorems the same prover solved at least once ([386f](../386f-scope/README.md) measures the
selection; the printed-rule count is 1,969). The other
3,069 failures are on never-solved theorems; 2,420 of them have a first printed error line
that aligns and all 2,420 are read here. A mark that covered only the solvable third would be
a statement about recoverable theorems, not about the failure stream; this read asks whether
the band percentile survives without a sibling. It does.

This is also the decisive within-attempt test the paired design only implies: the comparison
is against the same attempt's own windows at the same relative position, not only against
another attempt.

## Controls and robustness

- **Estimator control.** On the in-map failures of the same four banks the estimator
  reproduces 359: failed 0.632 against planted 0.493 on the sealed banks, gap **+0.139
  (0.113, 0.162)**; 359 read +0.132 (0.108, 0.156) on its own sealed sample. On all four
  banks the gap is +0.150 (0.132, 0.168) over 1,969 failures and 3,579 plants. The interval is
  363's corrected theorem-clustered bootstrap, which groups each theorem's siblings with its
  own failures; the frozen `gap_bootstrap` in 359/360 reuses one pooled sibling array and
  understates the interval (363's original finding).
- **Clipped bands.** 43.4% of the sealed never-solved rows have a `+-10%` band clipped at the
  attempt's edge. The exact self-inclusive null of the rank is `(k-1)/2k`, about 0.498 for
  these bands, so 0.50 is an approximation for every row. The clipped and unclipped rows read
  the same: 0.604 (n = 571) against 0.603 (n = 746), so the result is not a trend artefact of
  the position.
- **Placebo window (pre-registered).** The same statistic at a window 5% earlier in the same
  attempt reads 0.445 (0.426, 0.463): the error line sits 0.159 percentiles above it. The
  5%-later window reads 0.511 (0.492, 0.530), and their average 0.480 (0.467, 0.492) sits
  0.108 above (`+0.073` to `+0.143`). Under all three the mark is not the generic
  line-boundary shape.
- **Per bank.** Goedel sealed 0.623 (446 failures), DeepSeek sealed 0.594 (871); Goedel valid
  0.649 (438), DeepSeek valid 0.613 (665). The direction is the same on every bank; the sealed
  read is the frozen one.

## Population, statuses and guards

The four 359/365 miniF2F banks (Goedel-ProVer-V2-8B and DeepSeek-ProVer-V2-7B, valid and
sealed), reused through 386g's live `derive_bank`, which mirrors the frozen 386 pair map:
failed attempt, `finish_reason` `stop`, restorable code block matching the
verifier's hash, first **printed** error header in the proof body (379), a line in the raw
block grid, and a complete saved `prefill` array. A theorem is never-solved when the bank holds
no passing attempt of it for that prover (386f's definition); `band` rows (the theorem passed
but no plant lies in the `+-2%` band) are kept apart and not read here. Every failed attempt
gets one status; no row is imputed. The statuses per bank are in `analysis.json`
(`population`); the aligned never-solved population matches the earlier count of 2,420 exactly.

The plan, the module and the four banks' input-file digests are hashed in `freeze.json`;
`run` refuses a mismatch and `check` re-runs the whole read and requires `analysis.json` to
reproduce byte for byte. The freeze hashes the plan, the module and the four banks' 488
gen/verify files each; it does not hash the saved feature arrays or the imported modules, so it
pins the input rows' identity, not a re-read of the arrays. The population digest in the
result, and the independent re-derivation of the counts in verification, pin the derived
population. A plumbing
pass before the freeze computed the statistic once; this is therefore a replication of a seen
outcome on a new population, not a blind confirmation, and that is stated in the plan.

## What this does and does not mean

- **Coverage.** The at-line mark is a property of the failure stream's aligned failures, not of
  the solvable third. The strategy's scope sentence can now say that: 2,420 never-solved
  failures carry it without any plant.
- **Selectivity is about the line kind, not the population.** The mark sits on lines where a
  specific check fails — a refused tactic, an elaboration error — and not on the `unsolved
  goals` summary. That is what 379's print-order mechanism predicts: the summary is pinned at
  the declaration's `:= by` and printed when the block closes, so it is not the action that
  failed. The line kind and the mark agree.
- **Not a predictor or a locator.** The alignment selects on the failure, and the read is
  descriptive. It does not rank attempts, point to an edit, or show that a repair loop can use
  the mark; whether the mark beats Lean's message for the next check is still 319's question.
- **Limits.** Two 7-8B provers, one benchmark family (miniF2F), regex class labels from the
  first printed header, and a never-solved theorem defined inside the bank's loaded attempts.
  The percentile is a discrete rank in a band of median size in the hundreds of windows; the
  intervals are theorem-clustered (4,000 replicates, seed 386) and take the discreteness as
  measured.

## Compute

CPU only on the login node: `freeze` 3 s; the frozen read 4-5 min wall (four population
derivations at ~45 s each, the per-attempt array reads and the bootstraps), no GPU, Lean,
generation or API. Storage: `analysis.json` 24 KB and `freeze.json` 1 KB, both tracked; no arrays are
copied.
