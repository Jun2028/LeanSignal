# 401: 32B step marks, within-theorem ranking, and prompt-state solvability (5D-CPU)

**Status: read (one descriptive pass over the two saved 32B banks; no sealed bank exists at 32B, so every number is a development-bank read with a 95% interval, and no combination or rule is fitted).**

This is Job 5D-CPU: Goedel-Prover-V2-32B on the saved banks from 167 — ProofNet# valid (154 theorems x 16 samples) and miniF2F valid shard 0 only (61 theorems x 16; the other 183 miniF2F theorems were never generated at 32B). The design in [PLAN.md](PLAN.md) mirrors the 7-8B battery (386/389/395) where the saved cache allows it; the numbers below are computed from `cases.json`/`analysis.json` in one from-scratch pass.

## The coverage fact that shapes everything

The 32B feature cache (`167-features-32b`, `prefill-v1`) saves per-token signals for the **first 4,096 output tokens only**. These provers write long reasoning before the fenced proof (ProofNet median output 8,356 tokens), so on ProofNet most proofs start after the saved window: of 2,166 loaded failures, only 560 align with a refused line inside 4,096 (1,094 fall beyond it, 512 have no alignable error line). MiniF2F shard 0 is better covered by output length (median 3,229) but has few failures to begin with (226 loaded, 31 aligned). No per-line hidden states are saved at 32B, so the 389/395 token-vs-state partial correlations are not computable here; the state channel at the refused line is absent, not zero.

## Part I: refused-line token marks (tactic-failed vs unsolved-goals)

Within-attempt gap (line mean minus 20 preceding tokens) and paired delta (line mean minus passing siblings at the same line index), log-probability (nats):

| bank / class | n (attempts / theorems) | within gap (95%) | paired delta (95%) |
| --- | --- | --- | --- |
| ProofNet tactic-failed | 116 / 44 | -0.031 (-0.052, -0.013) | -0.091 (-0.124, -0.068), n=40 |
| ProofNet unsolved-goals | 41 / 13 | -0.007 (-0.028, +0.004) | +0.009 (-0.078, +0.037), n=16 |
| ProofNet other classes (unknown-name 171, type-mismatch 196, parse 4) | 403 / 88 | -0.048 (-0.068, -0.029) | -0.011 (-0.049, +0.025), n=118 |
| miniF2F tactic-failed | 6 / 5 | -0.082 (-0.147, -0.041) | -0.061 (-0.143, -0.014) |
| miniF2F unsolved-goals | 2 / 1 | +0.033 (n too small for an interval) | — |
| miniF2F other | 23 / 8 | +0.028 (+0.001, +0.053) | +0.070 (-0.006, +0.126), n=18 |

The class pattern points the 386 way (marked refused tactic, near-zero unsolved-goals) but at smaller within-attempt size than the 8B map. The miniF2F tactic-failed cell has n=6, under the plan's 30-attempt floor: it is printed here as a count with its interval and no further use is made of it. Length terciles (cut points 9/17 tokens on ProofNet, 9/20 on miniF2F) show the ProofNet tactic-failed within gap fading in the longest tercile (-0.058, -0.038, -0.001) while the paired delta stays negative in all three (-0.099, -0.105, -0.034). Partial correlation of the two marks given line/prefix length is 0.92 on ProofNet (n=40): both quantities contain the refused-line mean by construction, so this correlation is reported as a definitional overlap, not as two channels agreeing.

The pre-registered headline contrast — the paired theorem-level tactic-minus-unsolved within-gap difference — reads +0.030 (-0.045, +0.108) over the 8 ProofNet theorems carrying both classes, so this run does not establish that the tactic refused line drops more than the unsolved-goals one; on miniF2F no theorem carries both classes, so the contrast is undefined there. Delta shares (share of attempts with delta < 0): ProofNet tactic 0.775 (n=40), unsolved 0.313 (n=16), other 0.627 (n=118); miniF2F tactic 0.667 (n=6), other 0.222 (n=18). The secondary `top20_mean_logprob` within gap reads +1.430 (+0.309, +2.620) for ProofNet tactic-failed, -0.142 (-0.940, +0.413) for unsolved-goals, and +2.304 (+1.739, +2.872) for other; its scale differs from log-probability and it carries no further analysis.

## Part II: within-theorem ranking AUROC

Mixed theorems only; higher is more pass-like except `length` (shorter passes). Case counts are exact per feature — body-window features cover only the attempts whose proof starts inside 4,096.

