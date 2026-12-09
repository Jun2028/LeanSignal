# 053: strengthen the dissociation on clean miniF2F-valid

Record 053. Written and committed before any quantity below was computed.
Development work: every valid outcome used here has been read before (006,
025, 045). Parts 1 and 2 are exploratory descriptions that defend or qualify
earlier results; nothing here is a confirmation.

## Questions

1. **Statement baselines.** 045 found that the prompt-only hidden state
   (`prompt_last`, layer 27) separates never-solved from solvable theorems
   with out-of-fold AUROC 0.939 before any attempt, against 0.835 for
   statement length and source. Is that "the model knows", or does a
   stronger reading of the statement text alone match it?
2. **Robustness of the within-theorem null.** 025's frozen linear probe on
   theorem-centred layer-27 states at 4,096 tokens has within-theorem AUROC
   0.490. Does the null hold across the cached layers, at 512 and 4,096
   tokens, and with a nonlinear probe?
3. A figure and a results-section draft that state only what the records
   show.

## Inputs (read only)

- Rollouts and labels: `002-rollouts-v2-20261114` (244 valid theorems x 16,
  labels under the frozen 016 policy), via `early_abort.load_bank` (pool 16).
  Statement text from the same run's `bank.json`, valid entries only.
- Features: `002-features-v2-20261114/bank/valid`, `prefill-v1` (hash prefix
  `3b05d7f2f5a4`), token ids checked by hash.
- Figure inputs: `experiments/025-internal-signals/clean-valid.json` and
  `experiments/045-allocation-kill-test/result.json` (published numbers).
- No test split, no ProofNet# data, no new extraction, no GPU, no Lean, no
  paid API.

## Part 1: statement baselines

Unit: theorem (244; 42 never solved, 202 solvable, 97 mixed). Folds: the
5 theorem folds of `early_abort.fold_of`, as in 045. Every score is out of
fold; nothing is fit on a theorem's own fold.

**Statement text**: the prompt's Lean block after the boilerplate
(`import`, `set_option`, `open` lines), i.e. the docstring (informal
statement) and the formal theorem including its name, up to `by sorry`. The
fixed instruction text around it is dropped.

**Representations**

- `H`: the prompt-only hidden state (045's M1: `prompt_last`, layer 27).
- `S`: 045's statement features: log prompt characters and the 8 family
  indicators of `early_abort.FAMILIES`.
- `T`: TF-IDF over the statement text, fit in fold on training statements:
  tokens are maximal runs of non-whitespace split at brackets and
  punctuation (Lean symbols kept as tokens), unigrams and bigrams,
  `min_df = 2`, sublinear tf, L2 row norm.
- `E`: one small off-the-shelf text encoder on CPU:
  `sentence-transformers/all-MiniLM-L6-v2` (22M parameters), mean-pooled and
  L2-normalised last-layer token states over the statement text (truncated
  at the encoder's 256 tokens; the number truncated is reported). Revision
  and weight file sha256 are recorded. Not a prover; no prover weights.
- `SE`, `STE`: concatenations S+E and S+T+E (blocks standardised).
- `H+S`: the hidden state plus S (does the statement add to the state?).

**Heads** (each representation gets both; nothing tuned on held-out folds)

- `pca`: 045's stage 1 unchanged: in-fold PCA to 32 standardised
  components (S, with 9 columns, is standardised without PCA), then L2 = 1
  logistic regression with fractional target s/16.
- `cv`: L2 logistic regression with fractional target (weighted 0/1 rows) on
  the standardised full features, `C` chosen from {0.001, 0.01, 0.1, 1, 10}
  by inner 5-fold theorem cross-validation on the training folds only,
  maximising the inner never-vs-solvable AUROC.

**Outcomes** (score = predicted pass rate)

- AUROC never versus solvable (primary), never versus mixed, and Spearman
  with the pass rate s/16.
- 95% theorem bootstrap (2,000 resamples) for each, and theorem-paired
  differences `H(pca)` minus each statement baseline.

**Reading rule** (fixed now). The statement baseline for 051 is the
statement-only representation and head with the highest out-of-fold
never-vs-solvable AUROC here. Choosing it on these labels favours the
baseline, which is conservative for the claim that the hidden state adds
to it. If `H(pca)` minus that baseline has a 95% lower bound > 0, the
record says the hidden state carries difficulty beyond these statement
readings on valid (development); if the interval includes 0, it says
statement text explains the 0.94 as far as valid can tell. Either way 051
decides the test claim.

## Part 2: robustness of the within-theorem null (exploratory)

Rows: 025's `any_failure` at-risk samples, `length > p`, for
`p in {512, 4096}`. Grid: layers {9, 18, 27, 36} x p {512, 4096} x probe
{linear, nonlinear} = 16 cells. Positions: `prefix_p` (the cached positions
inside the trace). `prompt_last` is identical across a theorem's samples
and has no within-theorem content; `end` sees the whole trace and is not
an early signal: it is reported descriptively, outside the grid, as a
ceiling.

- Every cell is theorem-centred (`internal_signals.demean`), then in-fold
  PCA to 32 components (`pca_folds`), folds by `fold_of`.
- **Linear**: the frozen 025 probe (`probe_logits`, L2 = 1 logistic).
- **Nonlinear**: one MLP on the same 32 components, fixed now: one hidden
  layer of 64 ReLU units, L2 alpha 1e-2, Adam, 300 iterations, no early
  stopping, seed 0 (scikit-learn 1.6.1 `MLPClassifier`). Not tuned.
- Statistic: within-theorem AUROC (`within_stats`, 2,000 theorem bootstrap
  resamples) and pooled AUROC per cell.
- **Permutation max-test** across all 16 cells jointly: success labels
  permuted within 025's strata (theorem x number of prefixes the sample
  passes), every cell refit, statistic max |within - 0.5|, 200
  permutations (025's probe count). Adjusted p per cell.
- Reading: the null is robust if no cell has adjusted p < 0.05. Any cell
  with adjusted p < 0.05 is reported as a lead with its direction and size,
  not as a signal; it does not reopen within-theorem engineering (it is stopped)
  without a new decision.

## Part 3: figure and draft

- One figure, two panels. (a) Pooled and within-theorem AUROC by prefix
  length (512 to 8,192) for DeepConf lowest group, the pooled layer-27
  probe and text + Lean (025). (b) Never-versus-solvable AUROC after j
  failed draws (j = 0, 1, 2, 4) for the prompt hidden state, the failed-draw
  probe and DeepConf at 4,096, and the statement policy (045). Intervals
  where the source has them.
- `paper/`: a results section framed as "what verifier feedback leaves on
  the table", built from the records only; `claims.md` updated.

## Compute budget

CPU only on login-2 as user systemd units: about 4 h wall in total;
the permutation test with up to 16 worker processes. Encoder weights
(about 90 MB) are downloaded to a disposable scratch directory and deleted
at close. Recorded: wall, CPU, peak memory, storage; GPU, Lean, API and
tokens are zero.
