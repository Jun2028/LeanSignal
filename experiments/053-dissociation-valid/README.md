Development result on miniF2F-valid, both halves of the dissociation hold. With Goedel-Prover-V2-8B (244 theorems x 16, 016 labels, 5 theorem folds), the prompt-only hidden state separates never-solved from solvable theorems (AUROC 0.939) better than the best statement-only baseline (TF-IDF + MiniLM encoder + length and source, inner-CV logistic, 0.885): +0.054, theorem-paired 95% 0.008 to 0.101; pass-rate Spearman +0.137 (0.071 to 0.206). Theorem-centred linear and MLP probes at layers 9-36 and 512 / 4,096 tokens stay at within-theorem AUROC 0.46-0.58, and none survives a 16-cell permutation max-test (smallest adjusted p 0.34).

# 053: strengthen the dissociation on clean valid

Record 053. Status: **done** (development
work on valid outcomes read before; exploratory where the plan says so;
not a confirmation). Record: [plan](PLAN.md) (frozen before any
number), dev log, [statement.json](statement.json) (with
out-of-fold scores per theorem), [null.json](null.json),
[figure](figure.pdf) ([png](figure.png)).

## Question

(1) is the prompt hidden state's
0.94 more than statement difficulty; (2) does the within-theorem null of
025 survive other layers, prefixes and a nonlinear probe; (3) a figure and
a results-section draft. Motivation: [045](../045-allocation-kill-test/README.md)
(0.94 before any attempt, against 0.84 for length and source) and
[025](../025-internal-signals/README.md) (within-theorem 0.46-0.49 at 4,096).

## What was done

`scripts/dissociation.py` (self-test passes), three commands on the clean
valid bank `002-rollouts-v2-20261114` and `prefill-v1` features:

- `statement`: out of fold on 045's theorem folds, 7 representations
  (prompt state H; length + source S; TF-IDF T over the Lean statement and
  docstring; `sentence-transformers/all-MiniLM-L6-v2` mean-pooled embedding
  E, revision `1110a243fdf4`, weights sha256 `53aa5117…`; S+E; S+T+E; H+S)
  x 2 heads (045's PCA-32 logistic; L2 logistic with C chosen by inner CV).
  Theorem bootstrap, 2,000 resamples, paired against H.
- `null`: 025's at-risk samples, theorem-centred states, in-fold PCA-32,
  the frozen linear probe and a fixed MLP (64 ReLU units), layers 9/18/27/36
  x 512/4,096 tokens; 200-permutation max-test over the 16 cells, every
  probe refit. End-of-trace states as a ceiling outside the family.
- `figure`: from 025's and 045's published outputs.

Machine and cost: login-2 user systemd units, CPU only, in the study
container (scikit-learn 1.6.1, torch 2.6.0). Statement 41 s wall / 78 s CPU
/ 1.4 GB; null 14:29 wall / 9,369 s CPU (16 workers) / 2.2 GB peak per
process; self-test 12 s; figure a few seconds. No GPU, no Lean, no API, no
tokens generated. Storage: 0.5 MB in Git; disposable outside Git: encoder
88 MB and TinyTeX 210 MB under `work/tmp53`, removed at close.

## Result

| before any attempt | never vs solvable (95%) | H minus it (paired) | Spearman with pass rate |
| --- | --- | --- | --- |
| prompt hidden state H (045's M1) | **0.939** (0.890-0.977) | - | 0.762 |
| length + source S | 0.834 (0.755-0.900) | +0.104 (0.050 to 0.162) | 0.586 |
| TF-IDF T (better head) | 0.814 (0.749-0.877) | +0.125 (0.056 to 0.195) | 0.561 |
| MiniLM E (better head) | 0.814 (0.743-0.878) | +0.124 (0.063 to 0.195) | 0.518 |
| **S+T+E, inner-CV head** (best statement-only) | **0.885** (0.837-0.927) | **+0.054 (0.008 to 0.101)** | 0.625 |
| H+S | 0.937-0.943 | -0.004 to +0.002 | 0.765-0.783 |

| within-theorem AUROC | 512 tokens (97 mixed) | 4,096 tokens (49 mixed) |
| --- | --- | --- |
| linear, L9 / L18 / L27 / L36 | 0.476 / 0.467 / 0.492 / 0.488 | 0.568 / 0.543 / 0.490 / 0.493 |
| MLP, L9 / L18 / L27 / L36 | 0.479 / 0.464 / 0.480 / 0.508 | 0.534 / 0.503 / 0.579 / 0.530 |
| permutation max-test | smallest adjusted p 0.995 | smallest adjusted p 0.34 |
| ceiling: linear, end-of-trace state | 0.58-0.63, every interval above 0.5 (all samples, unadjusted) | |

- **The statement baseline frozen here for 051** (051 froze first, so it
  enters only as B3 by a logged 051 amendment before test labels) is S+T+E with the inner-CV
  head: block-scaled concatenation of 045's length + source features, the
  in-fold TF-IDF (unigrams + bigrams of Lean tokens, `min_df` 2) and the
  MiniLM embedding; L2 logistic on fractional pass-rate targets with C in
  {0.001, 0.01, 0.1, 1, 10} chosen by inner theorem CV on never-vs-solvable
  AUROC (`dissociation.py statement`, `STE:cv`).
- Panel (a) of the figure stops at 4,096 tokens: at 8,192 only 12 theorems
  are mixed (deviation recorded in the dev log).

## Interpretation

Most of what the prover's prompt state knows about a theorem's difficulty is
in the statement: three cheap readings of the text reach 0.81-0.83 each and
0.885 together. The prover's state still adds a small, interval-excluding
margin on valid (+0.05 AUROC, +0.14 rank correlation), and the statement
adds nothing to the state. "The model knows" is supportable only as "a
little more than its statement shows"; the paper should not lean on 0.94
alone. The margin's lower bound is 0.008, so the sealed test (051) decides.

The within-theorem null is not an artefact of layer 27, of 4,096 tokens or
of a linear read-out. The end-of-trace ceiling shows the probe pipeline can
detect a within-theorem difference, so the early null is about timing:
which attempt verifies becomes readable only as the attempt finishes.

What it does not show: anything on test or on ProofNet#; a stronger
encoder (one small general-text model only, 19 statements truncated at 256
tokens) or another prover's view of the statement; inner CV chose the top
of the C grid in most folds for H, S and T, so those heads may be slightly
under-fit. The ceiling's intervals are unadjusted and it was not tested.

## Next

- 051: add `STE:cv` as B3 by a logged amendment before test labels exist.
  051 applies every model fitted on all of valid, so B3 needs the fit-on-valid
  form: inner CV over C on all 244 valid theorems, then one fit, applied to
  test statements (TF-IDF vocabulary from valid). The margin on valid is small
  (lower bound 0.008), so B3's power should be checked before it is added.
- A math-aware or larger encoder, or the second prover's prompt state, are the natural stronger baselines; both are out of this scope.
- The end-of-trace ceiling could be traced over the last few thousand
  tokens to show where the outcome becomes readable; it is descriptive and
  not a compute-saving signal (strategy: stop within-theorem engineering).
- The draft's introduction and abstract still carry the old early-abort
  framing; rewriting them for the dissociation is the next paper task.
