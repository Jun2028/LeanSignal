# Experiment 166 (R1): re-formalise, don't resample

Status: **frozen** by the merge that adds this file and `freeze.json`, before
any new block is generated. Record 166. The GO/KILL
rule is the issue's; open points are fixed here. Read before the freeze:
development banks' saved generations, verifier rows and label-free
`reformalise.py sample` / `boundary` counts; nothing from 145, miniF2F-test,
ProofNet# test or the sealed Lean Workbook part.

## Question and hypothesis

Is a failed attempt's own reasoning worth re-formalising? Branch each attempt
at its reasoning→code boundary, resample only the final Lean block with no
error feedback, and compare with fresh sampling at equal generated tokens; an
outcome-blind control separates plan reuse from compute compression and the
nested design splits block-success variance. Hypothesis: a
final block is about a quarter of an attempt and plans are right far more
often than their Lean (FATE), so cheap re-formalisations may beat fresh
samples; risks are near-copies and bad plans (DSP: drafts beat sketches).

## Data (development only)

`goedel-minif2f`, `goedel-proofnet` (Goedel-Prover-V2-8B; miniF2F-valid
`002-rollouts-v2-20261114`, ProofNet# valid `038-proofnet-valid-20261114`) and
`deepseek-minif2f` (DeepSeek-Prover-V2-7B; miniF2F-valid
`054-second-prover-valid-20261114`). Each theorem has 16 attempts under the
016 policy (the banks' own rows), strata in `sample-counts.json`; always-solved
(16 of 16) theorems replay from the bank unchanged.

## Nested sample (frozen; `sample.jsonl`, `boundary-*.jsonl`)

- **Theorems:** every theorem not always solved. **Attempts:** its first 8 by
  sample index (0-7), passed or failed.
- **In scope:** the attempt stopped normally (`finish_reason` `stop`) with at
  least two Lean blocks under `rollouts.extract_code`'s patterns (first match;
  last verified). 3,299 attempts are in scope, excluding only truncations
  (`sample-counts.json`).
- **Boundary.** The prefix is the generated text up to and including the last
  block's opening fence line (```` ```lean4 ```` and its newline,
  `match.start(1)`); in tokens, the longest prefix of the saved `token_ids`
  whose decoding is a prefix of that text (`token_boundary`; exact when
  equal). The model gets the bank's prompt ids (re-rendered with its chat
  template, checked against `prompt_tokens`) then those ids, so the boundary
  state is the saved one (`boundary-summary.json`).

## Generation (frozen)

- **m = 4 final blocks** per in-scope attempt, k = 0..3, under the bank's
  protocol (vLLM 0.8.5.post1 V0, BF16, temperature 1.0, top-p 0.95, no stop
  string, no prefix caching, no preemption); `max_tokens` = the remaining
  context (`max_model_len` − prompt − prefix): Goedel 40,960 and 18
  sequences; DeepSeek 32,768 and 7. Seed:
  `sha256("r1/<bank>/<theorem>/<sample>/<k>")[:8]`.
- **Order:** k ∈ {0, 1} for every attempt first, then k ∈ {2, 3}; within a
  pass, theorems in seeded order `sha256("r1-order/<bank>/<theorem>")`,
  attempts by sample index.
- **New attempt** = decoded prefix + continuation, verified like a fresh bank
  attempt: `rollouts.full_code` (last Lean block, original statement restored,
  `apply?`/`exact?` rejected); not stopping normally is a failure.
- **Jobs:** one study GPU via `scripts/submit_study.py`, Goedel first (one
  job, at most 12 h walltime), then DeepSeek (at most 6 h); estimate about
  10 GPU-h; cap 20 GPU-h.

## Verification (frozen)

As in the banks: Lean 4.9.0, Mathlib `f0957a7` (pinned archive `d48db361…`),
`maxHeartbeats` 400,000, a 300 CPU-second limit, return code 0,
`#print axioms` within `propext`, `Classical.choice`, `Quot.sound`. Compiled with
`splice.compile_code` through `scripts/lean_slots.py` on login-2 (systemd
user units) under 144's watchdog (300 s silence: kill, retry once, then
failure). Identical code compiles once; code identical to a bank attempt
takes its verdict.

## Policies replayed at equal generated tokens (frozen)

Per theorem: the bank's 16 attempts with realised output tokens `c_s` and
verdicts; per in-scope attempt `s`, its m blocks with generated tokens `g_sk`,
prefix tokens `p_s` (before the boundary; prompt uncharged) and verdicts.

- **Unit:** one fresh-sample equivalent = the theorem's mean `c_s` over its 16
  attempts. **Budgets:** 4 and 16 units. **Prefix charge** λ ∈ {0, 0.1, 0.3}:
  a block costs `g_sk + λ·p_s`.
- **Orderings:** 200 per theorem, seeded
  `sha256("r1-replay/<bank>/<theorem>")`; fresh order = a random permutation of
  attempts 0-7 then 8-15 (exchangeable, so uniform and paired across
  policies); block order per attempt permuted.
