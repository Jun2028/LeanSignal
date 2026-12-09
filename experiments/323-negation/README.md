# 323: can an explicit negation search find a mis-formalised statement?

**Design frozen; the primary population is complete (960/960 draws over all 60 theorems) with 43
Lean-verified disproofs over ten theorems: 21 over seven valid-half theorems, hand-read as
formalisation defects under the audit's labels (19 rows under the printed statements too; the two
`Artin_13_4_10` rows are a counterexample to its printed docstring and defects only under the
audit's implicit premise), and 22 over three test-half theorems; the soundness guard has 0 verified
disproofs on all 60 hard-true statements (480/480 draws, 8 each; exact upper 6.0%; clean
`q4 == none` 0/51, upper 7.0%).
**Pooled statement-level recall is 10 of 60 (16.7%, exact 95% 8.3-28.5; valid 7/31, test 3/29), so
the frozen USABLE category is met on the full population at low recall. The plain-false cue
contrast is complete: the bare prompt finds 9 of 60 at eight checks (15.0%, 95% 7.1-26.6) against
the cued 8 of 60 (13.3%, 5.9-24.6), paired -1.7 pp (-8.3 to +3.3; one cued-only, two plain-only),
so the cue did not detectably help and the +1.9 failure-depth margin computed from the cued rate
is if anything conservative. The frozen six-run read is [analysis.json](analysis.json) and
the amended soundness reading [amended_reading.json](amended_reading.json) (USABLE, clean guard
0/51).**
This record restarts
the statement line of 197: the passive
channels failed to give a book-general verdict, so the question is the explicit one the audit
itself answers — can the prover *prove the negation* of a statement that failed 16/16, and at what
rate and cost? A Lean-verified disproof is a sound answer; recall is the open quantity, and its
concentration and the failed draws' reach are read in [372](../372-refutation-reach/README.md).

- **Question.** On the 60 audited-false and 248 audited-true-hard ProofNet# statements, can
  Goedel-ProVer-V2-8B, given the statement, produce a Lean-verified proof of its negation
  (a counterexample)? Primary: the 60 false rows at 16 samples, statement-level recall with an exact
  95% interval. Guard: 60 of the 248 hard-true rows at 8 samples (a verified disproof there is a
  finding, not a bug to hide). Contrast: the same 60 false rows under the bare Goedel prompt at 8
  samples, paired by seed. Floor: Lean's own tactics (`decide`/`norm_num`/`omega`/`aesop`), no model.
- **Why it matters.** 197's check-side signature is below its bar (AUROC 0.534) and the prompt-state
  arm is INCONCLUSIVE over text (0.724 test, +0.108 −0.025 to +0.250; leave-one-textbook-out 0.583).
  If an 8B can find the audit's disproofs at a usable rate, the loop has a sound abandon signal; if
  it cannot, the explicit-test channel needs stronger search, not a better passive signal. Either
  result bounds this channel at this prover and budget without closing the question.
- **Design.** [PLAN.md](PLAN.md) (population, exact statement construction, prompts, protocol,
  readings, power, and what the test cannot say), amended before any sample by
  [AMENDMENT.md](AMENDMENT.md): the pinned audit records a Lean negation proof for **57 of the 60**
  false rows and marks **3 missing** (`Axler_6_2`, `Axler_6_7`, `Dummit_Foote_8_3_6b`); the clean
  subset is 56 (also excluding the one provable original). A verified disproof on a "missing" row is
  a new Lean label, reported separately. The primary stays the frozen 60. [AMENDMENT-2.md](AMENDMENT-2.md)
  (after the valid-half pilot, before any test draw) fixes the guard reading: **USABLE is decided on
  the 51 guard rows whose audit `q4 == none`**; a hit on one of the 9 rows the audit already flags is
  a finding/new Lean label, not a soundness failure, and the full 60 are reported beside it
  ([amended_reading.py](amended_reading.py)). The freeze is [freeze.json](freeze.json) after the bank
  gate; the work folder is outside Git at `work/leansignal-323`.
