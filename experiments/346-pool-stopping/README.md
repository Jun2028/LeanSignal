# 346: can the pool's agreement tell the loop when to stop sampling?

Descriptive probe of open question 4 on the three sealed banks (340
population on miniF2F-test, 344 population on Lean Workbook-test).
PRE-REGISTERED as `PLAN.md` and FROZEN before the read; the module is
`leansignal/analysis/pool_stopping.py`. This record selects no head: it reports
the raw conditional curves, and a candidate stopping threshold would need its
own fresh frozen confirmation before entering `paper/` or `strategy.md`.

**Number note.** A sibling record, [346-two-level-loop](../346-two-level-loop/README.md), shares the number 346: this record was opened four minutes earlier, that one merged first, and both numbers stand because each record's freeze pins its own path. The two records are unrelated (the composition, not the stopping rule).

## What it holds

For each bank and pool size `k`, over 2,000 random `k`-subsets of the pool
(exchangeable prefixes, matching 341): the prefix pick (max mean-Jaccard
`text5`), whether it equals the full-pool pick (stability), and whether it
passes. Reported: the stability curve `S(k)`, theorem-level AUROCs of the
prefix leader score and margin against stable-majority labels, and stability /
solve rates by leader-score quartile at `k = 4` and `k = 8`.

## Result: the level is informative, but the pool is not settled

The leader agreement level has a clean dose-response on both stability and
success, on all three banks. At `k = 8` the subset-level stability rate rises
from **0.249** (Q1, 95% 0.222-0.273) to **0.399** (Q4, 0.361-0.445) on Goedel
miniF2F and from **0.243** to **0.400** on DeepSeek; the solve rate rises
**0.474** to **0.934** and **0.590** to **0.852**. At `k = 4` the solve rate
rises **0.472** to **0.886** (Goedel), **0.542** to **0.825** (DeepSeek) and
**0.469** to **0.669** (Lean Workbook). The quartile intervals are disjoint at
the extremes, so this is not noise: a high-agreement prefix is much more
likely to be both stable and passing.

But informative is not enough to stop. Even in the top quartile at `k = 8`,
five in eight prefixes still name a different attempt than the full pool
(stability ~0.40 on both miniF2F banks). The stability curve itself is slow:
`S(k)` = **0.149** at `k = 4` and **0.326** at `k = 8` on Goedel (**0.164**,
**0.342** on DeepSeek; **0.325** at `k = 4` and **0.553** at `k = 6` on the
8-sample Lean Workbook pools, whose whole pool is `k = 8` by construction).
A threshold on leader agreement at these pool sizes would stop early and
wrongly on most theorems. The AUROC cells say the same thing with less
precision: the stable-majority label has almost no positives at `k <= 8`
(4 of 121 Goedel theorems, 1 of 94 DeepSeek), so those AUROCs are undefined or
unreadable; where the label is populated (`k = 12`, Lean Workbook `k = 6`),
margin beats level (**0.677** vs **0.527**, **0.758** vs **0.600**, **0.693**
vs **0.570**), with intervals wide enough to call this suggestive only.

Deterministic anchors reproduce the records this reuses: the `k = 16` row
solves **80/121** and **67/94** (exactly 340) and the Lean Workbook whole
pool solves **52/85** (exactly 344), so the instrument and populations match.

Difference from 342's "roughly a quarter at `k = 4` and half at `k = 8`":
342 counted the single first-`k`-in-sample-order prefix, one draw per
theorem; this record averages 2,000 exchangeable subsets per theorem. The
estimands differ and the ordered prefix is more stable than a random subset,
so read the two as covering different arrival orders, not as disagreeing.

## What it means

- **The vote tells the loop how good the pick is, not whether the pool is
  settled.** High leader agreement predicts a passing prefix pick far better
  (solve-rate gradient to 0.85-0.93 at `k = 8`) than it predicts the
  full-pool pick (stability gradient to ~0.40). A loop may rationally *pick
  early* on a hot prefix, but it cannot *stop sampling* on agreement level
  at these sizes.
- **No stopping threshold is proposed.** Every quartile at `k <= 8` is both
  unstable-majority and (given 341's solved-count curve) less solved than the
  full pool, so any fixed rule would be a loss on this population.

## Reproduce

```bash
python3 -m leansignal.analysis.pool_stopping freeze --out experiments/346-pool-stopping/freeze.json
python3 -m leansignal.analysis.pool_stopping analyse \
  --freeze experiments/346-pool-stopping/freeze.json \
  --out experiments/346-pool-stopping/analysis.json
```

Banks are read-only under `data/`.

## Compute

CPU only. No GPU, Lean, API, generation or model call; the read re-reads saved
generations and verifier verdicts from the frozen sealed banks. `freeze`
took ~3 s (re-hashing 1,872 bank files); each `analyse` took ~2 min wall on
one core of the login node (subset loops plus 2,000-rep theorem-clustered
bootstraps); the record was analysed twice (once before AMENDMENT.md added
reporting fields, once after), so about 5 min wall total. Storage is this
folder plus the freeze. The 4.5 GB of bank data was built and verified by
129/130, 051/107 and is not created or modified here.
