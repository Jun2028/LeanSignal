**While a check holds its Lean slot the wall price is 1.06× its CPU price, and the ranking's saving
survives in wall seconds: a wall-priced bill buys the same 1.8–2.3× rows. But on a shared host the
elapsed bill is dominated by waiting for the six host-wide slots — the same six-worker batches
achieved 0.6–5.1× effective parallelism, 2.7× pooled — so CPU is the stable currency and wall is not.**

# Experiment 325 (W): the check's wall-clock price — does 293's CPU re-pricing survive in seconds?

- **Question.** 293 prices a Lean check by measured **CPU**-seconds: at the frozen b = 0.5 budget
  the 236/268 ranking solves +71.42 development rows for 64.1% less CPU (sealed +71.31 for 39.3%).
  A deployed check occupies one of six host Lean slots: does the ranking survive when every check
  is priced by its `wall_seconds`?
- **Status.** Done. PLAN, module, probe and 36-check sample frozen; two pre-recorded-run
  amendments fix bugs the first analysis attempts exposed
  (dev_log.md). Probe recorded on `login-2` at the freeze commit (36/36 verdicts
  agree, both arms; an earlier complete run is the pilot); [analysis.json](analysis.json)
  holds the recorded analysis ([probe.json](probe.json) its raw timings). Post hoc: the sealed split
  is open (268, 291, 293), so no new confirmatory gate.
- **Prices and populations.** **CPU** = the bank verify row's `cpu_seconds` (293's price); **Wall** =
  the same row's `wall_seconds` under 016, `run_lean`'s own timer starting when the Lean slot is held:
  in-slot stalls but **not** the wait *for* a slot. A row that never reached Lean costs 0 and still
  consumes a check (254). 19,733 of 20,576 attempts carry both timings; 843 (4.1%) are untimed
  no-code rows. 293's populations exactly: 236's three valid banks (642 rows / 398 statements, 321
  checks at b = 0.5) and 268's three sealed banks (644 / 400, 322 checks, `within` and `transfer`),
  with 236's permutation, 200 seeded orders and `RR` / `S_len` / `RANK`. Every number is 293's
  replay with `Cp` replaced by the wall-price matrix; no generation, Lean, GPU or API.
- **Gate.** Priced at 1, the replay reproduces 236's `primary.point` **71.42** and 268's **71.31**
  in both modes to < 1e-6 (`gate` in [analysis.json](analysis.json)).

## The conversion: wall seconds against CPU seconds

On all 19,733 timed rows of the six banks (not only the checks a policy selects):

| wall / CPU | n | p10 | median | p90 | p99 | mean | total bills |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| all timed rows | 19,733 | 1.012 | **1.058** | 1.088 | 2.574 | 1.088 | 210,960 wall-s / 198,834 CPU-s = **1.061** |

The ratio falls monotonically with the check's price — a fixed per-process cost dominates the cheap
checks. Verified checks read 1.066 and failed ones 1.042; failures are 72.0% of the wall bill and
72.1% of the CPU bill.

The batch logs (all `workers = 6`) give the *elapsed* price: 52 non-empty batches pooled 72,151 s
of batch wall against 196,728 CPU-s, **2.73 of 6** effective parallelism; one extreme 120-sample
batch took 7,711 s of wall for 577 CPU-s (0.07×). Per check the verifier is nearly CPU-bound; per
**batch** it is not, because `run_lean` waits for one of six host-wide slot locks.

The frozen probe isolates the in-slot ratio: 36 checks (12 per development bank, 4 per
saved-CPU tercile) re-verified on `login-2` with a fresh Lean 4.9/Mathlib cache under 254's
policy, `--workers 1` then `--workers 6`:

| arm | checks | verdicts agree | wall-s | CPU-s | wall/CPU median (p90) | enqueue→slot wait median | batch effective parallelism |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| workers = 1 | 36 | 36/36 | 519.3 | 499.3 | 1.083 (1.124) | 0.001 s | 0.96 |
| workers = 6 | 36 | 36/36 | 312.3 | 502.1 | 1.084 (1.138) | 0.001 s | 1.61 |

Concurrency itself costs 0.1% of wall/CPU when the slots are free, and no check waited for a slot.
The 1.61× batch figure is tail-bound: one 300 CPU-s check runs for ~305 s while the other 35 finish
in ~40 s.

## Wall-priced dominance at the frozen check budget

At b = 0.5, with every check priced by its measured wall seconds:

