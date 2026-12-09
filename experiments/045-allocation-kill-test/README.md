KILL on miniF2F-valid: with Goedel-Prover-V2-8B, 16 saved samples per theorem and stop-after-first-proof, no model-signal allocation policy (prompt-only hidden state; DeepConf confidence or a pooled layer-27 probe on failed draws at 512 or 4,096 tokens) solves more theorems than verifier-only round-robin at 20% or 30% of the all-16 budget, or reaches 95% or 100% of solvable theorems with fewer tokens (best: prompt-only +0.7 theorems at 20%, 95% −4.5 to 5.0). This holds although the prompt-only hidden state separates never-solved from solvable theorems with AUROC 0.94 before any attempt.

# 045: theorem-level allocation kill test

Record 045. Status: **done**
(development work on valid outcomes that had been read before; not a
confirmation). Record: [plan](PLAN.md) (frozen, Amendment 1
before any model signal was computed), dev log,
[result.json](result.json), exploratory
[10% budget](exploratory-budget10.json).

## Question

Signals rank theorems by difficulty (025), so can they
spread a sampling budget across theorems better than verifier feedback and
the statement alone, by giving up early on predicted-hopeless theorems?

## What was done

`scripts/allocation.py` replays the clean valid bank (`002-rollouts-v2-20261114`,
244 x 16, 016 labels; 202 solvable, 42 never solved) over 500 random sample
orders per theorem. Each policy predicts, out of fold (5 theorem folds), the
probability that the next draw succeeds and that draw's expected tokens.
A theorem keeps drawing while their ratio stays above a threshold, and
sweeping the threshold gives a budget-versus-solved curve. Policies:

- U, round-robin, which is every verifier-only rule: with binary feedback,
  exchangeable theorems and stop-after-first-proof, it is the cap curve;
- S, the statement (length, source family);
- S+L, the statement plus failed draws' lengths;
- M1-M5, S plus one model signal: `prompt_last` layer 27, or 025's DeepConf
  lowest-group and pooled layer-27 probe on the failed draws so far, at 512
  and 4,096 tokens;
- O, an oracle that knows the pass rates.

Theorem-paired bootstrap (2,000).

The plan was amended once, after the verifier, statement and oracle policies
had run and before any feature was read. The frozen next-success index
ignored per-draw cost: never-solved draws average 14.4K tokens against 1.6K,
and those theorems take 9.7M of the 10.7M all-16 tokens. The frozen
matched-set statistic could not decide either: MDE 1.00 at 0.95, and at
1.00 every imperfect policy needs the whole budget. The amendment added a
cost-aware index and solved theorems at 20% and 30% of the budget, and M
must now beat both U and S, because S turned out worse than U. Both rules
were evaluated.

Machine and cost: login-2 user systemd units, CPU only. Base phase 14 s
and 20 s, full run 92 s wall / 97 s CPU / 1.8 GB, exploratory 3:07 (void,
key collision) and 3:44. Self-tests 2 s. No GPU, no Lean, no API, no
tokens generated. Storage: 0.33 MB in Git, scratch outputs under
`work/tmp45` (deleted at close).

## Result

| policy | solved at 10% | 20% | 30% | tokens at 0.95 of solvable |
| --- | ---: | ---: | ---: | ---: |
| U round-robin | 160.9 | 189.5 | 195.2 | 2.49M |
| S statement | 171.1 | 184.7 | 191.0 | 3.58M |
| S+L + failed lengths | 177.7 | 191.3 | 195.7 | 2.29M |
| M1 prompt hidden state | 180.5 | 190.2 | 194.1 | 2.71M |
| M2-M5 failed-draw confidence / probe | 170-176 | 187.8-189.3 | 192.1-192.9 | 2.75-3.17M |
| O oracle | 202 | 202 | 202 | 0.66M |

- **Verdict: KILL** under the amended rule (no M beats U and S on any of
  the four statistics with a Bonferroni-20 lower bound > 0) and under the
  frozen rule (largest saving over S at 0.95 is M1's +27%, Bonferroni lower
  bound −0.34; at 1.00 every saving is 0).
