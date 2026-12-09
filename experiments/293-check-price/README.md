**At a fixed number of Lean checks the ordering is a free improvement: +71 rows and 39–64% less
measured verifier CPU; priced in measured CPU-seconds the same bill buys +133 to +166 rows instead of
+71, so a check count is not a price. The free prompt-length order alone gets +116 of that +166.**

# Experiment 293 (P): the check is a purchase — the 236/268 ranking priced in measured Lean CPU-s

- **Question.** 236 and 268 price a Lean check as **one count**. 254 measures instead a
  failure-dominated, tail-dominated bill (94% of the sealed bank's CPU-s on failed checks), and
  265/291 show most of the ordering's gain is a free prompt-length order. Does the ranking survive
  priced by each check's **own measured Lean CPU-s**, and does the check-count currency over- or
  under-state what it is worth?
- **Status.** Done. PLAN, module and `freeze.json` committed before the recorded run (re-frozen with the price-table pooling fix, still before it; dev_log.md);
  one analysis ([analysis.json](analysis.json)); `check_freeze.py` re-hashes the module, its
  six primitives and the 236/268 references, recomputes the six banks' row manifests from the raw
  files (so a post-freeze `cpu_seconds` edit shows), **and runs both records' own freeze checks**:
  OK. The pre-freeze scratch run in `dev_log.md` (`analysis.json.pilot`; since removed) matches the recorded gate, contrasts, frontier, solved, bill and failed-share blocks;
  only its RR pooled price row differs (earlier sum-over-orders variant).
  Post hoc and descriptive: the sealed split is already open (268, 291), so nothing here is a new
  confirmatory verdict.
- **Currency.** A check's price is its verify row's measured `cpu_seconds` under the frozen 016
  policy (`maxHeartbeats 400000`, 300 CPU-s backstop, 3600 s wall, 300 s silence); a row that never
  reached Lean costs 0 and still consumes a check (254). 4.1% of rows are untimed
  no-code rows (417/10,272 development, 426/10,304 sealed). No generation.
- **Populations and policies.** 236's three valid banks (642 rows / 398 statements) and 268's
  three sealed test banks (644 rows / 400 statements), with 236's attempt permutation, 200 seeded
  theorem orders and budget b = 0.5 (321 / 322 checks). Policies: `RR`, `S_len` (prompt characters
  ascending, 265), `RANK` (236's out-of-fold score; 268's `within` and `transfer` modes).
- **Gate.** With every check priced at 1 the replay reproduces 236's `primary.point` **71.42** and
  268's **71.31** in both modes to < 1e-6 (`analysis.json` `gate`) before any CPU number is read.

## Dominance at the frozen check budget

| population | policy | rows solved | measured bill (CPU-s) | CPU-s/check | CPU-s/solved | failed share of bill |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| development (321 checks) | RR | 174.58 | 3,408.9 | 10.62 | 19.53 | 76.4% |
| | S_len | 223.00 | 1,927.0 | 6.00 | 8.64 | 61.9% |
| | RANK | 246.00 | 1,225.1 | 3.82 | 4.98 | 26.0% |
| sealed, within (322 checks) | RR | 153.69 | 3,301.2 | 10.25 | 21.48 | 74.5% |
| | S_len | 210.00 | 1,799.0 | 5.59 | 8.57 | 54.9% |
| | RANK | 225.00 | 2,003.5 | 6.22 | 8.90 | 54.8% |
| sealed, transfer (322 checks) | RR | 153.69 | 3,301.2 | 10.25 | 21.48 | 74.5% |
| | S_len | 210.00 | 1,799.0 | 5.59 | 8.57 | 54.9% |
| | RANK | 225.00 | 1,949.7 | 6.06 | 8.67 | 52.2% |

Paired statement-clustered contrasts at b = 0.5 (one shared draw of the unique statements, 2,000
replicates; rows and CPU-s are measured on the same checked attempts):

| population | contrast | rows | measured CPU-s |
| --- | --- | --- | --- |
| development | **RANK − RR** | **+71.42** [+59.36, +83.32] | **−2,183.84** [−3,242.03, −1,293.18] (−64.1%) |
| | S_len − RR | +48.42 [+34.22, +61.75] | −1,481.90 [−2,482.26, −627.04] (−43.5%) |
| | RANK − S_len | +23.00 [+11.98, +35.00] | −701.94 [−1,597.88, −21.98] |
| sealed, within | **RANK − RR** | **+71.31** [+58.58, +84.03] | **−1,297.76** [−2,217.67, −679.06] (−39.3%) |
| | S_len − RR | +56.31 [+42.05, +68.96] | −1,502.24 [−2,293.95, −723.09] (−45.5%) |
| | RANK − S_len | +15.00 [+3.00, +29.00] | +204.47 [−784.45, +864.93] |
| sealed, transfer | **RANK − RR** | **+71.31** [+60.29, +85.29] | **−1,351.52** [−2,287.17, −783.35] (−40.9%) |
| | RANK − S_len | +15.00 [+5.00, +31.00] | +150.72 [−805.75, +698.80] |

The ordering is a **dominance** improvement in every population: more rows for a smaller bill, both
intervals excluding 0. The price is not uniform — 10.62 (development RR) against 3.82
(development RANK) CPU-s per check — and the model score's unique rows are cheaper than the length
order's on the development banks (−702 CPU-s for +23 rows) but not on the sealed ones (+204 / +151
CPU-s for +15 rows, intervals cross 0).

