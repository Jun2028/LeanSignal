# 398 plan: hidden-state and attention at later error lines

**Status: pre-registration, written before any later-site weight is read.**
No new generation, no Lean call, no threshold, usability bar or verdict.
This record queues two teacher-forced passes over saved attempts on the free
`auto_free` queue and fixes the cells the later read will report.

## What is missing, and what is not

The commissioned ProofNet# cell — DeepSeek-ProVer-V2-7B on ProofNet#
failures/plants — cannot be extracted, because no such saved attempts exist.
Both ProofNet# generation banks (038 valid, 145 test) ran Goedel-ProVer-V2-8B
only; the 32B ProofNet bank is Goedel-32B; no DeepSeek generation on any
ProofNet bank exists in the saved runs. The Goedel half of ProofNet# is already
complete across all three channels: token signals ([386k](../386k-proofnet-mark/README.md),
153 failures / 254 plants / 25 theorems), hidden state ([361](../361-step-states/README.md)
descriptive: AUROC 0.655 on the same 153/254), attention
([386b](../386b-failure-attention/README.md) proofnet-test bank, same rows).
A DeepSeek ProofNet# cell would need fresh generation and Lean verification,
which is a generation study, not an internals extraction, and is pre-registered
as such in the README; it is not queued here and no coverage is claimed.

What is genuinely missing is the hidden-state and attention read at **later**
error lines. [386p](../386p-later-errors/README.md) read only saved token
log-probabilities at later sites; its stored boundary states cover only the
first line ([386](../386-failure-map/README.md) captured the first line's
window) and [386b](../386b-failure-attention/README.md) queried only the first
line. Whether the state spike and the preamble-attention shift repeat at later
refusals the way the token dip does (−0.110 / −0.107 / −0.061 nats at site
k = 1 / 2 / 3+) is untested. This record tests it.

## Population

The frozen 386p population (`work/leansignal-386p/population.json`,
sha256 `7836e623…`): 2,786 failed attempts with at least two aligned error
sites over the four miniF2F banks (both provers, valid and sealed), 6,483
later sites. Extraction covers the 386p **primary** sites only: attempts whose
first site is a refused tactic step (`tactic-failed`, 1,711 attempts), and
their first sites plus every later `tactic-failed` site (3,437 sites:
k = 1: 1,711; k = 2: 737; k = 3+: 989). Later sites of other classes and
attempts whose first site is not `tactic-failed` are excluded and counted,
never imputed. Counts are rebuilt from the population file by
`build_specs.py`, which asserts each site's stored token span against the
rebuilt line grid and drops (counted) any site whose span disagrees.

Each site also carries its 386p reference lines (earlier accepted lines with
the same first word and length within 2 tokens) and its positional-control
line (the pseudo-target). Both are extracted as extra query/target lines of
the same attempt, so the read compares a site with its own attempt's accepted
lines, exactly as 386p compared token log-probabilities.

## Extraction (frozen modules, fresh inputs)

- **State:** `leansignal.features.failure_state_shift extract` over a spec
  built in the map's schema: each site is a failure row, its reference and
  pseudo lines its sibling rows (same attempt). One causal prefill per
  attempt captures the boundaries around every site and reference line.
- **Attention:** `leansignal.features.failure_attention extract` (the 386b
  frozen method: six-group key partition, quarter-depth layers, 16-token
  line queries plus `dec`) over pairs built in the 386b schema: each site is
  a pair row, references and pseudo its sibling roles. Statements are copied
  from the frozen 386b pairs (digest `ce1d0292…`); attempts without a parsed
  statement are excluded and counted.

`freeze.json` pins both specs' digests, both modules, the 386b plan, the
classifier and both tokenizers. Both jobs run on `auto_free` only.

## Cells the later read will report

No threshold and no verdict: the read reports intervals, and the question is
whether they repeat.

- **State (primary, deepest layer):** per site, the hidden-state shift across
  the site's line minus the mean shift across its reference lines. Reported
  pooled over later sites (k > 1) and by k = 1 / 2 / 3+, per bank and pooled,
  with 95% theorem-clustered bootstrap intervals (resample theorems, 2,000
  replicates, seed 398). Secondary: all four layers, the pseudo-control
  difference (site minus pseudo line), per-prover splits.
- **Attention (primary, deepest layer, query set `0`):** per site, the
  `prompt_pre` mass minus the mean `prompt_pre` mass over its reference
  lines. Same k cells and intervals. Secondary: `own_far`, entropy, top-1,
  the `dec` query set, pseudo-control difference, other layers.

Sites without a reference line contribute only to counts, never to a mean;
the pseudo difference covers the sites with a control but no reference.

## Power

Primary cells (sites with references): pooled later n = 868, k = 1 n = 644,
k = 2 n = 336, k = 3+ n = 532. For a paired mean at two-sided α = 0.05 and
80% power the minimum detectable effect is 2.8/sqrt(n) standard deviations
before cluster inflation: pooled later ≈ 0.10 SD, k = 1 ≈ 0.11 SD,
k = 2 ≈ 0.15 SD, k = 3+ ≈ 0.12 SD. Theorem clustering (roughly 140–200
theorems per k cell) widens these; the read reports the clustered intervals
and any comparison with first-line magnitudes from 386/386b is descriptive.
