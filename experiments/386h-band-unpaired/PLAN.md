# 386h plan: the position-matched mark without a plant

**Status: pre-registration, written before the frozen read.** No threshold, usability bar,
decision rule or verdict is declared. CPU only over the saved 359/365 per-token arrays;
nothing is generated, verified or trained.

## Question

359's mark is written as a matched-position excess. A failed attempt's log-probability at the
line of the first Lean error ranks at the 64th percentile of its own `+-10%` relative-position
band, against the 50th for the same theorem's passing attempt planted at the same relative
position: `+0.132 (0.108-0.156)` over 1,247 sealed failures. That read needs a passing sibling,
so it covers 1,969 of 5,289 failed attempts (37.2%), every one on a theorem the same prover
solved at least once ([386f](../386f-scope/README.md)).
The other 3,069 failures (58.0%) are on theorems the prover never solved; there is no plant to
compare against, and none of them is in the paired read.

The band percentile, however, is computed **inside one attempt**: it asks only whether the
window at the error line is more uncertain than the other windows of the same attempt's
`+-10%` band. Nothing in that statistic needs a sibling. This read computes 359's exact
statistic on the aligned never-solved failures and asks whether the mark, and its split by the
kind of line Lean names, survives without a plant.

## Population

The four 359/365 banks (`goedel-minif2f`, `goedel-minif2f-test`, `deepseek-minif2f`,
`deepseek-minif2f-test`), reused through [386g](../386g-within/README.md)'s live
`derive_bank` (`leansignal/analysis/failure_within_attempt.py`), which mirrors the frozen
386 pair map and keeps every aligned failure that found no plant. A failed attempt enters when
`finish_reason` is `stop`, its code block is restorable and matches the verifier's hash, the
first **printed** error header (379, `first_error_line`) falls in the proof body on a raw-block
line, and the saved per-token arrays have the attempt's token length. A theorem is
`never-solved` when the same bank holds no passing attempt of it for that prover — 386f's
definition — and `band` when the theorem passed but no sibling lies within the frozen `+-2%`
band. `band` rows are reported, not pooled with `never-solved`. Every failed attempt gets one
status; no row is imputed.

Under the printed rule the aligned never-solved population is 2,420 failures (the count
carries), split by bank in the result. The in-map population is the frozen 386 pair map, read
here only as the control that the estimator reproduces the paired result.

## Statistic

Exactly 359's `near_percentile` (`leansignal.analysis.error_localisation`), unchanged:

- the 16-token mean (stride 4) of a per-token family, at the window centred nearest the first
  printed error line's token-centre;
- its rank among the attempt's own windows whose centres lie within `+-10%` of the proof
  length of that centre; percentile = share of those windows more uncertain than the error
  window (`logprob` lower = more uncertain; `entropy` and `mass_above` higher = more
  uncertain);
- the error window is the one nearest the line's token-centre, not the last token before the
  line: the `dec` frame of the attention and hidden-state reads is a different position.

`logprob` is the primary family (the one 359 froze); `entropy` and `mass_above` are reported
beside it. The line's class is `class_of_printed` (379's first printed header, 360's
vocabulary: `tactic-failed`, `unsolved-goals`, `type-mismatch`, `unknown-name`, `parse`,
`other`).

## Nulls and pre-registered tests

Under no local mark, a window at the centre of its own symmetric band has expected rank 0.50.
The estimator's empirical null is the matched **plant** cell of the in-map control: 359 read
0.50, and this read re-computes it on the same four banks. A band clipped at the attempt's
edge has fewer windows on one side; those rows are reported separately as a sensitivity, and
the primary does not exclude them.

Two tests are pre-registered, both directional and both expected from the paired reads:

1. **The mark generalises.** Pooled over the two sealed banks, the never-solved failures'
   mean `logprob` band percentile is above 0.50 (95% theorem-clustered bootstrap interval
   excluding 0.50). Expectation from [386g](../386g-within/README.md): the never-solved
   failures' line-vs-before gap reproduces the in-map one, `-0.143` to `-0.063` nats on
   `tactic-failed`.
2. **The split by line kind generalises.** The same population's `tactic-failed` minus
   `unsolved-goals` mean percentile difference is above 0 (95% interval excluding 0).
   Expectation from [386c](../386c-class-gap/README.md)/[386d](../386d-line-shape/README.md):
   a refused tactic line carries the mark, an `unsolved-goals` summary line does not.

Each interval is reported as computed; no multiplicity correction is claimed for the pair and
the result says so. Everything else — the valid banks, each class's own mean, the other two
families, the in-map failed/plant cells, the clipped-band split, the band size, and a placebo
window at the same attempt 5% earlier in relative position — is descriptive and carries no
test.

The bootstrap resamples **theorems with replacement** (4,000 replicates, seed 386), keeping all
of a theorem's failures together; the class contrast is computed inside each resample. The
point estimates are the plain failure-weighted means.

## What a null would bound

At these two 7-8B provers on these four banks, a never-solved population whose mean percentile
is 0.50 would say the at-line mark is a property of failures on solvable theorems, not of the
failure stream, and the 359 headline would have to stay scoped that way. A class contrast of 0
would say the split by line kind is a property of the paired design.

## Freeze and read discipline

`freeze` hashes this plan, the module and the input row digests before any statistic is read;
`run` refuses a mismatch and writes one result. `check` re-runs the whole read into a temporary
folder and requires the committed result to reproduce byte for byte. The module is
`leansignal/analysis/band_unpaired.py` (`run --out`, `check --record`, `--self-test`).

A plumbing pass before the freeze confirmed that the arrays load, the band has at least three
windows for every aligned never-solved row (no percentile is undefined), and the estimator
reproduces the in-map plant mean near 0.50. That pass also computed the statistic itself; the
frozen read is therefore a replication of a seen outcome, not a blind confirmation, and the
result says so. The design, population, nulls and two tests above were fixed from the prior
paired and within-attempt reads, not from that pass.

## Compute

CPU only on the login node: the four `derive_bank` passes, the per-attempt array reads and the
bootstraps; no GPU reservation, no generation, no Lean verification, no API.
