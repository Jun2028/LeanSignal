# Experiment 231 (A): the failed check's signature as a retry allocator

Status: **frozen** by the commit that adds this file, `freeze.json`, the analysis
module and `make_freeze.py`, before the policy contrast is computed. Record 231. This is the A track's own pre-declaration:
the exploratory table in the issue is not a result, and the record reports the
one frozen analysis that runs after this commit.

## Question and hypothesis

After a failed Lean check, can the **check's own failure signature** allocate
re-formalisation retries **within a theorem** better than verifier-only
round-robin, at equal generated tokens?

The signature is free: it exists the moment the check fails. The pilot suggests
that fewer visible error sites and a shallower first error predict a compiling
retry. The hypothesis is that ordering a theorem's failed attempts by that
signature (NERR, CLASS) finds a compiling retry with fewer tokens than the
frozen attempt order (RR), so at the same retry budget more theorems retry-solve
and/or the first compile costs fewer tokens. The null is that the signature is
a between-theorem difficulty proxy only, with no within-theorem allocation
value.

## What was read before this plan (development banks only)

- Record 231, its two read-only checks, 166/176's plans and records, 045's
  KILL, `RELATED_WORK.md`'s allocation section, `paper/claims.md`.
- The reduced 166 block rows (`blocks-*.jsonl`) and the three banks'
  `gen/valid` and `verify/valid` rows: to reproduce the pilot table, count the
  population, and price the retry budgets. No pooled policy contrast was run
  before the freeze; the first is the single `analyse` run below. A pre-freeze
  power check counted the exactly variable rows (see "Power"); it printed the
  two primary-variable rows' per-row scores but no pooled contrast, and no
  design choice was changed after seeing them.
