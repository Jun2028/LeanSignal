# Experiment 236: the theorem-level difficulty prior under a scarce Lean-check budget

Status: **frozen** by the commit that adds this file and `freeze.json`, before any real-label
policy outcome is computed. Record 236, related to 045, 224, 240, 231 and 215. One
pre-declared primary; a null is a real result.

## Question

When Lean checks are the scarce resource, does the theorem-level prompt-state prior — 045's
strongest model-internal signal — solve more theorems than verifier-only round-robin at the same
number of checks? 045 killed the prior under a **generated-token** budget (MDE ≈ 12 theorems
against ≈ 12 of oracle headroom). C (224) and Q (240) show the currency is not cosmetic, and A
(231) shows the failed check's own signature does not allocate *within-theorem* retries. The
scarce-check regime is the one where a theorem-level ordering should matter most: with fewer
checks than theorems, the allocator decides which half of the bank is checked at all. On the
three development banks RR spends 957 / 2,090 / 1,100 checks to solve 202/244, 28/154 and 193/244
theorems, 4.7x / 74.6x / 5.7x the oracle's one-check-per-solvable-theorem.

## Population and currency

- Goedel miniF2F-valid (244 theorems), Goedel ProofNet#-valid (154), DeepSeek miniF2F-valid (244);
  642 rows, 398 unique statements (the two miniF2F banks share all 244 names). Valid splits only;
  no test split is read.
- The 16 saved attempts per theorem with their Lean verdicts, output lengths and truncation flags.
  No new generation, no Lean compile, no API.
- One Lean check = one saved attempt compiled; a theorem stops at its first passing check. The
  budget is a **total** number of checks across the bank, `B = round(b * n)`, with
  `b ∈ {0.1, 0.25, 0.5, 0.75, 1, 2, 4}` checks per theorem. **Primary `b = 0.5`**: with half the
  bank's theorems checkable once, the allocator decides *which half* is checked.

## Policies

| policy | next check goes to |
| --- | --- |
| `RANK` | **primary.** The theorem with the highest out-of-fold prompt score among those checked least so far: round-robin over the score-sorted order. `b = 0.5` checks the score's top half, `b = 0.1` its top tenth. |
| `RR` | verifier-only round-robin over the seeded theorem order (the exchangeable baseline) |
| `V` | greedy on a hazard fitted to the draw count alone |
| `S` | greedy on the draw count + statement (log prompt chars, source-family one-hots) |
| `PROMPT` | `S` + the out-of-fold prompt-state score |
| `PROMPT+` | `PROMPT` + failed-draw signals, chosen only if the out-of-fold at-risk log-loss improves |
| `ORACLE` | greedy on the true without-replacement pass rate `s/(16-j)` (labels only, upper bound) |
| `PERFECT` | one check per solvable theorem (the absolute ceiling, labels only) |

- **Score.** `prompt_last` hidden state (mean over the theorem's 16 attempts), layer 27 for both
  Goedel banks and layer 23 for DeepSeek; PCA-32 + L2=1.0 logistic on `s/16`, out of fold over 5
  theorem folds (`sha256('fold:'+name)`), with an inner cross-fit so every stage-2 training row
  also gets an out-of-fold score. The permutation placebo below shuffles this vector across
  theorems, which is a random theorem order in expectation — so the RANK null is exactly RR.
- **Replay.** One seeded attempt permutation per theorem, shared by every policy; 200 seeded
  theorem orders. RR is the average over the 200 orders; RANK uses its score order (ties by row).
  At `b ≥ 1` every theorem receives the same number of checks under RANK and RR, so those rows
  are structural zeros and confirm the replay; the informative budgets are below 1.

## Frozen reading

- **Primary:** pooled `RANK − RR` solved theorems at `b = 0.5` (321 pooled checks), **against its
  permutation placebo**: the same pipeline with the prompt score shuffled across theorems, 40
  shuffles, `Δ = (RANK − RR)_real − mean(RANK − RR)_shuffled`, one-sided
  `p = (1 + #{shuffled ≥ real}) / (1 + 40)`.
- **POSITIVE** iff `Δ ≥ 5` theorems **and** `p ≤ 0.05`; **NULL** otherwise, with the MDE and every
  curve reported either way.
- **Why a placebo rather than a zero null.** A design calibration with fabricated labels (no real
  outcome): the pass-count histogram shuffled across theorems, 8 draws. Under no theorem-level
  signal the hazard-only policy `S` is **−27.9** theorems vs RR at `b = 1` (`V` −6.4,
  `PROMPT` −32.2), because the fitted hazard chases failures and its statement features are noise;
  at `b = 0.5` they are −21.1 / −13.0 / −23.1. A zero-null test of `PROMPT − RR` would therefore
  be biased against the prior. The same calibration puts **RANK's null at 0.0 at `b = 0.5`** (mean
  over 8 draws; exactly 0.0 at `b = 1` and above, the structural zeros), so the permutation
  placebo is centered where the primary lives. The calibration output is `mock.json`.
- **Interval:** theorem-clustered paired bootstrap for the raw `RANK − RR`, 2,000 replicates, 95%
  percentile, resampling the **398 unique statements** (one shared draw across banks, so the 244
  shared miniF2F names are coupled). The row-clustered pooled interval is a sensitivity.
- **Secondary, descriptive only** (the primary is the only confirmatory test): RANK at the other
  budgets, `PROMPT − S`, `S − RR`, `V − RR`, `PROMPT+ − PROMPT`, `ORACLE − RR`, `PERFECT − RR`,
  per-bank primaries, checks-at-equal-solved, and a 20-permutation attempt-order sensitivity.
  No Holm; nothing is added after the freeze.

## Anti-leak and stop rules

- A theorem's own label never enters its score or hazard (5 outer folds, inner cross-fitting);
  `--self-test` includes label-flip probes (a flip in fold f must not move fold f's scores or
  hazard, and a deliberately leaking fit must move them).
- Features are pinned by each bank's exact `features.json` hash (the DeepSeek extraction has a
  different layer grid and hash), the `index.jsonl` sha256 and the npz manifest digest. A missing
  or mismatched file stops the run; no extraction is licensed.
- The only feature cache is a hash-keyed npz accelerator outside Git; a stale cache is rejected.

## What this cannot say

- Cross-fitting is on the **same bank**: a predictiveness test, not a new-bank generalisation or
  deployment result; the model has seen the other folds' 16-draw outcomes.
- The 16 attempts are already generated; generation cost is not counted (C/Q price both
  resources together).
- One check is one compiled attempt at a uniform price; CPU heterogeneity across checks is not
  priced here.
- Development banks only, descriptive relative to 045's token-budget kill; no test-bank claim.

## Compute

CPU only, login node, host Python 3.9.25 + numpy 1.23.5: no GPU, no Lean, no generation, no API.
Feature read from the hash-keyed cache; the run, 40 placebo shuffles and 20 attempt permutations
are expected ≤ 1 h wall. Output `analysis.json` well under 1 MiB; raw cache outside Git.

## One command

```
python3 -m leansignal.analysis.check_allocation run \
  --cache work/ls236/cache --out experiments/236-check-allocation/analysis.json
```
