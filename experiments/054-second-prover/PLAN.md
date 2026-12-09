# 054 Second prover on clean miniF2F-valid: frozen protocol

Frozen 2026-11-14, before any sample of this prover was generated. Record 054. This task chooses the prover and freezes the acquisition; it does not generate. Log: dev_log.md.

## Choice: DeepSeek-Prover-V2-7B

Chosen because its proofs check under the pinned verifier unchanged (same Lean environment as the incumbent, below), its family differs from Goedel-Prover-V2-8B (DeepSeek-Prover-V1.5-Base, Llama architecture and DeepSeek vocabulary), 13.8 GB of BF16 weights fit one H200 with 7 sequences of 32,768 tokens in the KV cache, and it runs the long-trace CoT regime (4,489 mean output tokens on miniF2F-test). Rejected: Kimina-Prover-Distill-8B (Qwen3-8B, the incumbent's family; Lean ≥ 4.15 stack, its server now defaults to Lean v4.26.0) and BFS-Prover-V2-7B (step-level tactic states, not whole-proof).

**Verifier evidence.** The DeepSeek-Prover-V2 paper (arXiv 2504.21801, §3) runs every experiment "with Lean 4.9.0-rc2, using the same testing environment as DeepSeek-Prover-V1.5". That repository's `mathlib4` submodule is `xinhjBrant/mathlib4@2f65ba7f`, and Goedel-Prover-V2's repository pins **the same commit** (GitHub API, checked 2026-11-14). That commit is upstream Mathlib `d1d1e4b` plus one commit changing only `lakefile.lean` and `lake-manifest.json`, and it is 392 commits behind our pinned verifier's Mathlib `f0957a7` (Lean 4.9.0). Both provers therefore come from the same Lean environment, and the gap to our verifier is the one the incumbent already crosses: pass@16 0.83 on clean valid ([036](../036-clean-valid-health/README.md)). Shared provenance, not a measured check-rate; the first pass measures it.

**Limitation.** miniF2F-valid is in DeepSeek-Prover-V2's training curriculum: the paper reserves miniF2F-test and says "the miniF2F-valid problems are incorporated into curriculum learning with subgoal decomposition", reporting 89.8% of valid solved. So valid pass rates are not clean generalisation numbers, and there may be fewer mixed theorems than for Goedel. The dissociation can still be measured on valid, but a reviewer may discount it there; a generality claim is strongest on miniF2F-test, which DeepSeek reserved and this study seals.

## What is acquired

- **Inputs**: the frozen 002 bank `002-rollouts-v2-20261114/bank.json` (sha256 `43d07030d3aeb5d244b76bb401d7e0e7fcf79cd300bc51e9712b2d2c0a6ec759`), rows with `split == "valid"`: 244 statements, linked into the run directory, not copied.
- **Prompt**: the bank's `prompt` field unchanged, the official DeepSeekCoTHandler prompt that Goedel-Prover-V2 inherited from DeepSeek-Prover-V2, so both provers read identical text. The card's example has a newline before the closing fence, the bank none; that one-character difference is kept for identical inputs. The chat template renders `<bos><｜User｜>prompt<｜Assistant｜>`; the smoke test shows each marker is one special token.
- **Decoding**: temperature 1.0, top-p 0.95, per-sample seeds `sha256(name/sample)[:8]`, 16 samples per theorem. Neither card nor paper states sampling settings; these are V1.5's (`configs/sampling.py`) and the incumbent's, so the banks differ only in the prover.
- **Context**: `max_model_len` 32,768. The paper extends the 7B context to 32,768 (the config's YaRN factor 16 over 4,096 would allow 65,536); the incumbent used 40,960, whose truncation can be re-scored at 32,768 for like-for-like comparison.
- **Engine**: vLLM 0.8.5.post1 V0 in the project container, no prefix caching, `generation_config='vllm'`, and no preemption by construction (7 sequences). The model has 32 KV heads × 128 dimensions × 30 layers, so 480 KiB of KV per token against 144 KiB for Goedel-Prover-V2-8B. The incumbent's jobs reserved 128.6 GiB (15.27 GiB of weights, 112.96 GiB of KV cache: 20.08 × 40,960 tokens); with 12.9 GiB of weights here about 115 GiB remains, about 251K tokens, and 7 × 32,768 = 229K fits. If the job refuses, resubmit with `--max-num-seqs 6`. YaRN is native in vLLM 0.8.5, and its RoPE cache matches transformers' up to position 40,959.
- **Generator code**: unchanged. `rollouts.py generate` reads `max_model_len` from `protocol.json` and the chat template from the model directory.
- **Labels**: `rollouts.py verify --split valid --heartbeats 400000 --cpu-limit 300 --timeout 3600` (frozen 016 policy), from the job's source snapshot on login-2, using the existing verifier cache `/var/tmp/leansignal-lean49-8s4p9fzu` (no new cache), with Lean only through the shared slots (verify_loop.sh).
- **Prefill extractor**: `prefill_features.py` assumed 36 layers, and the hook on layer 36 would fail on this 30-layer model. It now takes each model's quarter depths (`quarter_layers`): 8, 15, 23 and 30 here. The 36-layer definition and its hash `3b05d7f2f5a4` are unchanged, and the self-test covers a 6-layer YaRN Llama end to end.
- **Sealed**: miniF2F-test is not generated, verified or summarised.

## Budget (estimate, stated before generation)

GPU-hours = samples × mean output tokens / rate, for 244 × 16 = 3,904 samples. Mean output: the paper's 4,489 tokens for the 7B CoT mode on miniF2F-test (Table 3; valid is not reported). Rate: decoding is memory-bound. The incumbent ran 593 tok/s over its 13,538 s job (`generate-valid-*.json`), about 700 tok/s mid-run with 18 sequences. At the same bandwidth, 7 sequences of a model with 3.3× the KV per token give about 230-250 tok/s; this is extrapolated, not measured.

| mean output tokens | tokens | GPU-h at 400 tok/s | at 240 | at 180 |
| --- | --- | --- | --- | --- |
| 4.5K (paper) | 17.5M | 12.2 | 20.3 | 27.1 |
| 7K | 27.3M | 19.0 | 31.6 | 42.2 |

**Central estimate: about 20 GPU-h**, so about 10 h on each of two GPUs. Generation runs in two passes so a cut budget still leaves a usable bank: **pass 1** is samples 0-7 of every theorem, **pass 2** samples 8-15; an 8-sample bank on all 244 theorems is a valid fallback, a partial bank ordered by theorem would not be. Seeds depend only on (theorem, sample), so the split changes no sample.

**Budget rule (frozen).** After the first hour of pass 1, project the total from the job's printed tok/s and the mean output length so far. If two passes project above 30 GPU-h, stop after pass 1 and report; pass 2 is a separate decision.

**Storage.** The weights are 13.82 GB in the shared model folder `models/deepseek-ai__DeepSeek-Prover-V2-7B`, a sibling of the incumbent's, one copy; their purpose is generating this bank and its prefill features, kept until the paper is submitted (2027-01-11) and then removed unless a later record says otherwise. Generations take about 7.7 bytes per output token: about 135 MB at the central estimate and at most 1.0 GB at the cap, on scratch outside Git with the same retention. The 4.6 MB smoke-test download is removed once the full model folder exists. Prefill features later: about 0.5 GPU-h and about 1.7 GB, as in [007](../007-prefill-features/README.md).

## Stop rules

- **Verifier fit.** After the first verification pass on pass 1, if fewer than 20% of samples that returned a code block verify, inspect the Lean errors before generating more; unknown identifiers or a syntax version mismatch would mean the shared-provenance argument failed.
- **Corruption.** Apply [038's screen](../038-proofnet-valid/screen.py) definitions (005's loop and garbage rules) once the first theorems have 8 samples, with 038's stop rule.

## Commands (once a GPU is free)

From a clean checkout of `main` at or after the merge of this plan (submission refuses a dirty tree):

```bash
# 1. Weights (CPU; about 14 GB), on login-2 as a user systemd unit:
M=models/deepseek-ai__DeepSeek-Prover-V2-7B
U=https://huggingface.co/deepseek-ai/DeepSeek-Prover-V2-7B/resolve/a8d9e14432b2e8dd9df2a4d4e70f1ba9bc8d9b7b
mkdir "$M" && cd "$M" && for f in config.json tokenizer.json tokenizer_config.json \
  model.safetensors.index.json LICENSE README.md model-00001-of-000002.safetensors \
  model-00002-of-000002.safetensors; do curl -fL -o "$f" "$U/$f"; done
sha256sum -c <<'EOF'
f7eebe5f578ccfa90eea70b00c164adff6df2bdec511b9939c101234c3e3ae65 model-00001-of-000002.safetensors
7dd518c7ca44e82a7bda20f1959bd131b89f721c70fb3bc2e9ac0b53ad2c4ce9 model-00002-of-000002.safetensors
b65e97cd6b17aed8f52a8add5b06bc3802d6ae7fc070065974f4ad5247712e6e config.json
091b9dadb9845f0e8386c38bdb87e98db8adc7b0aacf36cb9257c00d0a668714 tokenizer.json
7f1394a1791473968ebf8ca25adc2c7f4678388a85c4aff1d4cffca881828734 tokenizer_config.json
EOF

# 2. Run directory
RUN=data/054-second-prover-valid-$(date +%Y%m%d)
mkdir "$RUN"
ln -s data/002-rollouts-v2-20261114/bank.json "$RUN/bank.json"
cp experiments/054-second-prover/protocol.json "$RUN/"

# 3. Pass 1: two GPUs, one job ascending and one descending
for d in asc desc; do
  python3 scripts/submit_study.py --job-dir "$RUN/jobs/gen-valid-p1-$d" --script rollouts.py --hours 8 -- \
    generate --run "$RUN" --split valid --model "$M" --samples-start 0 --samples-end 8 \
    --max-seconds 27900 --max-num-seqs 7 $([ $d = desc ] && echo --descending)
done
# Pass 2: the same with --samples-start 8 --samples-end 16 and job dirs gen-valid-p2-*, subject to the budget rule.

# 4. Labels, on login-2 from a job's source snapshot:
systemd-run --user --unit=leansignal-054-verify \
  bash "$RUN/jobs/gen-valid-p1-asc/source/experiments/054-second-prover/verify_loop.sh" \
  "$RUN" "$RUN/jobs/gen-valid-p1-asc/source" /var/tmp/leansignal-lean49-8s4p9fzu 6
```

## Compute recorded

Record scheduler GPU allocation and walltime (`qstat -x`), each job's `generate-*.json` (tokens, seconds, GPU), Lean CPU and wall seconds from `verify-*.json`, the weights download, storage (`du`) and paid API 0; mark unavailable items `not recorded`.

## Done

Both passes generated, or pass 1 plus a recorded budget decision; every sample labelled under the 016 policy; a README with counts, compute and the screen. Solve rates and the 006/025/dissociation analyses are separate tasks under those records' frozen rules.
