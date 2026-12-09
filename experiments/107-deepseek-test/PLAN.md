# Experiment 107: DeepSeek-Prover-V2-7B on sealed miniF2F-test, frozen screen and 051 extension

Status: **frozen** 2026-11-15; **run once** on 2026-11-15 ([result](README.md)), before any DeepSeek miniF2F-test metric, verdict, solve count or feature was opened. Freeze: [freeze.json](freeze.json)'s hashes and the squash-merge commit (107, dev log). Record 107; 051's text is unamended.

## Question

Does the dissociation confirmed for Goedel-Prover-V2-8B on sealed miniF2F-test ([051](../051-test-confirmation/README.md)) hold for DeepSeek-Prover-V2-7B (Llama, 30 layers; [054](../054-second-prover/PLAN.md)) on the same split, heads fitted on DeepSeek's miniF2F-valid bank? Only 051's two confirmed claims are replicated: no useful within-theorem signal, a strong prompt-only between-theorem signal (B1-B3). The cross-prover rows ask whether DeepSeek's own prompt state reads its failures better than other models' states or another prover's difficulty.

## What was read before this freeze

DeepSeek valid: 3,904 texts, 016 labels of samples 0-7 only (54 never, 64 mixed, 126 always at 8), no pass-2 verdict; prefill first read by the dry runs (dev log). DeepSeek test: listings only; verdicts exist ( counts) but none was opened, so the screen runs before any verdict is **read**, not before any exists.

## Inputs

