# Experiment 293 (P): the check is a purchase — the 236/268 ranking priced in measured Lean CPU-s

Status: **frozen** by the commit that adds this file, `freeze.json` and
`leansignal/analysis/check_price.py`, before the analysis recorded in
[analysis.json](analysis.json) was written into the record. Record 293. Post hoc and descriptive: the
sealed test split was already opened by 268 and re-read by 291, so this record states measured
contrasts and does not carry a new confirmatory gate.

## What was read before this plan

- 236's frozen plan, record, `analysis.json` and replay code (`leansignal/analysis/check_allocation.py`);
  268's the same (`sealed_ranking.py`); 265's `S_len` policy and its recorded values
  (`allocation_currency.py`); 291's sealed length baseline; 254's
  per-check CPU cap and `bill()` convention (`check_budget.py`); 224's `spend` and CPU-matched replay.
- The banks' verify rows: the `cpu_seconds` field exists on every row that reached Lean; a row that
  never reached Lean carries no code hash and no timing. Label-free counts only. The design and the
  frozen readings are the text of record 293, written before any CPU-priced number existed. A scratch
  run of the pre-freeze module (~08:41) did compute contrasts: its JSON was committed as
  `analysis.json.pilot` and removed after the price-table fix. Its gate, anchors,
  contrasts, frontier, solved and bill blocks are identical to the recorded run; only the RR row of
  its pooled price table is the earlier sum-over-orders variant. The pilot is disclosed so the
  pre-registration claim can be read against the actual commit history.

## Question

236 and 268 price a Lean check as **one count**. The verifier's own cost is not uniform: 254
measures a failure-dominated, tail-dominated bill (94% of the sealed bank's CPU-s on checks that
fail; the top decile is 48–53% of it), and 265/291 show most of the ordering's gain is a free
prompt-length order (68% development, 79% sealed). Does the ranking survive when each check is
priced by **its own measured Lean CPU-s**?

## Populations, prices and policies (frozen; 236's and 268's own)

- **Development**: the three valid banks of 236 (Goedel miniF2F-valid 244, Goedel ProofNet#-valid
  154, DeepSeek miniF2F-valid 244) = 642 rows, 398 unique statements.
- **Sealed**: the three sealed test banks of 268 (244 + 156 + 244) = 644 rows, 400 unique
  statements, both score modes (`within`, `transfer`).
- **Price of a check**: the bank verify row's measured `cpu_seconds` under the frozen 016 policy
  (`maxHeartbeats 400000`, 300 CPU-s backstop, 3600 s wall, 300 s silence). A row that never reached
  Lean costs 0 and still consumes a check (254's convention). Costs are deterministic — one host's
  measurements, never re-run here — and 417/10,272 development rows and 426/10,304 sealed rows
  (4.1%) are untimed no-code rows, all recorded as price 0.
- **Policies**: `RR` (the 200 seeded theorem orders of 236), `S_len` (prompt characters ascending,
  265's parameter-free order), `RANK` (236's out-of-fold prompt-state score; 268's two sealed
  score modes). The attempt permutation, theorem order seed and budgets are 236's exactly.
- **Budgets**: the frozen check budget b = 0.5 (321 development / 322 sealed checks; every bank
  `round(b * n_bank)`). The CPU unit is the **measured bill** of the checks a policy performs at
  that budget; the CPU-priced frontier then sets the budget equal to f × RR's bill, f ∈
  {0.25, 0.5, 1, 2, 4}, split over the banks by row share.

## Frozen readings

1. **Gate (hard).** With every check priced at 1, this module's own replay must reproduce 236's
   `primary.point` +71.42 and 268's `within`/`transfer` +71.31 to < 1e-6 before any CPU number is
   written. A mismatch stops the run.
2. **Dominance at b = 0.5** (the primary): for `RANK − RR` and `S_len − RR`, the paired
   statement-clustered 95% interval of (i) solved rows (the 236/268 anchor) and (ii) measured CPU-s.
   One shared draw of the unique statements per replicate (the two miniF2F banks share every name),
   2,000 replicates, budget scaled to the replicate's row count.
3. **The score's unique part**: `RANK − S_len` in rows and in CPU-s, same interval.
4. **Efficiency**: measured CPU-s per solved row for each policy at b = 0.5.
5. **Frontier** (descriptive, point estimates over the 200 orders): solved rows and checks afforded
   when the budget is f × RR's bill.
6. **Reading.** No gate. Positive statements are: an ordering **dominates** at the frozen check
   budget if it solves more rows (interval excludes 0) while its bill interval lies below 0; the
   check-count currency **misprices** the loop if the CPU-priced frontier at 1× RR's bill differs
   from the check-budget ordering by more than the check unit can express. Everything else is
   reported as measured, including nulls.

## What this cannot say

- It is a re-pricing of saved rows, not a deployment: no wall-clock contention, no queueing, no
  generation cost; the price is one host's measurement under one policy.
- The price is correlated with the signal by construction (longer prompts generate longer candidates
  and longer Lean runs), so "cheap-first pays" must be reported as a **price** fact, not as a new
  difficulty signal. The paper's 2026-11-16 direction ("avoid difficulty-based compute allocation")
  still governs what may enter the abstract; this record only measures what a check costs.
- The sealed banks are already open; nothing here changes 236's, 268's, 254's or 224's verdicts.

## Compute

CPU only. 236/268's pinned feature caches and the banks' saved rows; no GPU, no Lean, no
generation, no API. The 2,000-replicate bootstrap is the only cost; the record's Compute section
reports the measured wall and CPU seconds.

## Deliverable

`experiments/293-check-price/` (this plan, `freeze.json`, one `analysis.json`, a README with line-1
verdict, Compute and Next), module `leansignal/analysis/check_price.py` with a registered self-test.
No paper text is edited here.
