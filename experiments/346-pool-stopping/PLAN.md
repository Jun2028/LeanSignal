**Pre-registered descriptive probe, frozen before it is computed. No hypothesis
test, no GO, and no head is selected.** Answers open question 4:
does the pool's agreement tell the loop when to stop sampling?

## Question

340 showed that keeping the attempt whose proof text agrees most with its
siblings (mean Jaccard of 5-word shingles, `text5`) solves more mixed theorems
than a uniform pick, and 341 priced the pool size. 342 probed whether the
prefix pick is stable, but nobody read whether the prefix's agreement *level*
or *margin* predicts stability or success. This probe reads, per pool size `k`:

- the stability curve: how often the prefix pick is the full-pool pick;
- whether the prefix leader score or margin discriminates stable from unstable
  prefixes (theorem-level AUROC), and stability by leader-score quartile;
- the conditional solve rate by leader-score quartile (context only).

A stopping rule would need a threshold on the leader score or margin. This
probe reports the raw conditional curves and selects no threshold; a candidate
rule would need its own fresh frozen confirmation before entering `paper/`.

## Population and instrument (identical to 341/340)

Three sealed banks, mixed theorems only (at least one pass and one failure):

| bank | prover | pool | mixed theorems (340/cell) |
| --- | --- | --- | --- |
| miniF2F-test (`002-rollouts-v2-20261114`) | Goedel-ProVer-V2-8B | 16 | 121 |
| miniF2F-test (`054-second-prover-test-20261114`) | DeepSeek-8B | 16 | 94 |
| Lean Workbook test (`129-lean-workbook`) | Goedel-ProVer-V2-8B | 8 | 85 (344) |

`J` = pairwise proof-body 5-word-shingle Jaccard (statement excluded), computed
by 340's frozen pipeline: attempts with `finish_reason == stop`, code
restorable via `full_code`, `code_sha256` equal to the verifier row's.
`y` = the bank's frozen verifier verdict.

## Reads (all descriptive)

For each bank and `k` in `KS = (2, 3, 4, 5, 6, 8)` (plus `12, 16` on the two
16-sample miniF2F banks; a theorem with fewer loaded attempts uses its whole
pool, as in 341), over random `k`-subsets of the pool (`SUBSETS = 2000`
per theorem, fixed seed):

- per subset: pick = argmax mean-J to the other members; leader = top score;
  margin = top1 - top2 score; stable = (pick is the full-pool pick);
  solved = `y[pick]`.
- stability curve `S(k)`: per-theorem subset-mean stable, averaged over
  theorems; theorem-clustered bootstrap 95% interval (2000 reps).
- discrimination: theorem-level AUROC of per-theorem mean leader (and mean
  margin) against per-theorem mean stable, ties 1/2, with bootstrap interval.
- conditional rates: subset-level stability and solved rates by leader-score
  quartile (quartiles from all subset observations at that bank/`k`, a
  label-free statistic), reported at `k = 4` and `k = 8`.

## What this record does not do

- No stopping threshold is proposed; no hypothesis test or GO/NO-GO.
- Lean cost per check is not re-measured (the verifier rows carry
  `cpu_seconds`; 341 already priced the check).
- Nothing about other provers, larger pools, or sequential (in-order) sampling:
  subsets are exchangeable, matching 341.
