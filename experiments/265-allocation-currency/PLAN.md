# Experiment 265: is the check-budget ranking gain a currency effect or a scarcity effect?

Status: **frozen** by the commit that adds this file and `freeze.json`. Record 265, related to 236
(the result under test), 045 (the token-budget kill it contrasts with), 240 (the exchange rate
`r`) and (the paper sentence this corrects). Descriptive control, not a new confirmatory test:
an exploratory pilot (below) sized the design before the freeze. One pre-declared primary; either
answer corrects the paper.

## Question

236 shows that round-robin over the out-of-fold prompt-score order solves **+71.4**
more theorems than verifier-only round-robin when half the bank can be checked once, 76% of the
oracle's +94.4 headroom, and reads it as "the currency was the confound, not the signal" against
045's kill under a token budget. That reading was never tested, and the comparison is confounded:
045 tested **20-30% of the all-16 token budget** (~3.2-4.8 attempts/theorem), a regime where the
oracle's own headroom was only ~12 theorems, while 236's `b = 2` and `b = 4` rows are +0.9 and
+0.6 against +20.9 and +6.6. The two results may differ because of the **budget fraction**, not
because the unit is a check.

**Question.** Hold the policy (the static score ranking) and the budget fraction `b` fixed, and
vary only the price of an attempt. Does the ranking gain at `b = 0.5` exist under the token
currency too, or only when the attempt is a uniform check?

## Population and currencies

- Goedel miniF2F-valid (244), Goedel ProofNet#-valid (154), DeepSeek miniF2F-valid (244); the three
  236 development banks, 16 saved attempts each with their verdicts, `output_tokens`,
  `prompt_tokens` and `verify.cpu_seconds`. Valid splits only; no test split is read.
- Same out-of-fold prompt score as 236: `prompt_last`, layer 27 (Goedel) / 23 (DeepSeek), mean over
  the 16 attempts, PCA-32 + L2=1.0 logistic on `s/16`, outer 5 folds with inner cross-fitting.
