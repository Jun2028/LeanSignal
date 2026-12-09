# 357: whose read orders the checks? — pre-registration

**Status.** A descriptive follow-up to 355 (the deployed eight-sample composition) and 356 (its
free prompt-length decomposition), on a bank both records already opened. No new sealed
confirmation is declared, no frozen claim moves, and every interval here is descriptive. A
feasibility preview of the same quantities was run before this plan was written (the gate and the
three `RANK - RR` points), so the plan is not outcome-blind; the module and this plan are frozen
before the committed read, and the read re-runs every number from the frozen module.

## Question

At 355's deployed unit, how much of the allocation gain that the *prover's* prompt-state score
buys is reproduced by (a) an **untrained base model's** read of the identical prompt, and (b) a
**free prompt-length order**? And does the base model's read still add solved theorems over the
length order when both are used to order a fixed Lean-check budget?

This is the policy-level version of 051's base control (never-vs-solvable AUROC 0.912 for
Qwen3-8B against 0.920 for the prover, on this bank). It asks whether the number that makes the
submission's positive policy sentence — the allocation gain — is a prover-specific read or a
statement read that any model recovers.

## Population (fixed by 355; nothing new is loaded or generated)

Goedel-ProVer-V2-8B, sealed miniF2F-test bank, 244 theorems, the first eight generations per
theorem, the first attempt (sample id 0) checked once for each checked theorem, 122 checks per
bank at `b = 0.5`, the 200 seeded round-robin theorem orders of 236/355. Attempts are loaded
under 144's rule (`finish_reason == "stop"`, restorable code hashing to the verifier row). This is
355's `FIRST` cell and 356's population; the outcome matrix, the bank manifest and the feature
files are pinned in `freeze.json`.

## Scores (three orderings of the same 244 theorems)

- **PROVER** — 268's transfer score: prompt-state (`prompt_last`, layer 27) features of
  Goedel-ProVer-V2-8B fitted on the valid bank's fractional pass rates by 236's stage-1 pipeline
  (PCA 32, L2 logistic, C = 1) and applied to the sealed test bank. No sealed label enters the fit.
  This is the reference cell and the gate.
- **BASE** — the *same* stage-1 pipeline and the same valid-bank labels, on **Qwen3-8B's** prompt
  state for the identical Goedel-rendered prompt (086's `qwen3-8b-minif2f-{valid,test}.npz`,
  `prompt_last`, layer 27). Qwen3-8B has no Lean/prover fine-tuning. Same transfer direction.
- **LEN** — ascending `prompt_chars` (the statement-only prompt length, observable before
  generation, parameter-free). This is 356's `LEN`.

Policies: `RANK` checks the first `round(b*n)` theorems in descending score order (ascending
length for `LEN`); `RR` is the mean over the 200 seeded theorem orders. Every policy checks the
same first attempt of each checked theorem, so the contrast is a pairing over theorems.

## Gate (pre-declared)

`PROVER - RR` at `b = 0.5` must equal **34.11** solved theorems, 355's Goedel `A8`. If it does
not, the module refuses and writes nothing: the instrument or the population has moved.

## Estimates (all descriptive; no confirmatory decision)

At `b = 0.5`: `BASE - RR`, `LEN - RR`, `BASE - PROVER`, `BASE - LEN`, `LEN - PROVER`, each with a
theorem-clustered paired bootstrap (2,000 replicates; the module resamples theorem rows and
recomputes every order, so the interval carries the order's dependence on the sample). The full
budget sweep `b ∈ {0.1, 0.25, 0.5, 0.75, 1}` is reported, not selected on. Diagnostics: the score's
never-vs-solvable AUROC and its Spearman correlation with the theorem's pass rate, computed as in
268. The **share** of the prover gain reproduced by `BASE` is the ratio of the two `RANK - RR`
points; its uncertainty is carried by `BASE - PROVER`, not by a ratio bootstrap (a ratio is
unstable where the denominator is near zero).

## Reading rule (fixed before the committed read)

- The claim the record can make: whether a base-model read reproduces a **large share** of the
  prover-score allocation gain, and whether it **adds over prompt length** with an interval that
  excludes zero.
- The claim it cannot make: that the prover's state is worthless. `BASE - PROVER` is an estimate at
  244 theorems; its upper bound is the honest limit, and "not detected" means exactly the tested
  cell at its stated power.
- No number here is a new sealed confirmation; the talk and paper must say "descriptive" if they
  use one.

## What it cannot say

- One bank (Goedel miniF2F-test) and one base model. No DeepSeek prompt states exist for the
  DeepSeek template, so the second bank is not read.
- The base model may share pretraining with the prover; "untrained for proving" is not "trained on
  nothing", and the same statement text is in both models' corpora.
- The unit is the check budget at the first attempt with eight saved generations; it prices no
  generation or Lean CPU and is not an end-to-end loop.
- The base read is a fitted head on valid-bank pass rates; a statement-text-only reader is a
  different (and still untested at this unit) free control.

## Compute

CPU only: saved labels, the pinned prompt-state features of both models, the pinned prompt
lengths and the 200 seeded orders. No generation, no Lean, no GPU, no API, no model call.
