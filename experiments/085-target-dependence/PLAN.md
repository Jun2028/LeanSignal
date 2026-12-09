# 085: does the between-theorem result depend on the target?

Record 085.
Exploratory, development data: miniF2F-valid outcomes were read in 045, 053
and 064; ProofNet# valid outcomes in 050. Not a confirmation. No test data is
opened. This plan is committed before any number in it is computed.

## Question and evidence

The between-theorem half of the dissociation (C12) is scored on one label:
never solved in 16 samples (0/16 under 016). That label depends on the
budget: a theorem solved once in 16 is "solvable" at 16 and usually "never
solved" at 1. 053 found the prompt state `H:pca` at AUROC 0.939 against
0.885 for `STE:cv` (+0.054, 0.008 to 0.101), and pass-rate Spearman 0.762
against 0.625 (+0.137). Question: do H's AUROC and its paired margin over
`STE:cv` hold when the target is (a) never solved within k = 1, 2, 4, 8
samples, (b) pass rate, (c) expected output tokens to the first verified
proof? Hypothesis: the margin holds at every target (H's score was fitted on
pass rate, which every target is a function of), with smaller AUROCs at
small k, where "never within k" mixes hard and merely unlucky theorems.

## Scores (no new model, no head refit per target)

- **miniF2F-valid, 053's folds:** the out-of-fold `H:pca`, `STE:cv` and
  `S:cv` scores in `053-dissociation-valid/statement.json` (predicted pass
  rate; higher = more likely solved), unchanged.
- **miniF2F-valid, five other fold assignments:** `H:pca` and `STE:cv`
  refit with 053's code (`scripts/dissociation.py`, unchanged) under 064's
  fold prefixes `foldseed<j>:` (outer) and `foldseed<j>:inner:` (inner),
  j = 1..5, exactly as `064-source-strata/strata.py refit`. The prefix ''
  must reproduce 053's scores to 1e-6, else the run stops. Inputs: bank
  `002-rollouts-v2-20261114` (input hashes must equal 053's), features
  `002-features-v2-20261114/bank/valid`, MiniLM at
  `work/leansignal-encoders/all-MiniLM-L6-v2-1110a243` (every
  file's sha256 must equal 053's `encoder.files_sha256`).
- **ProofNet# valid (description only):** `H:pca` and `STE:cv` fitted out of
  fold with the same code and 053's fold rule on bank
  `038-proofnet-valid-20261114` (`load_bank(..., family='proofnet')`,
  154 theorems) and features `038-features-20261114/bank/valid`. S reduces
  to log prompt characters there (every family indicator is 0, as in 050).
  088 owns the ProofNet# baseline question; this record reports these
  scores only at the targets below.

Every head is the one 051 freezes: fitted on fractional pass rate s/16. The
question is whether that one fitted score ranks theorems well under other
evaluation targets, which is what 051 would report; fitting a head per
target is a different question and is not done.

## Targets (per theorem: s verified of 16, output tokens L_1..L_16)

1. **Never within k** (k = 1, 2, 4, 8; k = 16 reproduces 053). **Declared
   scheme: all C(16, k) subsets, averaged exactly**, as the ratio of
   expectations over independent per-theorem draws of k samples without
   replacement. With q_i = P(theorem i solved within k) =
   1 - C(16 - s_i, k) / C(16, k), the AUROC is
   sum over i != j of (1 - q_i) q_j c_ij, divided by the sum over i != j
   of (1 - q_i) q_j, where c_ij = 1 if score_j > score_i, 1/2 if tied, 0
   otherwise. At k = 16 this is 053's never-vs-solvable AUROC exactly
   (checked). A check, not the estimand: the mean ordinary AUROC over 200
   seeded draws (seed 0; each draw takes the first k of a random
   permutation of the 16 samples per theorem), point only.
2. **Pass rate**: Spearman of score with s/16, as 053.
3. **Expected output tokens to the first verified proof under random
   order**, exact over all orders: for s >= 1, E = sum over failed samples
   of L_j / (s + 1) plus sum over verified samples of L_j / s (a failed
   sample precedes every success with probability 1/(s + 1); a verified
   sample is the first success with probability 1/s); for s = 0, E = sum of
   all 16 L_j (censored at the 16-sample cost). Reported as Spearman of
   score with -E (positive = good). Secondary: the same Spearman on
   solvable theorems only (no censoring).

## Statistics

Per score and target: point and 95% percentile interval from a theorem
bootstrap (2,000 resamples, seed 0, `dissociation.boot_metrics`-style:
resample theorems, recompute every target's statistic on the resample);
paired H minus `STE:cv` on the same resamples (and H minus `S:cv` on 053's
folds). On the five other fold assignments the same bootstrap is run per
assignment (seed 0). ProofNet#: the same, 053's folds only.

## Reading (fixed before numbers)

On miniF2F-valid, compare every alternative target with the primary
(k = 16 for the AUROC targets; pass-rate Spearman for the cost target).
The targets **differ materially** if any of these holds:

- on 053's folds, H's lower 95% bound at some k falls to 0.75 or below
  (051's B1 bar) while it is above 0.75 at k = 16;
- on 053's folds, the H minus `STE:cv` lower bound is at or below 0 at some
  alternative target (it is above 0 at both primaries), and the point margin
  there is under half the primary's in at least 4 of the 6 fold
  assignments;
- the point margin at some alternative target differs from the primary's
  by more than 0.05 (AUROC) or 0.10 (Spearman) in the same direction in at
  least 5 of the 6 fold assignments.

Otherwise the result **does not depend materially on the target**. Intervals
at small k are expected to be wider; a wider interval alone is not a
material difference.

**Test amendment.** If material: propose a 051 amendment that adds the k =
1, 2, 4, 8 AUROCs, the pass-rate Spearman and the cost Spearman for H, S and
`STE:cv` and the paired margins to `test.json` as **declared descriptive**
rows: no new decision rule, B1-B3 and the primary target untouched, merged
before the 051 test run starts and before any test label is read. If not
material: the record declines the amendment and says so; the paper can cite
this record for target robustness on valid. Either way 086 may amend 051 in
parallel; whichever merges second rebases and re-records `freeze.json`.

ProofNet# results are description only and do not enter the reading.

## Budget and limits

CPU only, login-2 user systemd units, study container as in 053/064;
expected minutes of CPU. No GPU, no Lean, no API, no new model features.
The encoder copy is the one 051 already keeps; nothing new is acquired.
New script and outputs only in `experiments/085-target-dependence/`.
