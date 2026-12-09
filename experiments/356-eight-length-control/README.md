# 356: how much of the deployed eight-sample allocation gain is a free length order?

**On 355's deployed population a free prompt-length order gets +46.41 of the +71.41 solved
theorems the allocation buys (65.0%, 95% +32.88 to +56.69), and the learned prompt-state score
adds +25.00 over it (+14.00 to +38.00), resolved on both banks (+13, +6 to +21, Goedel; +12,
+4 to +20, DeepSeek).** The 79% / +15 (+3 to +29) decomposition the submission had been citing
(291) is a different replay unit, a different population and a different attempt: it cannot be
moved onto the deployed sentence.

Pre-registered in [PLAN.md](PLAN.md) and frozen before the `LEN` curve was computed
([freeze.json](freeze.json)); the module is `leansignal/analysis/eight_length.py`. This is a
**descriptive control** on banks 355/268/291 already opened: no new sealed confirmation, and no
number here moves a frozen claim. The gate passed: the replayed `FIRST` cells reproduce 355's
solved counts at every budget bit for bit, and the pooled `RANK - RR` point *and* 95% interval
equal 355's A8 exactly (same statements, same bootstrap seed), so the instrument is 355's
before the new order is priced.

## Question

The submission's central positive policy sentence is the deployed eight-sample read: at 122 Lean
checks per bank the plain loop solves 148.6 of 488 theorems, the allocation by the pre-attempt
hidden-state score 220 (**+71.4**), and keeping the pool's most-agreeing attempt instead of the
first adds **+3.0** (-7.0 to +13.0), not detected. How much of the **+71.4** does an order that
uses nothing but the statement's own length get, and how much does the learned score add over it?

## What ran

- **Population.** 355's exactly, through 355's own loaders: Goedel-ProVer-V2-8B and
  DeepSeek-ProVer-V2-7B sealed miniF2F-test banks, 244 theorems each, the first eight generations
  (sample ids 0-7), the saved Lean verdicts; 1,952 loaded first-eight attempts per bank, none
  incomplete. Never-solved at eight: 49 (Goedel) / 69 (DeepSeek); always: 88 / 101; mixed: 107 /
  74. Both banks share the 244 statements, so the prompt length column is identical.
