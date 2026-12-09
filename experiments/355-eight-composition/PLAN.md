# 355: does the two-level loop compose at the deployed eight samples?

Frozen before any eight-sample outcome is joined. Module
`leansignal/analysis/eight_pool.py`. One descriptive read of two banks that 340/341/346 already
read; no new sealed confirmation, no new generation.

## Question

The submission supports the two-level loop with **16**-sample pools (346: `RANK+VOTE` solves
113 and 109 of 244 on the two sealed miniF2F-test banks, against 74.88 and 69.615 for
`RR+SEQ`), while its recommended recipe is **eight** samples and one Lean check (341). The
headline pair is not generation-matched: the composed arm votes over sixteen saved attempts, the
baseline checks one. 349 measured the eight-sample composition only on the synthetic Lean
Workbook bank, where the pool term is `+4.0` (-5, +12), PARTIAL. On the two sealed miniF2F banks
the composition at the deployed size has never been read.

**Does ordering the theorems by the prompt score and keeping the most-agreeing proof still solve
more theorems at eight generated attempts per theorem, and does the pool still add on top of the
allocation there?**

## Population

The sealed miniF2F-test banks of 340: Goedel-ProVer-V2-8B (`002-rollouts-v2-20261114`) and
DeepSeek-ProVer-V2-7B (`054-second-prover-test-20261114`), **244 theorems each, 16 saved
attempts each**. All theorems, not only mixed, as in 346.

- **Pool.** The **first eight generations** (sample ids 0-7, the order the bank generated them):
  what a loop that stops after eight samples has in hand.
- **Loaded attempt.** 144's rule, unchanged: `finish_reason == stop`, the code restores through
  `full_code`, and the restored code's sha256 equals the verifier row's `code_sha256`. An
  unloaded attempt cannot pass; it sorts after the loaded attempts in every order.
- **`text5`.** Recomputed **within the eight**: the mean 5-word-shingle Jaccard of the attempt's
  proof body (statement excluded) with the other loaded attempts of the same pool. It is not
  inherited from the 16-sample order; that order is used only by the gate.

## Design (2 x 2, frozen)

| | check the first attempt (`FIRST`) | check the pool's most-agreeing attempt (`VOTE8`) |
| --- | --- | --- |
| **round-robin** (`RR`) | the default loop | the pool alone |
| **rank by the prompt score** (`RANK`) | the allocated default | the two-level loop at eight |

- **Allocation.** `RR` = 200 seeded theorem orders (`check_allocation.theorem_orders`), the
  exchangeable baseline of 236/268. `RANK` = descending **transfer** prompt score of 268
  (fitted on the valid counterpart bank; no sealed label enters it), ties by bank row.
- **Attempt.** `FIRST` = sample id 0, the attempt a loop checks by default. `VOTE8` = descending
  `text5` within the eight, ties by sample id, unloaded attempts last.
- **Budget.** `b` in {0.1, 0.25, 0.5, 0.75, 1.0} checks per theorem; **primary `b = 0.5`** (122
  checks per bank, 236/268/346's primary). A policy's solved count at `B = round(b n)` is the
  pass of its chosen attempt over the first `B` theorems of its order; no within-theorem repeat.
- **Currency and its asymmetry.** One check = one saved attempt compiled. The composed cells use
  **eight generations per theorem** (1,952 per bank) because the vote needs a pool; the `FIRST`
  cells need **one generation per checked theorem**. The comparison prices the pool's generation
  cost explicitly; it does not pretend the arms cost the same to generate. It charges no GPU
  second and no verification beyond the checks counted (`341` prices generation; `350/352` the
  next check).

## Estimands (frozen)

- **Primary `C8` = `RANK+VOTE8` - `RANK+FIRST`** at `b = 0.5`, pooled over the two banks: does the
  pool add solved theorems on top of the allocation when the default is the first attempt?
- **Deployment `T8` = `RANK+VOTE8` - `RR+FIRST`** at `b = 0.5`, pooled: the two-level loop at
  eight generations per theorem against the plain loop.
- **Secondary:** `A8` = `RANK+FIRST` - `RR+FIRST` (allocation alone at eight), `S8` =
  `RR+VOTE8` - `RR+FIRST` (the pool alone; reported, but the vote-vs-first policy read is 354's),
  `I8` = `C8` - `S8` (interaction), and every cell at every budget.
- **Intervals.** Theorem/statement-clustered paired bootstrap, 2,000 replicates, one shared draw
  of the 244 unique statement names (the 346 construction); per-bank intervals resample that
  bank's theorems. MDE = 2.801585 x the bootstrap SD of the paired difference.

## Gate (runs before any eight-sample statistic; a mismatch refuses the read)

1. Full-16 `RANK+VOTE` at `b = 0.5` reproduces **113** (Goedel) and **109** (DeepSeek) of 244.
2. Full-16 `RR+SEQ` at `b = 0.5` reproduces **74.88** and **69.615**.
3. The 16-sample `text5` order recomputed from the raw codes equals the committed
   `experiments/346-two-level-loop/orders-test.json` for all 488 theorems (same tie-break and
   unloaded-last rule).

## Subset sensitivity (critic finding 2)

The primary is one deterministic eight (samples 0-7). Beside it, **15 seeded eight-subsets per
theorem** (`sha256('eight-pool', bank, theorem, j)`, `permutation(16)[:8]`), for which `FIRST` is
the earliest sample id in the subset (the proxy for generation order):

- the 16 `C8` and `T8` points (first-eight plus the 15 draws), with mean/SD/min/max: is the
  first eight an artefact of which eight were drawn?
- a **hierarchical bootstrap**: per replicate, resample the statements *and* draw one of the 16
  subsets independently per resampled theorem; the 95% interval for `C8`/`T8` that includes the
  subset draw. This is the run-level interval the paper would need; it is labelled as such and
  does not replace the primary theorem-clustered interval.

## Reading (frozen)

- **`ADDS-AT-EIGHT`** iff the primary `C8` > 0 with its theorem-clustered 95% lower bound above
  zero. The deployment `T8` and its interval are then reported as the eight-sample loop's number.
- Otherwise **`NOT DETECTED`** at the realised MDE; the record says so, reports `T8`, and closes
  nothing. A null here bounds the composition at eight samples on these two banks.

Neither branch changes the 16-sample 346 result, and none of this is a new sealed confirmation:
both banks were read by 340/341/346, so every number is marked descriptive.

## What the read cannot say

- It cannot attribute a gain to the vote alone: the composed cells buy eight generations per
  theorem where the default buys one, and that price is stated, not removed.
- It cannot generalise beyond the two sealed miniF2F-test banks, their two provers and the eight
  samples; the Lean Workbook eight-sample composition is 349's (PARTIAL), not re-read here.
- It says nothing about the next check after a failure (350/352), about spending more than one
  check per theorem, or about GPU seconds.
- The 16 random sensitivity subsets are re-analyses of saved attempts, not fresh eight-sample
  runs; they bound subset choice, not sampler randomness.

## Compute

CPU only, on the login node: two bank loads (gen + verifier reads for the code hashes), the
recomputed 16 x 16 shingle Jaccard matrices, the 2,000-replicate bootstraps and the 16-subset
sensitivity. No GPU, Lean, generation, API or model call; storage is `analysis.json` and this
record. Wall/CPU/RSS are written into `analysis.json` and the README.
