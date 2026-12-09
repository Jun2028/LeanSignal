The between-theorem result does not depend on the target (exploratory, miniF2F-valid, Goedel-Prover-V2-8B, 053's pass-rate heads): the prompt state `H:pca` beats `STE:cv` at every target, never solved within k = 1, 2, 4, 8, 16 samples (margin +0.066 to +0.053, every lower bound above 0, H 0.911-0.943), pass rate (+0.137) and expected tokens to the first proof (Spearman +0.115, 0.057 to 0.177). Across six fold assignments the margin moves by at most 0.017 AUROC between targets. Not material, so the 051 amendment is declined.

# 085: does the between-theorem result depend on the target?

Record 085. Status: **done**. This is
development work on outcomes that 045, 050, 053 and 064 had already read.
It is exploratory and not a confirmation. No test data was opened. Record:
[plan](PLAN.md) (frozen before any number),
dev log, script [targets.py](targets.py),
[scores.json](scores.json) (out-of-fold scores per theorem and fold
assignment), [targets.json](targets.json).

## Question

C12 is scored
on a label that depends on the budget: never solved in 16 samples. Do the
prompt state's AUROC and its margin over the strong statement baseline
`STE:cv` (053) hold under other targets? The targets are never solved
within k = 1, 2, 4, 8 samples, pass rate, and expected output tokens to
the first verified proof. Motivation: [053](../053-dissociation-valid/README.md)
and [064](../064-source-strata/README.md).

## What was done

- **Scores.** On 053's folds these are 053's out-of-fold `H:pca`, `STE:cv`
  and `S:cv`, reproduced to 1e-6. `H:pca` and `STE:cv` were also refit with
  053's code under 064's five other fold assignments. On ProofNet# valid
  (154 theorems, description only), the same two heads were fit out of fold
  with 053's fold rule. Every head is fitted on pass rate s/16, as 051
  freezes it, and no head is refit per target.
- **Never within k.** The exact average over all C(16, k) subsets, as a
  ratio of expectations. With q = 1 − C(16 − s, k)/C(16, k), the AUROC is a
  pair-weighted Mann-Whitney statistic with weights (1 − q_i) q_j. At k = 16
  it is 053's AUROC exactly. As a check, 200 seeded draws agree to 0.001.
- **Cost to first proof.** The exact expectation over random orders:
  Σ_fail L/(s + 1) + Σ_verified L/s. Never-solved theorems are censored at
  their total 16-sample tokens. It is reported as Spearman with minus the
  cost, over all theorems and over solvable theorems only.
- **Intervals.** Theorem bootstrap, 2,000 resamples, seed 0 (053's
  resamples), with paired H minus baseline.

Machine and cost: login-2 user systemd units, CPU only. `scores` ran in
053's container: 68.8 s wall, 53.4 s CPU, 1.79 GB. `analyze` ran with host
python3: 100.4 s wall, 99.4 s CPU, 73 MB. The self-test took 0.5 s on
login-1. No GPU, no Lean, no API, no tokens generated. Storage: 0.35 MB in Git, plus copies in
`work/tmp85`, which was removed at close. The encoder is the
copy 051 already keeps, and nothing new was acquired.

## Result (miniF2F-valid, 244 theorems: 42 never, 97 mixed, 105 always)

| target (053's folds) | H:pca (95%) | `STE:cv` | H minus `STE:cv` (95%) | H minus `S:cv` (95%) |
| --- | --- | --- | --- | --- |
| never within 1 (expected 71.2 never) | 0.911 (0.879-0.938) | 0.846 | +0.066 (0.036 to 0.096) | +0.102 (0.063 to 0.144) |
| never within 2 (56.5) | 0.939 (0.903-0.967) | 0.878 | +0.061 (0.026 to 0.096) | +0.108 (0.064 to 0.155) |
| never within 4 (48.7) | 0.943 (0.903-0.976) | 0.888 | +0.055 (0.015 to 0.096) | +0.106 (0.056 to 0.156) |
| never within 8 (44.1) | 0.941 (0.895-0.978) | 0.888 | +0.053 (0.009 to 0.097) | +0.104 (0.051 to 0.158) |
| never within 16 (42; = 053) | 0.939 (0.890-0.977) | 0.885 | +0.054 (0.008 to 0.101) | +0.104 (0.050 to 0.162) |
| Spearman, pass rate (= 053) | 0.762 (0.688-0.820) | 0.625 | +0.137 (0.071 to 0.206) | +0.176 (0.101 to 0.258) |
| Spearman, −tokens to first proof | 0.815 (0.756-0.859) | 0.700 | +0.115 (0.057 to 0.177) | +0.154 (0.077 to 0.230) |
| same, solvable theorems only (202) | 0.727 (0.642-0.791) | 0.571 | +0.157 (0.070 to 0.254) | +0.154 (0.047 to 0.260) |

| H minus `STE:cv`, point | k = 1 | k = 4 | k = 16 | pass-rate Spearman | cost Spearman |
| --- | --- | --- | --- | --- | --- |
| 053's folds | +0.066 | +0.055 | +0.054 | +0.137 | +0.115 |
| five other fold assignments | +0.086 to +0.102 | +0.089 to +0.110 | +0.080 to +0.115 | +0.143 to +0.188 | +0.117 to +0.174 |

Every lower bound on every fold assignment is above 0, with the smallest
at +0.009 (053's folds at k = 8; foldseed3's solvable-only cost Spearman). Within an assignment, the AUROC margin
moves by at most 0.017 across k. The cost Spearman margin sits within
0.033 of the pass-rate margin. H's AUROC is lowest at k = 1, at 0.909-0.916
across assignments (lower bounds 0.874-0.886), which is still well above
051's 0.75 bar.

**Reading (plan's rule).** None of the three materiality criteria holds:
no H lower bound falls to 0.75, no margin lower bound falls to 0, and no
same-direction shift above 0.05 AUROC or 0.10 Spearman occurs. **The
targets do not differ materially, so the 051 amendment is declined.** The
test run proceeds with 051's targets unchanged.

**ProofNet# valid (description only; 126 never, 27 mixed, 1 always).**
H falls from 0.833 (0.743-0.909) at k = 1 to 0.775 (0.663-0.875) at
k = 16, while `STE:cv` stays at 0.66-0.68. The margin is +0.171 (0.057 to
0.286) at k = 1, +0.141 (0.038 to 0.245) at k = 4 and +0.095 (−0.017 to
0.208) at k = 16. The pass-rate Spearman margin is +0.147 (−0.002 to
0.297), and the cost Spearman is 0.598 against 0.270 (+0.327, 0.172 to
0.489). Here the 053 `H:pca` head gives 0.775 at 16, against 0.748 from
050's allocation-pipeline M1.

## Interpretation

On miniF2F-valid the dissociation's between-theorem half is not an
artefact of the 16-sample label. The prompt state ranks theorems by how
hard the prover finds them, so it keeps its edge over the statement under
every budget from 1 to 16 samples. It also keeps that edge for the
practical quantity, tokens until the first proof. That edge holds among
solvable theorems too, where nothing is censored. The smallest k is the
noisiest label, since a theorem solved 4 times in 16 is "never within 1"
three times in four, and even there H stays at 0.91. C12 can say this as
development evidence. A reviewer's "why 16?" has an answer on valid.

On ProofNet#, the 16-sample label is the one that hurts H. The 28
solvable theorems spread from 1 to 16 verified samples, and 10 of them have
4 or fewer. At small k the "solved" class is weighted towards theorems with
high pass rates, which H ranks well. At k = 16 the rarely solved theorems
count fully, and H separates them from never-solved ones less well. This
is description on a bank whose labels were read before. It bears on 088's
question of why ProofNet# is weaker, but it is not a test.

Not shown: anything on test; per-target refits (every head is fitted on
pass rate); intervals that account for fold choice (only per-assignment
intervals were computed); other provers. Draws within a theorem are
treated as exchangeable. The 16 samples are i.i.d. from one sampling
configuration, so k-subsets are a faithful model of smaller budgets only
under that same configuration.

## Next

- Run 051 as frozen. No target rows are added (amendment declined
  here, before any test label).
- Paper C12 (results section): one sentence citing this
  record. The margin holds for never-within-k at k = 1-16 and for
  tokens-to-first-proof Spearman on valid.
- 088: the ProofNet# small-k pattern (H 0.83 at k = 1, margin lower bound
  0.057) is worth reading beside its class-balance question. Any ProofNet#
  test plan would have to fix its target before labels.