- **Policies, at 122 checks per bank (b = 0.5).** One check per theorem, `B = round(b*n)`, the
  first attempt (sample id 0):
  - `RR` — verifier-only round-robin over 355's 200 seeded theorem orders;
  - `RANK` — descending 268 transfer prompt score (355's `FIRST`/`RANK` cell);
  - `LEN` — **the one addition**: ascending `prompt_chars`, the statement-only prompt length.
    Parameter-free, observable before generation; 265's amendment policy and 291's `S_len`, both
    defined before 268's outcome.
- **Estimands.** `LEN - RR` (what the free order buys), `RANK - LEN` (what the learned score adds
  over it), `RANK - RR` (the deployed gain, a reproduction), `share = (LEN - RR)/(RANK - RR)`.
  Intervals: theorem/statement-clustered paired bootstrap, 2,000 replicates, one shared draw of
  the 244 unique statements, 355's exact construction and seed.

## Result

Solved theorems (checks in parentheses), `b = 0.5` primary:

| bank | `RR` (122) | `LEN` (122) | `RANK` (122) | `LEN - RR` (95%) | `RANK - LEN` (95%) | `RANK - RR` (95%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Goedel miniF2F-test | 77.89 | 99 | 112 | +21.11 (+13.22, +27.08) | +13 (+6, +21) | +34.11 (+27.66, +39.85) |
| DeepSeek miniF2F-test | 70.71 | 96 | 108 | +25.30 (+17.70, +31.63) | +12 (+4, +20) | +37.30 (+30.58, +42.36) |
| **pooled (488 rows)** | **148.60** | **195** | **220** | **+46.41 (+32.88, +56.69)** | **+25.00 (+14.00, +38.00)** | **+71.41 (+60.76, +79.80)** |

The free order's share of the deployed gain is **65.0%** (bootstrap 95% +47.9% to +80.0%). The
learned score's unique part is positive in both banks and both intervals exclude zero; its 80%
smallest detectable effect at this unit is 17.98 solved theorems, so the observed +25 is not a
margin case.

The `b` sweep (pooled):

| b | checks/bank | `RR` | `LEN` | `RANK` | `LEN - RR` | `RANK - LEN` | share |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.1 | 24 | 29.39 | 40 | 46 | +10.61 | +6 (+1, +11) | 63.9% |
| 0.25 | 61 | 74.00 | 102 | 119 | +28.01 | +17 (+7, +26) | 62.2% |
| **0.5** | **122** | **148.60** | **195** | **220** | **+46.41** | **+25 (+14, +38)** | **65.0%** |
| 0.75 | 183 | 222.47 | 250 | 279 | +27.54 | +29 (+17, +42) | 48.7% |
| 1.0 | 244 | 296 | 296 | 296 | 0 | 0 | - |

At one check per theorem the budget covers the whole bank, so every order solves the same 296
sample-0 passes and the order cannot matter; the readable range is b ≤ 0.75.

## Why this is not 291's 79% / +15

Three differences, each of which moves the number:

1. **Unit.** 268/291 replay a *round-robin over rounds*: each round gives the next check to
   every unsolved theorem in order, and a theorem that passes stops spending. 355's unit — and the
   abstract's "checks the first attempt" sentence — gives one check to each of the first `B`
   theorems, so a solved theorem frees nothing within the budget.
2. **Population.** 291 pools three banks including Goedel ProofNet# (156 rows), where the score's
   addition over length is only +3 (interval -1 to +7). The deployed sentence is the two miniF2F
   banks (488 rows).
3. **Attempt.** 291 replays 268's within-theorem attempt permutation; the deployed loop checks
   sample 0. The same score order solves 112 and 108 of 244 at sample 0 here, against 106/102
   (mode A) under 268's permutation.

The near-equality of the two *allocation gains* (+71.41 here vs +71.31 there) is a coincidence of
different populations; the decompositions are not transferable.

## Reading

- **The deployed allocation is two thirds free, not four fifths.** A length-only order gets 65%
  of the gain at 122 checks per bank, and the learned score's remaining +25 is larger than the
  three-bank +15 and is resolved on both banks: the model-internal read is worth about a third of
  the allocation at the deployed size, and that third is not a margin case.
- **The share is budget-dependent.** It is 62-65% at b ≤ 0.5 and falls to 49% at b = 0.75, where
  the score's unique part grows to +29. Any single "X% free" sentence must name its budget.
- **What it does not say.** `LEN` is the crudest free pre-generation observable; 358 tests the
  stronger free reader at this unit and it captures 87.4% of the gain, leaving the learned score
  +9.00 (+1.00 to +22.00) over statement text. This record's +25 is the score's addition over
  *prompt length*, not over every free statement feature.

## Honest scope

- **Descriptive, not confirmed.** Both banks were read by 355/268/291 before this control. No
  number here is a new sealed confirmation; the talk and paper say "descriptive" wherever they use
  one, and the frozen `RANK - RR` reproduction is the only pre-declared quantity.
- **One new policy.** `LEN` is parameter-free and was specified in 265/291 before this record;
  no budget, bank, attempt or bootstrap rule changed. The `b` sweep is reported, not selected on.
- **The share is a ratio of two estimates.** Its interval is the paired bootstrap of the ratio on
  the same 2,000 statement draws; the two component intervals are reported beside it.
- **Checks only.** Generation and Lean-CPU prices are 341/346's; this record prices nothing
  beyond the check count and makes no generation-matched claim.

## Files

- Module: `leansignal/analysis/eight_length.py` (self-test registered in `tests/test_self_tests.py`).
- [PLAN.md](PLAN.md): the pre-registration; [freeze.json](freeze.json): module, plan, helpers,
  the 355 read and the bank manifests; [analysis.json](analysis.json): the read (solved tables,
  contrasts with MDEs, the share, per-bank intervals, the gate records).
- dev_log.md: the runs, including the two failed passes and the cold-read timing.

## Compute

CPU only; no GPU, Lean, API, generation or model call; model input/output tokens: none used. One
pilot (378 s wall, 28 s CPU, cold NFS reads of the two sealed banks and their pinned features)
and one failed first analysis (about 8 min wall, killed by a result-assembly bug after the
bootstrap and before any output was written; no number is read from it). The committed read: **37.4 s
wall, 35.0 s CPU, 116 MB peak RSS**, one core, on the gpu-login login node, with the banks
warm in the page cache. Storage: `analysis.json` 10.5 kB, `freeze.json` 1.9 kB in Git; the sealed
banks are read in place and not copied.
