# Experiment 254 (Pi): the verifier's per-check budget

**Issue:** 254. **Against:** C revision 2 (`currency.json` `revision` 2, merged).
**Frozen:** committed before the frontier or the C contrast is computed
(`freeze.json` pins the inputs and every constant below). **Branch:** `exp/254-check-budget`.

## Question

C (224) priced a Lean check at its measured CPU seconds and Q (240) swept the
token↔CPU exchange rate, but both take the *price of a check* as given by the frozen verifier
policy (`maxHeartbeats 400000`, 300 CPU-s backstop, 3600 s wall; 016). That price is a knob.
The measured per-check costs say it is unevenly spent: on the three frozen test banks most of the
measured verifier CPU-s go to checks that fail, and the heaviest checks are failures, not proofs.

If a check only has to be *decided* — E (213) tests whether the message adds anything over the
bare bit — then a tighter per-check CPU budget may buy the same verdicts for a fraction of the
verifier's time. That would move C's means-tested reading, not merely re-price it.

Three measurements on frozen data (no GPU, no Lean, no new generation):

1. **Frontier (primary).** For a per-check CPU cap `c`: `solved(c)` = theorems with at least one
   passing check of recorded cost `<= c`; `cpu(c) = sum over Lean-ran rows of min(cost, c)`;
   `cpu_per_solved(c) = cpu(c) / solved(c)`. Report the curve, the CPU saved, and the saved
   fraction. `c = 300` must reproduce the frozen policy's own solved count and measured CPU total
   (join).
2. **Where the bill goes (exploratory).** Share of measured CPU-s on failed checks, on theorems the
   bank's 16 attempts never solve, in the top decile of checks; cost quantiles by verdict kind;
   checks that hit the 300 s backstop. This part was already sketched in the issue body before the
   freeze and is reported as exploratory, not confirmatory.
3. **C's reading under the cap (sensitivity).** Re-run C's frozen CPU-budget replay with capped
   costs and capped verdicts at two caps chosen by the pre-declared rules below: `U − Fresh` on the
   sealed ProofNet# test bank and pooled over the two Goedel banks, plus the spend columns. At
   `c = 300` this replay must reproduce C's published CPU row (revision 2: +0.5929 pp sealed,
   −0.7100 pooled; join gate at 1e-6).

## Data and definitions

- Three frozen banks, exactly as C: `goedel-proofnet-test` (`145-proofnet-test`, sealed, 156),
  `goedel-minif2f-test` (`002-rollouts-v2-20261114`, 244), `deepseek-minif2f-test`
  (`054-second-prover-test-20261114`, 244); `verify/test` and `gen/test` rows, hashed in
  `freeze.json`.
- `cost` = the row's recorded `cpu_seconds`; a row whose `kind` never reached Lean (`truncated`,
  and any row with no measured cost) costs **0** and is a failure (Lean never ran). No bank-mean
  imputation in Parts 1–2. Part 3 uses C's loader unchanged, so it inherits C revision 2's pricing
  convention (a call is charged only where Lean ran) and C's exact draw stream.
- `solved_ref = solved(300)`, `cpu_ref = cpu(300)`.
- Cap grid `CAPS` (CPU-s): 3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 17, 20, 25, 30, 40, 50, 65, 80, 100,
  150, 300.
- **Cap-selection rules (fixed now, applied to Part 1's curve):**
  - `no_loss` = smallest cap in `CAPS` with `solved(c) == solved_ref` (ties to the smaller cap).
  - `half_bill` = smallest cap in `CAPS` with `cpu(c) <= 0.5 * cpu_ref`; if none, the smallest cap
    that `CAPS` offers above the grid's floor is not substituted — report "none".
- Intervals: theorem-clustered percentile bootstrap, 2,000 resamples, on `solved(c)/solved_ref`,
  `cpu(c)/cpu_ref` and `U − Fresh` (the last reusing `reformalise.bootstrap` with C's scheme key).

## Assumptions, stated

- **Cost determinism.** A recorded `cpu_seconds` is the cost of that candidate under the frozen
  policy; a cap replays it. A passing check cannot finish under a smaller cap (Lean work is not
  free), so a pass above `c` becomes a failure; a failure above `c` is a failure either way, only
  cheaper. Cost noise between two runs of one candidate is not modelled — a sensitivity multiplying
  every cost by 0.8/1.2 is reported beside the curve, not as an interval.
- **Scope of a cap's verdict change.** Only policies whose next step does not read the message text
  are in scope (Fresh, R, U): their walk depends on pass/fail and cost, both modelled here. If the
  diagnostic text matters for the next block, a capped check would hand back a different message;
  E (213) decides that, and nothing here pre-empts it.
- **Not a deployment claim.** Recorded costs are one host's (six Lean slots, this account's cgroup)
  under the banks' policy; the frontier is a replay of those costs, not a re-run of Lean.
- Post hoc and descriptive: the sealed bank has been read before (F1, C), and no verdict of F1 or C
  changes. What is new is the verifier's own budget axis.

## Readings (fixed before the run)

- **Primary join.** `solved(300)` equals the bank's solved count and `cpu(300)` the summed measured
  CPU (within 1e-6).
- **Primary answer.** The curve `(solved(c)/solved_ref, cpu(c)/cpu_ref)`: the tightest cap that
  keeps every solved theorem, and the CPU it saves, per bank and pooled.
- **Sensitivity answer.** C's `U − Fresh` at the two selected caps, against C's published sealed
  `+0.5929 (−1.0994, +2.3368)` and pooled `−0.7100 (−2.0927, +0.6501)`, both C revision 2. A contrast that moves out
  of its published interval is reported as such and does not re-open F1.
- No gate: this is a measurement, not a confirm/kill. The record's line-1 verdict states the
  frontier's shape and whether C's reading is robust to the verifier's budget.

## Budget

CPU only; one analysis on a login host (no GPU); ≤ 2 CPU-h. No Lean, no API.
