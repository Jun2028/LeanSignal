Inconclusive, leaning towards the edge holding within sources (exploratory, miniF2F-valid, Goedel-Prover-V2-8B, 053's out-of-fold scores). Within same-family never/solvable pairs, the prompt hidden state reaches AUROC 0.906 (0.802-0.973) against 0.814 for the best statement-only baseline `STE:cv`. The margin is +0.092 (−0.024 to 0.199), larger than the pooled +0.054 but with an interval that includes 0. The within-family pass-rate Spearman margin is +0.236 (0.118 to 0.350). 053's fold assignment gives the smallest pooled margin of six (+0.054 to +0.115).

# 064: is the prompt state's edge over statements present within miniF2F sources?

Record 064. Status: **done**. This is development
work on outcomes that 045 and 053 had already read. It is exploratory and not a
confirmation. Record: [plan](PLAN.md) (frozen before any number),
dev log, [strata.json](strata.json), [refit.json](refit.json),
script [strata.py](strata.py).

## Question

Strategy risk "statement difficulty", and the challenged assumption "which
data are used". miniF2F-valid mixes mathd, AMC, AIME, IMO and custom
problems. 053 found that the prompt state H beats the best statement baseline
(0.939 against 0.885). Is that edge only H ranking sources, which a baseline
with source features should already cover? Motivation:
[053](../053-dissociation-valid/README.md) and
[045](../045-allocation-kill-test/README.md).

## What was done

- `strata.py strata` uses 053's out-of-fold scores (no refit) and 016 labels.
  It computes AUROC over never/solvable pairs within one of 8 name families
  (`early_abort.family`) and over pairs between families, van Elteren
  weights, AUROC for each family with at least 5 never and 5 solvable
  theorems, and within-family Spearman with pass rate. Intervals use a
  paired theorem bootstrap within strata (2,000 resamples, seeds 0-5). The
  same analysis runs on 3 coarse strata.
- `strata.py refit` refits `H:pca` and `STE:cv` with 053's code under
  053's folds, which it reproduces, and under 5 other theorem-fold
  assignments.

Machine and cost: login-2 user systemd units, CPU only. strata took
89.8 s wall and 89 s CPU. refit took 32.3 s wall and 35 s CPU (4 threads,
1.47 GB), and a failed first launch used 5 s CPU. No GPU, no Lean, no API,
no tokens generated. Storage: 0.1 MB in Git. The disposable re-downloaded
MiniLM (88 MB, `work/tmp64`) was removed at close.

## Result

| never vs solvable, fine strata | H prompt state | `STE:cv` | H minus `STE:cv` (95%) | length + source `S:cv` |
| --- | --- | --- | --- | --- |
| pooled (all 8,484 pairs) | 0.939 | 0.885 | +0.054 (0.010 to 0.096) | 0.834 |
| within family (955 pairs) | **0.906** (0.802-0.973) | 0.814 | **+0.092 (−0.024 to 0.199)** | 0.669 |
| between families | 0.943 | 0.894 | +0.049 (0.008 to 0.091) | 0.855 |
| van Elteren weighted | 0.884 | 0.754 | +0.129 (0.014 to 0.237) | 0.604 |
| within, coarse strata (2,588 pairs) | 0.912 | 0.841 | +0.071 (−0.009 to 0.149) | 0.743 |
| Spearman with pass rate, within family | 0.624 | 0.388 | +0.236 (0.118 to 0.350) | 0.289 |

| family (never / solvable) | H | `STE:cv` | `S:cv` |
| --- | --- | --- | --- |
| amc12 (9 / 36) | 0.969 | 0.796 | 0.707 |
| mathd_numbertheory (6 / 54) | 0.994 | 0.864 | 0.759 |
| aime (8 / 7) | 0.821 | 0.500 | 0.393 |
| imo (14 / 6) | 0.821 | 0.786 | 0.429 |
| mathd_algebra, algebra, induction, numbertheory | 2, 1, 1, 1 never: not estimated | | |

Fold stability (5 other assignments): H stays at 0.935-0.943 and `STE:cv`
ranges over 0.828-0.855. The pooled margin is +0.080 to +0.115 and the
within-family margin +0.117 to +0.195. On 053's folds they are +0.054 and
+0.092, the smallest of the six.

## Interpretation

The prompt state's edge is not an artefact of ranking sources. Within a
source, H separates never-solved theorems well (0.906, above 051's 0.75
bar). Its point margin over the best statement baseline is larger there than
pooled, and within-source rank correlation with pass rate favours H clearly.
The within-family AUROC margin is not resolved, though: only 955 pairs
(11%) share a family, and four families hold them all, so its interval
includes 0. Under the reading fixed in the plan this is inconclusive. Source
features help `STE:cv` mostly between families (its within-family AUROC
falls to 0.81, length + source to 0.67).

053's +0.054 sits at the conservative end of fold-assignment variation. The
statement baseline's inner-CV head is the unstable part. That favours H, but
it also means test-time B3 depends on one fit's luck. The fit-on-valid form
in uses all 244 theorems and has no fold choice.

Not shown: anything on test or ProofNet#; fold-refit intervals, since only
points were computed for the other assignments; a stronger or math-aware
statement encoder. Family is a proxy for source and difficulty band, not a
difficulty measure.

## Next

- (posted there): keep the pooled B3. Before any test label, also
  declare a source-stratified H minus `STE:cv` AUROC difference (within-family
  pairs, stratified bootstrap) as a reported secondary, not a gate. Expect a
  wide interval on test.
- The paper's C12 wording can say the edge holds within competition
  families (amc12, aime) as development evidence. It should not claim a
  resolved within-source margin.
- ProofNet# valid has no comparable family field. A topic-based
  stratification there would have to be frozen before its labels are read
  (050 is frozen; this would be an amendment or a later exploratory).
