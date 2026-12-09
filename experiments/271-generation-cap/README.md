**The standard 4,096-token generation cap removes less than a fifth of 265's token-currency ranking gain:
at half an attempt per theorem the prompt-score ordering still solves +128.1 more theorems than
round-robin under the cap (95% +110.1 to +141.6; 81.5% of the uncapped +157.1), and its remainder over
a difficulty-blind prompt-length order grows to +48.0 (+32.0 to +66.0); the cap roughly halves the mean
attempt cost, shrinks its between-theorem spread 2–8x, and makes 24 of the 423 solvable theorems
unsolvable.**

# Experiment 271: does a 4,096-token generation cap shrink the token-currency ranking gain?

- **Question.** 265 shows that at half an attempt per theorem the prompt-score
  ordering pays +157.1 theorems under a token budget against +71.4 under a uniform check budget, and
  that the excess is a **cost channel**: the score's top half generates ~4x shorter attempts, so the
  same tokens buy 456 checks against 316. But 265 charges each attempt its saved, *uncapped* length.
  A deployment that caps generation at 4,096 tokens truncates the long failed attempts and compresses
  cost heterogeneity. How much of the +157.1 survives the project's standard cap?
- **Status.** Done. Frozen (PLAN + `freeze.json` + `inputs.json`), one analysis, no
  changes after the freeze. [analysis.json](analysis.json).
- **One-sentence answer.** About four fifths: the token-currency gain is **not** an artefact of
  uncapped attempts, and under the standard cap it is still +128.1 theorems and still beats a
  length-only order by +48.0.

## What ran

- **Population.** The three 265 development banks: Goedel miniF2F-valid (244), Goedel ProofNet#-valid
  (154), DeepSeek miniF2F-valid (244); the same 16 saved attempts per theorem. Valid splits only; no
  test split is read; no new generation, no Lean, no API.
- **Cap replay.** For cap `c`: an attempt **passes** iff it passed and its saved length is `<= c` (a
  proof that needed more than `c` tokens would be truncated and fail), and **costs**
  `min(length, c) + 0.3*prompt_tokens`. `c ∈ {inf, 8192, 4096, 2048}`; **primary `c = 4096`**,
  `b = 0.5`.
- **Score.** Refitted out of fold on the **capped** pass counts (`s_cap/16`), same recipe as 236/265
  (`prompt_last`, layer 27 / 23, mean over 16 attempts, PCA-32 + L2=1.0 logistic, 5 theorem folds
  with inner cross-fitting). A deployment under a cap would train on capped data.
- **Policies.** `RR` (200 seeded orders), `RANK` (refitted score order), `S_len` (prompt length),
  `CHEAP` (clairvoyant realised capped cost), `ORACLE` (capped pass count). Budget
  `B = b*n*mean(capped cost)`, `b ∈ {0.1, 0.25, 0.5, 0.75, 1, 2, 4}`.
- **Exact gate.** The `c = inf` arm must reproduce 265's pooled +157.125 to `<1e-6`; it does
  (`uncapped_gate` in the JSON).

## Result

### The cap curve at `b = 0.5` (pooled over the three banks)

| cap | RR | RANK | **RANK − RR** | surviving share | `S_len − RR` | checks RR |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ∞ (uncapped) | 170.9 | 328.0 | **+157.1** | 100% | +114.1 | 316 |
| 8,192 | 171.5 | 322.0 | **+150.5** | 95.8% | +102.5 | 318 |
| **4,096** | **151.9** | **280.0** | **+128.1** | **81.5%** | **+80.1** | **318** |
| 2,048 | 106.4 | 202.0 | **+95.6** | 60.8% | +64.6 | 320 |

- **Primary (`c = 4096`):** +128.1 (95% +110.1 to +141.6; +114.6 to +146.0 recentred on the point),
  **81.5%** of the uncapped gain. The uncapped arm reproduces 265 exactly, so the difference is the
  cap, not a pipeline change.
- **The ordering's remainder over length survives and grows.** `S_len − RR` falls with the cap
  (+114.1 → +80.1) while the score's remainder over it, `RANK − S_len`, is **+48.0** (+32.0 to +66.0;
  +30.0 to +64.0 recentred) at the primary, against +43.0 uncapped. The cap compresses the cost
  channel, so more of the surviving gain is the ordering itself.
