# 386: a descriptive map of the token-level signals around Lean's failure

**Pre-registration, written before any map number is read.** This record is the descriptive half
of the 2026-11-26 direction: take every token-level signal already
saved for the 359/365 attempts, align passing and failing attempts on the line Lean rejects, and
describe how each signal behaves before, at and after the failure, for both provers. It declares
no threshold, no decision rule, no usability judgement and no AUROC. It produces one tidy
per-attempt table and one plotting script, so the talk's single figure can be cut from it later.

Attention (statement / hypotheses / own earlier lines) is item 2 and belongs to
`exp/386-attention`; this record does not read attention weights.

## Population

The four miniF2F banks of 359/365, kept separate (two provers, development and sealed):

| bank | prover | split |
| --- | --- | --- |
| `goedel-minif2f` | Goedel-ProVer-V2-8B | valid (development) |
| `deepseek-minif2f` | DeepSeek-ProVer-V2-7B | valid (development) |
| `goedel-minif2f-test` | Goedel-ProVer-V2-8B | sealed test |
| `deepseek-minif2f-test` | DeepSeek-ProVer-V2-7B | sealed test |

An attempt is the 144 loaded population: `finish_reason == "stop"`, the restored code's sha256
equal to the verifier row's `code_sha256`.

- **Failure.** A verifier-failed attempt with a first `Candidate.lean:<line>:<col>: error:` in the
  saved messages (messages shorter than 3,990 characters, so the first error is not cut off), with
  that line in the proof body after `:= by`, and with the error line located in the raw Lean block
  by 359's line matching. The line's token span is read from its own bytes (below); it is not
  359's `error_tokens` span, whose convention includes the preceding newline token and drops the
  last content token.
- **Target line.** The error line's rank `T` among the non-empty raw-block lines after line 0;
  `target = b_T = start_T - 1` is the last generated token before the line (the state in which the
  model chooses it). The attempt enters only if the line has a non-empty token span.
- **Matched passing sibling.** The same theorem's passing attempts in ascending sample id; the
  first two whose non-empty line boundary lies within **±2%** of the failure's relative position
  `rel = target / n` are the plants. A failure enters only with at least one plant. Passing
  attempts have the same loaded-population and token-array conditions.
- **Token arrays.** The saved `prefill-v1` arrays must exist and have one entry per generated
  token; a mismatch is an exclusion, reported, never imputed.
- **Yield.** Every failure, exclusion reason and unique-attempt count is reported per bank. No
  row is imputed; the map describes the attempts that pass these conditions.

Development and sealed banks are never pooled in the table or the summary; the sealed banks are
read once, descriptively, with no tuning on them.

## Alignment: before, at and after

