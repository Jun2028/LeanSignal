# Experiment 325 (W): the check's wall-clock price — does 293's CPU re-pricing survive in seconds?

Status: **frozen** by the commit that adds this file, `wall_price.py`, the probe sample and
`freeze.json`, before the recorded wall-priced run of `wall_price.py run`. Record 325. Post hoc and
descriptive: the sealed split is already open (268, 291, 293), so this record states measured
contrasts and carries no new confirmatory gate.

## What was read before this plan

- 293's PLAN, README, `analysis.json`, `freeze.json` and `check_price.py` (the replay and its six
  primitives), and 236's / 268's frozen references they reuse; 254's per-check policy (400,000
  heartbeats, 300 CPU-s, 3,600 s wall, 300 s silence).
- The six banks' saved verify rows: every row carries both `cpu_seconds` and `wall_seconds`
  (`run_lean`'s own timer, started when the Lean slot is held). **A pre-freeze scratch reading of
  the per-row `wall_seconds / cpu_seconds` ratio was made and is disclosed in
  dev_log.md**: it computed the ratio distribution and totals only, no policy replay,
  no contrast, no frontier. The frozen readings below were not computed before this freeze.

## Question

293 prices a Lean check by its **measured CPU-seconds** and finds the 236/268 ranking saves
39–64% of the verifier bill and buys 1.9–2.3× the rows at a matched bill. But the deployed currency
is not CPU-seconds: a check occupies one of the host's Lean slots for its **wall** time, so a fleet
of `w` slots turns wall seconds into throughput. Does the ranking's advantage survive when every
check is priced by its measured wall seconds, and what is the conversion between the two prices?

## Populations, policies and budgets (frozen; 293's own)

- **Development**: 236's three valid banks — Goedel miniF2F-valid 244, Goedel ProofNet#-valid 154,
  DeepSeek miniF2F-valid 244 — 642 rows, 398 unique statements, 321 checks at b = 0.5.
- **Sealed**: 268's three sealed test banks — 244 + 156 + 244 = 644 rows, 400 statements, 322
  checks, both score modes (`within`, `transfer`). Already open; descriptive only.
- 236's within-theorem attempt permutation (k = 0), 200 seeded theorem orders, budgets
  {0.1, 0.25, 0.5, 0.75, 1.0, 2.0, 4.0}, primary b = 0.5, policies `RR`, `S_len` (265's
  parameter-free prompt-length order) and `RANK` (236's out-of-fold prompt-state score).
- **CPU price**: the verify row's `cpu_seconds` (293's price).
- **Wall price**: the same row's `wall_seconds` under the frozen 016 policy — the check's own
  slot-held wall time as the production batch measured it. The timer starts when the slot is held,
  so the wait **for** a slot is not in the price; the batch logs and the probe measure that
  separately. A row that never reached Lean costs 0 and still consumes a check (254).
- Every number is 293's replay with `Cp` replaced by the wall-price matrix. Nothing is regenerated:
  no generation, no Lean, no GPU, no API for the recorded analysis.

## Frozen readings

1. **Gate (hard).** With every check priced at 1 the replay must reproduce 236's
   `primary.point` **71.42** and 268's **71.31** in both modes to < 1e-6 before any wall number is
   written (293's gate, rerun here). The CPU-priced population numbers are then read from 293's
   frozen `analysis.json`, not recomputed.
2. **Conversion.** On every timed row of the six banks: the per-check `wall_seconds / cpu_seconds`
   distribution (median, p10/p90/p99), the total wall/CPU ratio, the same by saved-CPU decile and by
   outcome, the failed checks' share of the wall bill, and the number of rows whose wall exceeds 5×
   CPU. The six runs' non-empty verify batch logs give the fleet's effective parallelism
   (`children_cpu_seconds / wall_seconds` at `workers = 6`).
3. **Wall-priced dominance at b = 0.5.** With every check priced at its measured wall seconds:
   solved rows and wall bill for `RR` / `S_len` / `RANK`, and the paired statement-clustered
   contrasts `RANK − RR`, `S_len − RR`, `RANK − S_len` in both currencies, 2,000 replicates. The wall
   replay uses 293's bootstrap seed, so the two currencies share the same statement draws.
4. **Wall-priced frontier.** Solved rows at `f × RR`'s measured wall bill, f ∈ {0.25, 0.5, 1, 2, 4},
   split over the banks by row share with the strict stop (293's rule), against 293's CPU-priced
   frontier.
5. **Probe (control).** A frozen, stratified sample of **36** dev-bank checks (12 per bank; 4 from
   each saved-CPU tercile of that bank) is re-verified on `login-2`) at `--workers 1` and
   `--workers 6` with a freshly staged Lean 4.9/Mathlib cache, under 254's policy. Readings: the
   per-check wall/CPU ratio per arm, the enqueue→slot wait per arm, the fleet's
   `children CPU / wall` per arm, and verdict agreement with the bank's saved row. The probe is a
   validity/control reading on a second day and concurrency arm, not a new confirmatory test; a
   check whose verdict disagrees is reported and excluded from the ratio summary only.

## Decision rule and reading

Descriptive, no confirmatory gate. The record says whether the wall-priced contrasts keep the sign
and whether their intervals exclude 0, states the measured wall/CPU conversion, and states whether
the CPU-priced paper sentence ("measured verifier CPU", 39–64% less bill, 1.9–2.3× rows) is the same
statement in wall seconds up to that conversion. It edits no paper text.

## What this cannot say

- Not a deployment loop: no GPU generation, no simultaneous Lean+generation contention, one host,
  one day for the probe, two dates for the bank rows.
- The wall prices are the production batches' measured times under their own host load; they are
  not a controlled latency benchmark (the probe is the controlled part, and it is small).
- The strict-stop frontier is a point estimate without an interval (293's limitation), and the
  sealed split is open.
- No new verdict: this changes no result of 224, 236, 254, 268, 291 or 293.