- **Headroom is real**: the oracle beats U by 12.5 theorems at 20% and needs
  0.10 of U's tokens at 1.00. All of it is not drawing on never-solved
  theorems.
- **Minimum detectable effect** at 244 theorems, 20 comparisons, 80% power:
  11.9 theorems at 20% and 8.4 at 30%, about the oracle's whole headroom.
  Only a near-oracle allocator could be detected.
- **Conditional difficulty is strong.** Never versus solvable after j
  failures, prompt-only stage-1 score: 0.94 (0.90-0.98) at j = 0, 0.83 at
  j = 1, 0.73 (0.60-0.86) at j = 4. The failed-draw probes stay at
  0.73-0.76, DeepConf at 0.64-0.74, and the statement drops from 0.84 to
  about 0.4 by j = 4. Spearman with pass rate 0.59-0.78, above Bae et al.'s
  break-even of 0.3-0.4.
- **Statement features hurt**: S loses 4.8 theorems to round-robin at 20%.
  Adding them to a signal's hazard lowers its conditional AUROC (prompt at
  j = 4: 0.70 alone, 0.52 with S). Every M beats S by 3-5.5 theorems at 20%
  (none clears the Bonferroni bound) and loses to S+L.
- **Censoring**: at the 0.95 point policies lose 9-10 solvable theorems by
  construction; never-solved theorems are 0/16, so giving up on them is
  free here and would not be with more samples.
- **Exploratory, chosen after seeing the curves**: below one draw per
  theorem (10%), M1 gains 19.6 theorems over U (unadjusted 95% 1.8 to 41.7),
  but S+L gets 16.7, and M1 over S+L is +2.9 (−7.4 to 14.9).

## Interpretation

On miniF2F-valid the model knows from the statement's hidden state which
theorems it will not prove (AUROC 0.94). That knowledge does not turn into
allocation gains over round-robin. Above one draw per theorem, round-robin
already spends only about 2 draws per never-solved theorem before the budget
runs out. The missed solvable theorems are low-pass ones that need many long
draws, and every learned policy also deprioritises them. Below one draw per
theorem, any easy-first ordering helps, and the free failed-draw lengths do
nearly as well as the signals. This agrees with Bae et al.'s small miniF2F
gain (+2.1 points at 16 attempts). It also fits 025: the signals carry
difficulty, which matters for allocation only in regimes where round-robin
is already near the oracle's ordering or the sample is too small to detect a
difference.

What it does not show: a null for allocation in general. These are fixed
policy forms (a logistic hazard with statement terms, a ridge cost model,
threshold index rules). They were fit on 195 theorems per fold, on one easy
bank, where 105 of 244 theorems are always solved and "never" is censored
at 16. A signal-only hazard without statement terms was not replayed, and
mid-sample give-up was out of scope. The MDE (about 12 theorems at 20%)
means a real gain of a few theorems would be invisible at n = 244.

## Next

- Theorem-level allocation from model signals fails on miniF2F-valid; the
  fallback is the dissociation result. No sealed-test run of an
  allocation policy is warranted, and **extending the never-solved theorems
  beyond 16 samples is not needed** for this question.
- The paper can report the stronger dissociation: prompt-only difficulty
  AUROC 0.94 before any attempt (0.73 after 4 failures), within-theorem
  AUROC about 0.5 (025), and no allocation gain over round-robin. Report the
  conditional AUROC with the out-of-fold artifact (V's 0.35-0.46) beside
  it.
- ProofNet# valid (038) is the one place allocation could still matter
  (lower solve rate, longer traces). A rerun there should
  be frozen first: the cost-aware index, the 20%/30% budgets, U and S+L as
  comparators, a signal-only variant (no statement terms) as a declared
  policy, and the MDE from a planted simulation rather than S's SE.
- Bug class seen here: the exploratory driver's `budget%.1f` keys collided
  for 0.05/0.15; `compare` in `allocation.py` keeps that key format, so it is
  safe only with one-decimal budgets.
