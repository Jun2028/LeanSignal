# Experiment 250 (G3): the replay priced in measured per-request generator seconds

Status: **frozen** by the commit that adds this file and `freeze.json`, before the GPU timing run
and before any replay contrast is computed. Record 250, follows 238 (G2), related to 176, 224,
215 and 240.

**Amendment 1 (2026-11-24 02:55, before any timing row existed).** The first full-length
submission (`XXXXXX`) was killed after 13 min when its first 18-request Goedel batch had not
finished: a full-length batch waits for its longest request (the protocol allows up to
`max_model_len` tokens), so the 221-request plan could not fit the frozen 2 GPU-h. The workload is
reduced from 16 to 6 theorems per bank (82 timed requests: 54 Goedel + 28 DeepSeek); full
batches, full-length generation, the mixed arms, the price form, the replay and the reading are
unchanged. No timing row had been written and no analysis had run when the amendment was made.

## Question

238 (G2) tried to price F1's frozen replay in measured GPU-seconds from a homogeneous timing grid
and failed its frozen fit gate: the linear form missed R² ≥ 0.99 (0.916 / 0.945) and the grid ran
2.1–2.2x faster per output token than the real Goedel jobs it was meant to price. The cost model,
not the engine, was the problem. What are F1's Fresh and U arms worth when every candidate is
priced by **its own measured per-request service time**, on a real mixed workload?

This is a measurement, not a new arm: no F1 candidate is regenerated, and the replay keeps F1's
arms, populations, seeds, orderings and bootstrap. Post hoc and descriptive — F1 already opened
the sealed bank's verdicts. The paper's frozen bar and verdict are unchanged; no abstract number
moves on this record.

## Workload: real mixed batches from the three development banks only

- **Banks.** Goedel miniF2F-valid (`002-rollouts-v2-20261114`), Goedel ProofNet#-valid
  (`038-proofnet-valid-20261114`), DeepSeek miniF2F-valid (`054-second-prover-valid-20261114`).
  No test bank's prompt is ever timed.
- **Selection.** Per bank, the 6 theorems whose `seed_of("measured-currency", "select", bank,
  theorem)` is smallest that have an in-scope attempt in `166`'s frozen boundaries
  (`work/r1/work/boundary-<bank>.jsonl`). Each selected theorem contributes
  1 **fresh** request (its bank prompt through the model's chat template) and **4 U-block**
  requests (that prompt plus the first in-scope attempt's `prefix_tokens` tokens, k = 0..3 — the
  U arm's own block count). 60 Goedel requests (both banks), 30 DeepSeek requests: 82 timed requests in full batches (3 Goedel batches of 18, 4 DeepSeek batches of 7; the partial tails drop 6 and 2 requests).
- **Batches.** Requests are shuffled with `seed_of("measured-currency", "batch")` within a model
  and cut into **full** batches of the bank protocol's `max_num_seqs` (18 Goedel, 7 DeepSeek); the
  partial tail is dropped. Every timed request therefore sits in a full batch, the shape the bank
  runs used.
- **Protocol.** Each bank's `protocol.json`: T = 1.0, top-p 0.95, `max_tokens = max_model_len −
  input`, prefix caching off (`harness.engine` never caches), `max_model_len` 40960 (Goedel) /
  32768 (DeepSeek). Generation seeds `seed_of("measured-currency", "gen", request_id)`.

## Measurement

Per request, from vLLM's `RequestMetrics`: `arrival_time`, `first_scheduled_time`,
`first_token_time`, `finished_time`, `model_forward_time`, beside `input_tokens`, `output_tokens`
and `finish_reason`. Rows are appended outside Git under the job's `--work` directory.

- **Primary: service time** `service_s = finished_time − first_scheduled_time` — the GPU work the
  request waited through, excluding time spent queued behind other requests.
- `queue_s = first_scheduled_time − arrival_time`, `prefill_s = first_token_time −
  first_scheduled_time`, `decode_s = finished_time − first_token_time` and `model_forward_time`
  are reported beside it; queueing is **not** charged to a candidate.
- If any metrics field is missing for a finished request, the run stops and the record reports
  that. Wall-clock substitution is not licensed.

## Price: frozen before the run, before any replay contrast

Per model (Goedel: both Goedel development banks pooled; DeepSeek: its one bank), OLS **without
intercept** on all measured requests:

```
service_s = a*generated + b*prefilled + d*generated*(prefilled + generated/2)/1e6
```

The interaction `d` term is the attention work 238's secondary fit identified; it is primary here
because the real mixed workload has it. A per-batch intercept belongs to the batch, not to a
candidate, so it is excluded. **R², the median absolute residual and the measured (generated,
prefilled) ranges are reported as diagnostics, not gates.**

**Declared fallback.** If the fit gives a ≤ 0, b ≤ 0 or d ≤ 0, the price is the **per-arm measured
mean service seconds** (secondary), and the record says so in line 1. No other price is tried.

## Replay

- **Arms and draws: F1's, unchanged** — `gpu_currency.theorem_data` / `sequences` carry F1's exact
  draw stream (including the U4/C draws), F1's `seed_of("f1-replay", bank, theorem)`, 200
  orderings, and the three test banks (sealed ProofNet# 156, Goedel miniF2F-test 244, DeepSeek
  miniF2F-test 244).
- **Budget.** 16 × the theorem's mean **fresh-candidate measured seconds** — the measured-seconds
  analogue of F1's 16 × mean generated tokens. The walk stops before the first candidate that
  would exceed the budget and at the first success; score = share of the 200 orderings solved.
- **Join check (fatal).** The same replay in the token currency (charge 0 and 0.3) must reproduce
  F1's published per-bank per-arm totals to **< 1e−6 theorem** before anything is written;
  otherwise the analysis aborts.
- **Reading.** Descriptive. Report U − Fresh in measured seconds with F1's theorem-clustered paired
  bootstrap (2,000 replicates, 95% percentile, stratified by bank) per label; the measured seconds
  per candidate by arm and bank; the fitted coefficients, R² and diagnostics; and the share of
  replay candidates inside the measured token ranges (a transfer caveat, not a filter).

## Compute

One GPU, ≤ 2 GPU-h wall for the timing run (~360 requests, ~31 full batches); CPU analysis ≤ 30
min. No Lean, no API, no new labels, no regenerated F1 candidate.

## One command

```
python3 -m leansignal.studies.measured_currency analyse --work <rows dir> \
  --out experiments/250-measured-currency/analysis.json
```
