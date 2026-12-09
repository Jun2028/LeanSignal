# 167 The headroom ledger at 32B: frozen plan

Frozen by merge before any Goedel-Prover-V2-32B sample of the two banks
below exists. Record 167. Log:
dev_log.md.

## Question and hypothesis

With Lean as a perfect verifier, do the within-theorem null and the small
per-signal ceilings hold for Goedel-Prover-V2-32B? Null: a bigger prover is
an 8B world with its own solvable set, its ceilings those of an 8B bank
with the 32B never/solvable split and mean pass rate among solvable
theorems, DeepConf still reading nothing within a theorem. A boundary is a
ceiling above that prediction, or a DeepConf within-theorem signal.

## Evidence behind it

On Goedel-Prover-V2-8B's development banks, every tested use of a
proof-internal signal is capped by a small headroom. Within-theorem
DeepConf AUROC at 4,096 tokens ([025](../025-internal-signals/README.md),
[050](../050-proofnet-analysis/README.md)): 0.459 on miniF2F-valid (244 x
16; 49 mixed at risk), not powered on ProofNet# valid (154 x 16; 7 mixed
at risk). H(4096) over the best length cap
([006](../006-early-abort/README.md)): 0.080, 0.210. Oracle minus
round-robin at 20% / 30% of budget
([045](../045-allocation-kill-test/README.md)): 12.5 / 6.8, 6.9 / 5.0.
pass@16 − pass@8 ([160](../160-splicing/README.md)): 2.14, 2.75.
`scripts/ledger.py` recomputed the rows; (1) replicates on miniF2F-test
(051, 107).

## Day-0 gates (no outcome of the two banks or the sealed part is read)

- **Lean version (passed on documentation).** The model card pins the same
  `mathlib4` submodule (`2f65ba7f`, Lean 4.9 lineage) as the 8B model; 054
  traced it to upstream `d1d1e4b`, 392 commits behind our verifier's
  `f0957a7`.
- **Weights (recorded before download).** Revision `851bf85d`, 65.54 GB,
  every shard's SHA-256 checked against the Hub's LFS ids.
- **Smoke on other statements.** One job generates 4 samples for each of 6
  statements of the 129 reader-training part (shard 0/40), measuring the KV
  fit at the chosen `max_num_seqs` (the job refuses otherwise), throughput,
  and whether outputs check under the pinned verifier (016 policy). **Stop
  rule:** under 20% of returned code blocks verifying means read the Lean
  errors before generating; unknown identifiers or a syntax mismatch would
  mean the provenance argument failed.
- **`sorry` compile.** The first 5 ProofNet# valid statements in bank
  order compile with `sorry` under the pinned verifier (statements only).

## Acquisition

- **Banks, in order:** ProofNet# valid, 154 statements, the 009 hard bank
  (`bank.json` sha256 `9354f352…6885`), `--family proofnet`; then
  miniF2F-valid, 244 statements, the 002 bank (`43d07030…c759`). Four
  shards each (`--shard k/4`, bank index mod 4 = k, in order k = 0-3), so a
  budget stop leaves whole theorems with 16 samples each, not a
  length-biased subsample; ProofNet# alone projects to 48-64 GPU-h, so a
  stop inside it is likely and miniF2F may not start. Development lists
  only; no sealed bank (miniF2F-test, ProofNet# test, 145, the 129 sealed
  part) is generated, opened or summarised.
- **Run directories** (outside Git; `bank.json` symlinked, `protocol.json`
  written before generation):
  - `data/167-proofnet-32b`
  - `data/167-minif2f-32b`
- **Generation: 038's protocol, unchanged except the model.** Bank
  `prompt` through the chat template, temperature 1.0, top-p 0.95,
  `max_model_len` 40,960, `max_tokens` = 40,960 − prompt, seed
  `sha256(name/sample)[:8]`, samples 0-15; vLLM 0.8.5.post1 V0, prefix
  caching off, `max_num_seqs` from the smoke (the generator refuses when it
  × 40,960 exceeds the KV cache); `rollouts.py generate` at the merge
  commit through `scripts/submit_study.py`, one GPU per job.
- **Labels:** `rollouts.py verify --split valid --heartbeats 400000
  --cpu-limit 300 --timeout 3600 --silence 300` — 016 policy plus 144's
  watchdog (300 s wall kill, one retry, second overrun = kind `silence`).
  The 8B labels lacked the watchdog (300 CPU-s only); a silence verdict
  under 300 CPU-s is reported as the possible label difference. login-2
  systemd user units from the job's source snapshot; disposable verifier
  cache from `d48db361…`, removed after; Lean via `scripts/lean_slots.py
  --workers 3` (three of six host slots; 166 priority).
- **DeepConf features:** `prefill_features.py extract --first-tokens 4096`
  (prefill-v1 token arrays; the 64-layer model keeps layers 16, 32, 48, 64)
  on every sample; the causal cut is exact (self-test); at 12.4K tok/s a
  bank takes under an hour. Files outside Git:
  `data/167-features-32b`.

## Compute budget (frozen)

