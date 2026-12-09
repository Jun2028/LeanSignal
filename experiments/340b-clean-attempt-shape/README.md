# 340b: does the sealed attempt-shape signal survive decontamination?

**Yes within this subgroup's power.** On the 72 sealed miniF2F-test theorems with no near-duplicate
in five public Lean corpora (131), keeping the attempt whose proof text agrees most with its
siblings ranks attempt success at AUROC **0.647** (95% 0.562-0.734) on the Goedel bank and **0.690**
(0.579-0.787) on DeepSeek — as high as, or higher than, the full sealed bank (0.623 and 0.669). The
solved-count gain is positive but not resolved at 30 and 21 mixed theorems: Goedel 20 vs 18.2
(+5.9 pp, -6.5 to +18.3), DeepSeek 16 vs 13.9 (+9.8 pp, -5.1 to +24.4).

So the signal is not merely a memorised-template detector over the exposed 70% of miniF2F-test. That
does not prove reasoning: the clean subset is small, and the 5-word-shingle statistic can still pick
up shared proof idioms. It is a sensitivity, not a new primary, and it moves no 340 verdict.

- **Question.** 340 confirmed the ranking on both sealed banks but left the exposure objection open:
  172 of the 244 test statements have a near-duplicate in public corpora. If the signal only fires on
  those, it is not evidence about unseen problems.
- **Design and freeze.** [PLAN.md](PLAN.md) frozen before the subgroup outcome was joined;
  [freeze.json](freeze.json) pins this module, the plan, `experiments/131-test-bank-audit/overlap.json`
  (whose overlap rule and clean list were computed from statements before any outcome) and both
  sealed banks' manifests and gen/verify digests. Exactly 340's population, features and reads,
  restricted to the file's `clean` list; theorem-clustered 95% intervals, 4,000 replicates, seed 341.
- **Result.**

| sealed bank, clean-72 subgroup | mixed theorems | `text5` AUROC (95%) | solved / expected | gain (95%) |
| --- | ---: | --- | ---: | --- |
| Goedel miniF2F-test | 30 | **0.647** (0.562-0.734) | 20 / 18.2 | +5.9 pp (-6.5, +18.3) |
| DeepSeek miniF2F-test | 21 | **0.690** (0.579-0.787) | 16 / 13.9 | +9.8 pp (-5.1, +24.4) |

- **What it cannot say.** 30 and 21 mixed theorems are too few to resolve the *solved-count* gain;
  the AUROC intervals are the informative read. A null on this subgroup would have been "not
  resolved", not "no signal on clean theorems"; the reverse is true here. It tests one
  operationalisation at one pool size and does not say why the consensus works.
- **Compute.** CPU only; no GPU, Lean, API, generation or model call. One `analyse` run over the same
  two sealed banks (976 files re-hashed and re-read): about 6 min wall and 35 CPU-min on the GPU cluster's login node. Storage: [analysis.json](analysis.json) (about 3 KB) and this record.
