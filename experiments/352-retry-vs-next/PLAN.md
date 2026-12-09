# 352: at a fixed check budget, is the next check better spent on the runner-up or on the next theorem?

Frozen before the policy read. Module
`leansignal/analysis/retry_loop.py`. One frozen read, no subgroup, no re-read, no tuning.

## Question

350 read the fail path **inside** a theorem: on the sealed miniF2F banks the
completed pool's agreement order is one-shot (after the top pick fails, the
runner-up passes 29.4% against 36.6% for a random remaining attempt), and on the
sealed eight-sample Lean Workbook bank it still guides the next check (54.5%
against 34.0%). 346/349 price the composed loop that checks each theorem
exactly once. Neither reads the decision the choice creates **between**
theorems: at a fixed Lean-check budget, does spending the next check on the
same theorem's next-agreeing attempt solve more theorems than spending it on
the next theorem in the allocation order?

## Design (frozen)

Population: the banks and populations of 346 (sealed miniF2F-test, 244 theorems
each, 16 attempts, allocation by the transfer prompt score) and 349 (sealed
Lean Workbook, 448 theorems, 8 attempts, allocation by ascending prompt length).
All theorems, not only mixed. Saved outcomes and frozen orders; no generation,
no Lean, no GPU.

- **Policies.** Walk the allocation order with a check budget `B`:
  - `ONE`: check the rank-1 (most-agreeing) attempt once per theorem; this is
    346's `RANK+VOTE` and 349's `LEN+VOTE`.
  - `RETRY`: a failed rank-1 check spends the next check on the same theorem's
    rank-2 attempt before the loop moves on (at most 2 checks per theorem).
  - `RETRY2`: up to 3 checks per theorem before moving on.
  A retry is a check not spent on the next theorem: comparisons are at equal
  checks, never at equal theorems.
- **Budget.** `B = round(b * n)`, `b in {0.25, 0.5, 0.75}`; primary **b = 0.5**
  (122 checks per miniF2F bank, 224 on Lean Workbook, as in 346/349).
- **Gate.** `ONE` at `b = 0.5` must reproduce the frozen composed-loop counts
  exactly: 113 of 244 (Goedel miniF2F-test), 109 of 244 (DeepSeek miniF2F-test),
  74 of 448 (Lean Workbook). The gate runs before any retry statistic is read;
  a mismatch refuses the run.
- **Estimand.** Paired difference `RETRY - ONE` in solved theorems at equal
  checks; secondarily `RETRY2 - ONE`. Primary: the pooled miniF2F difference
  (sum over both banks, the two banks share all 244 statement names) at
  `b = 0.5`. Statement-clustered paired bootstrap, 2,000 replicates, one
  shared draw of the unique statements per replicate (the 346 construction);
  per replicate each bank re-ranks by its own score and its budget scales with
  its resampled size, as in 346. Lean Workbook gets its own theorem-level
  bootstrap (2,000 replicates) as the replication, reported separately.
- **Decision rule (primary).** `RETRY-ONE > 0` with the 95% interval above zero
  reads as the runner-up guiding the next check at loop level; `< 0` with the
  interval below zero reads as re-checking costing solved theorems; otherwise
  the difference is NOT DETECTED at its stated MDE and closes nothing.
- **Prediction from 350 (tested, not assumed).** On miniF2F the loop is
  expected to lose solved theorems by re-checking (runner-up 29.4% against the
  marginal next theorem's first-check rate, ~79% at `b = 0.5` on Goedel); on
  Lean Workbook it may gain (runner-up 54.5% against ~30%). A no-difference
  outcome is informative for the venue's question either way.

## Status of the data

Descriptive re-analysis: every bank outcome was already read (340, 344,
346, 349, 350). The freeze pins this module's simulation (arithmetic only)
so the read is auditable; no number here is a new sealed confirmation, and the
paper talk must say "descriptive" wherever it uses a number from this record.