| population | policy | rows solved | wall bill (s) | failed share |
| --- | --- | ---: | ---: | ---: |
| development (321 checks) | RR | 174.58 | 3,584.6 | 75.5% |
| | S_len | 223.00 | 2,083.0 | 62.2% |
| | RANK | 246.00 | 1,354.4 | 25.4% |
| sealed, within (322 checks) | RR | 153.69 | 3,398.7 | 74.1% |
| | S_len | 210.00 | 1,900.0 | 54.4% |
| | RANK | 225.00 | 2,101.2 | 54.1% |
| sealed, transfer | RANK | 225.00 | 2,049.9 | 51.7% |

Paired statement-clustered contrasts at b = 0.5 (2,000 replicates, 293's seed):

| population | contrast | rows | wall-s (interval) |
| --- | --- | ---: | --- |
| development | **RANK − RR** | +71.42 | **−2,230.3** [−3,302.2, −1,335.9] (−62.2%) |
| sealed, within | **RANK − RR** | +71.31 | **−1,298.1** [−2,235.6, −669.7] (−38.2%) |
| sealed, transfer | **RANK − RR** | +71.31 | **−1,348.3** [−2,298.6, −771.2] (−39.7%) |

Every wall-priced contrast keeps its CPU counterpart's sign, width and zero-crossing: the wall
bill of RANK − RR is 1.021× the CPU contrast on development and 1.000× / 0.998× sealed. The relative
saving is 2.0 pp smaller on development because RANK selects the cheap checks.

## The wall-priced frontier

Budget = f × RR's measured wall bill at b = 0.5 (3,584.6 development / 3,398.7 sealed wall-s), split
by row share, checks spent in the policy's order with the strict stop (293's rule):

| f | dev RR | dev S_len | dev RANK | within RR | within S_len | within RANK |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.5 | 86.9 | 219.0 | 283.0 | 74.0 | 185.0 | 206.0 |
| **1.0** | **173.1** | **290.0** | **340.0** | **140.7** | **247.0** | **275.0** |
| 4.0 | 388.5 | 390.0 | 397.0 | 351.4 | 351.0 | 357.0 |

At RR's own **wall** bill the ordering buys **+166.9 development rows** (against the +71.42 the
check count credits, **2.34×**; 1.8–2.3× across the three populations), +134.3 sealed-within
(**1.88×**) and +131.3 sealed-transfer (1.84×), against 293's CPU-priced +165.5 / +134.6 / +132.6.
The wall frontier and the CPU frontier agree row-for-row at every f: a cheaper check is a cheaper
wall slot, and the check budget's currency understates what the ordering is worth.

## Reading

**In-slot, wall is CPU up to a stable 6%: the CPU re-pricing is a wall re-pricing.** A check's own
wall time is 1.06× its CPU time with a tight distribution. The ranking's 39–64% CPU saving becomes a
38–62% wall saving, its +71 rows stand, and its 1.8–2.3× wall-priced frontier is 293's CPU-priced
frontier row for row.

**Elapsed, wall is queueing, and the queue is host-wide.** Before a check's timer starts it waits for
one of six host-wide slot locks; in the production batches that wait consumed about half of the
pool's capacity (2.73× of 6) and in one 2.1-hour batch essentially all of it (0.07×). So a
wall-second price is only reproducible on a host whose Lean slots are known.

## What this does not say

No deployment loop; the probe is 36 checks on one host; queueing is inferred from batch logs; the
frontier is a point estimate; the sealed split is open and no result of 224, 236, 254, 268, 291
or 293 changes.

## Compute

CPU only on `login-1` (analysis) and `login-2` (probe); no GPU, no LLM, no API.
Recorded analysis: **wall 395.8 s, process CPU 49.0 s, peak RSS 116 MB**. Probe: 36 checks × 2 arms,
**Lean CPU 1,001.4 s (0.278 CPU-h)**, wall 519.3 s + 312.3 s; children CPU 499.3 + 502.1 s. One disposable Lean 4.9/Mathlib cache
on `login-2`, pinned archive sha256 `d48db361…`, **3,410,287,001 bytes, 4,752 files**, removed
after the probe. BLAS was single-threaded (`OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`); the
host's default FlexiBLAS backend hung in LAPACK calls that day.

## Next

- Instrument `verify` batches with the per-check slot wait the probe measures, so wall-clock records
  do not have to infer queueing from batch totals (a harness change to be proved with `verify-harness`).
- For a contended wall-clock comparison, run the two policies' checks through the same slot-owning
  agent on the same host.
