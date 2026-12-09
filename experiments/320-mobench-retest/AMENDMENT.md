# Amendment (2026-11-25): the valid pilot STOPPED on truncation — the test proceeds with the format cost declared

**Status.** Pre-test amendment, made **before any MathOlympiadBench test-split sample exists**. The
171-theorem valid pilot ran (PBS `XXXXXX`, 23:31:14–01:03:36 SGT, 1.54 GPU-h, 171/171 verified) and
failed exactly one of the five pre-registered checks: **28/171 = 16.4%** of one-sample draws hit the
40,960-token cap against the **< 10%** line. The other four pass: pass@1 5/171 = **2.9%** (frozen
band 1–15%), in-scope share **83.0%** (≥ 60%), median output **13,039** tokens (< 20k), 0
unverified. The frozen gate STOPPED, so the test was parked; this amendment records the decision to
**proceed with the test inside the compute window** (Scheduling below) on the frozen population,
primary, charges and bar, with truncation counted as failure in both arms exactly as the protocol
already defines. A positive here is not a clean held-out replication: MathOlympiadBench ships in the
Goedel-ProVer-V2 dataset (`PLAN.md`, "Disclosure").

## What the pilot measured

| | value |
| --- | --- |
| stopped normally | 143/171 = 83.6% |
| output tokens, truncated vs normal (median) | 40,660 vs 12,079 |
| prompt tokens, truncated vs normal (median) | 300 vs 309 |
| compute | 1.54 GPU-h; 0 Lean CPU-h beyond the verify; 0 API |

## Why proceed

Most gate conditions pass (pass rate in band, in-scope share above 60%, every sample verified); the
failure is a format rate, so the bank still has room for the contrast, and the U arm's 83.0%
in-scope share keeps the redraw pool unthin. Abandoning the bank is the only alternative: the 320
memo's zero-noise bound (−0.004 pp) says the frozen 16-equivalent / 0.3 primary cannot be made
conclusive on the read 400 theorems, and new theorem clusters are the only route left. A format rate
declared before any test sample does not stop the only new-bank test the project has; a test that
fails on its own terms is a result.

## The format cost, declared before any test sample

- **Effective fresh mass.** At the pilot's per-sample rate, (1 − 0.164)^4 ≈ **0.49**, i.e. ≈ **88 of
  the 180** test theorems have a format-complete fresh set; ≈ **118 of the 720** fresh draws are
  expected to truncate. Realised shares are reported, since truncation may cluster by theorem.
- **Effective redraw pool.** ≈ **598 of 720** expected attempts are in scope and can contribute
  redraws; ≈ 122 contribute none.
- **Power.** The prospective MDE was 1.70 pp; the realised MDE will be larger. A null is
  **INCONCLUSIVE at the realised MDE**, and the record reports the realised MDE, discordance q and
  coverage beside the verdict. No bar is moved.
- **Reporting.** Per-arm truncation, no-checkable-block and verdict-kind rates are reported (the
  frozen `analyse` writes `fresh_kinds`, `redraw.kinds` and `in_scope_attempts`) next to the
  primary; no theorem is dropped for truncation.

## How a verdict may be read: the arms generate different units (declared before any test sample)

**Fresh** writes a whole proof; **U** rewrites only the final block of an in-scope attempt — a
shorter generation unit. The pilot's cap hits are whole-proof *output length* (truncated prompts 300
vs 309 median tokens), so a final-block redraw is expected to truncate less often on this bank; the
pilot measures no redraw arm, so the size of that gap is unknown before the run.

**Consequence, stated in advance:** part of any positive U − Fresh contrast is a property of the
retry as *deployed* — the redraw spends fewer tokens on cap-limited output — and not only evidence
that the *prefix content* helps. The record therefore reports the frozen `analyse`'s per-arm
`fresh_kinds` / `redraw.kinds` (which count `truncated`) and the realised MDE beside the primary,
and says which channel the contrast includes. The same caveat cuts a null: it bounds the deployed
contrast on this bank, not "the prefix is worthless".

**No truncation-filtered primary or branch.** Truncation is an arm-dependent outcome, so a contrast
conditioned on it may be a labelled descriptive sensitivity but cannot be the primary, a named
secondary that headlines, or a reason to re-read the verdict; nothing else in the frozen rule,
primary, charges, population or bar changes.

## The positive branch is renamed (2026-11-25, before any test sample)

