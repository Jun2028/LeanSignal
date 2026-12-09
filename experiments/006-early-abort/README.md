NO-GO on miniF2F-valid: on the clean study 002 bank (244 theorems x 16 samples, Goedel-Prover-V2-8B, labels under the frozen 016 verifier policy), a perfect aborter at 4,096 tokens saves only 8.0% of generated tokens over the best length cap at 95% of solvable theorems (H(4096) = 0.080, theorem-clustered 95% interval 0.007 to 0.254; gate needs H >= 0.30 and lower bound >= 0.15). Text and Lean-structure prefix features carry no within-theorem signal (AUROC 0.47-0.55 at p <= 4096) and none beats the best cap.

# Experiment 006 result: early-abort headroom on the clean valid bank

## Question and motivation

Can an early-outcome signal save verified compute against the free baseline,
the best length cap? The oracle aborter bounds what any signal at a
checkpoint could save; the gate in [PLAN.md](PLAN.md), frozen 2026-11-13
before any valid label existed, decides whether early-outcome prediction continues on this bank.
The pilot ran on the first bank, which the engine corrupted
([005](../005-valid-bank/README.md)); it is void. This is the first and only
gate measurement, on the bank regenerated without prefix caching or
preemption.

## What ran

- Plan unchanged; deviations forced by the bank change (run directory, label
  directory, cost rate) were recorded in the dev log before
  any clean label was read.
- Inputs: `data/002-rollouts-v2-20261114`,
  valid only (test not opened); `bank.json` sha256 `43d07030...c759`,
  `protocol.json` `bdd61120...6d67`; all 488 gen/verify file hashes in
  [valid-clean.json](valid-clean.json). 244 theorems, none excluded.
- Labels: 3,904 rows; 2,765 verified, 1,043 lean_error, 88 truncated, 8 at
  the 300 CPU-s backstop. Every Lean-checked row (3,816) carries the frozen
  policy (heartbeats 400000, CPU 300 s, wall 3600 s); the 88 truncated rows
  never reach Lean and carry none.
- Command (code with `scripts/early_abort.py` unchanged):

      python3 scripts/early_abort.py --run <run dir above> --split valid --features \
        --tokenizer models/Goedel-LM__Goedel-Prover-V2-8B/tokenizer.json \
        --gpu-seconds-per-token 0.0016491354312550117 --out experiments/006-early-abort/valid-clean.json

- Decode cost `g` = (16,942 + 13,626) GPU-s / 18,535,773 output tokens =
  1.649e-3 GPU-s per token: PBS walltimes of jobs XXXXXX (killed with exit 271
  after the bank was complete, so it wrote no generate record) and XXXXXX
  (exit 0), one H200 each, over all output tokens in the bank. It includes
  model loading and the 227 duplicate samples job XXXXXX discarded, so it is a
  slight overestimate per kept token.
- Machine and cost: login-1, 147 s wall, 127 s CPU, 641 MB peak RSS; no
  GPU, no Lean, no API. Detokenizer check 20/20 exact.

## Results

Bank: `S_max` = 202 of 244 theorems solved by at least one of 16 samples
(pass@16 0.83); 42 never solved, 97 mixed, 105 always solved. Only 1,174 of
3,904 samples (30%) reach 4,096 tokens; 75% of those fail.

Headroom at the 0.95 target (`S*` = 192). No-abort reaches it at 1,398,195
tokens with a uniform per-theorem budget of 15,924; no length cap does better
(best cap 11,264 ties no-abort, because the budget already cuts the long tail):

| p | H(p) | 95% interval | oracle tokens | samples started |
| --- | --- | --- | --- | --- |
| 512 | 0.362 | 0.197 to 0.641 | 891,675 | 957 (42 exhausted) |
| 1024 | 0.304 | 0.151 to 0.571 | 972,543 | 702 |
| 2048 | 0.212 | 0.088 to 0.446 | 1,101,474 | 527 |
| **4096** | **0.080** | **0.007 to 0.254** | 1,286,633 | 438 |
| 8192 | 0.000 | 0.000 to 0.096 | 1,398,195 | 364 |
| 16384 | 0.000 | -0.206 to 0.000 | 1,398,195 | 348 |

**Gate: NO-GO** (`H(4096)` = 0.080 < 0.15).

Other targets (same rule, not the gate): at 0.90 (`S*` = 182), H(4096) =
0.083 (best cap 9,216 ties no-abort). At 1.00 (`S*` = 202), H(4096) = 0.361:
the last ten solvable theorems need a budget of 88,998 tokens without abort,
and the oracle's saving there comes almost entirely from never-solved
theorems (2.14M vs 3.65M tokens) whose budget it shrinks. A deployable
aborter cannot know which theorems those are.

Random abort at the oracle's 4,096 rate (0.75, 200 seeds) reaches `S*` in
every seed but at 2.59M tokens on average, 85% more than no-abort.

