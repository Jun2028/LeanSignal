# 197-A1: does the prover's prompt state see a mis-formalised statement?

**Status: design frozen before the one-shot test read.** This is the deferred prompt-state arm of
197, run on CPU while the check-side arm generates. The
check-side arm asks whether the **failures look different**; this asks whether the model's state
already reads the statement as false **before any generation**. Same population, different channel.

## Question

Among ProofNet# statements Goedel-Prover-V2-8B fails at 16/16, does its prompt-only hidden state
separate the **audited provability-false** statements (the formalisation is wrong) from the
**audited-true hard** ones (the statement is true but the prover cannot prove it) — before spending
a single generated token?

If yes, the loop can flag a mis-formalised claim from the prompt alone; if no, the check buys only a
verdict about the proof, and even the model's own pre-generation state does not see the statement's
truth. That is the trust half of the workshop's theme.

## Population (frozen in `../197-misformalisation/labels.json`, no edit here)

| class | valid | test | role |
| --- | ---: | ---: | --- |
| mis-formalised (audit `q3=false`, `q1 != nl_wrong`) | 31 | 29 | positive class |
| audited-true, unsolved at 16/16 (`q3=true`, `solved16=0`) | 123 | 125 | comparator |
| audited-true, solved at 16/16 (`q3=true`, `solved16>0`) | 28 | 29 | **positive control only** |
| unaudited (5 rows) and the audit-conflict row (`Rudin_exercise_4_8a`) | — | 1 | excluded |

Every primary theorem fails all 16 samples, so difficulty at 16 is held fixed by construction. The
control rows are *not* in the truth comparison; they show that the same state and head see difficulty
on the same bank, which is what makes a truth null interpretable.

## Inputs (label-free)

- **Prompt states** of Goedel-ProVer-V2-8B (`prompt_last`, decoder layers 9/18/27/36), the model
  that generated the 16 samples:
  - 038-features-20261114/bank/valid `prefill-v1` for the 154 ProofNet#-valid true rows
    (123 hard + 28 solved + 3 unaudited; the unaudited are excluded by the labels);
  - 145-features/bank/test `prefill-v1` for the 156 sealed-bank rows (125 hard + 29 solved + 2
    unaudited; the audit-false rows are not in this bank);
  - a new **CPU-only** extraction of the 61 audit-false prompts from
    `197-misformalisation/bank-20261124b` (31 valid + 30 test, the conflict row included and
    excluded by label), same code, same bf16 CPU path, stored outside Git with its sha256 in
    `freeze.json`. The extraction reads prompts only; no outcome of this analysis exists yet.
- The 086 pipeline check (`cosine ≥ 0.99984` at layer 27) licenses using the cached GPU `prefill-v1`
  states and a CPU extraction of the same model in one matrix; the two are compared on the
  overlapping valid rows as a join check before any label is read.
- Statement text and prompt length from each bank's `bank.json`; TF-IDF and the textbook prior are
  the 197 check-side baselines, unchanged.

## Representation and head

- **H**: the `prompt_last` state at layer **27**, 4,096 float32 values, standardised on the training
  rows. Layer 27 is the layer 053/086 froze; layers 9, 18, 36 are declared secondaries.
- Head: the 197 head unchanged — L2 logistic regression, `C` by inner 5-fold theorem CV on the
  training rows only, class-Balanced weight. (The 053 PCA-32 head has too little data at 154 rows;
  PCA-32 is a declared secondary, not the primary.)
- Baselines, all fit on the valid split and applied to test: `text_length` (log prompt characters),
  `text_tfidf` (statement Lean block), `text_tfidf_length`, `textbook` (leave-one-textbook-out base
  rate). The best baseline is selected **on the valid out-of-fold read** and then used for the test
  contrast; selecting it on valid is conservative for H.

## Read (frozen now)

Two reads, one script, one output file, no re-run:

