# 359: can the model's per-token parameters mark where Lean's first error is?

**One confirmatory CPU read of the development pilot; frozen before any sealed verdict is
joined to a per-token feature.** This is the junction test: instead
of correlating the model's quantities with difficulty, do the per-token probabilities the
model emits during generation mark the place where Lean will refuse the proof? If they do,
a generation-time signal can point a repair at the suspect span. If they do not, the Lean
signal — if it exists anywhere — is not carried by model probabilities and the repair loop
must be driven by Lean's messages instead (237, 319).

## Why

The model-internal family is so far: whole-proof confidence and a linear hidden-state probe
do not rank attempts within a theorem (025); the prompt state ranks theorems by difficulty
(197); proof-text agreement across a pool ranks attempts (340). None of those asks where,
inside one failed proof, Lean will refuse it. The per-token features already extracted for
the sealed banks (`prefill-v1`: per-output-token `logprob`, `entropy`,
`top20_mean_logprob`, `mass_above`) make that answerable without any new generation or
Lean run: align Lean's first reported error line to its generated tokens, rank the error
window among windows in the same +-10% relative-position band of the same proof, and
compare against the same band of the same theorem's passing attempts (the sibling plant,
which is the position- and band-matched null).

Development pilot (un-frozen, valid splits, two provers): the near-band percentile of
failed-error windows averaged 0.542 (Goedel, 1,018 failures) and 0.505 (DeepSeek, 1,161)
against 0.500 for the plants; the globally most uncertain window sat ~50-60% of the proof
from the error. The pilot was a localisation disproof with a possible weak excess, not a
measurement — the sealed read is the measurement.

## Population

The sealed miniF2F-test banks (051/107):

| bank | prover | split |
| --- | --- | --- |
| `goedel-minif2f-test` (`002-rollouts-v2-20261114`) | Goedel-ProVer-V2-8B | test |
| `deepseek-minif2f-test` (`054-second-prover-test-20261114`) | DeepSeek-ProVer-V2-7B | test |

Loaded attempt: `finish_reason == "stop"`, code restorable through `full_code`, sha256
equal to the verifier row's `code_sha256` (the 144 population). A failed attempt enters
the primary only if it also has: a first Lean `error:` line in the proof body (not the
statement/header), saved messages not at the 4,000-character cap, a restorable raw code
block, token alignment, per-token features, and at least one passing sibling. Yield (and
each exclusion) is reported; excluded rows are never imputed.

## Signal and reads

- **Near-band percentile (primary quantity)**, one per per-token family: for the error
  window (16-token mean log-probability, stride 4), the share of band windows (centres
  within +-10% of the proof length around the error centre) that are more uncertain than
  the error window. The four families, all read identically: `logprob` (primary),
  `entropy`, `top20_mean_logprob`, `mass_above`.
- **Gap (primary)**: mean failed percentile minus mean sibling-plant percentile, pooled
  over both banks, theorem-clustered bootstrap (4,000 replicates, seed 359); per bank as
  replication.
- **Secondaries (descriptive per bank)**: global-band percentile, argmin-window distance
  (relative), and the share of attempts whose argmin window sits within the band.

## Decision rule

- **CONFIRMED-LOCALISES** iff the pooled `logprob` gap is >= **0.10** with the 95%
  lower bound > 0.
- **TRACE** iff the pooled gap's 95% lower bound is > 0 but the gap is < 0.10.
- **NO-LOCALISATION** otherwise.

The other three families are descriptive secondaries under the same quantity; no bar is
declared on them.

## What it cannot say

- Two 7-8B provers, one benchmark family (miniF2F-test). Nothing about scale, other provers
  or attention (the per-token token arrays are saved; attention weights are not).
- The first reported error line is Lean's first elaboration failure, not necessarily the
  causal root of the failure after it; a null does not show the model knows nothing about
  its proof — only that its emitted per-token probabilities do not mark the refusal locus.
- A trace or confirmation does not by itself build a repair tool: using the band as a
  repair target is the next design, gated on this read.

## Frozen files and commands

- Module: `leansignal/analysis/error_localisation.py` (self-test registered in
  `tests/test_self_tests.py`).
- Freeze: `freeze.json` — this module, this plan, and a digest over every `gen/test` and
  `verify/test` file read.
- Pilot: `python3 -m leansignal.analysis.error_localisation pilot --banks goedel-minif2f,deepseek-minif2f`
- Read: `python3 -m leansignal.analysis.error_localisation analyse --banks goedel-minif2f-test,deepseek-minif2f-test --freeze experiments/359-error-localisation/freeze.json --out experiments/359-error-localisation/analysis.json`
