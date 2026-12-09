**At a matched budget fraction the score ordering pays in both currencies — +157.1 theorems under the
token budget (95% +129.1 to +173.9) against +71.4 under the uniform check budget (paired +85.7, +60.8
to +100.1) — so the check unit is not what makes the ranking pay: the budget fraction sets the sign
(both are ≈0 from one attempt per theorem) and the unit's price heterogeneity sets the size. The
ordering is largely cheap-first — a clairvoyant cheap-first order matches it (RANK − CHEAP −7.0 under
tokens, +1.0 under checks), a difficulty-blind prompt-length order gets 73% of the token gain, and the
score's remainder over length is +43.0 (+25.0 to +70.0) under tokens and +23.0 (+11.0 to +34.0) under
checks.**

# Experiment 265: is the check-budget ranking gain a currency effect or a scarcity effect?

- **Question.** 236 shows round-robin over the out-of-fold prompt-score order
  solves +71.4 more theorems than verifier-only round-robin when half the bank can be checked once,
  and reads it as "the currency was the confound, not the signal" against 045's token-budget kill.
  But 045 spent 20–30% of the all-16 token budget (~3.2–4.8 attempts per theorem), while 236's own
  `b = 2` and `b = 4` rows are +0.9 and +0.6 — so which factor does the work?
- **Status.** Done, two runs. **Frozen** (PLAN + `freeze.json` + `inputs.json`); one
  frozen analysis (`analysis-frozen.json`), then **amendment 1** after critic review
  ([AMENDMENT.md](AMENDMENT.md)): cheap-first controls, predicted-cost budget, centred interval, the
  exact 236 gate, fresh label verification (reproducing every pin) and the pooled decomposition.
  `analysis.json` is the amended run; `check_freeze.py` is green before and after. Sized by the
  [PLAN.md](PLAN.md) pilot, this is a **descriptive control**, not a new confirmatory test.
- **One-sentence answer.** At a scarce budget the ranking pays in either currency; the unit only
  changes the size, and most of the token-currency size is a cheap-first channel that a deployment
  can predict before generating.

## What ran

- **Population.** The three 236 development banks: Goedel miniF2F-valid (244), Goedel
  ProofNet#-valid (154), DeepSeek miniF2F-valid (244); 642 rows, 398 unique statements, the same 16
  saved attempts with verdicts, `output_tokens`, `prompt_tokens` and `verify.cpu_seconds`. No
  generation, Lean or API; valid splits only.
- **Score.** 236's, unchanged: `prompt_last` (mean over 16 attempts), layer 27 (Goedel) / 23
  (DeepSeek), PCA-32 + L2=1.0 logistic on `s/16`, out of fold over 5 theorem folds with inner
  cross-fitting.
