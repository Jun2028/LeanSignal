# 361: does the prover's hidden state mark the step Lean rejects?

**Pre-registration, written before any hidden state is extracted or any AUROC is read.**
The module is `leansignal/features/error_states.py`; the run folder is outside Git at
`work/leansignal-361`. Related to 359 (per-token probabilities at the same
junction) and 338.

## Question

359 read the model's per-token probabilities at Lean's first error on the sealed miniF2F
banks: the error window sits at the 57th percentile of its local band, +0.070, below its
frozen 0.10 bar. That is one readout of the parameters. This study asks the same junction
question of the other readout:

> At the last token before the line Lean rejects, does the prover's hidden state separate
> that step from the same relative position of the same theorem's passing attempt, beyond
> what the per-token probabilities carry?

If yes, the model's parameters localise the failure in a way its output distribution does
not; if no, the parameter search is complete on both readouts and the Lean signal in this
line is the verdict and its labels, not the model's internals.

## Why this population and this position

- 025/051/107/130 trained probes on **prefix or end states** and asked whether an
  attempt passes. All are at chance within a theorem (0.465-0.585). None asks about the
  **step** the verifier rejects, which is the only place a repair could act.
- The model sees no Lean feedback during whole-proof generation, so any localisation it
  has must be internal. The state immediately before the failing tactic is where that
  would have to live; the realised token's probability at that point is 359's null.
- The position is the last token before the first-error line, i.e. the state in which the
  model chooses the tactic Lean rejects. The passing sibling is planted at the same
  relative position **and on a line boundary** (a tactic boundary, not an arbitrary token),
  chosen from the same theorem's passing attempts.

## Population (built by `pairs`, before any extraction)

144's loaded attempts (finish_reason stop, restorable code, sha256 equal to the verifier
row's code_sha256). A failed attempt enters only if it has a first-error line in the proof
body with un-truncated saved messages, its raw block, a token alignment, the target is a
line boundary, and at least one passing sibling has a line boundary within **±2%** of the
failed target's relative position. The failed target is the last token before the error
line; the sibling target is the nearest line boundary to the same relative position.

| bank | failures matched | sibling plants | theorems | failed attempts | no sibling | no error line / no align |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Goedel miniF2F valid (dev) | 371 | 678 | 93 | 1,051 | 434 | 235 / 11 |
| DeepSeek miniF2F valid (dev) | 354 | 588 | 87 | 1,234 | 653 | 204 / 23 |
| Goedel miniF2F test | 567 | 1,002 | 117 | 1,398 | 467 | 343 / 21 |
| DeepSeek miniF2F test | 455 | 810 | 90 | 1,606 | 842 | 291 / 18 |
| **test total** | **1,022** | **1,812** | **207** | | | |
| ProofNet#-test (third, descriptive) | 146 | 245 | 25 | 1,943 | 1,372 | 393 / 32 |

The development banks are the direction's fitting set; the sealed test banks are read once.
The test banks' verdicts were read by 359 and earlier records, so this is a **new-feature
one-shot read on already-read banks**, not a new sealed confirmation; the direction is fitted
on the valid banks only. ProofNet#-test is a **descriptive third bank**: it is the hard bank
(whether the miniF2F problems are too easy), it is Goedel-only, and its
outcomes were read by 347/350, so it carries no verdict and is not part of the primary. Its
Goedel direction is the one fitted on miniF2F valid, applied without refitting.

## Feature

For one attempt, `h[0]` is the hidden state at its first generated token and `h[t]` the
state at its target position; the feature is `delta = h[t] - h[0]` at four decoder layers —
9/18/27/36 of Goedel's 36-layer Qwen3-8B and 8/15/22/30 of DeepSeek's 30-layer Llama-7B
(4 x hidden width: 4,096 and 3,584; the `prompt_last`/prefix cache does not contain arbitrary
targets, hence the fresh extraction). Subtracting the first generated token removes the
theorem and prompt offset; both sides are position-matched by construction. The two models
have different widths, so **every fit and read is per prover family**; the pooled statistic
is defined below.

