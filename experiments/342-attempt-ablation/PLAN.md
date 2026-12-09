# 342: why does proof-text agreement work, and is a cheaper statistic enough?

Descriptive ablation on the saved sealed miniF2F-test banks (same 340 population:
finish_reason `stop`, restorable code, mixed theorems only, 16 samples). No new
hypothesis test and no GO: 340's frozen candidate stays `text5` regardless of
this read. No head is selected from this read; a cheaper statistic would need its
own fresh frozen confirmation before it enters paper/ or strategy.md.

Features (all label-free, computed from the completed pool; statement excluded):
- `text3`, `text5`, `text8`, `text12`: mean Jaccard of n-word shingles of the
  whole proof body with each sibling's (validation of the 340 instrument and a
  granularity check; `text5` must reproduce 340's policy gain and AUROC).
- `text5_last`: the same mean Jaccard restricted to the final blank-line block
  of the proof body (5-word shingles). The cheap-subset question.
- `support` (lemma-statement agreement, 340 control) and `body` (negative
  length, 340 control) as internal references.

Read per feature per bank: keep-the-best policy (solved theorems vs the
theorem's own pass rate, theorem-clustered 95% bootstrap, 2000 reps, seed 342)
and within-theorem pair AUROC (ties 1/2). Population and hash checks are 340's.

Stopping probe (descriptive): for the prefix of the pool in sample order at
k = 4 and k = 8, the fraction of mixed theorems whose highest-`text5` attempt
matches the full-pool pick, and the solved count of the prefix pick vs the
full-pool pick.

Commands:
  python3 -m leansignal.analysis.attempt_ablation freeze --out experiments/342-attempt-ablation/freeze.json
  python3 -m leansignal.analysis.attempt_ablation analyse --freeze experiments/342-attempt-ablation/freeze.json --out experiments/342-attempt-ablation/analysis.json
  python3 -m leansignal.analysis.attempt_ablation self-test