- `DV = …/leansignal/054-second-prover-valid-20261114` (244 theorems, `bank.json` sha256 `43d07030…`). `DT = …/leansignal/054-second-prover-test-20261114` (244 x 16, [protocol-test.json](../054-second-prover/protocol-test.json)).
- `prefill-v1` features, quarter layers 8/15/23/30 (054's prefill; valid at `…/054-features-20261114/valid/bank/valid`); `check_spec` requires 007's definition with those layers.
- Goedel `R = …/002-rollouts-v2-20261114`, `GF = …/002-features-v2-20261114` (layer 27); Qwen `Q = …/086-prompt-states` (layer 27); B3's MiniLM encoder (revision `1110a243`, files hashed); 051's [public-solutions.json](../051-test-confirmation/public-solutions.json); all pinned in `freeze.json` (`foreign_sha256`, `encoder_sha256`, `exclude_sha256`).

## Part 0: the test screen and a loop-only failure

`ds_screen.py screen --run DT --split test` reads `gen/test` text only, refusing unless all 244 theorems have 16 samples.

1. **036's five checks** (truncation, loop, garbage, duplicates, all-degenerate; 005's definitions and health.py's thresholds, self-tested) and **038's stop rule** (all 16 degenerate and looping or garbage before token 2,000, or > 10% garbage).
2. **Verdict** (`decide`): all pass -> **proceed**. 038 fires, or a 036 check other than the loop rate fails -> **stop** (no verdict read; reported not run). Only the loop rate fails and amendment 4's shape checks pass (rate <= 0.1128, clustered-loop share <= 0.25, early-onset share <= 0.20; `loop_rule.py` unchanged) -> **proceed**; a shape check fails -> **engine check**; ambiguous cases take the stricter action.
3. **Engine check** (amendment 5, generalised; `engine-prepare`, `engine-generate`, `engine-analyze`). Targets: theorems with >= 8/16 looping, else the 7 with most loops (ties by sha256(name)); controls: as many zero-loop theorems, first by name. One GPU job reruns samples 0-15 in a separate run directory, with 054's engine (7 sequences, no prefix caching). **Keep** iff target rerun loops >= ceil(56/77 x original loops), >= ceil(5/7 x targets) reproduced (loops >= min(8, original)), <= 0.20 early-onset, control loops <= floor(12/112 x 16 x controls), and no `preempt` line. Keep -> proceed; else regenerate the test bank once and proceed only on a direct proceed, else stop. Arm F dropped.

**Valid-bank** (`--split valid`, [screen-valid.json](screen-valid.json), 3,904 samples): all pass; clustered-loop share 0.229 (8 of 35 loops, one theorem) is close to the 0.25 rule, a disclosed fragility: a test bank above 5% loops could reach the engine check without corruption.

## Part 1: primaries (051's two confirmed claims)

`scripts/dissociation_test.py analyze --layer 23 --train-pool K`; 051's code, statistics, seeds and thresholds unchanged.

- **Layer:** the third of `quarter_layers(n)`: 27 of 36 (051's Goedel layer, reproduced) and **23 of 30** for DeepSeek, for the prompt state and 4,096-token probe.
- **Within null (C4 as equivalence):** DeepConf lowest-window confidence (no fitting) and the theorem-centred probe at 4,096 (PCA-32, L2 = 1, fitted on all DeepSeek valid at-risk samples); **both upper 90% theorem-clustered bounds under 0.60**, and 051's two-sided form.
- **B1-B3** (fixed sequence, two-sided 0.05), prompt-only state at layer 23, stage 1 on all 244 DeepSeek valid theorems: B1 lower 95% bound of never-vs-solvable AUROC > 0.75; B2 prompt minus statement (length + source) > 0; B3 prompt minus `STE:cv` > 0.
- **Replicated** iff the within null and B1 hold and the power rule does not downgrade the null. Reported, not new claims: 051's never-vs-mixed and within-family rows and the public-solution sensitivity (`--exclude`, 160 unlisted). No B4.

**Power** ([power.json](power.json), label-only planted signals, 051's method, 500 draws x 1,000 resamples): at AUROC 0.70 detection is at least 0.84 at both the 27 and 77 mixed-at-risk bounds, but null-claim power is only 0.43-0.76 at 27, so the likely outcome is "inconclusive", not a false null. **Run-time rule (frozen):** detection power on DeepSeek test's own at-risk labels (planted 0.70) is recomputed by `ds_extension.py`; under 0.80 the within null is **inconclusive (underpowered)**, not confirmed.

## Part 2: the sample-count rule for fitting (frozen before pass 2's labels)

`ds_extension.py pool` fixes K at run start: **K = 16 if every DeepSeek valid theorem has samples 0-15 generated, verified (016 policy) and featurized; otherwise K = 8** (samples 0-7, all present); reads counts only. Primary and extension share K; `analyze` recomputes and refuses a different value. At K = 8 allocation hazards fit on 8 draws; `design_beyond` shares draw 7's indicator for draws 8-15 and keeps the log(1 + j) terms (self-test). Test bank always has 16 samples.

## Part 3: declared secondaries (outside the B sequence, intervals reported)

`ds_extension.py analyze`: 2,000 theorem-bootstrap resamples, seed 1, paired; heads on DeepSeek valid. **(a) Cross-prover prompt states:** Goedel's and Qwen3-8B's (layer 27) states on the identical prompt, stage 1 fitted on valid, scored on test's never-vs-solvable; rows: each AUROC, own (layer 23) minus each. **Own above foreign** (lower > 0), **foreign above own** (upper < 0), else **not resolved**; only own-above-both supports a DeepSeek-specific reading. **(b) Goedel's measured difficulty:** score = minus Goedel's 16-sample test pass rate; unless own minus it has a lower bound above 0, another prover's measured difficulty predicts DeepSeek's failures as well as its own state, and self-knowledge needs (a)'s own-above-both. **(c) K-fold refit on test:** five theorem folds from `early_abort.fold_of` with nested inner folds, 051's heads; a refit-valid-fit gap is fit shift, not signal, and rescues no failed B1-B3. **(d) Allocation:** 051's part 3 plus M_STE at 10/20/30% of the all-16 cost, descriptive. **(e) Contamination:** never/mixed/always counts and Fisher p for valid vs test; a larger DeepSeek gap is consistent with training, not a test.

## Order of operations

1. This freeze merges; then `ds_screen.py screen --run DT --split test` runs once on a CPU host and the verdict is recorded. **Proceed**: features and verdicts may be read; **engine check**: it runs first; **stop**: nothing more is read.
2. Dry runs, not evidence: `dissociation_test.py analyze --dry-run insample|holdout --layer 23 --train-pool K`, `ds_extension.py analyze --dry-run insample|holdout`; a bug fix is a logged amendment re-pinning hashes.
3. The analysis runs once on a CPU host with every pinned hash checked:

       python3 experiments/107-deepseek-test/ds_extension.py pool \
         --valid-run DV --valid-features FV --out experiments/107-deepseek-test/pool.json
       python3 scripts/dissociation_test.py analyze --layer 23 --train-pool K \
         --run DV --features FV --encoder MINILM \
         --eval-run DT --eval-features FT --eval-split test \
         --freeze experiments/107-deepseek-test/freeze.json \
         --exclude experiments/051-test-confirmation/public-solutions.json \
         --out experiments/107-deepseek-test/test.json
       python3 experiments/107-deepseek-test/ds_extension.py analyze \
         --valid-run DV --valid-features FV --test-run DT --test-features FT \
         --goedel-run R --goedel-features GF --qwen Q --encoder MINILM \
         --freeze experiments/107-deepseek-test/freeze.json \
         --pool experiments/107-deepseek-test/pool.json \
         --out experiments/107-deepseek-test/test-extension.json

   `K` is `pool.json`'s value; `check_freeze` checks nine script pins and the exclusion list; the extension checks Goedel's and Qwen's hashes.

## Backward compatibility (Goedel)

`dissociation_test.py` changed from 051's frozen `eef05a185423…` (the hash in [051's freeze.json](../051-test-confirmation/freeze.json), which keeps it) to this folder's `freeze.json` hash; new options default to 051's values. With 051's inputs it reproduces [051's test.json](../051-test-confirmation/test.json) key for key apart from `compute`, `script_sha256` and `freeze` (dev log); 051's command pins the old bytes and refuses, and the old bytes are.

## What this does not show

One more prover on the same split. miniF2F-valid is in DeepSeek's training curriculum, so heads fit labels a model may have memorised, biasing the between-theorem rows towards failure; (c) measures that, not removes it. The same 244 test theorems serve both provers, so the cross-prover rows describe this benchmark, not provers in general. Equivalence covers the two primaries at 4,096; context is 32,768 against 40,960, so truncation is not like for like.

## Cost and retention

CPU only (login-2 user units, study container); no Lean, no API. The engine check, if reached, needs about one GPU-hour. B3's encoder copy (`work/leansignal-encoders/all-MiniLM-L6-v2-1110a243`, 92 MB) was re-downloaded at the pinned revision, kept for and deleted after's run, which records it.
