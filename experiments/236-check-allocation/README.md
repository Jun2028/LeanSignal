**At equal Lean checks, ordering theorems by the out-of-fold prompt-state score solves +71.4 more
theorems (95% +59.6 to +83.8 of 642) than verifier-only round-robin when only half the bank can be
checked once — against a permutation placebo of −0.2 ± 4.9 (delta +71.6, one-sided p = 0.024) —
76% of the oracle's +94.4 headroom; the gain is gone once every theorem gets a check.**

# Experiment 236: the theorem-level difficulty prior under a scarce Lean-check budget

- **Question.** When Lean checks, not generated tokens, are scarce, does the theorem-level
  prompt-state prior — 045's strongest model-internal signal — solve more theorems than
  verifier-only round-robin at equal checks? 045 killed the prior's allocation policies under a
  *token* budget; A (231) shows a failed check's own signature does not allocate within-theorem
  retries. With fewer checks than theorems, the allocator decides which half of the bank is
  checked.
- **Status.** Done. Design frozen (PLAN + `freeze.json` + input manifests); two
  documented amendments in dev_log.md (the pre-run primary switch and a
  post-point bootstrap-scaling fix), then one analysis. [analysis.json](analysis.json);
  mock.json is the fabricated-label calibration.
- **One-sentence answer.** The score's **ranking** is worth a great deal per check — 76% of the
  oracle headroom — while the same score delivered through an adaptive hazard policy buys less
  with intervals 4–5x wider; its value is a function of the budget fraction.

## What ran

- **Population.** Goedel miniF2F-valid (244), Goedel ProofNet#-valid (154), DeepSeek
  miniF2F-valid (244): 642 theorem rows, 398 unique statements (the two miniF2F banks share all
  244 names). Valid splits only; the 16 saved attempts per theorem with their Lean verdicts. No
  new generation, no Lean, no API.
- **Currency.** One check = one saved attempt compiled; a theorem stops at its first pass; the
  budget is a total number of checks `B = round(b * n)`, swept over
  `b ∈ {0.1, 0.25, 0.5, 0.75, 1, 2, 4}`. **Primary `b = 0.5`**: 321 pooled checks, half the bank
  checkable once.
- **RANK (primary policy).** The theorem with the highest out-of-fold prompt score among those
  checked least so far: round-robin over the score-sorted order. At `b = 0.5` it checks the
  score's top half; at `b = 1` and above every theorem receives the same number of checks as
  under RR, so `b = 1` is a structural zero that checks the replay (it reads exactly 0.0).
- **Baselines.** RR (verifier-only round-robin over 200 seeded orders); V/S/PROMPT/PROMPT+ (the
  adaptive hazard family, greedy on an out-of-fold discrete-time hazard — draw count only,
  +statement, +prompt score, +failed-draw signals); ORACLE (true `s/(16-j)`); PERFECT (one check
  per solvable theorem).