1. **Valid, out of fold (development).** 5 stratified folds; H's out-of-fold AUROC (false vs hard)
   and the paired difference from the best text baseline. The positive control: the same head for
   solved vs hard-true on the same rows.
2. **Test, one shot (the reading).** Train on all valid rows, score test once. The primary is the
   **H − best-valid-baseline** paired AUROC difference on test, with theorem-level 2,000-resample
   percentile intervals.

**Verdict**

- **HELPS** — H's test AUROC ≥ 0.70 with its lower 95% bound > 0.50 **and** H − best baseline's
  lower 95% bound > 0.
- **NO DETECTABLE SEPARATION** — H's test AUROC upper 95% bound < 0.70, **or** the H − best
  baseline upper bound < +0.05. (A gain smaller than five AUROC points is not a signal this record
  will claim even if its interval excludes zero.)
- **INCONCLUSIVE** — otherwise; report the point, the interval and the detection floor, never "the
  state cannot tell".
- **Secondary, declared here before the test read: pooled leave-one-textbook-out.** Fit the same
  head on all 60 false vs 248 hard rows, holding out one textbook at a time, and pool the
  out-of-fold scores. This is the higher-power read (60 positives) and is **descriptive of the
  whole audit population**, not a confirmation on an untouched split; the textbook prior falls back
  to the training base rate for an unseen book, and the text comparator is `text_tfidf_length` (the
  strongest text baseline that stays defined under this split). It is reported regardless of the
  primary's verdict. Its genesis is honest: the valid development read (state 0.713, contrast over
  text +0.09 with an interval crossing 0) motivated a higher-power descriptive read, chosen before
  any test state or label was opened.

- The verdict is interpretable only if the **positive control** reads AUROC ≥ 0.70 on valid with the
  same head; if the control fails, the record says the state/head is uninformative on this bank and
  the truth null is not evidence about truth.

**Power.** 29 test positives vs 125 negatives: Hanley–McNeil SE ≈ 0.061, one-sided 80%-power
detection floor ≈ 0.65 at the 0.05 level; the paired contrast has a larger SE, so only a gain of
roughly +0.10 AUROC is detectable. The record reports this floor rather than treating a wide
interval as a null.

## Threats

- **Post hoc on test.** The 086 states were extracted before this question existed, and the 145/038
  outcomes have been read for other questions; the false bank's *states* are new and label-free.
  This is a descriptive, post hoc read of a frozen population, not a confirmation on a fresh bank.
  The test split is read **once** by this script and the script refuses to overwrite its output.
- **Contamination.** ProofNet# may be in Goedel's training data; the audit-false rows are the ones
  the benchmark builder drops, so a model that saw the benchmark could also have seen the audit's
  negation. That would make a positive *detection* result (not a null) less surprising; the record
  reports it as a threat to generalisation, not to the measurement.
- **Precision join.** Cached states come from GPU bf16 prefill; the false states come from the CPU
  bf16 path that 086 verified against them. The join check compares the two on the overlapping
  valid rows; if the cosine is < 0.999 the analysis stops rather than mixing precisions.
- **The state is the statement prompt, not the failed attempt.** A null says the model's statement
  representation does not carry the audit label; it does not say no failure signature could.
- **One prover, one benchmark.** No other model, no deployment rate, no budget claim.

## What this does not say

- Not a detector for a proving queue: the 16.7% base rate is the audit's, not a deployment stream.
- Not a claim that the audit is perfect; the self-contradicting row is excluded and listed.
- Not a re-test of the check-side arm; the two channels are separate and reported separately.
- Not a claim about the prompt-state channel on other benchmarks or provers.

## Files

| File | Role |
| --- | --- |
| `PLAN.md` | this design |
| `freeze.py`, `freeze.json` | input hashes and the freeze, written before the test read |
| `leansignal/analysis/prompt_truth.py` | extraction join check, reads, baselines, verdict |
| `analysis.json` | the one-shot output (with compute) |
| `README.md` | verdict, result, threats, compute, next |
