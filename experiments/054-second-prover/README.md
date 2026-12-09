DeepSeek-Prover-V2-7B ran under the frozen 054 protocol. On miniF2F-valid (a bank it trained on, so descriptive only) 68.0% of 3,904 samples verify and 79.1% of theorems are solved at 16 samples (51 never, 93 mixed, 100 always). Its sealed miniF2F-test bank (244 × 16) is generated, verified (counts only), prefilled, and passes 107's frozen screen (proceed), using 13.4 GPU-h.

# 054 Second prover: the run

**Question.** Does a second prover from another family give a clean bank for the
within/between dissociation? This record covers the bank only (generation, labels,
features, screen). DeepSeek's miniF2F-valid is its fit bank, and its sealed
miniF2F-test bank feeds 107's frozen analysis.

**Motivation.** One prover is the paper's largest gap. The prover
choice and the protocol are in [PLAN.md](PLAN.md). The run log is in
dev_log.md.

## What ran

- Model: DeepSeek-Prover-V2-7B @ `a8d9e144`, the hash-identical copy at
  `…/confevolve/cache/models/DeepSeek-Prover-V2-7B` (five frozen sha256 values).
- Prompt, decoding (T = 1, top-p 0.95, per-sample seeds), 32,768 context, engine
  (vLLM 0.8.5.post1, no prefix caching, 7 sequences, no preemption) and the 016
  verification policy: all as frozen in [protocol.json](protocol.json).
  [protocol-test.json](protocol-test.json) is the same protocol for test.
- Runs (outside Git):
  - `…/leansignal/054-second-prover-valid-20261114`
  - `…/leansignal/054-second-prover-test-20261114`
  - features in `…/leansignal/054-features-20261114/{valid,test}/bank`
    (`prefill-v1`, layers 8/15/23/30)
- Order: valid 0-7 (stop rules), test 0-7, valid 8-15 beside it once a second GPU
  returned, then test 8-15 on two jobs. Seeds depend only on (theorem, sample), so
  the order changed no sample. Source revisions per job are in the dev log.
- Machines: H200 GPUs (gpu-16, -26 and others) through `scripts/submit_study.py`.
  Lean ran on login-2 as user systemd units through `scripts/lean_slots.py`.

## Results

| | valid (fit bank, contaminated) | test (sealed) |
| --- | --- | --- |
| samples | 3,904 (244 × 16) | 3,904 (244 × 16) |
| output tokens | 13,430,422 (mean 3,440) | 16,823,269 (mean 4,309) |
| truncated at 32,768 | 0 | 2 |
| 016 verdicts | 3,904, 0 timeouts | 3,904, 0 timeouts; not opened |
| features | 3,904 files | 3,904 files |
| screen | 036/038 pass (107 `screen-valid.json`) | **proceed** (`107/screen-test.json`) |

- **Stop rules** (valid samples 0-7): verifier fit 68% of samples, against a 20% floor.
  The corruption screen found 1.8% degenerate samples and no all-degenerate theorem.
  Both pass.
- **Budget rule**: measured 720 tok/s, not the 240 tok/s the plan extrapolated. Both
  valid passes took 5.4 GPU-h, against a 30 GPU-h stop.
- **Valid, descriptive**: pass@1 0.680, pass@16 0.791. At 16 samples, 51 theorems are
  never solved, 93 mixed and 100 always; Goedel had 42, 97 and 105. At 8 samples it is
  54, 64 and 126. Lean outcomes: 2,654 verified, 1,200 errors, 34 CPU-limit kills,
  16 search tactics.
- **Prefill check** (valid, 8 regenerated samples): median nucleus |difference| 1.8e-8
  nats, under 007's 0.05; mean 0.011; 9 of 19,184 tokens left the nucleus.
- **Test screen** (text only, after 107's freeze): truncation 0.0005, loops 0.025,
  garbage 0.017, no duplicates, 2 clustered theorems. The verdict is proceed.

## Cost

| item | amount |
| --- | --- |
| GPU (H200, scheduler walltime) | 13.4 h in total: generation 12.9 h (valid 5.42, test 7.44), prefill 0.49 h; one queued job deleted (0 h) |
| Lean verification (login-2) | valid 13,405 s wall and 42,528 CPU-s; test 17,779 s wall and 50,919 CPU-s (sums of `verify-*.json` passes, which overlap with other loops) |
| other CPU | the screens (seconds), counts; not recorded beyond the dev log |
| model tokens | 30.25 M output tokens generated. Prompt tokens are in the rows, not summed (`not recorded`). Prefill read 32.2 M tokens |
| storage | runs 123 MB (valid) and 146 MB (test); features 3.2 GB; no new weights |
| paid API | 0 |

Retention: as [PLAN.md](PLAN.md) sets for weights and generations (kept until the paper
is submitted, 2027-01-11). The features follow the same rule. The disposable verifier
cache was shared with earlier tasks and is not removed by this one.

## Interpretation

- The bank is usable: the verifier fits, the engine shows no corruption, and both
  splits are complete with features. DeepSeek valid has 93 mixed theorems at 16 samples,
  so the within-theorem analysis has material on the fit bank.
- What this does not show: anything about signals. The test verdicts are not opened;
107's frozen analysis runs once on it. Valid rates are contaminated (DeepSeek trained on
  miniF2F-valid) and support no inferential claim. DeepSeek's paper reports 89.8% on
  valid, for its curriculum pipeline with DeepSeek-V3, not for single-model sampling.
- Departures: the order (valid 8-15 beside test, not after it), the weights path and
  the verifier cache path. One count of test truncations (2) was seen before the screen
  ran. Each is logged in the dev log.

## Status and next

Done. Next:
- 107's frozen analysis runs on these inputs. K = 16 by 107's rule, because every
  valid sample is generated, verified and featurized.
- If the paper needs a DeepSeek base-model control, it would need V1.5-Base prompt
  states (strategy: not planned).
