# Experiment 006: early-abort replay and oracle headroom on miniF2F-valid

Status: plan frozen 2026-11-13 before any valid verdict exists (005
verification not started; valid generation running).
record 006.

## Question

How many generated tokens could a perfect early aborter save, at a matched
number of solved theorems, compared with the best length cap? A small answer
means no early-outcome signal can make early-outcome prediction a paper result
on this bank, and the direction must change.

Goedel-Prover-V2-8B writes long traces (thousands to ~40K tokens) and most
attempts fail on hard theorems
(proposal);
whether those tokens are avoidable *better than by truncating everything long*
is unknown. Length-capping is the free baseline any signal must beat
(strategy, risk "length confound").

## Inputs (explicit, hashed at analysis time)

- Run directory `data/002-rollouts-20261113`:
  `bank.json`, `protocol.json`, `gen/valid/*.jsonl`, `verify/valid/*.jsonl`;
  the analysis records the sha256 of every file read.
- **valid only.** The script refuses `--split test`; test stays sealed
  (strategy "Stop").
- Theorems with fewer than 16 generated samples are excluded and counted.

A sample succeeds iff its verify row has `passed is True`; `lean_error`,
`truncated` (no `stop`) and `timeout` (`passed` null) count as failures, per the
frozen protocol, and are reported separately. A missing verify row stops the
analysis, never counts as a success.

## Replay model (exact, offline)

Per theorem, samples are drawn **in sample-index order 0..15** (seeds are
independent hashes, so this is random; file order is completion order and
length-correlated, so it is never used). At each checkpoint `p` a sample
reaches (length `L > p`), the policy may abort it for `p` tokens and a failure;
otherwise it spends `L` tokens and yields its label. The theorem stops at its
first success, when `B` is spent, or when its 16 samples are exhausted.

- **Resample:** abort-freed tokens go to the next undrawn sample of the same
  theorem; when the pool runs out the theorem stays unsolved, its remaining
  budget unspent. An undrawn sample never succeeds; exhaustion counts are
  reported per policy, which is pool-limited if it depends on many.
- **Budget:** a uniform per-theorem `B` of generated tokens cuts and fails the
  sample in progress when `B` runs out. A theorem with infinite-budget
  trajectory (total spend `total_i`, success at cumulative spend `C_i`, or
  never) is solved iff `C_i <= B`, spending `min(B, total_i)`, so the
  tokens-versus-solved curve is exact. `T_pi(S)` = policy `pi`'s tokens at the
  smallest `B` that solves `S` theorems (infinite if unreachable). Started
  samples also cost a prompt prefill (secondary; abort-and-resample starts
  more).

## Policies

- **No-abort.**
- **Length cap `c`**: abort every sample at `c` tokens, `c` in 1024, 2048, ...,
  40960 (every 1024). The *best cap* at each `S` minimizes `T_cap_c(S)` over
  `c` on the same labels, favouring the baseline (conservative for the gate).
- **Oracle at `p`**: abort exactly the failing samples at checkpoint `p` (if
  reached), `p` in 512, 1024, 2048, 4096, 8192, 16384; oracle at 512 is the
  ceiling for this grid.
- **Random at matched rate**: abort each sample reaching `p` with probability
  `r` = the oracle-at-`p` abort fraction among samples reaching `p`; 200 fixed
  seeds; report mean `T(S)` and the share of seeds reaching `S`.
- **Scored**: abort at the first checkpoint where a per-prefix score (a
  pluggable function of theorem, sample, prefix, so later signals drop in)
  falls below a threshold; thresholds are swept into a curve.

## Headline metric and the go/no-go gate

`S_max` = theorems with at least one verified sample among 16 (no-abort, full
pool); target `S* = ceil(0.95 * S_max)`, secondary targets 0.90 and 1.00.
Headroom `H(p) = 1 - T_oracle_p(S*) / min_c T_cap_c(S*)`; intervals are 2,000
theorem-clustered bootstrap resamples of theorems, recomputing `S_max`, `S*`,
the oracle and the cap envelope (95% percentile, fixed seed).

**Gate on the oracle at 4096 tokens** (a model signal needs some trace to read):

- **GO** if `H(4096) >= 0.30` and its 95% lower bound `>= 0.15`.
- **NO-GO** if `H(4096) < 0.15`: early-outcome prediction cannot yield a paper result on this
  bank; the direction must change (harder bank, or another decision).
- **WEAK** otherwise: report; early-outcome prediction continues only if a harder
  bank shows larger headroom.