- **Fresh:** the attempts in that order. **R:** the same fresh attempts; after
  each fresh attempt that failed and has blocks (in scope, index 0-7), all m
  of its own blocks. Ratio 1 fresh : m blocks.
- **U (outcome-blind prefix control):** R's schedule and slots, but the i-th
  slot spends all m blocks of the i-th attempt of a seeded random permutation
  of the theorem's in-scope attempts, blind to outcome (DSP's "plan
  once, formalise many"); R − U isolates re-formalising *this* failed attempt
  over a random plan.
- **Stopping:** an item is spent if the running cost stays within budget,
  otherwise the policy stops (no skipping cheaper items); the theorem is
  solved if a spent item verified. Fresh at 16 units is exactly pass@16.
- **Score:** per theorem, the share of orderings solved; per bank, its sum
  over all theorems (always-solved included). **Interval:** paired bootstrap
  (2,000 replicates, stratified by bank, seeded), 95% percentile, of
  Σ(R − Fresh) / n in percentage points of the bank's (or pooled) theorems.

## Frozen rule (development banks; primary: budget 16, λ = 0)

Goedel pooled = Goedel miniF2F + ProofNet# valid, 398 theorems.

**GO** needs all of:
- (a) Goedel pooled R − Fresh ≥ **+1.5 pp**, 95% lower bound > 0;
- (b) DeepSeek miniF2F R − Fresh > 0, 95% lower bound > 0;
- (c) at λ = 0.3 the Goedel pooled gain is at least half of (a)'s point;
- (d) R ≥ U (point, Goedel pooled);
- (e) under 50% of R's re-formalised blocks are near-copies.

**KILL** if any hold:
- Goedel pooled R − Fresh < +0.5 pp, or its 95% lower bound ≤ 0;
- DeepSeek point ≤ 0;
- Goedel pooled R − Fresh at λ = 0.3 ≤ 0;
- near-copies ≥ 50% of R's blocks;
- the median, over mixed theorems, of (per-block success of R's blocks) /
  (fresh per-sample rate) is below 0.25.

**Otherwise:** descriptive, a section of the ledger paper. **After GO only:**
one confirmation on the sealed ProofNet# test bank (145), under a plan frozen
first. **Signal framing:** "signals" stays in R's section only if a frozen
predictor below reads salvageability at within-theorem AUROC ≥ 0.65; at or
below 0.55, R is a method section.

Fixed here (open in issue): **"R's re-formalised blocks"** = every
generated block of a failed in-scope sampled attempt, all three banks pooled;
truncated blocks and blocks with no new closed Lean block count in the
denominator, not as near-copies. **Near-copy:** the new final block (last
closed block starting after the boundary) has normalised edit similarity ≥ 0.9
to the attempt's own failed final block (comments removed, whitespace
collapsed, 1 − Levenshtein / longer length). **Per-block success (kill line):**
per mixed theorem (1-15 of 16 passed), passes / blocks over its failed
in-scope sampled attempts' blocks, divided by its passed/16 (theorems with
none counted out); median over mixed theorems, all three banks.
**Verdict precedence:** GO if (a)-(e) hold; else KILL if any kill line holds;
else descriptive.

## Shrink rule (label-independent)

If the GPU cap (20 GPU-h, both models) or the Lean limits (36 h wall,
2026-11-22 12:00 SGT) would be passed: a model whose blocks k ∈ {2, 3} are not
all verified is analysed with m = 2 (k ∈ {0, 1}), m = 4 reported on its
completed theorems only; lacking even m = 2, its theorems are
dropped from the end of the seeded order (both arms) and the drop
reported. Never m < 2.

## Reported, not in the rule

- **Variance split** (nested design): per theorem, one-way ANOVA of block
  success over its in-scope sampled attempts (between/within plan), summed by
  stratum and bank; block pass rate by the original attempt's verdict.
  **Near-copy rates** per bank (near, exact, no new block, truncated,
  passing); **Lean seconds** (CPU and wall) against the banks' own
  verification CPU seconds; generation tokens in and out.
- **Salvageability** (descriptive): a failed in-scope sampled attempt is
  salvageable if any of its blocks passes; within-theorem AUROC (pairs inside
  a theorem) per bank of the frozen predictors: prefix mean DeepConf token
  confidence (−mean top-20 log-probability), its lowest 1,024-token window,
  post-boundary mean log-probability and confidence, and a theorem-centred
  ridge probe (α = 1000, 5 theorem-grouped folds) on the third stored
  layer's `end` state; 165's sketches (s1-s3) if merged, else unavailable.

## Compute and limits

- One study GPU (queue small via `submit_study.py`), at most 20 GPU-h,
  reserved only while generating; no paid API.
- Lean only through `scripts/lean_slots.py` on login-2 as systemd user
  units; up to five of the host's six slots (shared with 165 and 167; 166
  priority); at most 36 h of Lean wall. One disposable cache from the pinned
  archive (`qualification.py stage`), metered and removed after use. Text
  stays in `work/r1/work`, outside Git, reduced to per-block
  rows without text after the record merges.
