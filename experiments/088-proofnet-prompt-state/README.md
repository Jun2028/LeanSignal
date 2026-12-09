Exploratory, ProofNet# valid (Goedel-Prover-V2-8B, 154 x 16, 016 labels): the prompt state's weaker never-vs-solvable AUROC there (0.775 like-for-like, not 0.748) is mostly the bank's difficulty. miniF2F-valid subsampled to ProofNet#'s balance and solvable pass counts drops from 0.939 to 0.818, while balance alone leaves it at 0.937. A miniF2F-valid-fitted probe scores 0.844 on ProofNet#. The state leads the best statement baseline `STE:cv` there by +0.095, but under 053's folds the interval reaches below 0 (−0.017 to 0.208). So the rule for scheduling ProofNet# test is **not met** (narrowly), although the other five fold assignments and the transfer fit all exclude 0.

# 088: why is the prompt state weaker on ProofNet# valid?

Record 088. Status: **done**. This is
exploratory: every label was read before (045, 053, 064, 050), so nothing
here is a confirmation. Record: [plan](PLAN.md) (committed
before any number), dev log, [result.json](result.json)
(with per-theorem scores), script [analysis.py](analysis.py).

## Question

050 found the prompt-only hidden state separating never-solved from
solvable theorems at 0.75 on ProofNet# valid, against 0.94 on
miniF2F-valid. That bears on C12's generality. The issue asks three
questions, in this order:
(1) the paired margin over 053's statement baselines refit on ProofNet#;
(2) whether the lower AUROC reflects a different task (126 never against
28 mostly barely-solvable theorems);
(3) whether the probe transfers between banks.
Hypotheses (plan): statement difficulty carries it (H1), the task is harder
(H2), too few positives to fit (H3), or the banks differ (H4).

## What was done

`analysis.py` uses `dissociation.py` and `dissociation_test.py` unchanged:

- Q1 runs `dissociation.run_statement` on ProofNet# with 053's folds and 5
  other assignments, plus a textbook-source sensitivity.
- Q2 evaluates 053's out-of-fold miniF2F-valid scores on 2,000 subsets each,
  matched in class balance, solvable pass counts, or both.
- Q3 transfers the prompt probe (`rate_model`) and B3's fit-on-train
  `STE:cv` (`ste_fit_apply`) in both directions, paired against the
  in-bank scores.

Theorem bootstrap, 2,000 resamples.

Inputs: miniF2F-valid `002-rollouts-v2-20261114` + `002-features-v2-20261114`
(bank hashes equal 053's); ProofNet# `038-proofnet-valid-20261114`
(`--family proofnet`) + `038-features-20261114` (index `01f7d9e9…`, as
050); B3's MiniLM, hashes checked.

Machine and cost: login-2 user systemd unit, study container, CPU
only. 63 s wall, 136 s CPU, 2.34 GB peak. A first launch failed at start
(singularity not on PATH). No GPU, Lean, API calls or generated tokens. Storage: 0.25 MB in Git, nothing new outside it.

## Result

**Like-for-like number.** 050's 0.748 is the allocation hazard model's
score (prompt plus statement terms). The raw prompt-state score in the same
file is 0.775, identical to `H:pca` here. The comparison with
miniF2F-valid's 0.939 (also raw) is 0.775.

**Q1, ProofNet# valid in bank (126 never / 28 solvable)**

| score | never vs solvable (95%) | `H:pca` minus it | Spearman with pass rate |
| --- | --- | --- | --- |
| prompt state `H:pca` | **0.775** (0.663-0.875) | - | 0.386 |
| prompt state, inner-CV head `H:cv` | 0.867 (0.789-0.934) | −0.092 (−0.161 to −0.029) | 0.502 |
| `STE:cv` (B3's baseline) | 0.680 (0.563-0.789) | **+0.095 (−0.017 to 0.208)** | 0.239 |
| `SE:cv` (best statement-only here) | 0.721 (0.614-0.823) | +0.054 (−0.050 to 0.159) | 0.294 |
| length `S:cv` | 0.632 | +0.143 (0.026 to 0.262) | 0.180 |
| MiniLM `E:cv` / TF-IDF `T:cv` | 0.624 / 0.416 | +0.151 / +0.359 | |
| `S'TE:cv`, textbook one-hot in S | 0.644 | +0.131 (−0.005 to 0.255) | |

Other fold assignments: `H:pca` 0.802-0.841 and margin +0.109 to +0.145.
All five lower bounds are above 0 (0.015-0.040). 053's assignment gives the
smallest margin, as on miniF2F (064).

**Q2, miniF2F-valid at ProofNet#'s task** (053's out-of-fold scores, 2,000
draws; mean and 2.5-97.5% of draws)

| subset | `H:pca` | `STE:cv` | margin |
| --- | --- | --- | --- |
| all 244 (42 never / 202 solvable) | 0.939 | 0.885 | +0.054 |
| (a) 42 never + 9 random solvable | 0.937 (0.852-0.981) | 0.884 | +0.053 |
| (b) as (a), pass counts matched to ProofNet# | **0.818** (0.688-0.923) | 0.718 | +0.100 (−0.056 to 0.280) |
| (c) 42 never + 42 matched | 0.816 (0.760-0.867) | 0.717 | +0.099 (0.024 to 0.177) |

**Q3, transfer** (fit on all of one bank, scored on the other)

| direction | `H` transferred | minus in-bank `H` | `STE:cv` transferred | `H` minus `STE` (both transferred) |
| --- | --- | --- | --- | --- |
| miniF2F-valid -> ProofNet# | 0.844 (0.750-0.922) | +0.069 (−0.039 to 0.172) | 0.676 (in bank 0.680) | +0.168 (0.044 to 0.303) |
| ProofNet# -> miniF2F-valid | 0.904 (0.854-0.944) | −0.035 (−0.066 to −0.007) | 0.764 (in bank 0.885) | +0.140 (0.066 to 0.220) |

**Decision rule (plan).** ProofNet# test is recommended only if the 95%
lower bound of `H:pca` minus `STE:cv` is above 0 under 053's folds and
under at least 5 of 6 assignments. 5 of 6 hold, but 053's (−0.017) does
not: **not met**.

## Interpretation

- **H2, mostly.** Class balance alone changes nothing. What lowers the
  AUROC is that ProofNet#'s solvable theorems are barely solvable (median
  pass count 9.5 of 16, against 15 on miniF2F). Matched to them,
  miniF2F-valid falls to 0.82, which closes 74% of the gap. By the plan's
  thresholds (0.80 / 0.90), H2 accounts for "part" of the drop, near the
  "most" end. The weaker number is largely a harder discrimination task,
  not a weaker state.