- **The clairvoyant cheap bound pulls away.** `CHEAP − RR` is +140.1 and `RANK − CHEAP` is **−12.0**
  (−22.0 to −1.0), where it was −7.0 with an interval crossing 0 uncapped: under a cap the refitted
  score is a slightly *worse* cost order than realised capped length, which is unobservable.
- **Per bank at `c = 4096` (`RANK − RR`):** Goedel miniF2F **+64.6** (RR 77.4, RANK 142.0),
  ProofNet# **+6.5** (6.5 / 13.0), DeepSeek miniF2F **+56.9** (68.1 / 125.0).

### What the cap does

| bank | solvable, uncapped → capped | mean attempt cost | between-theorem cost sd |
| --- | ---: | ---: | ---: |
| Goedel miniF2F | 202 → 191 | 4,821 → 2,580 | 5,215 → 1,201 |
| Goedel ProofNet# | 28 → 25 | 11,267 → 3,613 | 6,149 → 808 |
| DeepSeek miniF2F | 193 → 183 | 3,516 → 2,692 | 2,388 → 1,141 |

The cap roughly halves the mean cost and shrinks the between-theorem spread by 4.3x / 7.6x / 2.1x, which is
exactly the channel 265 identified: the long failed attempts that RR pays for are truncated. It also
makes 24 of the 423 solvable theorems unsolvable (their only passing attempts are longer than the
cap), so the capped comparison is within a slightly smaller world.

## What this says

- **265's token-currency number is not a clairvoyance artefact.** Under the project's standard
  4,096-token cap, the ordering still buys **+128.1** theorems at `b = 0.5` — 81.5% of the uncapped
  gain — with a theorem-clustered interval well away from 0. The abstract's "+157 per token budget"
  is an uncapped figure; the capped figure is +128.
- **The cap removes cost heterogeneity, not the signal.** `S_len − RR` drops by 34 theorems while
  `RANK − S_len` rises from +43.0 to +48.0: the surviving gain leans more on the score's ordering and
  less on its cheapness proxy.
- **The cost channel is real but bounded.** The clairvoyant cheap order is now 12 theorems ahead of
  the observable score (−12.0, interval excluding 0), so a better cost predictor than the refitted
  score could still pay; the observable policy is within 12 theorems of that bound.

## What this cannot say

- **Not a re-generation.** The capped attempt is the saved attempt truncated at `c`; a model that knew
  the cap might write a shorter proof instead. This is a lower bound on the cap's effect for the same
  sampler, not a new generation experiment.
- **Not a new score.** The refit uses the same prompt features and folds; only the labels are capped.
- **Not a held-out result.** Development banks only; same-bank cross-fitting.
- **The 2,048 row is a stress test**, not a deployment recommendation; the project's standard cap is
  4,096.

## Compute

CPU only, `login-1`, host Python 3.9.25 + numpy 1.23.5, BLAS threads capped at 2: **130 s wall /
30 s CPU, peak RSS 100 MB, 0 GPU-s, 0 Lean processes, 0 API calls** (the one analysis; the
`check-inputs` pass that rebuilt `inputs.json`: 77 s wall / 14 s CPU; a boot-20 smoke run: 74 s wall).
Storage: `analysis.json` 43 KB, `inputs.json` 4 KB, `freeze.json` 7 KB; the feature cache is the
hash-keyed npz accelerator outside Git, shared with 265 and verified against the pinned manifests.
No generation, no compilation, no tokens.

## Reproduce

```
python3 experiments/271-generation-cap/check_freeze.py
python3 -m leansignal.analysis.generation_cap run \
  --cache work/ls265/cache --out experiments/271-generation-cap/analysis.json
```

The seeds are fixed by name; the uncapped arm is an exact gate against 265's +157.125.

## Next

- **Carry the bound into the paper.** The talk's "157 per token budget" should say "128 under the
  standard 4,096-token cap"; the abstract can carry it if six words can be cut elsewhere.
- **Re-generate under the cap.** If GPU time is available, generate fresh attempts with a 4,096-token
  cap and a score refit on them: this experiment's lower bound assumes the sampler's prefix is
  unchanged.
- **A better cost predictor.** `CHEAP` is 12 theorems ahead of the observable score under the cap; a
  predicted-cost order that uses the score *and* prompt length (rather than the score alone as the
  ordering key) might close some of that gap.
