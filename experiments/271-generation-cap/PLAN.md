# Experiment 271: how much of the token-currency ranking gain survives a 4,096-token cap?

Status: **frozen** by the commit that adds this file, `freeze.json` and `inputs.json`. Record 271, a
sensitivity for 265. One pre-declared primary: the pooled `RANK - RR` at the standard
cap and `b = 0.5`, reported as the **fraction** of 265's uncapped +157.1 that survives. A small
surviving fraction would materially weaken the abstract's "157 per token budget"; a large one bounds
it. This is a re-pricing of saved attempts plus an out-of-fold score refit, not new generation.

## Question

265 shows that at half an attempt per theorem the prompt-score ordering pays +157.1 theorems under
a token budget against +71.4 under a uniform check budget, and that the excess is a **cost channel**:
the score's top half generates ~4x shorter attempts, so the same tokens buy 456 checks against 316.
But the replay charges each attempt its saved, uncapped length. Under a hard generation cap `c`, a
deployment truncates the long failed attempts, compressing cost heterogeneity. How much of the gain
survives the project's standard 4,096-token cap?

## Population and cap replay

- Goedel miniF2F-valid (244), Goedel ProofNet#-valid (154), DeepSeek miniF2F-valid (244); the same
  16 saved attempts per theorem as 236/265; valid splits only.
- For cap `c`: an attempt **passes** iff it passed and its saved length is `<= c` (a proof that needed
  more than `c` tokens would be truncated and fail), and **costs** `min(length, c) + 0.3*prompt_tokens`
  (C/Q's prefix convention). `c in {inf, 8192, 4096, 2048}`; **primary `c = 4096`**, `b = 0.5`.
- The prompt score is **refitted out of fold on the capped pass counts** (`s_cap/16`), because a
  deployment under a cap trains on capped data. `c = inf` must reproduce 265's pooled primary
  through an exact gate (`+157.125` to `1e-6`); the uncapped score is the refit's `inf` case.
- Budget `B = b * n * mean(capped attempt cost)`, swept over `b in {0.1, 0.25, 0.5, 0.75, 1, 2, 4}`.

## Policies

| policy | next attempt goes to |
| --- | --- |
| `RR` | verifier-only round-robin over 200 seeded theorem orders (averaged) |
| `RANK` | round-robin over the refitted out-of-fold prompt-score order (265's policy) |
| `S_len` | round-robin over prompt length ascending (observable, difficulty-blind) |
| `CHEAP` | round-robin over the theorem's realised capped mean cost (clairvoyant cheap-first bound) |
| `ORACLE` | round-robin over the capped pass-count order (labels only) |

Shared seeded within-theorem attempt permutation; a theorem stops at its first pass; a policy stops
when the next attempt cannot be afforded.

## Frozen reading

- **Primary:** pooled `RANK - RR` theorems at `c = 4096, b = 0.5`, with a statement-clustered paired
  bootstrap (2,000 replicates, one shared draw of the 398 unique statements), reported as the
  **fraction of 265's +157.125 that survives**. Also `RANK - S_len` and `RANK - CHEAP` at the
  primary (does the ordering's remainder over a length-only policy survive the cap?), and the
  `c`- and `b`-curves.
- No POSITIVE/NULL verdict: this is a **bound**, not a new test. The record states the surviving
  fraction and its interval; the abstract/talk sentence changes only if the capped number is
  materially below +157.
- **Exact gate:** the `c = inf` arm's `RANK - RR` must equal 265's +157.125 (`<1e-6`); it shares the
  labels, orders, attempt permutation and policy. The run refuses otherwise.

## Anti-leak and stop rules

- The refit uses the same 5 theorem folds and inner cross-fitting as 236/265; a theorem's own
  capped label never enters its score.
- Labels and costs are the same files, pinned by this record's `inputs.json` (built by 265's
  `check_inputs`, which re-reads the bank and asserts the label cache agrees).
- Only the valid split is accepted (`ea.load_bank` refuses `test` without `sealed_ok`).

## What this cannot say

- The capped attempt's pass/fail is the saved attempt's outcome truncated at `c`; a model that
  *knew* about the cap might write a shorter proof instead. This is a lower bound on the cap's cost
  for the same sampler, not a re-generation.
- The refit uses capped labels, but the prompt features are the same extraction; no new features.
- Development banks only; same-bank cross-fitting; no held-out claim.

## Compute

CPU only, `login-1`, host Python 3.9.25 + numpy 1.23.5, BLAS threads capped at 2. Four caps ×
3 banks × 7 budgets × 200 orders, plus a 2,000-replicate bootstrap at the primary cap: expected
~3-5 min wall. No GPU, no Lean, no generation, no API.

## One command

```
python3 -m leansignal.analysis.generation_cap run \
  --cache work/ls265/cache --out experiments/271-generation-cap/analysis.json
```
