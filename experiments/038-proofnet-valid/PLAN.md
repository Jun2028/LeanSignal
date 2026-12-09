# 038 ProofNet# valid bank: frozen protocol

Frozen 2026-11-14, before any sample of this bank was generated. Record 038. Log:
dev_log.md.

## What is acquired

- **Inputs**: the frozen 009 hard bank `bank-20261113/bank.json` (sha256
  `9354f3528da3bf73c4dfb9804648d41aa1a6af38cdf7933be3c432c6c0316885`,
  [009 manifest](../009-hard-bank/manifest.json)), rows with
  `family == "proofnet"` and `split == "valid"`: 154 statements. No 009 file
  is edited.
- **Run directory**:
  `data/038-proofnet-valid-20261114/`
  holding a symbolic link `bank.json` to the 009 bank (no copy) and
  [protocol.json](protocol.json) from this folder.
- **Generator**: Goedel-Prover-V2-8B, decoding and engine identical to
  `002-rollouts-v2-20261114/protocol.json` (temperature 1.0, top-p 0.95,
  40,960-token context, per-sample seeds, vLLM 0.8.5 V0, no prefix caching,
  18 sequences so nothing is preempted). 16 samples per theorem.
- **Command** (one GPU, through `scripts/submit_study.py`):
  `generate --run <run> --split valid --family proofnet --model <model>
  --samples-start 0 --samples-end 16 --max-seconds 24300`, job directory
  `<run>/jobs/gen-valid-0`, walltime 7 h.
- **Verifier**: `rollouts.py verify --split valid --heartbeats 400000
  --cpu-limit 300 --timeout 3600` (frozen 016 policy), every 15 minutes on
  login-2 from the job's source snapshot
  (verify_loop.sh), Lean only through the shared slots,
  using the existing login-2 verifier cache (no new cache).
- **Sealed**: ProofNet# test (156) and the MathOlympiadBench test half are
  not generated, verified or summarised by this task.

## Budget (estimate, stated before generation)

GPU-hours = samples x mean output tokens / rate. Rate: 700 tok/s per GPU, the
completed-token rate the clean miniF2F-valid jobs print at 18 sequences
(XXXXXX: 702 tok/s after 11,705 s; XXXXXX: 672 tok/s). 154 x 16 = 2,464
samples.

| mean output tokens | tokens | GPU-h |
| --- | --- | --- |
| 4.7K (clean miniF2F valid so far) | 11.6M | 4.6 |
| 10K | 24.6M | 9.8 |
| 20K | 49.3M | 19.6 |
| 40K (cap) | 98.6M | 39.1 |

This task's allotment is one GPU and 10 hours of wall time in total, so it
reserves **one 7-hour job** (7 GPU-h at most), enough for the whole bank only
if the mean stays below about 6.9K tokens. The engine enqueues theorems in
bank order and resumes per sample, so an unfinished bank is completed by
re-running the same command (a follow-up task's decision, not this one's). A
partial bank is ordered by the source's chapters and is not a random subset.

**Storage**: the clean valid bank stores about 7.7 bytes per output token
(text and token ids): about 130 MB for 7 GPU-h, at most 0.76 MB per sample
at the cap (1.9 GB for the full bank in the worst case). Retention: kept on
scratch outside Git for study 002 and the paper (labels, features and the
replay read it); removed after the paper is submitted, unless a later record
says otherwise.

## Corruption screen (text only, no verdicts)

[screen.py](screen.py) applies 005's loop and garbage definitions unchanged
to theorems with 16 samples. It runs when the first theorems complete
(about an hour in) and at the end. **Stop rule**: if any theorem has all 16
samples degenerate *and* its degenerate samples show garbage or loops within
their first 2,000 tokens, or more than 10% of samples carry garbage (clean
miniF2F valid snapshot: 2%), the job is held, the texts are inspected by eye
and the job is deleted if they show the first bank's corruption. Long but
well-formed traces and truncation alone do not trigger the rule: harder
statements are expected to run longer.

## Compute recorded

Scheduler GPU allocation and walltime (`qstat -x`), the job's own
`generate-*.json` (tokens, seconds), Lean CPU and wall seconds from
`verify-*.json`, storage (`du`), paid API 0. Anything unavailable is marked
`not recorded`.

## Done

Protocol merged before submission; job submitted; when generation and
verification end, a README with counts (samples, truncated, labelled and
pending), compute and the screen, and STATUS updated. **No solve rate or
other verdict summary is read or reported here**: 036 freezes the
primary-bank rule before clean outcomes are read, so pass rates on this bank
wait for that rule. Bank health and the 006/025 analyses are follow-up tasks.
