# 346: do the two levels compose? Allocation by the theorem, selection by the pool

**They compose.** On the sealed miniF2F-test banks, at **half a Lean check per theorem**, ordering
theorems by the prompt score and checking the pool's most-agreeing attempt solves **113 of 244**
Goedel theorems and **109 of 244** DeepSeek theorems out of the **122 checks** each bank can spend.
Round-robin plus the first attempt solves **74.9** and **69.6**. The allocation level and the pool
level each add, and the composition is additive within noise: the pool adds **+14.0** solved
theorems on top of the allocation (95% +3.0 to +24.0), the allocation adds **+66.6** on top of the
vote (+56.0 to +77.6), and the interaction is **+3.1 (-6.0 to +11.1)**.

**Number note.** A sibling record, [346-pool-stopping](../346-pool-stopping/README.md), shares the number 346: it was opened four minutes before this record and merged after it, and both numbers stand because each record's freeze pins its own path. The two records are unrelated (the stopping rule, not the composition).

## The question

Two levers are separately established. The theorem-level prompt state orders which theorems get a
check, worth +71.31 of 644 sealed rows at half a check per theorem (268, after 236). The
completed 16-attempt pool's proof-text agreement ranks which attempt passes (340, AUROC
0.623/0.669; +10.7 pp DeepSeek confirmed, +5.3 Goedel not), eight samples capture the gain (341),
and it replicates on sealed Lean Workbook. **Does a loop that uses both get both, or do the
levers compete for the same check?**

## Design (frozen before the sealed read)

[PLAN.md](PLAN.md); one sealed read; [freeze.json](freeze.json) pins the module, the plan, the
helper modules, both banks (490 files each: manifest, protocol, every `gen/test` and `verify/test`
file) and the vote-order file, all hashed before any outcome was joined.

2 x 2 on the two sealed miniF2F-test banks of 340 (244 theorems x 16 attempts each):

- **Allocation** `RR` = verifier-only round-robin over 200 seeded theorem orders; `RANK` =
  descending prompt score, the **transfer** score of 268 (fitted on the valid counterpart bank;
  no sealed label enters the fit).
- **Attempt order** `SEQ` = 236's frozen per-theorem attempt permutation (the order 268's RANK
  cell used); `VOTE` = descending `text5`, the mean Jaccard of the proof body's 5-word shingles
  with the theorem's loaded siblings (340's label-free feature).
- **Budget** `b = 0.5` checks per theorem (122 checks per bank, half the bank once); every budget
  in the sweep is at most one check per theorem, so a policy's solved count is the pass of its
  chosen attempt over the first `B` theorems of its order.
- **Currency** one check = one saved attempt compiled. The pool is treated as in hand; its
  generation price is 341's result, not this one.

## Frozen result (b = 0.5)

| sealed bank | RR+SEQ | RR+VOTE | RANK+SEQ | RANK+VOTE | C | S |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Goedel miniF2F-test (244, 122 checks) | 74.9 | 79.3 | 109.0 | **113.0** | +4.0 | +4.4 |
| DeepSeek miniF2F-test (244, 122 checks) | 69.6 | 76.1 | 99.0 | **109.0** | +10.0 | +6.5 |
| pooled | 144.5 | 155.4 | 208.0 | **222.0** | **+14.0 (3.0, 24.0)** | **+10.9 (2.8, 19.5)** |

`C = RANK+VOTE - RANK+SEQ` (the pool on top of the allocation), `S = RR+VOTE - RR+SEQ` (the pool
alone). Pooled contrasts, statement-clustered paired bootstrap (2,000 replicates, one shared draw
of the 244 unique statement names; the two banks share all 244 statements):

| contrast | point | 95% | MDE (80%) |
| --- | ---: | --- | ---: |
| **C, pool on top of allocation** | **+14.0** | **+3.0 to +24.0** | 15.3 |
| **A', allocation on top of pool** | **+66.6** | **+56.0 to +77.6** | 15.1 |
| S, pool alone | +10.9 | +2.8 to +19.5 | 11.9 |
| A, allocation alone | +63.5 | +53.4 to +75.2 | 15.9 |
| T, composed loop vs RR+SEQ | +77.5 | +66.4 to +89.7 | 16.8 |
| I, interaction (C - S) | +3.1 | -6.0 to +11.1 | — |