- **GPU: one study GPU at a time, at most 60 GPU-h of allocated walltime
  total, the smoke included**; a job at the cap is cancelled. The smoke
  measured 150 output tok/s with 6 sequences, and 32B traces 1.32x the 8B
  length, so ProofNet# (8B mean 11.2K) projects to about 35M tokens, 48-64
  GPU-h. Projections use the latest job's tok/s and the bank's 32B mean so
  far, else 1.32x the 8B mean (ProofNet# 11.2K, miniF2F 4.7K). Order:
  ProofNet# shards 0-3 → prefill → miniF2F shards 0-3 → prefill; a shard
  starts only if hours used, its projection and 1 GPU-h for prefill fit in
  60. Jobs one at a time (at most 24 h each); unfinished shards resume and
  written samples are skipped; incomplete shards (every theorem with 16
  samples and 16 verdicts) are dropped whole from every analysis.
- **Lean: at most 24 h of wall time** for all verify passes.
- **Storage:** weights 65.54 GB, removed after merge unless
  kept; samples about 8 bytes per output token (up to 0.5 GB);
  features about 0.7 MB per sample (up to 5 GB); all outside Git, kept
  until the paper is submitted.
- **API:** no paid calls.

## Analysis (once, after every analysed bank is labelled and prefilled)

`scripts/ledger.py analyse` over both banks and features (`--shards
<bank>,4 --workers 16`) writes `ledger.json`; a bank with no complete shard
is dropped.

### Quantities, by the frozen code of their records

1. **DeepConf.** Within-theorem AUROC of `deepconf_lowest_group` at 4,096
   output tokens from prefill-v1 arrays
   (`internal_signals.confidence_features`, window 2,048, k = 20); longer
   samples are at risk, label `passed is True`, higher = success; pooled,
   theorem-clustered percentile bootstrap 2,000 resamples, seed 0, 90%
   interval (`dissociation_test.within_interval`).
2. **Abort.** H(4096) at 95% of solvable theorems over the best length cap
   (`early_abort`; bootstrap interval beside it).
3. **Allocation.** Oracle minus round-robin solved theorems at 20% and 30%
   of the all-16 cost (045's `oracle_q`, `cap_curve`, `describe_curve`;
   500 replay orders).
4. **Recombination.** pass@16 − pass@8 in theorems, averaged over all
   8-subsets (160 estimated it by 200 subsets).

### Predictions (frozen from the 8B pools; no 32B outcome used)

- **Two-part model** over the analysed theorems: N0 never solved, N1
  solvable, m their mean pass rate among solvable theorems. Each
  never-solved theorem resamples an 8B never-solved theorem of the same
  benchmark whole (its 16 failed lengths); each solvable theorem draws an
  8B solvable theorem and a pass rate (c + 0.02) / (16 + 0.04) shifted by
  one log-odds constant set so the mean equals m, counts binomial
  conditioned on at least one success, each sample taking a length from
  that 8B theorem's same-outcome sample. 4,000 simulated banks per bank
  (seed 0) give the predictive distribution of (2), (3) at 20% and 30%,
  and (4).
- **Chosen on 8B data only.** A beta-binomial posterior was rejected (the
  8B ceilings fell at percentiles 0.00-0.04 of its replicates), and a
  one-part uniform log-odds shift too (calibrated at 0.19-0.35, but
  shifting the 126 never-solved ProofNet# theorems together predicted
  pass@16 − pass@8 of 25 at pass@1 0.2 against 3 at 0.1). The two-part
  model put both 8B banks' four ceilings at percentiles 0.19-0.60 for
  ε = 0.02, 0.05 and 0.1; ε = 0.02 kept.
- **Predicted upper bound:** the 1 − 0.05/m quantile of each ceiling's
  predictive distribution, m = 4 per analysed bank (m = 8 with both),
  one-sided, Bonferroni-corrected. Tables over a grid of solvable share and
  m (500 draws each) are committed ([predictions.json](predictions.json));
  the analysis recomputes at the observed N0, N1, m with the same code and
  seed.

### Frozen reading

- **Minimum: 20 mixed theorems at risk at 4,096 tokens**, pooled — 051's
  pessimistic count, where the two-sided equivalence had power 0.28 at
  AUROC 0.50; below it (1) is inconclusive.
- **Null holds at scale** iff the minimum is met, DeepConf's 90% interval
  lies inside (0.40, 0.60), and every ceiling of every analysed bank is at
  or below its predicted upper bound.
- **Boundary found** iff the minimum is met and DeepConf's 90% lower bound
  is above 0.55, or some ceiling exceeds its predicted upper bound; the
  paper reports it as a lead finding. The record says whether it reaches
  its record's bar (H ≥ 0.15, oracle − U ≥ 6 theorems, or pass@16 − pass@8
  ≥ 10).
- **Otherwise inconclusive.** Undefined ceilings make the null unavailable.

`ledger.reading` fills the pre-written null, boundary and inconclusive
sentences.

## What this cannot show

The banks are development banks on which the 8B ledger was built, 32B
contamination is unknown, DeepConf is the only within-theorem reader, and a
boundary says the 32B bank differs from the null's 8B world without saying
why.
