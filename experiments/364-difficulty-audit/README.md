# 364: were the benchmarks too simple? A descriptive difficulty audit

**The attempts are not a few lines, and the hard bank is hard: it solves 0.18-0.19
where miniF2F solves 0.82-0.83.** This descriptive audit answers from the
saved banks, before any verdict: the per-attempt signal searches were mostly run
on the easy end (mixed sets of 97-123 theorems), while the hard end has only
26-27 mixed theorems, so the same signal is 4-5x sparser there. A design detail
is in [PLAN.md](PLAN.md); the numbers are in `difficulty.json`, recomputed by
`difficulty.py` over the four named banks.

## Measured difficulty

Solved = at least one verify row with `passed == true`. Attempt length =
`output_tokens` over every generated row (the whole completion, commentary
included, so not lines of proof).

| family | split | theorems | attempts | median | mean | p10 | p90 | solved (pass@16) | mixed |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| miniF2F | test | 244 | 3,904 | 3,285 | 5,662 | 1,003 | 12,338 | 199 (0.816) | 123 |
| miniF2F | valid | 244 | 3,904 | 2,206 | 4,748 | 964 | 10,770 | 202 (0.828) | 97 |
| ProofNet# | valid | 154 | 2,464 | 6,738 | 11,198 | 1,692 | 40,680 | 28 (0.182) | 27 |
| ProofNet# | test | 156 | 2,496 | 5,878 | 10,555 | 1,578 | 40,678 | 30 (0.192) | 26 |

The ProofNet# tails sit at the generator's cap: p90 ≈ 40,680 tokens in both
splits (observed max 40,819; `max_model_len` 40,960). 347's read is
mixed-only, so it reports 26 mixed theorems on the test bank; at the bank level
the same loaded rule solves 30 of 156, because four theorems pass all 16 loaded
attempts and carry no pass/fail pair. The 26-vs-30 gap is the mixed filter, not
a length-stop rule.

## Answer to

- **Attempts are long on every bank.** Even the shortest median here (2,206
  output tokens on miniF2F valid, ~10k at p90) is not "a few lines". The
  ProofNet# medians (5,878-6,738) are 1.8-3x the miniF2F medians, with
  means above 10,000.
- **The easy/hard split is real.** miniF2F pass@16 is 0.82-0.83 with 97-123
  mixed theorems; ProofNet# pass@16 is 0.18-0.19 with 26-27 mixed. The
  per-attempt searches (359's matched population is 210 theorem-prover rows
  over 139 distinct theorems on miniF2F) had a real mixed
  population to work with, and 347 already showed the pool feature
  transferring to the hard bank at the smaller scale.
- **Sparsity bites on the hard bank, where it matters.** 361's descriptive
  third bank is that hard bank (153 failures / 254 plants over 25 theorems),
  and 362's population is hard-true rows unsolved 16/16 plus audited-false
  rows: 362's verdict is priced on hard rows, while 361's primary read is on
  miniF2F and the hard bank is descriptive only, not a hard-bank verdict.

## What this does not say

A bank-level pass@16 does not make a signal usable: 359's trace is on the
easy bank's mixed set (+0.132 on the corrected alignment), and its transfer to
the hard bank is now read descriptively on 25 of the 26 mixed theorems
([386k](../386k-proofnet-mark/README.md)): +0.150 (+0.090, +0.206), an
interval that overlaps the miniF2F one, so no transfer or equivalence is
claimed. A sensitivity that adds every eligible pass after the first two
reaches +0.141 (+0.082, +0.201) over 26 theorems. The comparison is not under one
verification policy: the miniF2F bank used the 120 s policy, the two ProofNet#
banks the frozen 016 policy (016 showed the 120 s policy undercounts real
proofs). The 0.82-vs-0.18 gap is far larger than that difference, but the table
is not a uniform-verifier comparison. This audit is a difficulty header for
citing, not a verdict on any experiment.

## Compute

CPU only; no GPU reservation, no new generation, no new Lean verification, no
API use. `difficulty.py` reads the four saved banks once (12,768 generation
rows and 12,768 verify rows) and took **~15 s** wall on the login node. Storage
is this folder's `PLAN.md`, `difficulty.py`, `difficulty.json` and `README.md`.
