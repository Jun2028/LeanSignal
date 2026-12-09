# Experiment 045: theorem-level allocation kill test on clean miniF2F-valid

Record 045. Committed before any quantity below was computed; prior reads of
valid outcomes, difficulty AUROCs and oracle headroom (006, 025, 036) make this
not a confirmation.

## Question

Can model signals improve how a sampling budget is spread across clean
miniF2F-valid theorems beyond verifier feedback and the statement?

## Evidence behind it

025 found signals rank theorem difficulty, not attempts within a theorem; 006
found oracle headroom at 1.00 comes from giving up on never-solved theorems
(small at 0.95). Allocation needs never-solved versus solvable after j
failures: a signal separating them better than j alone and the statement would
reach the same solved set with fewer tokens. Risk: verifier feedback already
captures this.

## Inputs (read only)

- Rollouts and labels: `002-rollouts-v2-20261114` (244 theorems x 16, 016
  labels), loaded with `early_abort.load_bank` (pool 16, `verify/`). Hashes in
  the output.
- Features: `002-features-v2-20261114/bank/valid`, `prefill-v1`
  (`features.json` prefix `3b05d7f2f5a4`), token ids checked by hash.
- Nothing from test, ProofNet# or any other bank.

## Replay model

- **Cost**: output tokens (006's headline cost); no trace-level abort (006's
  NO-GO).
- **Order.** R = 500 seeded random orders per theorem's 16 saved samples, same
  for every policy; stop after first verified proof; may give up before a draw,
  never more than 16 draws.
- **Decision points** are between draws only: before draw j+1, after j
  failures; no mid-sample give-up.
- **Index policies.** Each predicts
  q(t, j | information) = P(draw j+1 succeeds | first j failed). A theorem keeps
  drawing while the running minimum over j of q stays >= lambda; raising lambda
  weakly lowers cost and solved (monotone curve). Thresholds: lambda = 0 (all
  16) plus 400 quantiles of pooled q. Expected cost and solved add across
  theorems, so curves and bootstrap resamples sum per-theorem vectors.
- **Matched solved set.** S_max = theorems with >= 1 verified sample. Tokens at
  target f = cheapest interpolated curve point with expected solved >= f x
  S_max; f in {0.95, 1.00}.
- **Budget curve.** Expected solved at 10%, 20%, ..., 100% of the all-16 cost
  (interpolated).

## Policies

Verifier feedback is binary and theorems exchangeable a priori, so every
verifier-only rule (k consecutive failures, Beta-prior marginal gain) depends on
j alone and is a per-theorem cap; randomising caps is interpolation.

- **U, verifier-only**: cap curve, n = 0..16, stop after first proof,
  interpolated. A fitted j-only hazard (V) checks it reproduces U; the curve
  sweeps k and the prior, so no CV.
- **S, verifier + statement**: hazard on j and statement features (log prompt
  characters, the 8 family indicators of `early_abort.FAMILIES`).
