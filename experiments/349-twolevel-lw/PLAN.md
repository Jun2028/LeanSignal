# 349: does the composed loop hold on a third bank? The 2x2 on sealed Lean Workbook

**Pre-registered 2026-11-25, frozen before any verdict of this bank is joined to an
order.** Strategy's Bet 2 names the next read: "the composed loop at eight samples,
on a non-miniF2F bank." 346 measured the composition (ordering theorems, then
keeping the pool's agreeing proof) on the two sealed miniF2F-test banks at 16
samples, and 344 measured the pool vote alone on the sealed Lean Workbook bank at
8 samples. This read runs 346's 2x2 once on Lean Workbook: 448 theorems x 8
samples, the practical pool size 341 prices. It answers whether the loop's two
levers compose off the miniF2F family.

## Why

346's allocation lever was the fitted prompt-state score (transfer 268 mode B).
That scorer is a model forward pass plus a fit — deployable only within a bank
family that has its own valid counterpart. The free competitor (291) is
`prompt_chars` ascending: the length of the prompt the model read, observable
before generation, no fitted parameter, which buys 79% of the sealed allocation
gain. This read swaps 346's scored allocation for that free order and asks the
same composition question on a third bank, at the pool size the project would
actually deploy. If the pool adds on top of the free order here, the loop rule
"order by prompt length, keep the agreeing proof" is fully label-free, and the
paper's loop sentence stops being miniF2F-bound at 16 samples. If it does not,
the composition claim is bounded to the two miniF2F banks and the paper must say
so.

## Population

The sealed half of the 129 Lean Workbook bank (`bank.json` split `test`):
**448 theorems x 8 samples**, the same rows 344 reads. Attempt population is
144's (`finish_reason == "stop"`, restorable code, sha256 equal to the verifier
row's `code_sha256`); an unloaded attempt cannot pass and sorts last in the vote.
All 448 theorems enter; the never/always/mixed split and the budget census are
reported, not filtered. Design counts (pilot, plumbing only): 3584 verify rows,
131 length stops, 0 code-hash mismatches, never/always/mixed = 305/58/85 — the
85 mixed theorems 130/344 report.

## Design (2 x 2, one sealed read)

- **Allocation.** `RR` = verifier-only round-robin over 200 seeded theorem orders
  (the exchangeable baseline of 236/268). `LEN` = ascending `prompt_chars`,
  ties by `bank.json` row order — 291's `S_len`. `prompt` here is the shipped
  generation prompt (`bank.json` row field `prompt`); its length differs from
  the statement (`lean4_code`) length by a constant 341 chars across all 448
  rows, so the order is the statement-length order up to a constant.
- **Attempt order inside a theorem.** `SEQ` = the frozen permutation family of
  236 (`seed_int('check-attempt', bank, theorem, k=0)`), at this bank's pool
  size 8, the order 268's RANK cell used. `VOTE` = descending `text5`, the
  mean Jaccard of the attempt proof body's 5-word shingles with its loaded
  siblings (340's label-free feature, `ac.shingles`); ties by sample id;
  unloaded attempts last (same rule as 346's `build_orders`).
- **Budget** `b = 0.5` checks per theorem (224 checks over 448 theorems),
  primary; sweep 0.1, 0.25, 0.5, 0.75, 1.0 as in 346. At most one check per
  theorem, so a policy's solved count is the pass of its chosen attempt over
  the first B theorems of its order.
- **Currency** one check = one saved attempt compiled. The pool is treated as in
  hand; its generation price is 341's result, not this one.

## Reads and decision rules

Frozen, mirroring 346's statistics (2,000 paired bootstrap replicates,
theorem-level resampling of the 448 rows — the statements are unique within this
bank, so there is no cross-bank clustering to keep; per replicate each policy is
replayed over the resampled rows at its own budget `round(b * n_rows)`):

- **Primary — C = LEN+VOTE − LEN+SEQ**: the pool adds on top of the allocation.
- **Secondary — A' = LEN+VOTE − RR+VOTE** (allocation adds on top of the vote),
  S = RR+VOTE − RR+SEQ (the pool alone), A = LEN+SEQ − RR+SEQ,
  T = LEN+VOTE − RR+SEQ, and the interaction I = C − S.
- **Verdict: COMPOSES iff C's 95% lower bound > 0 and A''s > 0** (the same rule
  346 froze); PARTIAL iff exactly one; NOT DETECTED otherwise. Every contrast
  reports its point, 95% percentile interval and MDE (2.801585 x bootstrap sd);
  a null keeps its MDE and closes nothing.
- At 85 mixed theorems the policy intervals are expected to be wide (the 344
  interval spanned 1.5-16.5 pp for the vote alone): this read is powered to
  confirm a large composition term and to bound the rest, not to resolve small
  ones. No subgroup, no second run, no tuning.

## Gates (run before the verdict is written; a failure stops the read)

1. **Population gate.** 448 theorems, 3584 verify rows, 0 code-hash mismatches,
   never/always/mixed = 305/58/85.
2. **Reproduction gate.** Flipping to 344's mixed-only read: the top-of-VOTE
   pick solves exactly **52** of the 85 mixed theorems against expected 44.3 —
   344's frozen policy numbers, replayed through this module's matrices. A
   mismatch means the vote implementation diverged; the read does not proceed.

## What it cannot say

- One prover (Goedel-ProVer-V2-8B), one bank family (Lean Workbook Plus), one
  pool size (8). A difference from 346 can be a pool-size effect.
- The allocation is the free length order, not the fitted prompt score, so this
  read cannot price the score's unique +15 (+3 to +29) on this bank; it prices
  the deployable variant.
- The pool's gain here can still be shared idioms rather than correct reasoning
  (344's caveat); the bank has no clean-subgroup control.

## Frozen files and commands

- Module: `leansignal/analysis/two_level_lw.py` (self-test registered in
  `tests/test_self_tests.py`).
- Orders (label-free, built before the freeze): `vote-orders.json`
  (`build-orders`, reads generations and verifier code hashes only) and
  `length-order.json` (`build-length`, reads `bank.json` prompts only).
- Freeze: `freeze.json` — this module, this plan, the helper modules it imports
  (`attempt_consensus`, `check_allocation`, `harness.rollouts`), the bank
  manifest and protocol, a digest over every `gen/test` and `verify/test` file
  read, and the two orders files, all hashed before any outcome is joined.
- Commands (CPU only; no GPU, Lean, API, generation or model call):
  `python3 -m leansignal.analysis.two_level_lw pilot`
  `python3 -m leansignal.analysis.two_level_lw build-orders --out experiments/349-twolevel-lw/vote-orders.json`
  `python3 -m leansignal.analysis.two_level_lw build-length --out experiments/349-twolevel-lw/length-order.json`
  `python3 -m leansignal.analysis.two_level_lw freeze --out experiments/349-twolevel-lw/freeze.json`
  `python3 -m leansignal.analysis.two_level_lw analyse --freeze experiments/349-twolevel-lw/freeze.json --orders experiments/349-twolevel-lw/vote-orders.json --length experiments/349-twolevel-lw/length-order.json --out experiments/349-twolevel-lw/analysis.json`
- The bank tree is read-only under
  `data/129-lean-workbook/bank/`.
