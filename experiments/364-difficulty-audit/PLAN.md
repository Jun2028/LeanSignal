# 364: were the benchmarks too simple? A descriptive difficulty audit of the saved banks

Status: **design fixed before the read**. A descriptive audit, not a frozen
experiment with a verdict: the plan names the exact banks and the exact
statistics, and there is no bar, no tuning and no held-out read. Its purpose is
to answer ("were the attempts a few lines? if so the signal is sparse")
with measured numbers that future work can cite, not to conclude anything about
the research line.

## Question

The question is whether the theorems the lab runs are too simple, and whether
the attempts are short ("a few lines"), which would make any per-attempt signal
sparse. The question is descriptive: how long are the saved attempts, and how
often does a theorem solve at 16 samples, on the banks the lab actually used?

## Population (exactly four saved banks, no re-selection)

| # | bank (read-only, outside Git) | split | saver |
| ---: | --- | --- | --- |
| 1 | `002-rollouts-v2-20261114` | test | miniF2F, Goedel-ProVer-V2-8B, 16 samples |
| 2 | `002-rollouts-v2-20261114` | valid | miniF2F, Goedel-ProVer-V2-8B, 16 samples |
| 3 | `038-proofnet-valid-20261114` | valid | ProofNet#, Goedel-ProVer-V2-8B, 16 samples |
| 4 | `145-proofnet-test` | test | ProofNet#, Goedel-ProVer-V2-8B, 16 samples |

All paths are under `data/`. One row per
attempt (each `gen/<split>/<theorem>.jsonl` file holds 16 rows; the theorem is
the file stem), one row per `verify/<split>/<theorem>.jsonl` file. No theorem
is dropped, no split is pooled, and each bank is reported on its own.

## Statistic (computed once, no per-bank choice)

- Attempt length: `output_tokens` over every generated row in the split.
  Report count, median, mean, p10 and p90.
- Solved: a theorem counts as solved when at least one of its verify rows has
  `passed == true` (the same as `kind == "verified"` in these banks). Report
  solved / theorems (pass@16) and the mixed count (at least one pass and one
  fail).
- The 347 `loaded` rule (excluding length-stopped attempts) is **not** used
  here. 347's read is mixed-only and reports 26 mixed theorems on the test
  bank; at the bank level the same loaded rule solves 30 of 156, because four
  theorems pass all 16 loaded attempts and are not mixed. The README states the
  rule whenever the number is quoted.

## What this audit cannot say

Attempt length is output tokens, not lines of proof; `output_tokens` here is
the prover's whole completion, which includes commentary. A bank-level pass@16
does not say whether a signal is usable: 359/360 required mixed theorems
inside one bank, and a sparse bank gives few of them. The audit is a difficulty
header, not a verdict on any experiment.

## Read

`python3 experiments/364-difficulty-audit/difficulty.py` over the four banks,
writing `difficulty.json`. The README's table is copied from that JSON. No
GPU, no new generation, no Lean verification, no API call.
