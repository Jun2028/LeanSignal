# 350: after a failed check, does the pool tell the loop where to look next?

**Descriptive re-analysis; the pre-declared primary is UNRESOLVED on the sealed miniF2F banks and
RESOLVED on the sealed Lean Workbook bank.** Every shipped read of the pool-agreement signal is
one-shot: check the most-agreeing attempt once and keep it. The venue asks what a failed check
should change next, and the top-agreement pick fails on 68 of the 215 mixed sealed miniF2F theorems,
leaving unchecked siblings whose texts were already read. This record reads whether the agreement
order still guides the next check after a failure.

Pre-registered in [PLAN.md](PLAN.md) and frozen before the fail-path statistics were computed
([freeze.json](freeze.json)); the module is `leansignal/analysis/fail_path.py`. The four banks'
outcomes are already read (340, 344, 347), so this is a **descriptive re-analysis**: no number
here is a new sealed confirmation, and the paper call is the same. The `m = 1` row reproduces all
four frozen policy counts exactly (Goedel 80/73.549, DeepSeek 67/56.969, Lean Workbook 52/44.339,
ProofNet# 17/11.53), so the instrument and population match the records it re-reads.

## The two pre-declared reads

- **P1, the conditional second check.** On mixed theorems whose top-agreement attempt failed, the
  second-ranked attempt's pass rate `q2` against a uniformly chosen remaining attempt's rate
  `u2 = passes / (loaded - 1)`.
- **P2, the two-check value.** At two checks per theorem, `mean(A2 - E2)`: solved by the top-two
  agreement order against two uniform draws without replacement.

Theorem-clustered 95% intervals, 4,000 replicates, seed 350. Pooled sealed miniF2F is the
pre-declared primary; every bank is also reported separately.

## Result: the fail path is guided on Lean Workbook, not on miniF2F

| unit | mixed | first pick failed | rank-2 passes | `q2` | `u2` | `q2 - u2` (95%) | verdict |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| pooled sealed miniF2F | 215 | 68 | 20 | **0.294** | **0.366** | **-7.2 pp (-15.2, +1.1)** | **UNRESOLVED** |
| Goedel miniF2F-test | 121 | 41 | 13 | 0.317 | 0.395 | -7.8 (-18.3, +3.3) | UNRESOLVED |
| DeepSeek miniF2F-test | 94 | 27 | 7 | 0.259 | 0.322 | -6.2 (-17.8, +6.1) | UNRESOLVED |
| **Lean Workbook sealed** | **85** | **33** | **18** | **0.545** | **0.340** | **+20.6 pp (+4.0, +37.0)** | **RESOLVED** |
| ProofNet# (unsealed for the feature) | 26 | 9 | 2 | 0.222 | 0.183 | +4.0 (-19.5, +32.4) | UNRESOLVED |

At this power the second check is not detectably guided on the two sealed miniF2F banks; its point
estimate is below what a uniformly chosen remaining attempt gives. On the sealed eight-sample Lean
Workbook bank the same estimand is positive and its interval clears zero. ProofNet# is too small to
read (9 conditional theorems).

The same split appears in the two-check value:

| unit | `A1` check 1 | `E1` | `A2` checks 1-2 | `E2` | `A2 - E2` (95%) | verdict |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| pooled sealed miniF2F | 0.684 | 0.607 | 0.777 | 0.771 | **+0.5 pp (-3.4, +4.5)** | **UNRESOLVED** |
| Goedel miniF2F-test | 0.661 | 0.608 | 0.769 | 0.772 | -0.4 (-5.9, +5.0) | UNRESOLVED |
| DeepSeek miniF2F-test | 0.713 | 0.606 | 0.787 | 0.770 | +1.7 (-3.7, +6.9) | UNRESOLVED |
| **Lean Workbook sealed** | 0.612 | 0.522 | **0.824** | 0.729 | **+9.5 pp (+2.8, +16.2)** | **RESOLVED** |
| ProofNet# | 0.654 | 0.443 | 0.731 | 0.624 | +10.7 (-1.9, +23.2) | UNRESOLVED |

`A1`, `E1` etc. are fractions of mixed theorems. The `m = 1` gains are 340's and 344's exactly
(+7.7 pp pooled miniF2F, +9.0 pp Lean Workbook). The marginal arithmetic makes the split concrete:
on pooled miniF2F the second check adds **+9.3 pp** against a uniform second draw's **+16.4 pp**, so
it erodes the first-check gain from +7.7 to +0.5 pp; on Lean Workbook it adds **+21.2 pp** against
**+20.7 pp**, so the first-check gain persists at +9.5 pp.

## What it means

- **The pool's ordering is a one-shot selector on the sealed miniF2F banks.** It tells the loop
  which finished attempt to check first, not where to look after that check fails: the runner-up
  passes at 29.4% against 36.6% for a random remaining attempt (-7.2 pp, -15.2 to +1.1), and two
  checks per theorem buy no more than two uniform draws (+0.5 pp, -3.4 to +4.5).
- **On the sealed Lean Workbook bank it is not one-shot.** After a failed leader the runner-up
  passes at 54.5% against 34.0% for a random remaining attempt (+20.6 pp, +4.0 to +37.0), and the
  two-check policy keeps its gain (+9.5 pp, +2.8 to +16.2). The same prover (Goedel-ProVer-V2-8B)
  appears on both sides of the split, so the split is not a prover difference: it is the bank and
  its generation run.
- **The loop-level reading is decision-relevant, and descriptive.** On miniF2F the mixed
  population's first check passes at 60.7%, while the runner-up after a failure passes at 29.4%:
  moving the next check to a fresh theorem looks far better than re-checking the same one. On Lean
  Workbook the two are level (54.5% in-theorem against 52.2% fresh). This is not a paired
  allocation experiment (the fresh-theorem rate is the mixed population's, not the allocated
  next theorem's); it fixes the direction the allocation line (236/268/346) should test next.
- **For the paper and the talk.** The shipped sentence "keeping the agreeing proof" is exactly the
  first check; it is not a policy for the second. The honest answer to the venue's question is the
  split: on the miniF2F banks the pool's agreement is spent by the first check, on the sealed
  eight-sample Lean Workbook bank it still guides the next one. A loop that pools and fails on
  miniF2F should move on, not re-check the runner-up.

## What it cannot say, and the open puzzle

- **Descriptive, not confirmed.** The banks' outcomes were read before this analysis. The
  pre-declared primary (pooled sealed miniF2F) is UNRESOLVED; the Lean Workbook result is a
  separate bank read in the same frozen run and would need its own fresh confirmation to be a
  confirmed claim. The paper sentence says "descriptive".
- **Why the split.** The obvious candidates are pool size (8 against 16), the benchmark family, and
  the generation run. Pool size alone does not carry it: an exploratory control (not in the frozen
  read, five fixed random 8-sample subsets of each 16-sample miniF2F pool, same feature and orders)
  gives `q2 - u2` = **-2.3 pp** on Goedel (range -15.5 to +10.6) and **+5.5 pp** on DeepSeek
  (range +1.0 to +10.7), well short of Lean Workbook's +20.6 pp at eight samples. The split tracks
  the bank/run, not the sample count; the mechanism (proof diversity, pass density, or what
  agreement means in a synthetic bank) is untested.
- **Not a re-scored order.** Rank 2 is the full-pool `text5` ranking; removing the failed attempt
  from the sibling set would change the scores slightly and is not read here.
- **No check price.** The analysis counts checks, not tokens or Lean CPU; 341/346 price the pool
  and the allocation, and this record does not re-price them.
- **The all-theorem population is reported, mixed-only is primary.** Including all-pass and
  all-fail theorems (the population a real loop faces) moves the point towards zero; on Lean
  Workbook it still resolves (+2.0 pp, +0.3 to +3.8; `analysis.json` `all_read`), on miniF2F it does
  not. The mixed read is primary because it matches the frozen policy records it must reproduce.

## Files

- Module: `leansignal/analysis/fail_path.py` (self-test registered in `tests/test_self_tests.py`).
- [PLAN.md](PLAN.md): the pre-registration; [freeze.json](freeze.json): module, plan, helper and
  bank digests; [analysis.json](analysis.json): the read (83 KB), including both populations,
  curves `m = 1..16` (`1..8` on Lean Workbook), conditional marginals for ranks 1-8, and headroom.
- dev_log.md: the run, the gate catch, and the exploratory controls.

## Compute

CPU only; no GPU, Lean, API, generation or model call. One `analyse` run on the GPU cluster's login node:
**1 min 38 s wall, 9 min 10 s CPU**, reading 2,184 saved gen/verify files and 7,731 loaded attempts
from four banks and running 4,000-replicate theorem-clustered bootstraps. Feature extraction (pilot)
24 s + 27 s wall; freeze 2 s. Two earlier attempts were refused by the reproduction gate (47 s and
50 s) because the plan quoted the 340 README's rounded expected values (73.5/57.0) instead of the
`analysis.json` values (73.549/56.969); the reference was corrected before any new statistic was
read. Exploratory controls (per-sample rates, rank-1/rank-2 similarity, the 8-sample subsets) are
about 2 min of CPU. Storage: `analysis.json` 83 KB in Git; no scratch tree added. Model
input/output tokens not recorded (none used).
