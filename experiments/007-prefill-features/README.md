Teacher-forced features for the whole clean valid bank (3,904 samples, 19.5 M tokens) were extracted in 25 minutes on one H200 (job XXXXXX); generation-time and teacher-forced log-probabilities agree to bf16 noise (nucleus mean |difference| 0.0046 nats, 1 of 20,026 tokens outside the nucleus). Test is not extracted.

# Study 002 prefill features (record 007)

**Question.** Can per-token confidence and prefix hidden states for every saved
trace be recovered by one teacher-forced pass, instead of regenerating? The
features feed early outcome prediction.

**What was built.** `scripts/prefill_features.py`.
Each saved sample (bank prompt through the official chat template, plus the
saved output token ids) is prefilled once through Goedel-Prover-V2-8B with
Hugging Face transformers (bf16, SDPA, no KV cache). Causality means the state
at output position k depends only on the prompt and the first k output tokens,
so one pass gives every prefix exactly. One `.npz` per sample
plus an index row (token-id hash, positions, seconds, bytes); the run resumes
from the index.

## Frozen feature definition (`prefill-v1`, hash prefix `3b05d7f2f5a4`)

Defined once in `FEATURES`; the output directory refuses a different version,
and changing it means a new version and directory, never after seeing test
outcomes.

- **Per output token**, float32, from the distribution that predicted it
  (temperature 1, float32 softmax of bf16 logits): `logprob` and `entropy` of the
  full distribution, `top1_logprob`, `top20_mean_logprob` (the negative of
  DeepConf's token confidence with k = 20), `mass_above` (probability of strictly
  more likely tokens) and `nucleus_logmass` (log mass of the top-p 0.95 nucleus,
  vLLM keep rule).
- **Hidden states**, float32, at the last prompt token, at output prefixes
  512, 1K, 2K, 4K, 8K and 16K tokens (only those not longer than the trace),
  and at the last output token; decoder layers 9, 18, 27 and 36 of 36, each the
  block output before the final RMSNorm.

**Full versus sampled distribution.** Sampling used top-p 0.95; the values above
are of the untruncated distribution. Both are kept: the token was inside the
sampling nucleus iff `mass_above < 0.95`, and its probability under the sampling
distribution is `logprob - nucleus_logmass` (`nucleus_logprob()`). vLLM 0.8.5's
V0 sampler (`model_executor/layers/sampler.py`, lines 271-284) computes returned
log-probabilities after temperature and top-p masking, so generation-time values
match the nucleus version; floating-point differences can move a token across
the nucleus boundary, which the consistency check counts.

**Consistency mode.** `gpu-run` first regenerates 2 samples for each of the first
4 valid theorems (4,096-token cap, fresh seeds) with vLLM and their
sampled-token log-probabilities, teacher-forces those exact token ids, and
writes `compare-valid.json`: quantiles of |generation - teacher-forced| for the
full and nucleus versions, and the count of sampled tokens outside the
teacher-forced nucleus. Only then does it extract the bank; each step runs in a
fresh process so vLLM's GPU memory is released.

## CPU self-test (what it checks)

Tiny random-weight Qwen3 (36 layers, width 32, vocabulary 97), no download:
log-probability, entropy and top-1 against a direct full forward pass (output
token j predicted at position prompt+j-1); LM-head chunking does not change
results; the hook layers equal HF `hidden_states[L]` (the last layer after
applying the final norm); a prefix-only pass reproduces the full pass's prefix
state (causality); prefixes longer than the trace are absent; nucleus membership
and mass against a brute-force copy of vLLM's ascending top-p mask on 200 rows;
and end to end on a fake directory: limit, resume, no repeat, test-split
rows ignored, `compare` output. Not checked on CPU: the real tokenizer's prompt
length (the run aborts on any mismatch with the saved `prompt_tokens`), GPU
memory at 40K tokens, vLLM regeneration.

## Estimate (before acquisition)

`estimate` on the valid bank as written at 2026-11-13 10:15 UTC (generation
still running, so short samples are over-represented): 434 samples, 2.25 M
tokens (mean 5,188, max 20,486), 42.8 PFLOP of prefill (2 x 8.19 B parameters
per token plus causal attention).

| Full valid bank, 3,904 samples | Tokens | Prefill | GPU-hours at 200 / 100 TFLOP/s |
| --- | ---: | ---: | ---: |
| Mean as observed so far (5.2K) | 20 M | 0.39 EFLOP | 0.5 / 1.1 |
| Pessimistic: mean 12K, long tail to 40K | 47 M | ~1.2 EFLOP | 1.7 / 3.3 |