- One attempt costs:
  - `token`: `output_tokens + 0.3 * prompt_tokens` (C/Q's prefix convention); `r = 0`.
  - `r`: `output_tokens + 0.3 * prompt_tokens + r * cpu_seconds`, `r` in
    `{30, 100, 300, 750, 1500, 3000}` generated tokens per Lean CPU-second; **750** is Q's (240)
    measured boundary (723-761).
  - `check`: `1` per attempt, the uniform price of 236.
- Budget: `B = b * n * mean_attempt_cost` (for `check`, `B = b * n`), with
  `b in {0.1, 0.25, 0.5, 0.75, 1, 2, 4}`. **Primary `b = 0.5`**: both currencies afford ~0.5 attempts
  per theorem under RR, so the allocator decides *which half* is attempted.

## Policies

| policy | next attempt goes to |
| --- | --- |
| `RR` | verifier-only round-robin over a seeded theorem order (200 orders, averaged) |
| `RANK` | round-robin over the out-of-fold prompt-score order: **236's policy, unchanged** |
| `ORACLE` | round-robin over the true pass-count order (labels only, an upper bound) |

All policies share one seeded within-theorem attempt permutation (primary `k = 0`) and the same
16-round round-robin structure; a theorem stops at its first pass, and a policy stops when the next
attempt cannot be afforded. At `b >= 1` every theorem receives one attempt per round under both
`RR` and `RANK`, so those rows are structural controls, not evidence.

## Frozen reading

- **Primary:** pooled `RANK - RR` solved theorems at `b = 0.5` under the **token** currency
  (`r = 0`), with a statement-clustered paired bootstrap (2,000 replicates; one shared draw of the
  398 unique statements, so the 244 shared miniF2F names are coupled; the replicate budget scales
  with its row count and the bank's full-bank mean price). The **check**-currency value at the same
  `b` is reported beside it and must reproduce 236's +71.4 within the bootstrap (a machinery check,
  not a new estimate).
- **D1 (the pre-declared decision):** the token-currency `RANK - RR` is **>= 5 theorems** and its
  95% lower bound is **> 0**. If D1 holds, the reading "the ranking only pays in the check
  currency" is refuted and the operative variable is the budget fraction (scarcity). If D1 fails,
  the currency reading survives and 236's sentence stands.
- **Placebos, both pre-declared, at `b = 0.5`:**
  - **score shuffle** (40 draws): the prompt score permuted across theorems, both currencies —
    the 236 null; `p = (1 + #{shuffled >= real}) / (1 + 40)`.
  - **cost shuffle** (40 draws, token currency): the cost matrix's theorem rows permuted, so the
    score can no longer select cheaper attempts; the real token-currency gain minus this
    distribution is the part attributable to cost selection.
- **Secondary, descriptive:** the full `(currency, b)` surface; the `r` curve at `b = 0.5` and
  `0.25`; per-bank primaries; a 20-permutation within-theorem attempt-order sensitivity; the
  Spearman correlations between the score and the attempts' tokens/CPU seconds; the checks each
  policy actually affords.

## The pilot that sized the design (disclosed, not part of the frozen run)

Before the freeze, a pilot at `k = 0`, 50 theorem orders, no bootstrap and no placebos was run on
the same three development banks: at `b = 0.5` the pooled token-currency `RANK - RR` was +156.0
(+82.8 / +6.0 / +67.2 per bank) against +71.4 under the check currency (+32.5 / +6.4 / +32.6), and
both currencies were ~0 at `b >= 1`. The pilot only sized the design. The frozen run adds the
bootstrap, both placebos, the rate curve, the per-bank report and the sensitivity; the decision
threshold `MIN_GAIN = 5` and "lower bound > 0" are the project's standard and were not chosen from
the pilot's magnitude. Because the pilot saw the answer, this record is **descriptive**: it
corrects an interpretation; it is not a new confirmatory result.

## Anti-leak and stop rules

- A theorem's own label never enters its score (5 outer folds, inner cross-fitting; the 236
  self-test covers the label-flip probe).
- Labels and costs come from the same bank files; `load_costs` asserts the theorem order equals the
  label loader's order, so a row cannot be paired with another theorem's cost.
- Features are pinned by each bank's exact `features.json` hash, `index.jsonl` sha256 and npz
  manifest digest; the cost files are pinned by this record's own `gen`/`verify` manifest digests.
  A missing or mismatched file stops the run; no extraction is licensed.
- Only the valid split is accepted (`ea.load_bank` refuses `test` without `sealed_ok`).
- The only cache is a hash-keyed npz accelerator outside Git; a stale cache is rejected.

## What this cannot say

- Cross-fitting is on the same bank; this is a predictiveness test, not a new-bank deployment.
- The 16 attempts are already generated; the "cost" is the saved attempt's realized length, and a
  deployment cannot know it before generating. The token currency's extra attempts are therefore an
  **expected** cost advantage of ranking easy (short) theorems, not a per-theorem guarantee; the
  cost-shuffle placebo measures exactly this channel.
- One check is one compiled attempt at a uniform price in the `check` currency; `r = 750` prices CPU
  at Q's measured boundary, not this node's measured rate.
- Development banks only; no test-bank claim.

## Compute

CPU only, login node `login-1`, host Python 3.9.25 + numpy 1.23.5, BLAS threads capped at 2:
no GPU, no Lean, no generation, no API. Feature read from the hash-keyed cache. Expected <= 30 min
wall for the one analysis plus two placebos and 20 attempt permutations. Output `analysis.json`
well under 1 MiB; raw caches outside Git.

## One command

```
python3 -m leansignal.analysis.allocation_currency run \
  --cache work/ls265/cache --out experiments/265-allocation-currency/analysis.json
```
