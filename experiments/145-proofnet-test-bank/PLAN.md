# 145 Sealed ProofNet# test bank for Goedel-Prover-V2-8B: frozen protocol

Frozen 2026-11-16, before any sample of this bank was generated. Record 145. Log: dev_log.md.

## Question and motivation

Stage A (144) is decided on development banks. Its confirmation needs a bank
whose outcomes and lemma labels nobody has read. ProofNet# test was frozen in
[009](../009-hard-bank/README.md) and has never been generated. Its valid half
had pass@16 0.18 and long traces ([038](../038-proofnet-valid/README.md),
[050](../050-proofnet-analysis/README.md)), so it should hold many unsolved
attempts full of `have` lemmas. This task only acquires the bank. It tests no
hypothesis and reads no outcome.

## What is acquired

- **Inputs:** the frozen 009 bank `bank-20261113/bank.json` (sha256
  `9354f3528da3bf73c4dfb9804648d41aa1a6af38cdf7933be3c432c6c0316885`), rows
  with `family == "proofnet"` and `split == "test"`: 156 statements. No 009 or
  038 file is edited.
- **Run directory:**
  `data/145-proofnet-test/`
  with a symbolic link `bank.json` to the 009 bank (no copy) and
  [protocol.json](protocol.json) from this folder.
- **Protocol:** 038's unchanged. `protocol.json` differs from 038's only in
  its `study`, `frozen`, `splits` and `generation_jobs` fields; `model`,
  `generation`, `engine`, `verification` and `bank` are identical (checked by
  a JSON diff before the freeze). Goedel-Prover-V2-8B, official prompt,
  temperature 1.0, top-p 0.95, 40,960-token context, seeds
  `sha256(name/sample)`, vLLM 0.8.5 V0, no prefix caching, 18 sequences (no
  preemption; the job refuses otherwise). 16 samples per theorem.
- **Generation:** two one-GPU jobs through `scripts/submit_study.py`,
  `rollouts.py generate --run <run> --split test --family proofnet --model
  <model> --samples-start 0 --samples-end 16 --shard K/2 --max-seconds 30900`,
  walltime 9 h. A shard left unfinished at the limit is resubmitted with the
  same command; the engine resumes per sample and keeps each sample once.
- **Labels:** the frozen 016 policy (`rollouts.py verify --split test
  --heartbeats 400000 --cpu-limit 300 --timeout 3600`) on login-2, as a
  systemd user unit running
  129's verify_loop.sh, Lean only
  through `scripts/lean_slots.py`. Its six slots are shared with stage A
  (144); the cap is not raised. If no verifier cache exists on login-2,
  one disposable cache is staged from the pinned archive
  (`qualification.py stage`, sha256 `d48db361…`), shared with 144 if it needs
  one, and removed when neither task needs it.
- **Features:** `prefill_features.py gpu-run --split test` (`prefill-v1`,
  as 038's job XXXXXX): per-token confidence arrays and the prefix hidden
  states, so the span-confidence baseline exists. One GPU job after
  generation ends. Prefill reads token ids, never a verdict.
- **Screen:** [038's screen.py](../038-proofnet-valid/screen.py)
  `--split test` (text only), at the first complete theorems and at the end.
  Stop rule as 038: if any theorem has all 16 samples degenerate with garbage
  or loops in their first 2,000 tokens, or more than 10% of samples carry
  garbage, the jobs are held and the texts inspected for the first bank's
  corruption.

## The seal

- Read and reported: sample and theorem counts, output-token statistics,
  truncation, the screen, verdict-row completeness (rows written, rows left
  as `timeout`), compute.
- **Not read, not computed, not reported:** any verdict kind other than
  truncation and timeout, solve rates, pass@k, per-theorem outcomes, mixed
  counts, and any lemma label. `rollouts.py summary` is not run (it refuses
  test without `--unseal`). The bank opens only for a frozen stage A/B
  analysis, run once.

## Budget (stated before generation)

156 × 16 = 2,496 samples. At 038's mean of 11.2K output tokens, about 28M
tokens; at 038's 573 tok/s per GPU, about 13.6 GPU-h of generation, about
7 h on two GPUs. Prefill: 038 took 37 min of one GPU for 28M tokens.

- **GPU cap for this task: 24 GPU-h** of scheduler walltime for generation
  and prefill together. If generation reaches it, it stops; theorems without
  16 samples are recorded by name (bank order) and left for the analysis to
  exclude outcome-blind.
- **Wall time:** 24 h from the freeze.
- **Lean:** 038 used 14,840 CPU s for 2,464 samples; similar here.
- **Storage:** about 250 MB of samples and verdicts, about 1.6 GB of
  features, outside Git. Purpose: the sealed confirmation bank of stages A and
  B. Retention: kept until the paper is submitted (2027-01-11), then removed
  unless a later record says otherwise.

## Compute recorded

Scheduler GPU walltime per job (`qstat -x`), each job's `generate-*.json` and
`extract-*.json`, Lean CPU and wall seconds from `verify-test-*.json`,
storage (`du`), paid API 0. Anything unavailable is marked `not recorded`.

## Done

Generated, labelled (completeness only), prefilled and screened; the
record merged; the GPUs released.