- **Currencies.** One attempt costs `output_tokens + 0.3*prompt_tokens` (token, `r = 0`), that plus
  `r*cpu_seconds` (`r` in `{30, 100, 300, 750, 1500, 3000}` tokens per Lean CPU-second; **750** is
  240's measured boundary, 723–761), or `1` (uniform check, 236). Budget
  `B = b*n*mean_attempt_cost` or `b*n`, `b ∈ {0.1, 0.25, 0.5, 0.75, 1, 2, 4}`.
- **Policies** (round-robin, stop at first pass; one seeded within-theorem attempt permutation, and a
  policy stops when the next attempt is unaffordable, a `skip` sensitivity passing over it): `RR` over
  200 seeded theorem orders; `RANK` over the prompt-score order (**236's policy, unchanged**);
  `S_len` over prompt length ascending (observable, difficulty-blind); `CHEAP` over realised mean
  generated tokens ascending (clairvoyant cheap-first bound); `ORACLE` over true pass count.
- **Controls.** 40 score and 40 cost shuffles at `b = 0.5`; a 2,000-replicate statement-clustered
  paired bootstrap; a **predicted-cost budget** charging every attempt the out-of-fold mean cost from
  `log(prompt chars)` and the score. **Gate:** the check arm reproduces 236's pooled +71.42 (`got` =
  71.419999…, tolerance `1e-6`).

## Result

### The two endpoints at the primary (pooled, `b = 0.5`)

| policy | token Δ vs RR | check Δ vs RR |
| --- | ---: | ---: |
| `RR` (round-robin) | 170.9 solved | 174.6 solved |
| `S_len` (prompt length, observable) | **+114.1** (+88.6, +138.3) | +48.4 (+34.9, +62.8) |
| `RANK` (prompt score) | **+157.1** (+129.1, +173.9) | **+71.4** (+58.5, +84.7) |
| `CHEAP` (realised length, clairvoyant) | +164.1 (+143.1, +183.7) | +70.4 (+56.5, +83.3) |
| `ORACLE` (true pass count, static) | +173.1 (+147.2, +190.9) | +80.4 (+65.9, +94.4) |

Percentile bootstrap; since points average 200 orders but replicates 20, the recentred interval is
**+157.1 (+140.3, +185.1)** (token) and **+71.4 (+58.1, +84.3)** (check); paired token-minus-check
**+85.7 (+60.8, +100.1; +71.4, +110.6 recentred)**.

### Every budget, and the cheap-first controls

- **Every budget (pooled; Δ is `RANK − RR`).** Token Δ peaks +162.2 at `b = 0.25`, +157.1 at the
  primary, then +9.7 / +3.0 / +1.7 at `b` = 1 / 2 / 4; check Δ is exactly 0.0 at `b = 1`. Both orders
  give every theorem one attempt per round from `b = 1`, so the gain is a *first-pass allocation*
  effect; 045's regime (`b ≈ 3.2–4.8`) reads +1.7.
- **A clairvoyant cheap-first order matches the score.** `RANK − CHEAP` is **−7.0 (−27.0, 0.0
  percentile; −14.0, +13.0 centred)** under tokens and **+1.0 (−6.0, +9.0)** under checks; both
  include 0. The score is also a cost prior, so the same token budget affords **456 checks against
  RR's 316**.
- **But the score beats a difficulty-blind length order.** `RANK − S_len` is **+43.0 (+25.0, +70.0
  centred)** under tokens and **+23.0 (+11.0, +34.0)** under checks; a prompt-length-only policy gets
  73% / 68% of the gain, and the remainder is real and positive.
- **The token excess is ex-ante predictable.** Charging the out-of-fold predicted mean cost
  (regression on `log(prompt chars)` and score; Spearman 0.81 / 0.57 / 0.77 with realised tokens)
  keeps `RANK − RR` at **+159.9** (`RR` 174.1, `RANK` 334.0; `S_len` +115.9, `CHEAP` +153.9).

### The rate curve at `b = 0.5`

Pricing Lean CPU time makes `RR` worse (expensive failed compiles) and leaves `RANK` roughly flat, so
`RANK − RR` widens from +157.1 at `r = 0` to +185.2 at `r = 3,000`. The uniform check price (+71.4)
is therefore the **most conservative** point: the `skip` sensitivity gives +154.1 / +175.8 / +177.3
at `b = 0.5`.

### Placebos and accounting

- **Score shuffle (40 draws).** Token: real +157.1 vs shuffled mean +2.5 (sd 10.8, range −26.9 to
  +18.1), Δ +154.6, `p = 1/41 = 0.024`; check: +71.4 vs +0.3 (sd 5.0), `p = 0.024`.
- **Cost shuffle (40 draws).** Permuting the cost matrix's theorem rows moves the token gain from
  **+157.1 to +67.7 ± 10.3** (range 42.8–82.5).
- **Decomposition at `b = 0.5`** (accounting, not causal shares): ordering at equal checks **+69.1**,
  extra attempts bought by cheaper theorems **+89.5**, residual **−1.5**, total **+157.1**.
- **Zero-CPU / truncated rows** (88 / 313 / 16): checks count a truncated generation that never
  reached Lean (inherited from 236) while the composite charges zero CPU; ProofNet# has 12.7%
  zero-CPU rows. Attempt permutations (20 draws) stay positive (20/20) at token +155.8, check +67.9.

## What this says

- **Two factors, different roles.** The budget fraction sets the sign, the unit's price heterogeneity
  the size (tokens ~2.2x the uniform check); 236's reading is half right, and the check price is the
  conservative measure.
- **A difficulty prior is largely a cost prior** — indistinguishable from a clairvoyant cheap-first
  order, with a difficulty-blind length order getting ~70% of its gain.
- **The token excess is predictable** and available before generating; **045's kill is reproduced at
  its own budget** (+3.0 at `b = 2`, +1.7 at `b = 4`).

## What this does not say

Not a deployment number and not a new-bank generalisation: a bank where difficulty and length are
less associated would see less, and the static oracle is not 236's adaptive one (+80.4 vs +94.4).

## Compute

CPU only, `login-1`, host Python 3.9.25 + numpy 1.23.5, BLAS threads capped at 2. The amended
analysis: **195 s wall / 82 s CPU, peak RSS 100 MB, 0 GPU-s, 0 Lean processes, 0 API calls**; the
frozen pre-amendment run was 241 s wall / 73 s CPU. The `check-inputs` pass that rebuilt
`inputs.json`: 31 s wall / 13 s CPU. The pre-freeze pilot: ~60 s wall. Storage: `analysis.json`
136 KB, `analysis-frozen.json` 81 KB, `inputs.json` 4 KB, `freeze.json` 8 KB; the feature cache is
the hash-keyed npz accelerator outside Git (6 MB, re-verified against the pinned manifests; not a
permanent artifact). No generation, no compilation, no tokens.

## Reproduce

```
python3 experiments/265-allocation-currency/check_freeze.py # amended code + input hashes
python3 -m leansignal.analysis.allocation_currency run \
  --cache work/ls265/cache --out experiments/265-allocation-currency/analysis.json
```

Seeds are fixed by name, so a rerun reproduces every field (only the two timing fields differed when
checked). The **frozen pre-amendment** result is reproducible and kept as
`analysis-frozen.json`.

## Next

- **Cap the generation.** Re-run the token currency with every attempt truncated to 4,096 tokens (the
  project's standard cap) to see how much of the +86 cheap-first channel survives.
- **Cross-bank transfer** (Goedel miniF2F → Goedel ProofNet#); **236 corrected in place** (its +71.4 stands); **price 254's 5 CPU-s cap**, which shifts the `r` curve's right end.
