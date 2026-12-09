# Experiment 238 (G2): the measured generator currency for the re-formalisation replay

Status: **frozen** by the commit that adds this file and `freeze.json`, before any timing run and
before the replay is applied to the sealed bank. Record 238,
which reopens a measurement designed earlier and closed. Related: F1 176, S 215, C 224.

## Question

Every token-currency result in the submission charges a reused prefix token at a **convention**
(F1 176: 0.3 of a generated token). Nobody has measured that fraction. What does a prefilled token
actually cost beside a generated one on the engine the bank runs used, and does F1's held-out
re-formalisation gain survive when both arms are priced in **measured generator seconds**?

This is the third and last currency: 215 re-priced in Lean CPU-s, 224 in verifier calls and
measured Lean CPU, and the GPU-seconds column in both is a token-rate model, not a timing.

## Data

- **Timing:** `leansignal.features.engine_timing` on the two models and their own bank protocols
  (`goedel`: Goedel-Prover-V2-8B, max_model_len 40960, max_num_seqs 18; `deepseek`:
  DeepSeek-Prover-V2-7B, 32768, 7). Prefix caching stays **off**: `harness.engine` never caches
  prompt blocks because vLLM 0.8.5 corrupted whole theorems under it (experiment 005), so the
  engine we can use is the engine measured.
- **Replay:** F1's frozen rows, unchanged: `work/f1/blocks/blocks-<bank>.jsonl`
  (per-block output, prefix, input tokens, verdict, measured compile CPU) and the banks' own
  `gen/test` + `verify/test` rows, with prompt lengths from F1's `boundary-<bank>.jsonl`.
  The three F1 test banks; the sealed ProofNet# test bank is opened only inside `replay`, as in F1
  and 224, and this record is post hoc and descriptive (F1 already opened it).

## Timing protocol (frozen)

- Frozen grid: prompt tokens P in {1024, 4096, 8192} x forced output tokens G in {8, 256, 2048};
  every cell is one full batch of `max_num_seqs`, run `REPS = 3` times; cheapest G first so a
  wall-time stop loses only the expensive tail.
- One warm-up batch (P = 1024, G = 64) discarded: first batch pays cudagraph capture and autotune.
- Prompts are synthetic token ids in [1000, 30000), reproducible from `1000 + 31*P + G`; no bank
  prompt, verdict or Lean output is read, so no bank data can leak into the timing.
- `SamplingParams(temperature=1.0, top_p=0.95, max_tokens=G, min_tokens=G, ignore_eos=True)`:
  every sequence emits exactly G tokens, so G is not a random variable.
- Each row records the wall seconds of `engine.generate` over the whole batch and the number of
  generated tokens. Resumable, append-only `timing-<model>.jsonl`; no row is ever rewritten.

## Cost model (frozen)

Fit per model, by ordinary least squares over the 27 rows:

```
seconds(batch) = a * generated_tokens + b * prefilled_tokens + c
```

- `a` and `b` are seconds per generated and per prefilled token at a full batch (the amortised cost
  of a candidate under continuous batching). `c` is per-batch engine overhead and is **never**
  charged to a replay candidate.
- **The measured prefix charge is λ = b / a**: the number of generated tokens one prefilled token
  is worth. Its 95% interval is a nonparametric bootstrap over the 27 timing rows (2,000 resamples
  of rows with replacement, `np.random.default_rng(20261123)`).
- Secondary, reported but not used for the primary replay: the same fit with an attention-work
  term `d * generated * (prefilled + generated/2) / 1e6`, because decode slows as context grows.
- **Fallback, declared before the run:** if a model's primary fit has R² < 0.99, or b ≤ 0, its
  charge and replay are reported as **not identified** and the abstract is not changed from it.

## Replay (frozen)

- F1's own draw order, seeds and code path: `reformalise_f1.sequences`, `seed_of('f1-replay', bank,
  theorem)`, 200 orderings per theorem, arms Fresh, R and U; the first-3-field join against
  `f1.sequences` is a self-test, and the token replay at charges 0 and 0.3 is reproduced against
  F1's `analysis.json` totals as the join check.
- Candidate cost in seconds: `a * output_tokens + b * input_tokens`, with `input_tokens` the
  candidate's real prompt (Fresh) or prompt + prefix (U/R), from F1's rows. A truncated candidate
  is priced normally (it generated its tokens) and still counts as no Lean check, as in 224.
- Budget: **16 fresh-sample equivalents measured in seconds** — 16 x the theorem's mean
  `a*output + b*prompt` over its 16 bank attempts. A walk stops at the first success or the first
  candidate that would exceed the budget, as in F1/224.
- Intervals: theorem-clustered paired bootstrap, 2,000 replicates, stratified by bank, seed
  `seed_of('gpu-currency-boot', label, mode, arm_a, arm_b)`.
- Labelled populations exactly as 224: `sealed` (ProofNet# test, 156), `goedel` (both Goedel test
  banks, 400), `minif2f` (244), `deepseek` (244).

## Reading (frozen)

- **Descriptive.** F1's PARTIAL verdict and every token reading stand unchanged; this record adds a
  currency and does not re-open a confirmatory question.
- Primary report: **U − Fresh, 16 measured seconds**, mean over orderings, pp of theorems, with its
  95% interval, on the sealed bank and pooled. Secondary: R − Fresh and U − R in the same currency;
  the token readings at charges 0 and 0.3; the mean seconds spent per theorem up to first success
  or the budget; and the Lean checks/CPU from 224 for the same policies.
- The number the paper quotes is **λ**, the measured charge, with its interval — replacing the
  0.3 convention in the sentence that cites it — plus whether U − Fresh's interval excludes 0 in
  measured seconds. No GO/KILL: U − Fresh meeting F1's +1.0 pp/lower > 0 bar is reported as
  "meets the same numeric bar", never as a new confirmation.
- Honest null: if the same-seconds interval contains 0 while the token interval does not, the record
  says the token gain is an artefact of the prefix convention.

## What this cannot measure

- **Prefix caching on.** The harness forbids it for correctness (005). Caching can only make a
  reused prefix cheaper, so the **cached direction can only favour U**; this record bounds U's cost
  from above, not below.
- **Wall-clock contention** with many jobs sharing a GPU node, or throughput under a different
  batch size than the bank protocol.
- Context growth beyond the grid: Fresh attempts longer than 2,048 generated tokens are priced at
  the same `a`; the interaction model's charge is reported so the extrapolation is visible.
- No Lean runs and no generation beyond the timing grid.

## Budget

One study GPU, **at most 2 GPU-h** wall through `harness.submit`, submitted on a free GPU and never
queued against two held. No Lean. The replay is CPU-only. Compute is recorded in the record.

## Done when

`experiments/238-gpu-currency/` holds this PLAN, `freeze.json`, the text-free timing rows (outside
Git), `cost-model.json`, the replay `analysis.json`, a `dev_log.md` and a `README.md` with a line-1
verdict, a Compute section and a Next line; both modules have self-tests in `tests/test_self_tests.py`;
`tests/run.sh` passes; 238 closes with λ and the replay verdict.