The critic's seventh pass (364, finding 5) read the frozen **CONFIRMED** branch as a prefix-content
confirmation. It is not one: the arms generate different units, and a scope sentence three pages away
does not travel with a verdict string, so the positive branch is renamed **REPLICATED-DEPLOYED** in
`PLAN.md`, in `leansignal/studies/mobench_retest.py` (`RULE`, `verdict()`) and in the self-test, its
meaning fixed in `PLAN.md` "Scope of the positive branch".

| item | before | after |
| --- | --- | --- |
| positive branch label | CONFIRMED | **REPLICATED-DEPLOYED** |
| U − Fresh point / bar / interval | ≥ +1.0 pp / 95% lower > 0 | unchanged |
| primary, charges, population, budgets | 4 eq, λ = 0.1, 180 | unchanged |
| what a positive licenses | "survives on new theorems" | "the retry **as deployed** pays on these theorems", not "prefix reuse is the cause" |

`freeze.json` is re-issued because the plan input and the module hash move; `check-freeze` re-hashes
six inputs. A clean prefix-content inference needs a length-matched control (a fresh arm capped at
the redraw's output distribution, or a redraw from a fixed random prefix); that is an open puzzle,
not a reason to defer the deployed-contrast test.

## Scheduling (2026-11-25, before any test sample)

`instructions/targets.json` closes the compute window at `2026-12-02T00:00:00-12:00` = **2026-12-02
12:00 UTC = 20:00 SGT**, one minute after the abstract deadline (2026-12-01 23:59 AoE = 2026-12-02
19:59 SGT). `checks/compute_guard.py` refuses a GPU job outside the window, so "after the deadline"
(what the first version of this amendment said) is "never". This section replaces the timing bullet.

The test runs **inside the window**, in this queue order:

1. 237's amended free-plan generation, which has the first claim on a free slot;
2. 319's pilot and, if its own gates pass, its full run (priority and go/no-go are that record's);
3. this test, as soon as those release the slots — expected start **2026-11-27**, and in any case
   such that its GPU phases finish before the window closes.

The measured wall is **~10–14 h of GPU time**, mostly on **one** GPU (the redraw arm appends to one
shared work file, so it is one stream; the pilot's ~110 whole proofs/GPU-h and F1's ~700 blocks/GPU-h
give 720 fresh + ~2,400 blocks ≈ 9–10 GPU-h plus model loads), and the two Lean verify passes
(~18 CPU-h over 6 workers) are CPU-only on login-2. Starting by **2026-12-01 08:00 SGT** leaves a
wide margin.

The GPUs have ~169 GPU-h of the 200 h cap left and the wall is ~5.7 days of two GPUs, so this
inserts a test rather than displacing one: 237/319 keep their priority. If the test lands before
the submission, whether it enters the abstract is a separate decision; the paper package does not cite
it now.

## Re-freeze

`PLAN.md` carries this amendment; `freeze.json` is re-issued 2026-11-25 before any test sample, and
`check-freeze` re-hashes the six inputs. The module hash is unchanged (the frozen `analyse` already
reports the format metrics; no code changed). The pilot's valid samples live in
`work/p320/pilot`, are never read by the test, and cannot move the bar.

## GPU-cluster host amendment (2026-11-25, before any test sample)

**Why.** The GPU move repointed `SOURCE_BANK` in the module after this record's freeze
(`04:14:45`), so `assert_frozen` refuses every outcome-bearing phase on `main` today (`module`
`ba69efcf...` against `ab0514a8...`). The diff is that path alone.

**What changes.** The freeze is re-issued through the study's own `freeze` phase; `frozen_at` and
`sha256.module` move, and nothing else: the six input hashes and the rule, primary, budgets and
charges are unchanged, and `check-freeze` prints "6 inputs match; rule and primary unchanged". GPU-cluster
launches pass `--max-num-seqs 4` (the default 18 cannot start at 40,960 tokens on the GPU cluster's
184,448-token cache). The width is throughput, not sampling: the U arm's per-request seeds are
unchanged, and the width is recorded in the generation record.

**What does not change.** Population (180 MathOlympiadBench-test theorems), the 4-equivalent /
charge-0.1 primary, the +1.0 pp bar, the truncation amendment and the pilot gate; no test sample
exists (`work/p320/run` has no `gen/`).

**Re-freeze.** `frozen_at` 2026-11-25T04:14:45+0800 -> 2026-11-25T16:19:51+0800; `sha256.module`
`ba69efcf...` -> `ab0514a8...`. GPU-cluster launch: the test `generate` phase adds `--max-num-seqs 4` and
runs on the free queue with a longer wall than the 3 h H200-cluster queue allowed (the generator resumes
from present rows).
