# 400: failure-boundary prefix resampling (frozen plan)

**Pre-registered 2026-11-28, frozen before any generation.** This plan fixes the
truncation rule, arms, budgets, seeds, verify step and read before
`leansignal.studies.prefix_resample` generates anything. Status: design frozen;
no result is claimed. Related: [319](../319-rloop/README.md) (error text helps a
rewrite but loses to a redraw), [386](../386-failure-map/README.md) and
[390](../390-own-lines/README.md) (internal marks localise at the refused line),
[397](../397-disproof-price/README.md) (budget-arithmetic style) (valid-fit, sealed-read discipline).

## Question

Does truncating a failed proof *before* the line Lean rejects — with no error
message and no forced tactic — and sampling continuations from that prefix
beat matched-token fresh full-prompt draws for reaching a verified proof?

## Population (saved banks only, no new prefix source)

Bank: Goedel-ProVer-V2-8B on miniF2F, run
`data/002-rollouts-v2-20261114`. This is
the only miniF2F bank with saved failures on both splits; the second prover
has no saved sealed generation, so no sealed prefix exists for it.
Development split `valid` is run first; sealed split `test` is read once
under the identical rule. Splits are never pooled for a verdict.

An attempt is eligible when all hold: `finish_reason` is `stop`; `full_code`
restores and its sha matches the verify row; the row is `passed=False`,
`kind=lean_error`; saved `messages` are under the 4,000-character cap
(`len < 3990`); `first_error_line` (first printed header, in the proof body)
exists; its class via `err_class` is `tactic-failed`; `error_tokens`
aligns it to generated tokens; the rejected raw-block line is body line
`>= 1`; the truncated prefix is at least 100 tokens and the remainder at
least 100 tokens. Exclusions are counted per reason, never imputed. The cap
is `N_CAP = 200` attempts per split, ordered by
`sha256("prefix400-order/<theorem>/<sample>")` and taking the first 200;
if fewer are eligible, all are taken. The order uses ids only.

## Truncation rule (exact)

Let `raw_block(text) = (start, raw)` (last fenced block) and `ri` the
rejected line's index in `raw` via the sequence-match of normalised restored
code lines to raw lines. The prefix is `text[:c0]` with
`c0 = start + sum(len(x)+1 for x in raw_lines[:ri])`: everything before the
rejected line, ending at its start. `prefix_tokens` is the count of saved
`token_ids` wholly ending at or before `len(text[:c0].encode())` bytes, so
the prefix stored is always before the rejected line. Prefix respect: the
prefix is rebuilt from the saved gen row (`text`, `token_ids`) only.
Verifier messages are read solely for the error line and class and never
enter any prompt; no error text, hint or tactic is appended anywhere.

## Arms and budgets

Per attempt, `L` is the saved `output_tokens`. Total budget is
`B = 4 * L` output tokens. Arms share the bank protocol
(`temperature=1.0`, `top_p=0.95`, `max_model_len=40960`,
`max_tokens = 40960 - len(prompt_ids)` per draw):

- `fresh`: `M_FRESH = 4` full-prompt draws, seeds
  `seed_of("prefix400", split, theorem, sample, "fresh", k)`, `k = 0..3`.
- `prefix`: `M_PREFIX = 8` continuations from `prompt_ids +
  token_ids[:prefix_tokens]`, seeds with `"prefix"`, `k = 0..7`.

The prefix arm gets more draws because each costs only its remainder;
the primary decides whether that token saving converts into more solves at
the same total. Generation order is seed order; analysis charges each arm's
draws in that order by *actual* `output_tokens`.

## How continuations are sampled (engine API)

The generate phase runs only inside the GPU job. It builds the engine once
via `leansignal.harness.engine.generation_engine(model, 40960,
max_num_seqs)` (`--max-num-seqs`, frozen width 4; GPU-cluster KV cache fits four
40960-token sequences, never preempts, `enable_prefix_caching=False`),
tokenises prompts with the engine tokenizer (`apply_chat_template`), and
submits each cell with `core.add_request(id, {"prompt_token_ids": ids},
SamplingParams(temperature=1.0, top_p=0.95, max_tokens=mx, seed=...))`,
stepping `core.step()` and writing rows atomically. `mx = 40960 - len(ids)`.
The bank's saved `token_ids` prefix is reused verbatim, never re-encoded, so
no BPE merge crosses the truncation. Default model path is the frozen
local Goedel copy in the submit command. Sharding (`--shard K/N`) splits
*by attempt* in hash order so both arms of an attempt share a shard.

## Lean verify step (launcher)

Verify runs on CPU with a staged verifier cache (`--project`), 6 workers.
Each generated text is rebuilt whole (`prefix_text + continuation` for
prefix, the text itself for fresh), restored with `full_code`, and compiled
once per unique code hash via `splice.compile_code`, which calls the one
launcher `leansignal.harness.lean.run_lean` (host slots, silence and wall
limits) under the 016 policy (400,000 heartbeats, 300 CPU-s, 3,600 s wall).
Non-`stop` draws and unextractable codes are recorded as
`truncated`/`no_code_block` failures without a compile. Dedup is by
`sha256(code)` across the split. No re-diagnosis of saved attempts.

## Frozen analyse (simple comparison, no AUROC)

Coverage first: every scheduled cell generated and verified, else
`INCOMPLETE` with counts. Per attempt and arm, draws in `k` order:

- primary `solveWithinB`: a passed draw with cumulative actual output
  tokens `<= B`; paired difference `prefix - fresh` in percentage points,
  theorem-clustered bootstrap, 2,000 replicates, seed
  `seed_of("prefix400-boot", split, label)`, 95% interval. Verdict
  `HELPS` iff the lower bound is `> 0` and the point is `>= 1` pp,
  `HURTS` symmetric, else `NO DETECTABLE EFFECT`.
- secondary `solveWithin4` (first four prefix draws vs four fresh),
  per-draw pass rates, tokens and tokens per draw, cost per certified
  (actual output tokens in the arm / attempts that arm solved within `B`,
  `unavailable` when zero), truncation rates (generated draws whose
  `finish_reason` is other than `stop`, per arm).

No tuning on `valid` beyond this rule; `test` is the single confirmatory
read. Internal signals are not read in this study.

## Queue and budget arithmetic (auto_free only)

`auto_free` is unlimited; paid `auto` is closed and never used. `B` and
`M` above give, at the cap, at most `2400` blocks per split
(`200 * 12`), i.e. `4800` total. Mean saved `L` and `P` from the frozen
population price actual output tokens (prefix cost uses `L - P` per draw
as the remainder proxy); GPU hours are tokens / 81.5 / 3600 (the measured
A40 rate from [377](../377-check-cost/README.md)); Lean hours assume
30 CPU-s per block. `freeze.json` records the realised table. Four
`--shard K/4` generation jobs per split, each `< 24 h` wall (request
`< 24 h`), plus CPU verify jobs; `submit` refuses paid and gates on
priority jobs, and any refusal is recorded verbatim in the record.

## Reproduce

`sample`, `boundary`, `freeze`, `check-freeze`, `generate` (PBS,
auto_free), `verify`, `analyse` via `python3 -m
leansignal.studies.prefix_resample <phase> --work <work>`.