## Direction, primary and verdict

- Per family, direction `d` = mean(dev failed `delta`) - mean(dev sibling `delta`), unit
  norm, fitted on that family's valid bank only.
- **Primary:** per family, AUROC of `delta . d` separating the sealed test bank's failed
  targets (positive) from their matched passing siblings (negative), theorem-clustered
  4,000-replicate bootstrap. **Pooled primary:** the equal-weight mean of the two families'
  AUROCs; its interval resamples theorems within each family (4,000 replicates).
- **Baseline:** the same construction on the saved per-token arrays of the same attempts at
  the same two positions — each of `logprob`, `entropy`, `top20_mean_logprob`, `mass_above`
  with its dev-fitted direction, and the four-family combined difference-of-means readout,
  per family. The pooled baseline is the equal-weight mean of the two families' combined-token
  AUROCs. The hidden state is only a new signal if it beats that baseline.
- **Verdict.** CONFIRMED iff the pooled primary's 95% lower bound is > 0.50 and its point is
  at least the pooled combined-token baseline's point + 0.05. TRACE iff the lower bound is
  > 0.50 but it does not beat the baseline. NULL otherwise. Never "no signal": the interval
  bounds the tested readout, at two 7-8B provers and these banks.
- **Power.** 1,022 failures / 1,812 siblings over 207 theorem clusters (567/1,002 over 117
  for Goedel, 455/810 over 90 for DeepSeek); the theorem-clustered 95% half-width on the
  pooled AUROC is expected ~0.04, so a 0.05 gap over the baseline is at the detection edge;
  a point estimate below 0.55 would make the 0.05-gap claim implausible.

## Third bank (descriptive, declared before the read)

The hard ProofNet#-test bank (Goedel-ProVer-V2-8B, 145) enters as a descriptive third bank
because it asks whether the problems the signals were measured on are too easy.
146 failures / 245 plants over 25 theorems; the Goedel direction fitted on miniF2F-valid is
applied without refitting, and the AUROC is reported beside the primary with its own interval.
It is not part of the primary and does not change the verdict; a null there is not evidence
against the miniF2F read (the bank is small and the transfer is one direction).

## Secondaries (declared, not verdicts)

Per family and per family's bank; per layer (direction refitted on each layer's block,
labelled with that model's layer numbers); the paired difference
`score(failed) - mean score(siblings)`; the token baselines per family. A positive paired
difference with a lower bound > 0 is reported beside the primary even when the primary
verdict is TRACE.

## What a null bounds

At these two 7-8B provers, on miniF2F, the hidden state at the token before Lean's first
error does not separate the rejected step beyond per-token probabilities. It does not rule
out (i) step-level signals that see Lean's goal state — the model never sees it here;
(ii) larger models; (iii) a signal read from a different point (e.g. after the failing
tactic, which would already be post-hoc); or (iv) a non-linear readout with more capacity
than a difference-of-means direction.

## Compute (planned)

- Population build: CPU, minutes, no GPU.
- Extraction: one prefill pass per unique attempt, 2,666 sequences (1,893 failed attempts
  and 773 unique sibling plants; the 3,323 sibling *plants* reuse those attempts), 1 GPU,
  < 30 min wall at the saved 4k-token traces; storage ~0.3 GB outside Git in
  `work/leansignal-361`. **Amendment before extraction:** the first draft said
  4,825 sequences because it counted sibling plants as sequences; the third-bank amendment
  added 191 unique attempts (146 failed + 45 unique plants). Only the cost estimate changed,
  not the population, feature, estimand or verdict rule.
- Analysis: CPU, minutes. Lean and generation: none (saved attempts only).

## Order of operations

1. `pairs` on all four banks → `pairs.json` (done; positions only, no outcome of this read).
2. `freeze` — hashes this plan, the module, every verifier and generation row it reads, and
   `pairs.json`.
3. `extract` on the GPU (GPU-cluster free queue) — resumable, one index row per attempt.
4. `analyse --freeze` — the one read; writes `analysis.json`, then the record's README opens
   with the result.