For one attempt let `B = [b_1, ..., b_m]` be the boundaries of the non-empty raw-block lines after
line 0: line `k` starts at token `start_k` (the first token whose bytes intersect the line's first
byte), ends at `end_k` (the last token whose bytes intersect the line's last byte, plus one), and
`b_k = start_k - 1` is the last token before it (the newline token, when the line is its own
token; the state in which the model chooses the line). The line's own token span is
`[start_k, end_k)`; a token that straddles the line end is included, and the preceding newline
token is not part of the line's signal mean. An attempt with no located error line in the raw
block, or with an empty line span, is excluded and reported; nothing is patched.

- **`rel`** = `b_T / n`, the relative position of the last token before the target line. This is
  361's convention, so the failure's target and the sibling's plant are both "the last token
  before a line".
- **`before`** — the 20 generated tokens immediately preceding the line's first token:
  indices `start_T-20 .. start_T-1`, labelled offsets **-20 .. -1**; positions outside the output
  are absent.
- **`at`** — the line's own tokens, `[start_T, end_T)`, labelled offsets **0 .. L-1** where `L`
  is the line's token count. For the figure, each attempt contributes one value per signal at the
  line: the mean over its line tokens, so a long line does not weigh more.
- **`after`** — the 20 generated tokens immediately following the line's last token, labelled
  offsets **+1 .. +20**.
- **Line index** — `k = -2 .. +2` around the target line (negative = above it), with the state
  taken at boundary `b_{T+k}`. The table stores `line_index`, `token_index` and `target_line`.

The sibling plant is the line whose boundary is nearest `rel` within the band; its line index is
computed in its own proof and the same -2..+2 window is read around it. Every failure and every
plant is a separate attempt; a passing attempt that plants for several failures appears once per
plant, with `pair_sample` naming the failure.

## Signals

All four token arrays are already saved; no new generation and no Lean call.

| name in the table | saved array | definition |
| --- | --- | --- |
| `logprob` | `logprob` | log-probability of the realised token under the full next-token distribution |
| `entropy` | `entropy` | entropy (nats) of the full next-token distribution |
| `top20_mean_logprob` | `top20_mean_logprob` | mean log-probability of the 20 most likely tokens |
| `mass_above` | `mass_above` | total probability of tokens strictly more likely than the realised token |

**Top-k margin proxy, stated plainly.** A true top-1-versus-top-2 margin is not among the saved
arrays: `top1_logprob` is saved but the runner-up's log-probability is not, so no margin can be
recovered without a new forward pass. `top20_mean_logprob` is the declared proxy for the top-k
margin in this record; that is what its rows and figure panels are labelled.

The hidden-state shift is the fifth signal, read by the one new prefill pass below.

No signal is oriented, differenced, ranked or thresholded. Each is reported as a mean and a 95%
interval over attempts at each position, beside the same quantity for the matched plants.

## Hidden-state shift

- **State.** The hidden state at a line boundary is the output of the last token before that line,
  taken from decoder block `L` before the final RMSNorm (the `prefill-v1` convention). Four
  quarter-depth layers: Goedel 36 layers -> **9, 18, 27, 36**; DeepSeek 30 layers -> **8, 15, 23,
  30** (hidden width 4,096 for both, from the model configs).
- **Primary shift.** For line index `k`, `hs_shift[k] = || h(b_{T+k}) - h(b_{T+k-1}) ||_2` per
  layer: the movement of the representation between choosing line `k-1` and choosing line `k`.
  Line index 0 is therefore the shift that leads into the failing / planted line; -2..-1 are
  before it, +1..+2 after it.
- **Secondary.** `hs_from_first[k] = || h(b_{T+k}) - h(first generated token) ||_2`: 361's
  delta-from-first-token readout, at the same positions, reported descriptively.
- **One pass.** One causal prefill per unique attempt captures the first generated token and the
  union of the boundaries needed at `T-3 .. T+2` for every role that attempt plays (a passing
  attempt can plant at several positions). The pass is resumable: one index row per attempt, an
  attempt is skipped only when every required position is already stored, and the analysis
  refuses a partial index. Arrays are stored in float32 outside Git (about 1.5 GB planned).
- **Invalid features not reused.** The first 361 extraction (`XXXXXX`) stored one plant position
  per sample and its numbers are withdrawn (`experiments/361-step-states/AMENDMENT.md` on the
  `exp/361-length-control` branch). This pass stores every requested position per sample and
  borrows only the post-fix `prefill_at` idea; it is its own module and its own freeze. It queues
  behind the corrected 361 extraction PBS `XXXXXX`.

## Table, summary and figure

**Tidy table** (outside Git, one row per attempt per position): `bank, prover, split, theorem,
sample, role, pair_sample, target_line, target_token, position_kind, region, offset, line_index,
token_index, n_tokens, line_tokens, rel, pair_rel, logprob, entropy, top20_mean_logprob,
mass_above, hs_shift_l1..l4, hs_from_first_l1..l4`. `role` is `failure` or `sibling`;
`position_kind` is `token` (region `before`/`line`/`after`) or `line` (region `line_boundary`,
line index -2..+2). The four token signals also sit on the line rows at the boundary token.

**`figure-data.csv`** (in Git, figure-ready): the same table aggregated to
`signal, bank, prover, split, role, axis, position, n_attempts, n_theorems, mean, lo, hi`.
Intervals are 95% theorem-clustered bootstraps (2,000 replicates, seed 386): theorems are
resampled, never attempts, so repeated attempts of one theorem are not treated as independent.

**`map.json`** (in Git): a compact summary by prover/bank — population and yield, and for each
signal the `before` mean (over offsets -20..-1), `at` mean (the line mean), `after` mean (over
+1..+20) with its interval and attempt/theorem counts, plus provenance (freeze, input digests,
PBS id) and the state-coverage counts.

**Figure.** `plot_map.py` reads `figure-data.csv` and writes `figure.pdf` (page 1: the four token
signals, rows = signal, columns = prover, x = token position with 0 the line mean, curves =
failure/sibling and valid/sealed with 95% bands; page 2: `hs_shift`, rows = layer, columns =
prover, x = line index; page 3: `hs_from_first`) and the PNG previews. It draws no threshold, no
bar and no verdict.

## Read discipline

1. `pairs` on the four banks: population and geometry only, no signal value.
2. `freeze`: hashes this plan, both modules, every generation/verifier row, the per-token arrays
   of every unique attempt, and `pairs.json`.
3. `map-tokens`: one read of the four saved arrays; writes the token table and the token summary.
   The sealed banks are read here once.
4. `extract` on one free-queue GPU-cluster GPU: one prefill per unique attempt, resumable; PBS id
   recorded.
5. `join-state`: joins the prefill rows to the same table without re-reading the token arrays;
   writes the final table, `figure-data.csv` and `map.json`.
6. `plot_map.py`: the figure.

The sealed split is never read before the freeze, and no outcome selects a stratum, a position or
a signal for the figure. The map is computed once at the frozen definitions; a failure of the
alignment check is reported, not repaired by a new rule.

## What this map does not cover

- Attention weights: item 2, `exp/386-attention`, a separate prefill with eager attention.
- Causality: the map reads positions that Lean's first error names after generation; it does not
  intervene on the model or on Lean.
- Goal states: the model never sees Lean's goals in whole-proof generation, so no goal-conditioned
  signal is read here.
- Other provers, scales or benchmarks: two 7-8B provers on miniF2F; the ProofNet# third bank of
  365 is not part of this map.

## Compute and order of operations

- Population build, freeze, token map, join and figures: CPU only on the login node; no GPU
  reservation, no generation, no Lean verification, no API call. The measured wall/CPU times and
  table sizes go in the record's Compute section.
- Hidden-state pass: one GPU-cluster A40, free `auto_free` queue, **2.0 GPU-hours requested at most**,
  no paid queue. About 2,743 unique attempts and 13.2M forward tokens; one pass each; storage
  about 1.5 GB outside Git at `work/leansignal-386`. It is submitted with a PBS
  dependency so it cannot start before the corrected 361 extraction `XXXXXX` starts; its id is
  recorded.
- A systemd user finish unit waits for the pass, resumes it if short, runs the frozen
  `join-state`, regenerates the figure, updates this record and pushes the branch.

## Frozen files and commands

- Modules: `leansignal/analysis/failure_map.py` (pairs, freeze, token map, join, self-test) and
  `leansignal/features/failure_state_shift.py` (extract, coverage, self-test), both registered in
  `tests/test_self_tests.py`.
- Freeze: `freeze.json` (this plan, both modules, the `pairs.json` digest, and a digest over every
  generation/verifier row and per-token array read).
- Commands, from the repository root:

```
python3 -m leansignal.analysis.failure_map pairs --data work/leansignal-386/data
python3 -m leansignal.analysis.failure_map freeze --data work/leansignal-386/data \
  --out experiments/386-failure-map/freeze.json
python3 -m leansignal.analysis.failure_map map-tokens --data work/leansignal-386/data \
  --run work/leansignal-386 --record experiments/386-failure-map \
  --freeze experiments/386-failure-map/freeze.json
python3 -m leansignal.analysis.failure_map join-state --data work/leansignal-386/data \
  --run work/leansignal-386 --record experiments/386-failure-map \
  --freeze experiments/386-failure-map/freeze.json \
  --state work/leansignal-386/features
python3 experiments/386-failure-map/plot_map.py --record experiments/386-failure-map
```