- **H3, some.** On ProofNet# the PCA-32 head underfits (inner-CV head 0.867).
  The miniF2F-fitted probe (244 theorems, 202 solvable) does better there
  than the in-bank fit (0.844 against 0.775; interval includes 0).
- **H4, not supported for the state, supported for the text.** The
  state's direction carries across banks in both directions with little
  loss. Statement-text fits do not: TF-IDF is below chance on ProofNet#,
  and `STE:cv` fitted on ProofNet# loses 0.12 on miniF2F.
- **H1 is not the explanation.** Statement baselines fall more than the
  state does (best 0.72). At the matched difficulty the state's margin
  (+0.10) is about twice miniF2F's pooled +0.054. On both banks the state
  keeps a positive point margin over every statement baseline. The margin
  is not resolved under 053's folds on 154 theorems.
- **What it does not show.** It is exploratory and every number was chosen
  after labels were read. There is one prover and one encoder. In Q2 the
  26 miniF2F solvable theorems with pass count 1-9 are reused heavily, so
  its ranges are narrow by construction. Goedel's exposure to ProofNet is
  unknown. The transfer margin with lower bound 0.044 is the
  configuration a 051-style ProofNet# test would use (fit on
  miniF2F-valid). It was not the frozen decision quantity, and choosing it
  now would be choosing on these labels.

## ProofNet#-test recommendation

Do **not** schedule ProofNet# test for C12 under the issue's rule. The
paper reports ProofNet# valid as a replication of the negatives, plus this
description: the prompt state's between-theorem signal is lower on a
harder bank, mostly because the task is harder; it transfers across banks,
and its point margin over statement baselines is positive.

If the ProofNet# test is wanted anyway, the evidence favours a
plan frozen in 051's form: the probe and `STE:cv` fitted on miniF2F-valid
and applied unchanged, B1's bar adjusted for the harder task. Its power at
about 28 solvable theorems would need checking first. That plan would be a
new decision, not this rule's outcome.

## Next

- Open: whether to freeze a 051-form ProofNet#-test plan (above).
  Until then, nothing is scheduled.
- 051's B1 bar (0.75) was set on miniF2F's difficulty; Q2 shows how
  strongly the AUROC depends on the solvable theorems' pass counts. A
  difficulty-matched reading beside B1 (pass-count-stratified AUROC) could
  be worth declaring as a descriptive addition before the test run, if the
  amendment window is still open.
- On ProofNet# the PCA-32 head underfits; any future frozen plan on a hard
  bank should consider the inner-CV head.
