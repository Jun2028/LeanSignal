# 342: why does proof-text agreement work, and is a cheaper statistic enough?

Descriptive ablation on the saved sealed miniF2F-test banks (340 population).
PRE-REGISTERED as `PLAN.md` and FROZEN before the read; the module is
`leansignal/analysis/attempt_ablation.py`. This record selects no head: the
frozen 340 candidate is `text5` and a cheaper statistic would need its own
fresh frozen confirmation before it enters `paper/` or `strategy.md`.

What this record holds: the granularity of the agreement signal
(`text3`/`text5`/`text8`/`text12`), a cheap-subset variant (`text5_last`, the
final blank-line block only), the lemma-statement control (`support`) and the
negative-length control (`body`), each reported with a keep-the-best policy gain
(solved theorems vs the theorem's own pass rate, theorem-clustered 95%
bootstrap) and a within-theorem pair AUROC; plus a probe of the pool's
prefix stability at k = 4 and k = 8 against the full-pool pick.

Result: see `analysis.json`. The `text5` line reproduces 340 exactly
(Goedel +5.33pp, AUROC 0.623, 80/121 solved; DeepSeek +10.67pp, AUROC 0.669,
67/94 solved), so the instrument and the population match the frozen read.
Granularity: `text3` matches or exceeds `text5` on both banks (Goedel +9.46pp,
95% +3.1 to +15.7); `text8` tracks `text5`; `text12` is weaker. The lemma
control reads 0.506 on Goedel, i.e. the effect sits in the raw proof text, and
the negative-length control keeps the 340 pattern (AUROC 0.577, shorter
passes more often; the helper's max-body policy keeps the longest and solves
55/121, while the shortest solves 69/121; see
[348](../348-length-policy-correction/README.md)). On prefixes, the full-pool pick is
stable for roughly a quarter of theorems at k = 4 and half at k = 8, so the
vote carries pool-wide terms; 343 tests a fixed token-window subset instead.

Raw-trace note: the final blank-line block coincides with the whole proof body
on 311 of 313 sampled attempts (proofs are single-block), which is why
`text5_last` reproduces `text5`; the cheap-subset question is tested on fixed
token windows in `experiments/343-cheap-subset/` instead.

## Compute

CPU only. No GPU, Lean, API, generation or model call; the read re-reads saved
generations and verifier verdicts from the frozen sealed banks. `freeze` took
~2 s; `analyse` took ~87 s wall (2000-rep theorem-clustered bootstrap, single
core). Storage is this folder plus the freeze.