- **Reconciliation of the numbers in the brief.** The pilot table reproduces
  exactly: 2,107 failed in-scope attempts over **292 unique theorem names**
  (388 bank-theorem rows: 120 / 150 / 118), 291 retry-compiles (13.81%), and
  the bucket pass rates 42.3/39.4/19.0/11.8/2.9, 8.9/5.1/3.7/2.3/1.7 and
  27.2/22.8/14.2/9.4/2.0 (the last with the 7 missing-message attempts counted
  as `nerr = 0`, the pilot's convention).
  - The within-theorem AUROC of `nerr` (fewer visible error sites wins) is
    **0.598 / 0.619 / 0.455** per bank, pooled **0.546** (unique-name
    bootstrap 0.484-0.612; bank-row bootstrap 0.480-0.607), over **77 bank
    rows / 65 unique names / 455 pairs** (452 with the 7 missing messages
    dropped; pooled 0.550 then). The independent check's per-bank values are
    exact. Its pooled point **0.513 is not reproduced from the stated
    attempt-level missing-zero definition**: that definition gives 0.546, and
    its own interval 0.483-0.611 is centred on 0.546. Its "46 of 292" and
    "264 pairs" are not reproduced by the definitions tried here (attempt-level
    both-outcome is 77 rows / 65 names / 455 pairs); this record states its own
    definitions and reports the check's per-bank values, without claiming its
    pooled row is wrong. The one number from that check that must not be missed
    is the one it made: **the pooled 0.70 is mostly between-theorem**
    (raw-`nerr` AUROC pooled 0.298; Goedel miniF2F 0.290, ProofNet# 0.333,
    DeepSeek 0.356; fewer-error-wins orientation 0.702 / 0.710 / 0.667 / 0.644).
    The within-theorem value is the honest strength of the signal an allocator
    can use.
  - The pilot's class split (21.2% vs 9.0%, permutation p = 0.003) is **not
    reproduced** by the pre-declared classifier below; the pilot's classifier
    was not saved. That p is not evidence for CLASS and is not used.

## Data and population (frozen; hashes in `freeze.json`)

| key | prover | bank | rows | failed attempts | retry-compiles |
| --- | --- | --- | ---: | ---: | ---: |
| `goedel-minif2f` | Goedel-Prover-V2-8B | miniF2F-valid (`002-rollouts-v2-20261114`) | 120 | 533 | 26.3% |
| `goedel-proofnet` | Goedel-Prover-V2-8B | ProofNet#-valid (`038-proofnet-valid-20261114`) | 150 | 952 | 4.1% |
| `deepseek-minif2f` | DeepSeek-Prover-V2-7B | miniF2F-valid (`054-second-prover-valid-20261114`) | 118 | 622 | 18.0% |
| **pooled** | | | **388 / 292 names** | **2,107** | **13.81%** |

- **Flow.** 642 bank-theorem rows in total -> 254 excluded because they have no
  failed in-scope sampled attempt (206 solved 16/16, 48 mixed but already solved
  by pass@16) -> **388 analysis rows** (169 already fresh-solved, 219
  never-solved); 292 unique names. The 254 are counted, not silently dropped;
  every never-solved theorem has a retry pool.
- **Attempt pool.** A theorem's first 8 bank attempts (samples 0-7); in scope
  if the attempt stopped normally and its text has at least two Lean blocks
  under 166's patterns. The pool for allocation is its **failed** in-scope
  attempts whose four 166 re-formalisation blocks were generated and verified.
  Re-derived from the bank text and asserted against the block rows: every
  block row is an in-scope attempt, and every pool attempt has k = 0..3.
- **Missing signal.** 7 DeepSeek attempts, in 7 distinct rows (2 in
  both-outcome rows), have no saved `messages` (a bank cache row). They remain
  in the walk; `nerr`/class are **unranked** (sorted last, by attempt order).
  For the AUROC headline they are set to 0 to match the pilot and the check;
  the dropped-message variant is reported, and the policy never treats a
  missing message as a low error count.
- **Inputs are read-only:** the three `blocks-*.jsonl`, and the three banks'
  `gen/valid` + `verify/valid` rows and `bank.json`. No new generation, no
  Lean, no GPU. Hashes are pinned by `freeze.json`; the analysis refuses to run
  if any changed.
- **Limits.** Development banks only; every row was read before (the pilot),
  and no held-out or sealed bank is opened (the issue's optional held-out
  replication is not added). The result is about allocating this saved retry
  pool at these budgets, not about a new generator or a live harness. `nerr`
  is a monotone distance proxy, not an error taxonomy; the CLASS split is one
  pre-declared classifier, not a validated error theory.

## Signals (available before any retry; no outcome leak)

- **`nerr`** = the number of `error:` occurrences visible in the saved Lean
  `messages` (the bank stores at most 4,000 characters). It is a **monotone
  proxy for how far the failed proof was from compiling** — the number of
  visible error sites — **not an error type**. It is monotone in distance; the
  record says so in every sentence that uses it. A missing message is not zero.
- **`class`** = the class of the **first visible error header**, exactly:
  1. take the substring from the first literal `error:` to the next `error:`
     (or the end), capped at 4,000 characters; take its **first line** (the
     error's own header, not its proof context or "Try this" suggestion);
  2. apply the first matching rule: `heartbeat` (`maximum number of heartbeats`,
     `(deterministic) timeout`, `timeout at`, `maximum recursion depth`);
     `instance` (`failed to synthesize`, `instance synthesis`,
     `synthesize instance`, `typeclass`); `tactic` (a `tactic '...' failed`
     line, `rfl tactic failed`, `function expected`, `invalid projection`,
     `unexpected token`, `not a positivity goal`, `failed to prove positivity`,
     `failed to unify`, `insufficient number of binders`, `unknown tactic`, or
     a failing `linarith`/`omega`/`simp`/`ring`/`norm_num` header); `type`
     (`type mismatch`, `application type mismatch`, `mod_cast has type`,
     `... has type ... expected to have type`); `unsolved` (`unsolved goals`);
     `unknown` (`unknown identifier`/constant/namespace/declaration,
     `invalid field ... the environment does not contain`);
  3. otherwise `other`; no `error:` gives `cpu_limit` when the row's kind is
     `cpu_limit`, else `other`; no message gives `missing`.
  The **CLASS priority** is exactly `tactic`, `instance`, `heartbeat`, `type`,
  `unsolved`, `unknown`, `cpu_limit`, `other`, `missing`; ties by attempt
  order. Rationale: the fix-not-resample result locates repair in shallow
  tactic-execution failures, so execution classes come first and structural
  errors last. This is a pre-declared literature prior, not a replication; its
  header-only classifier gives (any-of-four retry-compile rates, descriptive)
  tactic 21.5% (n=750), instance 3.5% (142), heartbeat 18.6% (113), type 13.9%
  (216), unsolved 10.0% (329), unknown 6.3% (332), cpu_limit 3.8% (26),
  other 9.9% (192), missing 0% (7). These differ from the pilot's unreproduced
  class table and are not used to reorder the priority.
- Both are computable by the harness from the same run: it must store the
  failed attempt's `messages` (truncated at 4,000 characters), its `kind`, and
  the theorem/sample key. The record says this so the signal is not mistaken
  for new instrumentation.

## Replay (frozen)

- **Fresh basket:** the theorem's 16 saved attempts, already paid and identical
  under every policy. Its pass@16 is not recharged. **Retry budget:** B ∈ {4, 16}
  additional fresh-sample equivalents, where one unit is the theorem's mean
  output tokens over its 16 attempts (one attempt's worth). **Prefix charge**
  λ ∈ {0, 0.1, 0.3, 1.0}: a block costs `output_tokens + λ·prefix_tokens`.
  Charge 0 is the pure generated-token comparison; at the primary charge 0.3
  the 0.3·prefix term prices the re-prefill, a convention from 166, **not
  generated tokens**. The record labels the primary as a token-equivalent
  comparison under that convention.
- **Policy order:** an order over the theorem's failed pool attempts. The
  policy walks the blocks of each attempt consecutively, k in one of the **24
  exhaustive permutations of 0..3**, shared by every policy and budget. It
  stops at the first compiling block or at the first block that would take the
  running total over `B·unit` (1e-9 tolerance); there is no skipping to cheaper
  blocks or attempts. All 24 block orders are enumerated exactly; the
  arbitrary saved k order is not a hidden choice and there is no Monte Carlo
  error from this step.
- **Policies (the whole family):**
  - `RR` — frozen attempt order (the existing U order): ascending sample.
  - `NERR` — ascending `nerr`; missing last; ties by attempt order.
  - `CLASS` — the class priority above; ties by attempt order.
  - `ORACLE` — **upper bound within this family only, never a deployable
    policy**: for each block order and charge, the attempt order that reaches a
    compiling block at the minimum cumulative cost. Its binary headroom at the
    primary is at most the 3 family-variable rows; it is reported with its own
    interval and is not tested as a policy.
  No other policy, budget, charge, class order or walk is added after the
  freeze.
- **Scored outcome:** `retry_solved` — 1 if the retry phase reaches a compiling
  block within the budget; per-row score = mean over the 24 block orders.
  `total_solved` = `fresh pass@16 OR retry_solved`; because the fresh basket is
  constant, its contrast is exactly the retry contrast on the **219
  never-solved rows** (169 already-solved rows contribute 0). Both are
  reported; the 388-row `retry_solved` is the pre-declared primary (the issue's
  within-theorem allocation question), the 219-row `total_solved` is the
  decision-relevant diagnostic and is reported with its own interval.

## Primary, secondaries, reading, multiplicity

- **Primary (binding from the issue):** `NERR − RR` in `retry_solved`, **budget
  16, charge 0.3**, pooled over the 388 rows. **POWERED** iff the 95 %
  interval's lower bound > 0; **NULL** otherwise (including an interval entirely
  below 0). The point is also reported against the **effect size that matters,
  +1.0 pp** (= 3.88 of the 388 rows; 2.19 of the 219 never-solved rows).
  Clearing +1.0 pp is descriptive, not part of the POWERED rule.
- **The primary cannot reach +1.0 pp, and this is pre-declared.** Exact
  enumeration over the frozen family's 24 block orders finds **2
  primary-variable rows** (NERR and RR differ; both are never-solved) and 3
  family-variable rows at 16/0.3. The largest possible primary point is
  therefore **0.52 pp** (0.77 pp across the family), below +1.0 pp, and the
  worst-case MDE is 1.02 pp. The primary is a **ceiling null**: its NULL will
  mean the design could not represent the effect that matters, not that the
  effect is absent. The record says this in its verdict, not in a footnote.
- **Secondaries (15, pre-declared, Holm at family-wise 5 %):** `NERR − RR` and
  `CLASS − RR` at budgets {4, 16} × charges {0, 0.1, 0.3, 1.0}, minus the
  primary. Unadjusted 95 % intervals are reported; the Holm-adjusted p-values
  are labelled secondary and cannot change the record's verdict. The
  informative binary secondary is **4 equivalents, charge 0.3**: 25
  primary-variable rows (family 32), maximum point 6.44 pp (family 8.25 pp),
  MDE 3.61 pp. It too cannot resolve +1.0 pp (MDE 3.61 > 1.0), but it can
  detect a several-pp effect.
- **Pre-declared continuous diagnostic (not the verdict):** the **charged
  tokens spent to the first compile** (or to the stop), per policy, at budget
  16 charge 0.3 and at 4/0.3, paired NERR − RR and CLASS − RR, lower is better,
  name-clustered bootstrap. The binary outcome hides savings (9 vs 15 units
  looks the same as 15 vs 16); this diagnostic is where any allocation benefit
  would show. It is reported descriptively, never as a POWERED verdict.
- **Diagnostics (no confirmatory claim, no multiplicity):** per-bank contrasts
  (NERR, CLASS, ORACLE vs RR) at every budget/charge; ORACLE − RR and
  ORACLE − NERR (binary and continuous headroom); the 219-row `total_solved`
  contrast; the within-theorem and between-theorem AUROCs (pair-weighted and
  equal-weight-per-theorem); the both-outcome population; coverage and the
  exact variable counts; bucket, class and tie rates; a paired sign-flip p for
  the primary.
- **Cluster:** the theorem-clustered paired bootstrap, 2,000 replicates,
  percentile 95 %, **resampling the 292 unique theorem names** (the two miniF2F
  banks share statements). Sensitivity: resample the 388 bank-theorem rows.
  Seed 231; AUROC seed 232. p-values, where Holm needs them: two-sided
  bootstrap p from the same draws; the sign-flip p is a separate diagnostic.
- The primary is one test; no alpha spending on it. A NULL is recorded as a
  result, not retried into a different policy.

## Power

The contrast is fixed by the saved blocks, so the variable set is exact: replay
the frozen family over all 24 block orders and count rows whose policy means
differ. Coverage = rows whose total pool cost fits the budget.

| budget, charge | rows fully covered | primary-variable rows | family-variable rows | max primary point | MDE (2.80·sqrt(m)/n) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **16, 0.3 (primary)** | **331** | **2** | **3** | **0.52 pp** | **1.02 pp** |
| 16, 0 | 373 | 1 | 2 | 0.26 pp | 0.72 pp |
| 16, 0.1 | 366 | 1 | 2 | 0.26 pp | 0.72 pp |
| 16, 1.0 | 168 | 14 | 18 | 3.61 pp | 2.70 pp |
| 4, 0.3 | 87 | 25 | 32 | 6.44 pp | 3.61 pp |
| 4, 0 | 157 | 15 | 21 | 3.87 pp | 2.79 pp |
| 4, 0.1 | 128 | 18 | 26 | 4.64 pp | 3.06 pp |
| 4, 1.0 | 35 | 27 | 43 | 6.96 pp | 3.75 pp |

- **The primary is saturated and null by ceiling.** At 16 equivalents and
  charge 0.3 the budget covers every retry block in 331 of 388 rows; only 2
  rows can move at all, the maximum possible point is 0.52 pp, and the MDE
  (1.02 pp) exceeds it. The +1.0 pp effect cannot be reached. The record's
  NULL is therefore a statement about the design's resolution, not evidence
  that the signal has no allocation value.
- The analytic MDE is `2.80·sqrt(m)/n` for m primary-variable rows and n = 388
  (the 80 %-power factor for a two-sided 5 % test; worst-case variance of a ±1
  flip on the movable rows). The realized bootstrap SE of the primary is
  reported beside it. The B=4 primary-variable count is 25, so even the
  informative secondary is powered only for effects of about 3.6 pp or more;
  the +1.0 pp bar is not resolvable at any frozen binary budget.
- The **219-row decision-relevant** `total_solved` has the same 2
  primary-variable rows (max 2/219 = 0.91 pp), so it is also below +1.0 pp; it
  is reported because it removes the 169-row dilution, not because it can
  rescue the binary test.

## Reported beside the primary

- The **within-theorem AUROC** of `nerr` (0.546 pair-weighted; 0.598/0.619/0.455
  per bank; 77 rows / 65 names / 455 pairs; equal-weight-per-theorem version
  also reported) and the **between-theorem** value (raw-`nerr` pooled 0.298),
  so the signal is not sold as more than it is.
- The **both-outcome count** (77 bank rows / 65 unique names / 455 pairs; 15
  never-solved) and the exact variable/coverage table above.
- **Per-bank contrasts** and the **oracle headroom** (binary at every
  budget/charge; continuous at the primary).
- **Raw trace excerpts** (theorem, sample, `nerr`, class, first error line,
  block outcomes, policy orders) for a few rows, in `analysis.json` and the
  record; no generated text is written.
- Compute: CPU wall/user/sys, peak RSS, the container's Python/numpy, no GPU,
  no Lean, no API, no new tokens; storage of `analysis.json`.

## Pre-freeze review

A fresh critic (read-only, same rows) returned **AMEND BEFORE FREEZE**. Its
findings and their disposition:

- **Adopted:** the MDE constant is 2.80, not 1.4; the class must be read from
  the first error's header, not the 4,000-char segment, or tactic keywords in
  goal text relabel structural errors; the shared miniF2F statements need
  name-clustered policy bootstraps; the 24 block orders should be enumerated,
  not sampled 200 times; the 254 excluded rows and the 219/15 decision splits
  must be reported; a continuous first-pass cost is the informative outcome
  when the binary is saturated.
- **Not adopted:** the critic recommended making the continuous first-pass
  cost or the 4-equivalent budget the primary, with its own effect bar. The
  issue's sketch binds the binary primary at 16/0.3, so it stays; the
  continuous cost is pre-declared as a diagnostic and the record's Next says a
  follow-up should make the cost (or 4 equivalents) primary with its own
  pre-declared effect. The disagreement is recorded here, in the dev log and on
  231.
- **Corrected by the exact enumeration:** the critic's earlier "11 movable
  rows / 2.84 pp" was a loose upper bound; the exact primary-variable count is
  2 (0.52 pp). The critic's own corrected count (3 family-variable rows) is
  reproduced.

## Reading the null (pre-declared)

If the primary is NULL, the record says: at 16 retry equivalents and a 0.3
prefix charge, the frozen binary contrast has only 2 variable rows and a 0.52
pp ceiling, so this design cannot represent the +1.0 pp effect; the NULL is a
resolution/ceiling result. Beside it, the 4-equivalent secondary (25 variable
rows, max 6.44 pp, MDE 3.61 pp) and the continuous first-pass cost diagnostic
are reported with their own intervals. The null does not say the signature is
useless as a difficulty measure (the between-theorem AUROC 0.298/0.702 says it
is not), only that this binary test cannot answer the allocation question.

## Prior art stated in the plan

- **045** (allocation KILL): no *model-signal* allocation beats verifier-only
  round-robin at the theorem level. This track tests a *verifier-derived*
  signal, which 045 did not have; different unit and question.
- **2610.26942 (Fix, Not Just Resample)**: step-level repair gains come almost
  entirely from shallow tactic-execution failures, not structural errors; the
  class split is the whole-proof analogue.
- **2610.22698 (Repair, Retry, and the Cost of Hindsight)**: no one-step
  feedback condition beats instruction-only resampling at equal tokens without
  the failed proof. Here the allocator changes **which attempt**, not **what
  text**; the comparison is independent of the diagnostic's content.
- **VERITAS (2606.19399)** collapses rich verifier signals to a binary bit;
  this is an ablation of one free summary instead.
- **BudgetPV (2611.26906)** is an across-subgoal allocator; **Failure Signals**
  (NeurIPS 2026) an across-theorem retry allocator with no consistent fitted
  benefit. Both differ in unit (within-theorem attempt choice).

## Compute and constraints

CPU only on the study container's Python 3.9 + numpy (the same interpreter as
`tests/run.sh`); no GPU, no Lean, no API, no new generation. The one analysis
loads 2,107 attempts and 8,428 blocks and replays 388 × 24 orderings; a few
CPU-minutes, recorded in `analysis.json`'s `compute` and the record. Storage:
`analysis.json` only (small); no `.jsonl`, logs, generations or weights in Git.

## Freeze protocol and commands

The freeze commit adds this PLAN, `freeze.json`, the analysis module and
`make_freeze.py`. `freeze.json` pins the sha256 of: each `blocks-*.jsonl`, the
`verify/valid` and `gen/valid` file manifests of the three banks, the three
`bank.json`, this PLAN, and
`leansignal/analysis/verdict_allocation.py`. The analysis re-hashes all of them
and refuses to run if anything changed; it refuses to overwrite an existing
`analysis.json` (the analysis runs once). Anything after the freeze is a
disclosed amendment, never a silent change.

```sh
python3 -m unittest tests.test_self_tests -v # module self-test, no data read
python3 experiments/231-verdict-allocation/make_freeze.py # writes freeze.json (once)
python3 -m leansignal.analysis.verdict_allocation analyse --out experiments/231-verdict-allocation/analysis.json
```