Cost variants at 0.95 (1,000 resamples):

| cost | no-abort | best cap | oracle 4096 | H(4096) | interval |
| --- | --- | --- | --- | --- | --- |
| tokens | 1,398,195 | 1,398,195 (11264) | 1,286,633 | 0.080 | 0.006 to 0.254 |
| GPU-s | 2,480 | 2,480 (11264) | 2,296 | 0.074 | 0.006 to 0.242 |
| GPU-s + Lean CPU-s (1:1) | 5,835 | 5,389 (10240) | 4,574 | 0.151 | 0.035 to 0.326 |

Lean CPU per check (10/50/90th percentile): verified 2.3/2.9/8.1 s,
lean_error 2.7/7.5/35.0 s; the 8 backstop rows cost about 300 s each. Even
with verification counted the lower bound stays under 0.15.

Prefix-feature baselines (out-of-fold L2 logistic, 5 theorem-grouped folds;
pooled AUROC with theorem-clustered 95% interval; within-theorem AUROC uses
pairs from the 97 mixed theorems and has no interval in the script's output):

| set | p | pooled AUROC | interval | within | between | best `vs_best_cap` |
| --- | --- | --- | --- | --- | --- | --- |
| text | 1024 | 0.75 | 0.71-0.80 | 0.50 | 0.76 | -0.033 |
| text | 4096 | 0.59 | 0.51-0.68 | 0.47 | 0.59 | -0.031 |
| lean | 1024 | 0.65 | 0.61-0.69 | 0.49 | 0.65 | -0.002 |
| lean | 4096 | 0.67 | 0.60-0.74 | 0.55 | 0.67 | +0.001 |
| text_lean | 1024 | 0.80 | 0.76-0.84 | 0.49 | 0.80 | -0.010 |
| text_lean | 4096 | 0.69 | 0.62-0.77 | 0.55 | 0.69 | -0.030 |
| prompt (difficulty) | 1024 | 0.78 | 0.72-0.83 | 0.50 | 0.78 | -0.648 |
| split-half rate (reference) | 1024 | 0.94 | 0.92-0.96 | 0.36 | 0.94 | 0.000 |

Every deployable set has within-theorem AUROC 0.47-0.55 at p <= 4,096
(1,016 to 3,521 within pairs). The pooled AUROC comes from between-theorem
pairs, and the prompt-only model (prompt length and source family, known
before generation) matches the text model, so what these features detect is
theorem difficulty. The best in-sample threshold of any deployable set is
within 0.5% of the best cap (+0.004 for text_lean at 512, +0.001 for lean at
4096; in-sample; no gain is established). Rows at 8,192 (34 positives,
79 within pairs from 12 theorems; within 0.87 for text) and 16,384 (one
positive) are too small to read.

## Interpretation

- **Bet 1 cannot yield a paper result on miniF2F-valid.** On the clean bank
  traces are short: 70% of samples end before 4,096 tokens, so an abort at
  4,096 has little left to save; and at 95% of solvable theorems the uniform
  budget alone already acts as the best length cap. Even a perfect signal at
  4,096 buys at most about 8% (interval up to 25%), and a real signal would
  recover a fraction of that.
- Headroom is large only at 512-1024 tokens (0.30-0.36), where a signal has
  read almost nothing and the oracle's saving depends on giving up on
  never-solved theorems; at 512 all 42 never-solved theorems exhaust their
  pool.
- The pilot's "difficulty only" reading of text and Lean-structure features
  survives the clean bank: no within-theorem signal at any frozen prefix.
- The NO-GO is about compute saving on this bank, not about whether
  model-internal signals say which attempt fails (025, claim C4), which the
  gate does not test.

What this does not show: one prover, one benchmark, 16 samples per theorem
(the replay cannot draw more), and an oracle restricted to the frozen
checkpoint grid. The gate prefix 4,096 was chosen when first-bank traces looked
long; it stays frozen and is not re-chosen from these numbers.

## Next

- Per the plan, NO-GO sends the early-outcome question to the harder bank: run this script
  unchanged on ProofNet# valid (038) once it is generated and verified under
  the 016 policy; longer traces there may leave more after 4,096.
- 025 is unaffected as a within-theorem signal test; its compute-saving
  framing (C3) should not be the paper's headline on miniF2F.
- The 1.00-target headroom (0.36) is driven by giving up on never-solved
  theorems: a theorem-level give-up rule (cap plus stop after k consecutive
  capped failures, the pilot's proposal 2) is the realistic version of that
  saving and is a different question from trace-level abort; it would need its own frozen secondary plan.
- `early_abort.py` reports within-theorem AUROC without an interval; 025's
  analysis has its own clustered bound, but the 006 table should gain one if
  it is used in the paper.

Status: done.
