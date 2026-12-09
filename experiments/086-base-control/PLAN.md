# Experiment 086: does the base model's prompt state predict Goedel's failures?

Record 086. Serves the dissociation result and its largest risk,
statement difficulty. Written
2026-11-14 before any base-model feature exists. Development work on
miniF2F-valid outcomes read before (045, 053); not a confirmation.

## Question

Goedel-Prover-V2-8B's prompt-only hidden state separates its never-solved
from solvable miniF2F-valid theorems at AUROC 0.939, +0.054 (0.008 to
0.101) over the best statement-only baseline `STE:cv` (053). Is that
self-knowledge acquired by prover training, or would the model it was
fine-tuned from read the same difficulty off the same prompt? The model
card (`base_model: Qwen/Qwen3-8B`, in the local copy's `README.md`) names
**Qwen/Qwen3-8B**, the post-trained hybrid release, not Qwen3-8B-Base; that
checkpoint is the control.

## What is run

1. **Prompt-only states, label-free.** `scripts/prompt_states.py` renders
   each theorem's prompt with Goedel's tokenizer and chat template (the
   identical token ids the prover saw; the run's `bank.json` prompts only, no
   generation, verdict or feature file is read), runs one forward pass of
   the prompt and keeps the last prompt token's state at the quarter layers
   (9, 18, 27, 36, as `prefill-v1`). Banks: miniF2F-valid (244), miniF2F-test
   (244, sealed: no outcome is read, nothing about it is summarised) and
   ProofNet# valid (154). The base tokenizer must give the same ids; if it
   does not, Goedel's ids are used and the difference is recorded.
2. **Pipeline check.** The same script on Goedel itself (valid), compared with
   the cached `prefill-v1` `prompt_last` states (GPU, bf16, full sequences):
   cosine similarity and the M1 AUROC from each. This bounds the effect of
   device and code path, since Goedel's test features come from the GPU
   prefill and the base model's from this pass.
3. **Valid comparison (053's M1 pipeline).** Out of fold on 045's theorem
   folds: H (Goedel, cached, layer 27) and Q (base, layer 27), each with 045's
   PCA-32 L2 = 1 logistic on s/16 (`dissociation.fit_pca_head`); `STE:cv` and
   S as in 053. Theorem bootstrap 2,000, seed 0, paired. Reported: AUROC never
   vs solvable, never vs mixed, Spearman with pass rate; **H minus Q** and
   **Q minus `STE:cv`** with 95% intervals. Exploratory beside it: Q at layers
   9/18/36, Q with the `cv` head, H+Q.
4. **Amendment B4 to 051** (before the 051 test run): Goedel minus base
   never-vs-solvable AUROC on test, both stage-1 models fitted on all valid,
   the same paired bootstrap as B1-B3. Whether B4 sits in the fixed sequence
   after B3 or is a declared secondary is decided from its power on valid
   (resampled out-of-fold scores, as `power.json`), and justified in 051's
   PLAN. The base features' files are pinned in `freeze.json`.

## How it will be read

- H clearly above Q (interval above 0): prover training adds difficulty
  knowledge beyond the base LM's reading of the prompt.
- Q matching H (interval covers 0, Q also above `STE:cv`): difficulty is
  readable by the base LM; the paper says so and drops "self-knowledge".
- Q at or below `STE:cv`: the base reads no more than strong statement
  features; the edge, if any, comes from prover training.

The valid result is development evidence only; the test decides B4.

## Budget and compute

CPU only, on login-2 as user systemd units in the study container
(128 cores, AMX bf16); bf16 weights, `sdpa`. About 900 prompt passes of a
few hundred tokens: expected under an hour. The allotted GPU is used only if
the CPU pass is too slow, and then only after miniF2F-test generation ends.
No Lean, no API.

## Artifacts and retention (recorded before download)

- **Qwen/Qwen3-8B weights**, revision `b968826d9c46dd6066d109eabc6255188de91218`
  (about 16 GB, bf16 safetensors), at
  `models/Qwen__Qwen3-8B`; every file's sha256 in the
  dev log. Purpose: this control only. **Retention:** kept until the 051 test
  run has read the base test features, then removed, unless a later
  record keeps them; the dev log records the removal.
- **Prompt states** (about 642 x 4 x 4096 float32, under 50 MB) in
  `data/086-prompt-states/`,
  outside Git, kept with the study's features (retention as 007). Their
  sha256 goes into 051's `freeze.json`.