- **Score.** `prompt_last` hidden state (mean over the theorem's 16 attempts), layer 27 (Goedel)
  / 23 (DeepSeek); PCA-32 + L2=1.0 logistic on `s/16`, out of fold over 5 theorem folds with
  inner cross-fitting, so a theorem's own label never enters its score.
- **Confirmatory test.** A **permutation placebo**: 40 shuffles of the prompt score across
  theorems through the whole pipeline; POSITIVE iff real `RANK − RR` minus the shuffled mean is
  ≥ 5 theorems and one-sided `p = (1 + #{shuffled ≥ real}) / (1 + 40) ≤ 0.05`. The shuffled mean
  is −0.2 (sd 4.9, range −11.6 to +10.4), i.e. the placebo is centered.
- **Interval.** Theorem-clustered paired bootstrap, 2,000 replicates, 95% percentile, resampling
  the 398 unique statements (one shared draw across banks, so the shared miniF2F names are
  coupled); the replicate budget scales with the replicate's bank size. Row-clustered sensitivity:
  +71.4 (+61.7, +81.1).

## Result: RANK − RR, solved theorems

| budget b (checks/theorem) | RANK − RR | 95% | oracle − RR | RANK captures |
| ---: | ---: | ---: | ---: | ---: |
| 0.1 | +18.6 | +14.1, +23.8 | +26.6 | 70% |
| 0.25 | +41.8 | +34.0, +51.0 | +55.8 | 75% |
| **0.5 (primary)** | **+71.4** | **+59.6, +83.8** | **+94.4** | **76%** |
| 0.75 | +72.4 | +61.4, +79.9 | +108.4 | 67% |
| 1 | 0.0 | 0.0, 0.0 | +61.0 | 0% (structural: every theorem checked once) |
| 2 | +0.9 | −0.4, +4.7 | +20.9 | 4% |
| 4 | +0.6 | −0.2, +2.8 | +6.6 | 9% |

- **Per bank at b = 0.5.** Goedel miniF2F **+32.5** (+26.5, +38.6) of the oracle's +36.5 (89%);
  Goedel ProofNet# **+6.0** (+2.7, +9.7) of +21.0 (29%); DeepSeek miniF2F **+32.9** (+26.4, +39.2)
  of +36.9 (89%). Its AUROC for never-solved vs solvable at `j=0` is 0.939 / 0.775 / 0.928 and
  Spearman with the pass rate 0.762 / 0.386 / 0.723 — weakest score, least captured.
- **Not a bootstrap artefact.** Attempt-permutation sensitivity at the primary: RANK − RR mean
  **+67.9** (sd 2.2, range +62.7 to +71.5) over 20 within-theorem draw orders, all 20 positive.
  MDE = 2.80 × 6.14 = 17.2 theorems, far below the effect.
- **The adaptive family buys much less, with much wider intervals** at b = 0.5: `S − RR` +13.4
  (−44.1, +59.1), `PROMPT − RR` +40.4 (−28.6, +76.3), `PROMPT − S` +25.0 (+3.0, +54.0), `V − RR`
  −10.6 (−25.6, +2.0). The score does add over the same hazard (`PROMPT − S`), but the ranking
  policy is the stronger and far more precise way to spend it.
- **Where the gain comes from.** At b = 0.5 the pooled solved counts are RR 174.6, RANK 246.0,
  ORACLE 269.0, PERFECT 272.0; the remaining gap to ORACLE is ordering error, largest on
  ProofNet#.

## The calibration that set the design

`mock.json`: 8 fabricated-label draws (each theorem's pass count from the bank's histogram, its
passing attempts random). Under no theorem-level signal the hazard family is far below RR —
`S − RR` −21.1 at b = 0.5 and −27.9 at b = 1 (`V` −13.0 / −6.4, `PROMPT` −23.1 / −32.2) — so a
zero-null test of the adaptive policy would have been biased. RANK reads **0.0** at b = 0.5
(mean over 8 draws) and exactly 0.0 at b ≥ 1 (the structural zeros), hence the permutation
placebo.

## What this says

- **The prior is worth a lot in the verifier currency.** A signal that 045 killed under a token
  budget solves 71 more theorems per 321 checks here — 76% of what an oracle that knows every
  theorem's pass rate would get. The 045 token-budget kill was a **budget-fraction** result, not
  a currency result: 045 spent 20–30% of the all-16 token budget, where this record's own rows
  are +0.9 (`b = 2`) and +0.6 (`b = 4`). 265 re-runs this policy at the same `b = 0.5` under a
  generated-token budget and gets **+157.1** (95% +129.1 to +173.9). **The unit changes the size;
  the budget fraction changes the sign.**
- **How you spend it matters as much as whether it is good.** The same score delivered as a
  ranking captures 76% of the headroom with a ±11-theorem interval; delivered through the
  adaptive hazard it is +40 with a ±52 interval.
- **The gain is a first-round effect.** It peaks at 0.5–0.75 checks per theorem and is gone by
  b = 2, where every theorem is covered and the marginal decision is whom to re-check — the
  question A (231) also found no signal for.
- **ProofNet# is the limit case.** The score is weakest there (AUROC 0.775, Spearman 0.386) and
  RANK captures only 29% of the headroom; the miniF2F banks capture 89%.

## What this does not say

- Cross-fitting is on the **same bank**: a predictiveness test, not new-bank generalisation — the
  model has seen the other folds' 16-draw outcomes.
- The 16 attempts are already generated, so generation cost is not counted: this is the verifier
  currency alone, one compiled attempt at a uniform price; no Lean was run here, and C's CPU axis
  is the complementary reading. RANK is also static — no policy re-ranks after a failure.
- `ORACLE` is a greedy on the true without-replacement pass rate, not the ceiling: its headroom is
  +94.4 against `PERFECT`'s +97.4, so +71.4 is 76% of the greedy oracle and 73% of the perfect
  ceiling; the record's 76% uses the greedy one.

## Compute

CPU only, `login-1`, host Python 3.9.25 + numpy 1.23.5: **1,003 s wall / 506 s CPU**, peak RSS
89 MB, 0 GPU-s, 0 Lean processes, 0 API calls. The feature read used the hash-keyed cache outside
Git; `check-inputs` before the freeze was 406 s wall / 40 s CPU. One analysis after the
amendments; the earlier frozen run (2,052 s wall; same point estimate and placebo; superseded
by amendment 2) is recorded in dev_log.md.

## Reproduce

```
python3 experiments/236-check-allocation/make_freeze.py # rebuilds freeze.json from inputs
python3 experiments/236-check-allocation/check_freeze.py # verifies code, banks, features
python3 -m leansignal.analysis.check_allocation run \
  --cache <feature-cache-dir> --out experiments/236-check-allocation/analysis.json
```