| feature | ProofNet AUROC (95%), n attempts | miniF2F AUROC (95%), n |
| --- | --- | --- |
| length (body tokens) | 0.654 (0.563-0.740), 592 | 0.693 (0.566-0.809), 400 |
| mean body confidence (in window) | 0.515 (0.406-0.625), 380 | 0.462 (0.334-0.603), 198 |
| worst-line min | 0.589 (0.515-0.670), 380 | 0.592 (0.494-0.670), 199 |
| worst-line p10 | 0.566 (0.455-0.672), 380 | 0.450 (0.336-0.597), 199 |
| end-state norm | 0.475 (0.398-0.553), 323 | 0.243 (0.151-0.356), 138 |
| pool agreement `text5` | 0.614 (0.510-0.718), 592 | 0.664 (0.573-0.756), 400 |

Proof length is the strongest single row on both banks, as in 365/395; worst-line min is the strongest saved-signal row on both; mean confidence sits at chance everywhere. `end_norm` has no consistent orientation at 32B (0.475 on ProofNet, 0.243 on miniF2F, n=11 theorems), so its higher-is-pass orientation is a reported fact, not a stable direction. m=1 gains over uniform are inside their intervals throughout except `text5` on miniF2F (+0.138, +0.022 to +0.230). No combination was fitted, so there is no 395 Part B verdict here.

## Part III: prompt-state theorem solvability

All 154/61 theorems; solvable = at least one pass in 16 (40/154 and 52/61, recomputed from gen/verify). Prompt-state norm AUROC for solvable vs never-solved, per saved layer (16/32/48/64):

| layer | ProofNet AUROC (95%) | miniF2F AUROC (95%) |
| --- | --- | --- |
| 16 | 0.639 (0.542-0.729) | 0.688 (0.500-0.860) |
| 32 | 0.376 (0.280-0.476) | 0.370 (0.158-0.609) |
| 48 | 0.801 (0.708-0.879) | 0.887 (0.778-0.965) |
| 64 | 0.231 (0.148-0.324) | 0.019 (0.000-0.058) |

The 48-layer norm separates solved from never-solved theorems on both banks; the deepest (64) layer points the other way on both. Pass-rate Spearman reads +0.49/+0.47 at layer 48 and -0.44/-0.66 at layer 64. The norm does track length: statement length and prompt-token count correlate at 0.94/0.95 with each other, each correlates -0.20/-0.21 (ProofNet) and -0.39/-0.37 (miniF2F) with pass rate, and the layer-48 norm correlates -0.56/-0.46 with prompt tokens while layer 64 correlates +0.44/+0.63 — so part of the prompt-norm solvability read is statement length, and it is reported as such. The secondary L2 logistic probe on the 5,120-dim prompt state (per-theorem mean vector, theorem-grouped 5-fold, out-of-fold) reads 0.780 (0.676-0.875) and 0.985 (0.950-1.0); with 154/61 theorems and 5,120 features these are descriptive separations on development banks, not a deployable score, and no baseline comparison (length/TF-IDF) was fitted in this job. Prompt states vary by up to 35 norm units across a theorem's samples in the cache (batching numerics), so per-theorem means were used.

## What this bounds and what it does not

Two development banks, one prover, the first 4,096 tokens of each attempt. Everything read here is a theorem-clustered descriptive interval on valid data; there is no sealed 32B read, no fitted weight, and no selection rule. The step-level read covers only failures whose refused line falls in the saved window (26% of ProofNet failures, 14% of miniF2F ones), the ranking read covers attempts in the same window, and the prompt read covers every theorem. The 32B token-vs-state comparison and any post-4,096 behaviour are outside what this cache holds; the exact insufficiencies are stated above rather than filled in.

**Plan:** [PLAN.md](PLAN.md) **Results:** [analysis.json](analysis.json) **Traces:** [cases.json](cases.json) **Module:** `leansignal.analysis.marks_32b` (`leansignal/analysis/marks_32b.py`)

## Compute

CPU only: no GPU submission, no GPU import, no Lean re-verification (every `lean_error` row already carried `messages`), no API call. Analysis wall time about 2 minutes on the login node in the final `analyse` pass (BLAS threads capped at 4; the login node is heavily contended and uncapped threads thrash on the many small bootstrap ops; self-test seconds). Storage outside Git: the two record JSONs in this folder, under 1 MB.
