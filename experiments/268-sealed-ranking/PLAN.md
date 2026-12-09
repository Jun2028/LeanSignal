# Experiment 268: does 236's check-budget ranking replicate on sealed banks, and does the prior transfer?

**Status.** Design frozen (this file + `freeze.json` + `inputs.json`) before any sealed-bank outcome.
One analysis. CPU only.

- **Question.** 236 is the package's strongest positive: at `b = 0.5` (half a
  check per theorem) a score-ordered check order solves +71.4 of 642 theorems over verifier-only
  round-robin, 76% of the oracle headroom. It is **valid/development banks only**, and its own
  record names "new-bank generalisation" as the missing test. Does the same frozen policy
  replicate on the three **sealed test** banks, and does a score fitted on a *different* bank
  transfer to them?

- **Population.** The three sealed test banks, one row per theorem, 16 saved attempts each with
  their saved Lean verdicts and saved `prompt_last` features:
  | bank | run | split / filter | features | layer |
  | --- | --- | --- | --- | --- |
  | Goedel miniF2F-test (244) | `002-rollouts-v2-20261114` | `test` | `002-features-v2-20261114/bank/test` | 27 |
  | Goedel ProofNet# test (156) | `145-proofnet-test` | `test`, `family=proofnet` | `145-features/bank/test` | 27 |
  | DeepSeek miniF2F-test (244) | `054-second-prover-test-20261114` | `test` | `054-features-20261114/test/bank/test` | 23 |

  644 theorem rows, 400 unique statements (the two miniF2F-test banks share all 244 names). No new
  generation, no Lean, no GPU, no API.

- **Two score modes (co-primaries), frozen before the outcome.**
  - **A, within-bank (replication of the procedure).** 236's pipeline unchanged, out of fold on
    the sealed bank itself: `prompt_last` hidden, mean over the theorem's 16 attempts; PCA-32 +
    L2 = 1.0 logistic on `s/16`; 5 outer theorem folds with inner cross-fitting. The bank's own
    labels fit the score out of fold exactly as in 236; this is a predictiveness replication, not
    a deployment estimate.
  - **B, cross-bank transfer (deployment-valid).** The same pipeline fitted on the *valid*
    counterpart bank (Goedel miniF2F-valid → Goedel miniF2F-test; Goedel ProofNet#-valid →
    ProofNet# test; DeepSeek miniF2F-valid → DeepSeek miniF2F-test) and applied to the sealed
    bank's prompt states. No sealed-bank label enters this fit.

- **Policies (as 236).** `RR` = verifier-only round-robin over 200 seeded theorem orders;
  `RANK` = round-robin over the score-sorted order; `ORACLE` = greedy on the true `s/(16-j)`;
  `PERFECT` = one check per solvable theorem. The frozen per-theorem attempt permutation orders the
  attempts inside a theorem (`k = 0` first). One check = one saved attempt compiled. Budgets
  `b ∈ {0.1, 0.25, 0.5, 0.75, 1, 2, 4}` checks per theorem, **primary `b = 0.5`** (322 pooled
  checks). `b = 1` is the structural zero (every theorem once).

- **Primary contrasts.** For each mode separately, pooled `RANK − RR` solved theorems at `b = 0.5`:
  - 95% **statement-clustered paired bootstrap**, 2,000 replicates: one shared draw of the 400
    unique statements per replicate, each bank replaying at its own fixed check budget;
  - 40-shuffle **score placebo**: the score is shuffled across theorems within each bank and the
    whole pooled `RANK − RR` is recomputed; `delta = real − mean(shuffled)`,
    `p = (1 + #{shuffled ≥ real}) / (1 + 40)` (the 236 rule).

- **Frozen decision (each co-primary separately).** `POSITIVE` iff `delta ≥ 5` theorems and
  one-sided `p ≤ 0.05`; `NULL` otherwise, with the observed interval and MDE. The **joint reading**
  is pre-declared:
  | A | B | reading |
  | --- | --- | --- |
  | + | + | the gain replicates on sealed banks and the prior transfers across banks |
  | + | − | the gain is real but the score needs the target bank's labels; deployment must collect them |
  | − | + | bank-dependent evidence, not a replication; report both, promote neither |
  | − | − | 236's gain does not replicate on sealed banks; the paper must scope the claim to the three development banks it was measured on (its current text already says "development theorem rows"), and the talk/claims map carry the sealed null |

- **Secondaries (descriptive, no gate).** Per bank `RANK − RR` at `b = 0.5` with a per-bank
  bootstrap; every budget; share of the ORACLE headroom captured; score AUROC (never-solved vs
  solvable at draw 0) and Spearman with the pass rate; verdict-kind composition; the row-clustered
  pooled interval beside the statement-clustered one; attempt-permutation (`k = 1`) sensitivity of
  the pooled RANK count.

- **What this can and cannot say.** It can say whether the 236 policy, unchanged, reproduces its
  sign and rough size on banks that were never used to fit it. Mode B is the deployment-valid
  estimate; mode A is not (it fits on the sealed bank's own labels, out of fold). It cannot say the
  score is useless if mode B is null: mode A separates "the signal is not there" from "the signal
  does not transfer as a fitted linear map". It says nothing about generation cost (attempts are
  saved) or CPU heterogeneity inside a check (one check is a count, as in 236).

- **Integrity.** The test split is unsealed only through `early_abort.load_bank(..., sealed_ok=True)`
  in this frozen module, after `check_freeze.py` passes. `inputs.json` pins `bank.json`,
  `protocol.json`, the gen/verify file manifests, `features.json`, the feature index and the npz
  feature manifest for every test and valid bank; it carries no outcome aggregate. No hyperparameter,
  bank, feature dir, policy, budget or reading may change after this freeze; a change is an
  explicit amendment in `dev_log.md`, not a silent edit.

- **Compute.** CPU only, login host, host Python 3.9 + numpy: `check-inputs` reads and hashes
  all six feature sets once (cached under `work/sealed-ranking/cache`, outside Git);
  the run reads the caches and replays 644 theorems × 16 attempts × 7 budgets × 200 orders, with two
  pooled bootstraps and 80 placebo replays. No GPU-s, no Lean process, no API call.

- **Reproduce.**
  ```
  python3 -m leansignal.analysis.sealed_ranking check-inputs \
      --out experiments/268-sealed-ranking/inputs.json
  python3 experiments/268-sealed-ranking/make_freeze.py # writes freeze.json
  python3 experiments/268-sealed-ranking/check_freeze.py
  python3 -m leansignal.analysis.sealed_ranking run \
      --out experiments/268-sealed-ranking/analysis.json
  ```
  The feature cache is an accelerator only: a cache whose `features_hash`, `index_sha`, `dir` or
  `layer` differs from the pin is rejected, never used.