- **M1-M5, verifier + statement + one model signal** (decision family): M1
  `prompt_last`, layer 27 (before any draw); M2, M3 DeepConf lowest-group
  confidence (025's `confidence_features`) at 512 and 4,096 tokens; M4, M5
  pooled layer-27 probe at 512 and 4,096. M2-M5 are the mean over j failed draws
  longer than p, else 0 plus a missing indicator.
- **S+L, secondary baseline** (not in the decision rule): S plus free trace
  feedback from failed draws (mean log length, share hitting the 40,960 cap); a
  signal beating S but not S+L is not specific to model internals.
- **O, oracle**: knows each theorem's pass rate s/16, exact without-replacement
  hazard s/(16 - j); headroom bound.

### Fitting (all out of fold, nothing tuned)

- Folds: 5 theorem-level folds by `early_abort.fold_of(name)`.
- **Stage 1** (M1, M4, M5): in-fold PCA to 32 standardised components (025's
  `pca_folds`), L2 = 1 logistic with fractional target s/16; M1 one row per
  theorem, M4/M5 one per failed sample longer than p. Training values via inner
  5-fold split; scalar = stage-1 log-odds.
- **Stage 2**: L2 = 1 logistic on rows (t, r, j) from R_train = 50 replay orders
  of training theorems, every j at risk, target draw j+1 succeeds; one-hot j
  (16), each standardised scalar z as z and z x log(1 + j), missing indicators
  plain. Held-out q from the fold fit.

## Step 1: conditional difficulty signal

For S, M1-M5, S+L and each signal alone (stage 2 with j and signal): AUROC of
-q for never-solved versus solvable among (theorem, order) pairs still unsolved
after j = 0, 1, 2, 4 failed draws, over R_auc = 50 orders, each weighted
1/R_auc. At j >= 1 solvable equals mixed; at j = 0 compare never versus
mixed (always-solved excluded). 95% theorem-clustered bootstrap
intervals (1,000 resamples; predictions fixed); raw signal AUROCs (no model)
for M2-M5 (j >= 1) and M1 (stage-1 log-odds).

## Step 2: replay

Curves and matched-set tokens for U, V, S, S+L, M1-M5 and O. Saving of A over B
at target f: D = (T_B - T_A) / T_B. Theorem-paired bootstrap, B = 2,000:
resample theorems, recompute S_max, curves and both T; predictions fixed (fit
uncertainty not in the interval; a limitation).

## Step 3: minimum detectable effect, before the comparison

Computed and committed to the dev log after U, S, O and before any M:
bootstrap SE of D(S over U) at each target, and
MDE = (z_{1 - 0.05/(2 x 10)} + z_{0.80}) x SE, the smallest saving over S
detected with 80% power by the rule below, assuming S-versus-M SE equals
S-versus-U. Also reported: oracle saving over U and over S.

## Step 4: decision rule (frozen)

Family: 5 model-signal policies x 2 targets = 10 comparisons of M over S.
Bonferroni: two-sided 0.05 / 10, lower bound at the 0.25% quantile.

**GO** if, for at least one M and one f in {0.95, 1.00}:
1. D(M over S) has lower bound > 0 and point estimate >= 0.05 (a saving below
   5% is not worth a sealed-test run); and
2. verifier-only leaves headroom that matters at that f:
   (T_U - T_O) / T_U >= 0.15.

Otherwise **KILL**. If GO comes only through a policy that does not also beat
S+L by point estimate, report that caveat. Also reported, not gating:
D(S over U), D(O over S), headroom (T_S - T_O)/T_S, every M's D with unadjusted
95% interval.

## Censoring

Never-solved means 0 of 16, so giving up looks free. Report, at each matched
point per policy, solvable theorems given up (S_max minus expected solved),
never-solved given up before 16 draws, and samples drawn on never-solved
theorems. Extending them is decided in `Next`, only if GO.

## Budget

CPU only: login-2 user systemd units (1 CPU on login-1). Under 2 h CPU
and 4 GB expected. No GPU, no Lean, no API. Outputs:
`scripts/allocation.py` (`--self-test`), `result.json`.

## Amendment 1 (2026-11-14, before any model signal was computed)

Made after the base phase (U, V, S, S+L, O; no feature file opened next to a
label), for two dev log reasons:

- The frozen index ignores cost per draw: never-solved draws average 14.4K
  tokens against 1.6K for always-solved and consume 9.7M of the 10.7M all-16
  tokens. **Primary index** becomes q(t, j) / c(t, j), c = expected tokens of
  the next draw, ridge least squares (L2 = 1, floor 100 tokens) on q's features
  and rows. The frozen index (q alone) is still reported as `|hazard`.
- The frozen statistic cannot decide: at 0.95 the curve is flat (SE of D(S over
  U) 0.28, MDE 1.00); at 1.00 every policy short of perfect separation needs the
  whole all-16 budget. **Co-primary**: solved theorems at 20% and 30% of the
  all-16 cost (stop after first proof).

Amended rule: **GO** if some M, on one of the four statistics (tokens at 0.95,
at 1.00; solved at 20%, at 30%), beats **both** U and S with a Bonferroni lower
bound > 0 (family 5 x 4 = 20), a saving >= 0.05 or a gain >= 3 solved theorems,
and the oracle headroom over U at that statistic (>= 0.15, or >= 6 theorems).
Otherwise KILL. U is a comparator because S was worse; beating S alone would
not show a signal beats feedback. The frozen rule's verdict is also reported.
The MDE is recomputed from the largest bootstrap SE among S, V and S+L over U.

Addition (not a rule change): each policy's Spearman correlation of
order-averaged hazard with theorem pass rate at j = 0 and j = 1, next to Bae et
al.'s break-even of about 0.3-0.4. Round-robin over unsolved theorems is U
(interpolated cap with stop after first proof). The replay uses real samples,
keeping correlated failures within a theorem.