## The CPU-priced frontier (descriptive, point estimates over the 200 orders)

The budget is **f × RR's measured b = 0.5 bill** (3,408.9 development / 3,301.2 sealed CPU-s), split
over the banks by row share; checks are spent in the policy's order only while the remaining budget
covers the next check (strict stop):

| f | dev RR | dev S_len | dev RANK | sealed RR | sealed S_len | sealed RANK (within / transfer) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.25 | 49.8 | 152.0 | 198.0 | 39.0 | 133.0 | 149.0 / 170.0 |
| 0.5 | 87.8 | 220.0 | 287.0 | 74.1 | 185.0 | 208.0 / 217.0 |
| **1.0** | **174.5** | **290.0** | **340.0** | **140.4** | **248.0** | **275.0 / 273.0** |
| 2.0 | 321.5 | 350.0 | 365.0 | 265.0 | 286.0 | 309.0 / 310.0 |
| 4.0 | 389.6 | 393.0 | 397.0 | 351.4 | 352.0 | 357.0 / 357.0 |

At RR's bill the ordering buys +165.5 (dev RANK) / +134.6 (sealed within) / +132.6 (transfer)
rows against the +71.42 / +71.31 the check-count budget reports — **1.9–2.3× more**, because cheap
checks buy more checks: at f = 1.0 the ordering affords 449 (S_len) and 513 (RANK) development checks
against RR's 332, and 477 / 495 sealed against 380. A skip-and-continue probe at the same bills gives
+157 / +130 / +124 rows (**1.7–2.2×**), so 1.9–2.3× is an upper bound.
The free length order alone gets +115.5 (dev) and +107.6 (sealed) of those gains — 70% and 80%.

## Reading

**The check count is not a price.** At the frozen half-bank budget the ranking also cuts the verifier
bill by 39–64%, and because the bill is what the loop spends, a CPU-priced budget buys
1.9–2.3× the rows the check currency credits. Most of that value is the free prompt-length order; the
learned score's unique part is +15–23 rows, cheap on development and not detectably cheaper sealed.

## What this does not say

- Not a deployment: no wall-clock contention, queueing or generation cost; `cpu_seconds` is measured
  CPU time, not latency, from one host under one frozen policy assumed deterministic (254).
- Not a new signal: the price correlates with the prompt by construction (longer prompts write longer
  candidates that compile longer), which is a **price** fact, not evidence for a new difficulty
  feature; the 2026-11-16 direction on difficulty-based allocation is untouched.
- 236's k = 0 permutation attaches costs to attempts, so a second permutation re-draws the
  first-check price (not run).
- The frontier uses a strict stop at the first unaffordable check; with the budget split by row share,
  extra budget can be stranded in a bank whose next check is expensive: at f = 1.0 sealed RR affords
  380 checks but solves 140.4 rows, **below** its 153.7 at b = 0.5. Part of the CPU-priced contrast is
  therefore RR's strict-stop penalty, not cheaper checks; the frontier is a point estimate without an
  interval.
- The sealed split is open; this record changes no verdict of 224, 236, 254, 268 or 291 and is
  not a confirmatory test.

## Compute

CPU only, on `login-1`: **wall 237.4 s, process CPU 51.1 s, peak RSS 124 MB**; no GPU, no Lean,
no LLM, no API. Data: the banks' saved generation/verification rows (1,286 verify files, `cpu_seconds`
only) and 236/268's pinned feature caches. The recorded run had a warm cache; during a host
I/O stall the same cold load took 551 s (development) + 1,248 s (sealed), recorded in
dev_log.md, not counted as analysis time.

## Next

- If a contended host is the deployment target, repeat the price with wall seconds, not CPU seconds
  (the queueing cost 254/224 do not measure).
