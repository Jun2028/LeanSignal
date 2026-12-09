# 346: do the two levels compose? Allocation by the theorem, selection by the pool

Frozen before the sealed read. Module
`leansignal/analysis/two_level.py`. One sealed read, no subgroup, no re-read, no tuning.

## Question

Two levers are separately established on the sealed miniF2F-test banks:

- **Where to spend a Lean check.** The theorem-level prompt score orders theorems so that, with
  fewer checks than theorems, the checked half solves far more than round-robin: +71.31 of 644
  sealed rows at half a check per theorem (268, reproducing 236).
- **Which attempt to keep.** Once the 16-sample pool is complete, keeping the proof text that
  agrees most with its siblings ranks the passing attempt (AUROC 0.623/0.669) and solves more
  mixed theorems than a uniform pick (+5.3 pp Goedel, not confirmed; +10.7 pp DeepSeek, confirmed;
  340), at eight samples it captures the gain (341), and it replicates on sealed Lean Workbook

The loop can use both. **Do they compose?** At half a check per theorem, does the pool vote add
solved theorems *on top of* the score's allocation, and does the allocation add *on top of* the
vote? If they are substitutes, the second lever should be described as a repair for the checks the
first lever cannot avoid spending, not as an independent gain.

## Design (2 x 2, frozen)

Population: the two sealed miniF2F-test banks of 340 — Goedel-ProVer-V2-8B (`002-rollouts-v2`,
244 theorems) and DeepSeek-ProVer-V2-7B (`054-second-prover-test`, 244 theorems); 16 saved
attempts each; all theorems, not only mixed. The vote uses 340/144's loaded-attempt population
(`finish_reason == stop`, restorable code whose sha256 equals the verifier row's `code_sha256`);
attempts outside it cannot pass and sort last.

- **Allocation.** `RR` = verifier-only round-robin over 200 seeded theorem orders (the
  exchangeable baseline of 236/268). `RANK` = descending prompt score, ties by bank row.
  Primary score: **transfer**, 268's mode B fitted on the valid counterpart bank; no sealed
  label enters the fit. Secondary: 268's within-bank out-of-fold score (a predictiveness read,
  not a deployment estimate).
- **Attempt order inside a theorem.** `SEQ` = 236's frozen per-theorem attempt permutation
  (`ca.attempt_permutation(..., k=0)`), the order the 268 RANK cell used. `VOTE` = descending
  `text5`, the mean Jaccard of the attempt proof body's 5-word shingles with its loaded siblings
  (340's label-free feature), ties by sample id, unloaded attempts last.
- **Budget.** `b ∈ {0.1, 0.25, 0.5, 0.75, 1}` checks per theorem; primary **b = 0.5** (half the
  bank checkable once, 236/268's primary). Every budget is at most one check per theorem, so a
  policy's solved count at `B = round(b n)` is the pass of its chosen attempt over the first `B`
  theorems of its order; no within-theorem repeat is priced here.
- **Currency.** One check = one saved attempt compiled. The pool is treated as in hand (the
  currency is Lean checks, as in 236/268); the generation price of the pool is 341's result,
  not this record's. No new generation, Lean, GPU or API work.
- **Estimand.** `C = RANK+VOTE − RANK+SEQ` (selection on top of allocation), `A' = RANK+VOTE −
  RR+VOTE` (allocation on top of selection), `S = RR+VOTE − RR+SEQ` (selection alone),
  `I = C − S` (interaction), `T = RANK+VOTE − RR+SEQ` (the composed loop vs the plain
  round-robin). Pooled over both banks; a theorem/statement-clustered paired bootstrap (2,000
  replicates, one shared draw of the 244 unique statement names) supplies the intervals.

## Reading

Primary `C` at `b = 0.5`, pooled:

- **COMPOSES** iff `C > 0` with a 95% lower bound above zero **and** `A' > 0` with a 95% lower
  bound above zero. The abstract may then say the two levers add: order the theorems, then keep
  the pool's most-agreeing attempt.
- **PARTIAL** iff exactly one of those lower bounds is above zero. Report which lever adds to
  which and scope the composed-loop claim to it.
- **NOT DETECTED** otherwise. This closes nothing: the record reports `C` with its MDE, the
  interaction, and the per-budget curve, and names the composition question open at the tested
  power.

Secondary and descriptive: `A'`, `S`, `I`, `T` at the primary and at every budget; the same
contrasts under the within-bank score; per-bank tables. `S` is expected to be positive where
340's policy leg is (DeepSeek) and small on Goedel; `I < 0` would mean the levers are
substitutes, `I > 0` that allocation enriches the set where the vote can act.

## What the read cannot say

- It cannot attribute the pool's gain to generation: the vote is selection over already-generated
  attempts, and its samples are a sunk cost here.
- It cannot generalise beyond the two miniF2F-test banks and their provers; the Lean Workbook
  replication is selection alone, not composition.
- It is a re-analysis of sealed banks already read by 340/341, not an independent confirmation
  of the vote's value; the new object is the composition term.
- A positive `C` is not a deployment policy: it prices a check, not a GPU-second, and the
  score/attempt rule is fitted on a sibling distribution (268 transfer).

## Commands

```
python3 -m leansignal.analysis.two_level self-test
python3 -m leansignal.analysis.two_level build-orders --split valid --out <orders-valid.json>
python3 -m leansignal.analysis.two_level analyse --split valid --score-mode within \
    --orders <orders-valid.json> --out experiments/346-two-level-loop/dev.json # development
python3 -m leansignal.analysis.two_level freeze --split test --orders <orders-test.json> \
    --out experiments/346-two-level-loop/freeze.json
python3 -m leansignal.analysis.two_level analyse --split test --freeze \
    experiments/346-two-level-loop/freeze.json --orders <orders-test.json> \
    --out experiments/346-two-level-loop/analysis.json # one sealed read
```

## Compute

CPU only: order building is the expensive step (~1.3 s/theorem, both banks); the replay and the
2,000-replicate bootstrap are seconds. No GPU, Lean, generation or model call; the feature npz
caches are copied from 268's accelerator and re-validated by the pinned extraction hash.
