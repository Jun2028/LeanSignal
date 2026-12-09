# 088: why is the prompt state weaker on ProofNet# valid (0.75 vs 0.94)?

Record 088. **Exploratory**: every
label used here was read before (045, 053, 064 on miniF2F-valid; 050 on
ProofNet# valid). Nothing here is a confirmation. CPU only, cached inputs,
no ProofNet# test data. This plan is committed before any number below is
computed.

## Evidence and hypotheses

050 found the prompt-only hidden state (045's M1: prompt_last, layer 27,
PCA-32 logistic on pass rates, out of fold) separates never-solved from
solvable ProofNet# valid theorems with AUROC 0.748 (0.621-0.855), against
0.939 on miniF2F-valid. Candidate explanations, not exclusive:

- **H1, statement difficulty carries it.** On ProofNet# the state may add
  nothing over the statement text, or the text may also be weaker.
- **H2, the task differs.** 126 never against 28 solvable (pass@16 0.18),
  and the solvable ones are mostly hard (27 mixed, 1 always). Finding a few
  barely-solvable theorems among many never-solved is harder than 053's
  42 never against 202 mostly easy solvable theorems.
- **H3, too little to fit.** 28 positives in four training folds.
- **H4, the bank differs** (textbook analysis and algebra versus
  competition problems), so what the state encodes on miniF2F does not
  carry over.

## Inputs (hashes recorded by the script)

- miniF2F-valid: run `002-rollouts-v2-20261114`, features
  `002-features-v2-20261114/bank/valid`; 053's `statement.json` (its
  out-of-fold scores).
- ProofNet# valid: run `038-proofnet-valid-20261114` (`--family proofnet`,
  154 theorems), features `038-features-20261114/bank/valid`.
- Encoder: B3's MiniLM, `work/leansignal-encoders/all-MiniLM-L6-v2-1110a243`,
  file hashes checked against `dissociation_test.ENCODER_SHA256`.
- Code: `scripts/dissociation.py` and `scripts/dissociation_test.py`
  unchanged; one driver, `analysis.py`, in this folder.

## Q1. Paired margin on ProofNet# valid

`dissociation.run_statement` unchanged on the 154 theorems: all 7
representations x 2 heads, 053's theorem folds, theorem bootstrap with
2,000 resamples, paired against `H:pca`. `early_abort.family` maps every
ProofNet# name to `other`, so S is log prompt length alone, as in 050.

- **Primary quantity:** `H:pca` minus `STE:cv`, never-vs-solvable AUROC.
  The parts (`S`, `T`, `E`, `SE`) are reported beside it.
- **Checks:** `H:pca` here must equal 050's M1 0.748 within 0.01 (same
  head and folds; a mismatch is recorded and explained, not fixed). The
  margin is recomputed under the 5 other fold assignments of 064
  (`foldseed1:`-`foldseed5:`).
- **Sensitivity (declared):** S with the ProofNet# textbook as a one-hot
  source (`proofnet_<Book>`), giving `S'`, `S'TE:cv`. ProofNet#'s
  bank.json family field is not used for labels.

## Q2. Is the task harder? miniF2F-valid at ProofNet#'s balance and difficulty

053's out-of-fold `H:pca` and `STE:cv` scores (fitted on all of
miniF2F-valid, not refitted), evaluated on subsets of miniF2F-valid; 2,000
draws, seed 0:

- **(a) balance:** all 42 never-solved plus 9 solvable drawn at random
  (42 x 28 / 126 = 9.3).
- **(b) balance and difficulty:** as (a), but each solvable theorem is
  drawn to match the pass count of a ProofNet# solvable theorem drawn at
  random (exact count if miniF2F-valid has one, else the nearest).
- **(c) difficulty only:** all 42 never-solved plus 42 solvable drawn as in
  (b).

Reported: mean AUROC and 2.5-97.5% range over draws for both scores and
their difference. Draw variation includes the small sample, so the ranges
describe the subsampled task, not an interval for a population.

**Reading fixed now.** If (b)'s mean `H:pca` AUROC is at or below 0.80,
the balance and difficulty of ProofNet# account for most of the drop (H2).
If it stays at or above 0.90, they do not, and the drop is about the bank
or the fit (H3, H4). Between, partly.

## Q3. Transfer between banks

`dissociation_test.rate_model` (045 stage 1, PCA-32, L2 = 1) for the prompt
state and `dissociation_test.ste_fit_apply` (B3's fit-on-train `STE:cv`),
fitted on all of one bank and applied to the other, both directions:

- miniF2F-valid -> ProofNet# valid: AUROC, with the paired difference
  against the in-bank out-of-fold score (Q1's `H:pca` and `STE:cv`),
  theorem bootstrap on ProofNet#, 2,000 resamples. Transferred `H` minus
  transferred `STE:cv` too. This is also the dry run of what a ProofNet#
  test analysis fitted on miniF2F-valid (051's design) would see.
- ProofNet# valid -> miniF2F-valid: the same, against 053's out-of-fold
  scores.
- Both fits on 154 vs 244 theorems; a transfer score above the in-bank fit
  points at H3, one below it at H4.

## Decision this informs (from the issue)

ProofNet# test (156 sealed theorems, about 14 GPU-h) is recommended only if
Q1 shows a margin whose lower bound is clearly above zero. Fixed here as:
the 95% lower bound of `H:pca` minus `STE:cv` is above 0 under 053's folds
**and** under at least 5 of the 6 fold assignments. Then a frozen
between-theorem plan for ProofNet# test must be written before any
generation. Otherwise the recommendation is not to generate ProofNet# test
for C12, and the paper reports ProofNet# valid as a replication of the
negatives plus this description.

## Outputs, cost, retention

`result.json` in this folder (scores per theorem included, under 1 MB).
Runs on login-2 as user systemd units, in the study container
(`pytorch_2.6.0_cuda_12.8.sif` + study venv). Expected under 10 CPU-min.
No GPU, Lean, API or tokens. Nothing new kept outside Git.