**Verdict: COMPOSES.** The frozen rule required C's lower bound above zero *and* A's lower bound
above zero; both hold. The interaction is not resolved (-6.0 to +11.1), so the record claims the
two levers **add**, not that they amplify each other. The b-sweep is in
[analysis.json](analysis.json) `contrasts` (0.1, 0.25, 0.5, 0.75, 1); at b = 1 the allocation arm
is structurally inert (every theorem gets one check) and the read reduces to 340.

**Population note.** The vote is over loaded attempts, and this record's mixed count uses all 16
bank samples: two Goedel theorems (`mathd_algebra_113`, `mathd_numbertheory_127`) have 15 loaded
attempts that all pass and one truncated sample, so they count as mixed here (123) while 340's
loaded-attempt rule reads them as all-pass (121). At b = 1 the VOTE cell is therefore 82 of 123
where 340 reads 80 of 121: the two extra are exactly those theorems, not a replay discrepancy.
The composition contrast uses the same all-theorem population in both arms, and the vote's first
choice cannot be a truncated sample (it sorts last), which is part of why a vote-chosen check is
worth more than a permutation-chosen one.

## What it changes

- **The loop has a measured policy.** Order theorems by the prompt state; for each theorem in that
  order, generate the pool and check the most-agreeing attempt. At half a check per theorem this
  solves 222 of the 244 checks spent across the two banks, against 144.5 for round-robin + the
  first attempt, at the same number of checks. It is a selection-and-allocation rule, not a
  generation rule: it changes where checks go and which finished proof is kept.
- **The pattern's two levels are not redundant.** C is positive while the interaction is not
  resolved: the pool's gain on the allocated set is about its gain on a random set. A critic can
  no longer say the two halves are the same finding at two granularities.
- **The talk's one table** is the 2 x 2 above; the one-sentence loop is "order the theorems, then
  keep the proof that agrees with its siblings".

## Development read (valid banks, before the freeze)

The same 2 x 2 on the two valid banks with the within-bank score ([dev.json](dev.json)) gives
C = +4.0 (-1.0, +10.0), A' = +58.5, S = +11.0, I = -7.0 (-12.9, -0.8): there the composition term
was **not detected** and the interaction was negative. The sealed read does not reproduce the
substitution. Two differences are visible: the valid banks are saturated (105 and 100
always-solved of 244, so RANK+SEQ already solves 118/115 of its 122 checks, while the sealed banks
have 76/85 always-solved), and the sealed primary uses the transfer score rather than the valid
out-of-fold score. The dev read selected no head, budget or subgroup; it is reported because it is
the reason the sealed read was run and because it shows the composition term is bank- and
score-dependent, not a mechanical consequence of the replay.

## What this cannot say

- **The pool is a sunk cost here.** The read prices checks, not GPU-seconds; the generation price
  of the 16-sample pool is 341's (eight samples + one check capture the selection gain). Whether
  the **composed** loop keeps its gain at eight samples is the next read, not this one.
- **Two provers, one benchmark family.** The banks are miniF2F-test; the Lean Workbook replication
 tests selection alone, not composition.
- **A re-analysis, not an independent confirmation of the vote.** The banks were read by 340/341;
  the new object is the composition term and its interval. The score is 268's transfer mode, so a
  deployment needs a labelled sibling distribution.
- **Not a deployment estimate.** A check's cost varies by theorem and host; the read spends
  checks, not CPU-seconds.

## Files

| File | Role |
| --- | --- |
| [PLAN.md](PLAN.md) | Frozen design, reading and decision rule. |
| [freeze.json](freeze.json) | Hashes of the module, plan, helpers, both banks and the orders file. |
| [analysis.json](analysis.json) | The one sealed read: 2 x 2 cells, contrasts, bootstrap, decision. |
| [dev.json](dev.json) | The valid-bank development read. |
| [orders-test.json](orders-test.json), [orders-valid.json](orders-valid.json) | Label-free vote order per theorem (sample ids), built by `build-orders` from the generations and verifier code hashes. |
| dev_log.md | Development and sealed-read log. |

## Compute

CPU only, single core: order building ~10 s per bank; the sealed read **27.4 s wall, 26.5 s CPU**,
108.5 MB peak RSS (the freeze check re-hashes 980 bank files). No GPU, Lean, API, generation or
model call. The four feature accelerators (npz, 2.2 MB each) were copied from 268's cache after
their pinned extraction-hash checks; the bank and verifier files are the frozen 340 population.