- **Status (2026-11-26 13:30 SGT; live state).** The primary arm is final: **960/960 draws
  over 60/60 theorems**, **43 Lean-verified disproofs over 10 theorems**. Valid half **496/496** and
  **21 disproofs over 7 theorems** (Pugh 3.63b 6, Ireland_Rosen 5.13 5, Ireland_Rosen 4.8 3,
  Artin 13.4.10 2, Axler 4.4 2, Ireland_Rosen 18.4 1, Rudin 5.2 2), i.e. **7/31 = 22.6% (exact 95%
  9.6-41.1)**; test half **464/464** and **22 disproofs over 3 theorems** (Ireland_Rosen 1.30 13,
  Ireland_Rosen 4.6 8, Munkres 29.4 1), i.e. **3/29 = 10.3% (2.2-27.4)**. Pooled **10/60 = 16.7%
  (8.3-28.5)**. The seventh valid statement, `Rudin_5_2` (samples 10, 14), takes `f = id`,
  `g = 1/y` and refutes the derivative identity at `x = 1/2`: the formal `f⁻¹` is the pointwise
  inverse `fun y => y⁻¹`, so `g = f⁻¹` holds while `deriv g (1/2) = -4 ≠ 1`. All 21 valid rows carry
  the frozen negated statement and only `propext, Classical.choice, Quot.sound`; all three
  test-half counterexamples are now hand-read, so all ten refuted statements are described in
  [talk/refutations.md](../../talk/refutations.md). The soundness guard generated **480/480
  draws over all 60 statements** (240 valid + 240 test, 8 each) and has **0 verified disproofs**
  (statement-level 0/60, exact upper bound 6.0%; the clean `q4 == none` guard is 0/51, upper 7.0%;
  one guard row is false in the audit's current taxonomy, [375](../375-audit-relabel/README.md), which
  makes the current-label count 0/59 and 0/50 clean — that row was searched at 8 checks and not refuted).
  The valid half's exposure-adjusted bound is ≈14.9% (57 of 240 draws truncated; the
  `upper_exposure_adjusted` fields of [amended_reading.py](amended_reading.py), which refuses to
  write a partial reading); the pooled exposure-adjusted bound is 7.8% (clean 9.1%). Format (false arm): **15.9%** truncation at the 40k cap on the 60 statements
  (13.9% valid, 18.1% test) and **0/427** completed valid-half draws without a checkable theorem.
  **USABLE is met** under the frozen rule on the full 60 (10 of 60; guard 0 of 60). All six runs
  are verified (`seen` 960/480/480); the frozen `analyse` and the amended reading are
  [analysis.json](analysis.json) / [amended_reading.json](amended_reading.json), and the cue
  contrast above is read from them. The primary arm's verification is **1.74 Lean
  CPU-h** over the 960 verify rows (146 CPU-s per verified row); the test half's generation records
  are in the run folder.
  **Recorded cost.** The run records’ engine hours cover 885 of the 1,920 draws (finished draws:
  166 cued-false, 265 cued-true, 454 plain-false); killed or timed-out jobs wrote no generation
  record, so generation is **33.4 GPU-h at least** (7.7 / 3.8 / 21.8 by arm), a lower bound, not
  the full cost — job-level hours are in the compute ledger. Verification covers all 1,920 verify
  rows: **3.50 Lean CPU-h** (12,612 CPU-s), **293 Lean CPU-s per verified row** over the 43 rows. Work folder
  `work/leansignal-323`; the cache `/var/tmp/leansignal-lean49-noh7bpvu` on
  login-2 is to be removed after the run. Details and commands in dev_log.md.
- **Budget (post hoc).** The frozen plan reports the cumulative curve in seed order. Re-read under
  exchangeable samples, the same valid-half rows put an 8-sample budget at **5.7 of 31 statements
  (81% of the 16-sample 7/31)** and 12 samples at 6.6; the last half of the 16-sample budget buys
  about 1.3 statements. This is a descriptive subsampling read of the frozen rows
  ([budget_read.py](budget_read.py), [budget_read.json](budget_read.json)); it changes no primary
  and used no GPU.
- **Population labels (pre-sample).** The audit's own `q1` says all 60 primary rows are true
  informal claims whose *formalisation* is wrong, and 9 of the 60 guard rows already carry an audit
  error type; the frozen design therefore measures mis-formalisation recall, and the guard is 85%
  faithful by prior. Table, source and script: [POPULATION_LABELS.md](POPULATION_LABELS.md); the
  guard amendment that follows from it: [AMENDMENT-2.md](AMENDMENT-2.md).

## Compute

- **Bank build** (CPU, login-2): 120 unique negated statements compiled with `sorry` under Lean
  4.9.0/Mathlib `f0957a7`; 120/120 passed, 323.0 s wall, 292.2 CPU-s, 4 workers
  (`bank-summary.json`).
- **Tactic floor** (CPU, login-2): 60 statements × 4 tactics at a 30 s wall, 0/240 verified;
  334.5 s wall, 929.0 CPU-s, 3 workers (`automation.json`).
- **Generation** (GPU, 6 × 1-GPU PBS jobs): 1,920 draws total (60×16 cued-false, 60×8 cued-true,
  60×8 plain-false), Goedel-ProVer-V2-8B; 33.4 GPU-h recorded for the 885 finished draws
  (7.7 / 3.8 / 21.8 by arm) — a lower bound, since killed or timed-out jobs wrote no generation
  record.
- **Verification** (Lean CPU, login-2): 1,920 candidates under the frozen 016 policy, six
  workers; 12,612 CPU-s (3.50 CPU-h) in the verify rows.
- **Analysis** (CPU): the frozen `analyse` phase; no GPU, no model. The post-hoc budget read
  (`budget_read.py`) is CPU only as well: it re-reads saved verify rows and adds no generation.
- One disposable Lean cache `/var/tmp/leansignal-lean49-noh7bpvu` (3,410,287,001 bytes) staged on
  login-2 for this record, removed after the run.