Effective throughput of batch-1 HF prefill plus the 152K-vocabulary sort on H100
is not measured; the job log prints tokens per second every 50 samples.
Consistency regeneration adds about 8 x 4K output tokens plus model loading
(minutes). Request 6 h walltime with `--max-seconds 19800`; extraction resumes
if a second job is needed.

Storage for valid: hidden states at most 8 positions x 4 layers x 4,096 x 4 B =
0.52 MB per sample, at most 2.05 GB; token arrays 24 B per token, 0.5-1.1 GB for
the scenarios above (bound 3.8 GB at 40K everywhere): about 3 GB, at most 6 GB.
Test, when extracted, is the same again.

**Artifact purpose and retention (decided before acquisition).** Purpose: inputs
for study 002's early-prediction probes and confidence baselines (bets 1 and 2).
Location outside Git:
`data/002-features-20261113/`.
Kept until study 002's analysis is closed and the IJCAI submission (2027-01-11)
is done; then the hidden-state arrays are deleted unless a merged record needs
them re-run, and the token arrays (about 1 GB) are kept until the paper's
decision. No model weights are copied.

## GPU command (one GPU, after valid generation job XXXXXX ends)

From a clean checkout that includes this record:

```sh
python3 scripts/submit_study.py \
  --job-dir data/002-features-20261113/jobs/valid-1 \
  --script prefill_features.py --hours 6 -- gpu-run \
  --run data/002-rollouts-20261113 \
  --split valid --model models/Goedel-LM__Goedel-Prover-V2-8B \
  --out data/002-features-20261113 \
  --max-seconds 19800
```

If the job stops early, resubmit with a new `--job-dir` (`valid-2`); finished
regeneration, comparison and samples are skipped. Running it while generation
is still writing extracts only finished samples.

## Status and next

**Valid done (2026-11-14).** Job XXXXXX extracted all 3,904 clean valid
samples into `002-features-v2-20261114/` (25:25 GPU wall on one H200, about 14K
tokens/s, peak 29.8 GB GPU memory, 1.71 GB on disk); the consistency check passes
025's frozen gate. Job XXXXXX crashed on the container's flash-attn before
extracting (fixed). Details in the dev log.

- Test features (`--split test`) read no Lean outcome; extract them with the same
  command and a new job directory when the test bank exists. At the measured rate
  miniF2F-test takes well under an hour of one GPU.
- No plan yet measures prefill against decode cost for claim C6; the job logs
  give prefill throughput (14K tokens/s, batch 1) only.

## 2026-11-13 addition: real-weights CPU smoke run

Goedel-Prover-V2-8B on CPU (float32, 8 threads) on the three shortest valid
samples with at least 1,024 output tokens, one per theorem, chosen by a rule
fixed before reading outcomes (dev log). Everything the tiny model
could not check passes with the real tokenizer and weights: prompt lengths match
the saved `prompt_tokens`, the saved ids decode to the saved text, shapes and
positions follow `prefill-v1`, all values are finite, 0 of 3,155 sampled tokens
lie outside the teacher-forced nucleus, and layer 36 at `prefix_512` reproduces
the stored log-probability of the next token (offset correct).

No bug was found and the feature definition is unchanged (hash `3b05d7f2f5a4`);
the script gained `--dtype` (default: bf16 on GPU, float32 on CPU), checked by
`smoke_check.py`. bfloat16 against float32 on CPU: mean
|log-probability difference| 0.0023 nats, median 0, p99 0.06, no nucleus flips.
Files are 2.2 KB above the size formula (npz headers), so the storage estimate
stands. Memory: the LM-head statistics need about 12 GB transient per
2,048-token chunk beside 16.4 GB of bf16 weights; the 40K-context activations
are not measured, so rerun with `--chunk 1024` if GPU memory runs out. The GPU
command and 6 h walltime are unchanged.

## Compute

CPU only for the design work: two self-test runs in the PyTorch Singularity
image on the login node, 122 s wall / 87 s user CPU, then 206 s wall / 107 s user
CPU / 0.74 GB peak; one `estimate` run (not timed). The smoke run:
extraction 14:32 + 8:48 wall (717 s user CPU), bf16 3:30 wall (76 s user),
checks 1:31 wall (user CPU not recorded), self-test 63 s wall; peak 38.75 GB
RSS. Storage: the script; smoke outputs (1.2 MB) and
temporary self-test files were removed. The feature bank itself is 1.71 GB
on disk (Status); its GPU use is job XXXXXX's 25:25 wall on one H200.