Why 0.30: a real signal recovers only part of the oracle's headroom (perhaps a
third to a half), and about 10-15% realized savings is the least worth a paper
claim against length capping. With the gate, report theorem outcome classes
(never, mixed `0 < k < 16`, always solved) with each class's share of the
oracle's saving (never-solved savings are difficulty as much as trace state),
`H(p)` per `p`, exhaustions and failure kinds.

## Baselines any model-internal signal must beat (after 005 labels)

Features of the first `p` tokens, decoded from saved token ids with the model's
byte-level BPE vocabulary (checked against the saved text), for samples reaching
`p`:

- **Length only:** no information beyond the checkpoint, so its policy family
  is the length cap, recorded not fitted.
- **Text:** zlib compression ratio, distinct-line ratio, maximum line repeat,
  per-1K counts of "Wait", "Hmm", "Alternatively", "But", characters per token,
  prompt length.
- **Lean structure:** whether a ```` ```lean4 ```` block opened, code-block
  count, tokens since the first Lean block, counts of `sorry`, `have`, `nlinarith`,
  `linarith`, `norm_num`, `simp`, `omega`, maximum Lean-line repeat.
- **Text + Lean structure.**

Fit: L2 logistic regression (numpy IRLS, standardized, penalty 1.0, no tuning),
one model per prefix, 5-fold cross-validation grouped by theorem with folds
fixed by sha256 of the theorem name; out-of-fold scores feed the scored policy
at one checkpoint `p`. Reported per `p` and set: AUROC among samples reaching
`p` (theorem-clustered bootstrap interval) and `T(S*)` along the threshold
sweep against the best cap and the oracle. Threshold and `p` are chosen on
valid, so those figures are in-sample, not evidence; a test run needs them
frozen.

## Outputs, cost and retention

Code is `scripts/early_abort.py` (simulator, policies, features, analysis,
`--self-test`); the record is this folder (small JSON results; no rollout text
in Git); cached feature tables stay under the run directory with sizes listed.
Compute: CPU only on the login node, recording CPU time, wall time and peak
memory; no GPU, no API, no Lean (labels come from 005).

## What this does not show

The oracle bounds a checkpoint-grid aborter, not a signal: a GO says a signal
*could* matter, not that one exists. Valid has 244 theorems and
16 samples each, so pools cap any resampling saving; the result covers one
prover and one benchmark.

## Additions frozen 2026-11-13 before any pilot result was read

Added (pilot) and (cost) and committed before the replay ran
on any real label; nothing above (gate, thresholds, policies, features,
headline metric) changes.

**Pilot mode** (`--verified-only`): theorems with all 16 samples generated but
not all verified are excluded and counted, not fatal; output is labelled
`pilot` and is never the gate.

**Theorem-difficulty diagnostics** (same CV, prefixes, bootstrap): `prompt` =
prompt characters plus a one-hot of the source family (the theorem name's
prefix before the first digit-bearing part: `mathd_algebra`,
`mathd_numbertheory`,
`amc12*`, `aime`, `imo`, `algebra`, `numbertheory`, `induction`, other),
deployable before generation; `split_half_rate` (reference only) = the solve
rate of the theorem's samples whose index has the other parity, carrying its
difficulty without its own label. AUROC is split into **within-theorem** pairs
(a success and a failure from the same theorem; only mixed theorems contribute)
and **between-theorem** pairs; a within-theorem AUROC near 0.5 means theorem
difficulty, not trace state.

**Secondary cost models.** The replay repeats in each cost unit (exact
`min(B, total)` rule; verification is spent continuously like generation). Per
started sample: `tokens` = generated tokens (the frozen headline);
`gpu_seconds` = `g * (generated tokens) + g * prompt_tokens`, with `g` = job
GPU-seconds per output token (wall time x GPUs / output tokens; generation
record if it exists, else last progress line); prefill charged at the decode
rate is an upper bound (it penalizes abort-and-resample most), and linear
decode understates what aborting long traces saves; late tokens cost more
(attention, KV-cache preemption). `gpu_plus_lean_cpu` adds the measured
`cpu_seconds` of every sample finishing without abort or budget cut at `stop`
(truncated and code-less samples cost 0), 1 GPU-second to 1 CPU-second (rate
stated, not estimated; CPU measured under login-node load). Per cost:
`T(S*)` at 0.95 for no-abort, the best cap re-chosen, oracle at every `p`,
random at the oracle's 4096 rate (200 seeds), `H(p)` and the ranking; the
headline and gate stay in tokens.
