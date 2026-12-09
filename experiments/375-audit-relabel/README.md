# 375: did the external audit's labels move, and do our numbers move with them?

**Label-version sensitivity of 197, 323 and the submission packet; no new sample.** The
ProofNet# audit the project pins (`marcusm117/ProofNet-Verified@1604143`, the Lean 4.28 snapshot)
labels 61 statements provability-false. The project's current `main` (`57c4e00`) labels the same
statements from a later pass, and **7 of the 366 statements both versions label change their
provability verdict: 4 move true→false, 3 move false→true.** All four new false rows sit in the
population 323 calls "audited-true hard", and three are in the test split; two of the 60 primary
false rows are provable in the current taxonomy (both vacuously true); one conflict row outside
the primary moves to true. The current taxonomy also audits one row the pinned table left
unaudited (`Rudin_exercise_4_8b`) and calls it false.

The headline counts move little: statement-level refutation recall **10 of 60 = 16.7%
(8.3-28.5) pinned, 10 of 58 = 17.2% (8.6-29.4) with the two current-true rows removed**, and 10
of 62 = 16.1% (8.0-27.7) if the four current-false rows without a 16-check negation arm count as
misses (one was asked 8 times in the control arm and not refuted; three were never asked); the 16-check false share **19.5% → 20.1%** (60/308 → 62/308); the control arm
**0/60 (upper 6.0%) → 0/59 (6.1%)**, or 0/50 after removing the one false row from the 51
pinned-`none` rows. Every one of the ten Lean-verified disproofs
remains a disproof under both label sets, and one hit's defect class moves. The packet's "none of
60 audited-true controls" is the one sentence this record says needs a scope: one of the 60 is
false in the current revision — a missed refutation, not a false certificate.

## Question

A failed check can be answered by testing the statement, and the submission rests on that test on
one audited bank: 10 of the 60 audit-false ProofNet# statements refuted at 16 attempts, 0 of 60
controls (323), with the failure-depth curve (369) built on the same labels. The labels are an
external artifact with a version history; the project's notes already record that the current
release counts 63 false rows against the pinned 61. This record asks what the counts hide: *which
rows moved, and does our reading change if the current labels are used?* No new generation, no
Lean, just the two tables joined by name.

## What moved

The join maps the taxonomy's `proofnet-<n>` stems through the audit's statement index for the
367 retained problems; each moved row's reasoning was checked against its statement text (the
Munkres rows name the `Icc 0 1`-as-`ℕ` inference the banks contain). The seven co-audited flips:

| statement | split | pinned | current | pinned defect | current defect |
| --- | --- | --- | --- | --- | --- |
| `Axler_exercise_5_24` | test | true | **false** | none | misunderstanding of Lean |
| `Munkres_exercise_13_6` | valid | true | **false** | none | misunderstanding of Lean |
| `Munkres_exercise_21_6b` | test | true | **false** | none | misunderstanding of Lean |
| `Munkres_exercise_24_3a` | test | true | **false** | none | misunderstanding of Lean |
| `Ireland_Rosen_exercise_2_21` | valid | false | true | missing implicit premise | missing implicit premise |
| `Rudin_exercise_4_8a` | test | false | true | nl wrong | none |
| `Rudin_exercise_5_3` | test | false | true | missing implicit premise | misunderstanding of informal statement |

The current audit gives each a counterexample — `finrank U` partially applied (a
function-valued rank read pointwise), `1 / 0 = 0` putting `0` into the K of Munkres 13.6, and
`Icc 0 1` inferred on `ℕ` in Munkres 21.6(b) and 24.3(a). The two
primary rows that move to true are *vacuously* true: one needs an inconsistent hypothesis at
`n = 0`, the other drops `N > 0` from a threshold and is closed by `N = 0`. For that second row the two
passes cannot both be right; this record does not adjudicate which proof is flawed.

## What it changes

| count | pinned (60/248) | current labels |
| --- | ---: | ---: |
| primary false rows | 60 | 58 (two vacuous rows move out) |
| refutation recall on the primary | 10/60 = 16.7% (8.3-28.5) | 10/58 = 17.2% (8.6-29.4) |
| recall if the four untested current-false rows count as misses | — | 10/62 = 16.1% (8.0-27.7) |
| false share of the 16-check failure stream | 60/308 = 19.5% (15.2-24.4) | 62/308 = 20.1% (15.8-25.1) |
| control arm, all 60 | 0/60 (0-6.0) | 0/59 (0-6.1) |
| control arm, pinned `q4 = none` rows | 0/51 (0-7.0) | 0/50 (0-7.1) |
| curve depth-0 false share (369) | 60/365 = 16.4% (12.8-20.6) | 62/365 = 17.0% (13.3-21.2) |
| curve depth-0, negation-measured arms only | 60/365 | 58/361 = 16.1% (12.4-20.3) |
| 197 valid/test false class | 31/29 | 30/28 |
| 197 valid/test hard-true class | 123/125 | 122/122 |

The depth curve itself is not re-estimated. Its negation arm exists for the 60 pinned false
statements only; the four current-false rows have no 16-check negation arm (one was asked 8 times
in the control arm and not refuted), so `b_f` is undefined for them. The all-label row includes them as false (365 statements, 62 false); the
measured-arm row leaves them out (361, 58 false). Both are reported; neither replaces the frozen
read, which stays label-pinned.

## The certificate survives

The ten statements with a Lean-verified disproof are false in both label sets. The disproofs are
machine-checked: whatever the label history, those ten formal statements are false. One hit's defect class moves (`Ireland_Rosen_exercise_5_13`,
missing implicit premise → misunderstanding of Mathlib); the hand-read descriptions in
[talk/refutations.md](../../talk/refutations.md) are unchanged. The four rows the current audit
newly calls false are the part of the current false population with no 16-check refutation arm
(one was asked 8 times in the control arm and not refuted) — which is why "10 of 60" and "10 of
62" are different statements, and why the packet's control sentence should say which version its
60 rows are.

## Limits

- No new sample; three of the four current-false rows were never asked for a negation and the
  fourth only 8 times without a disproof, so their 16-check refutability is unmeasured. Their
  defects resemble one the search has met (`Rudin_5_2`), but that is an analogy, not an estimate.
- The current taxonomy is a later pass by the same project, not an independent audit. Its per-row
  Lean proofs are cited in its reasoning but were not re-verified here; the claim is about label
  *movement*, not about which version is correct.
- The pinned 4.28 label table is used by every record that froze on it; this record does not
  change those records, it measures what the current labels would do to their headline counts.
- The four new false rows all carried `q4 = none` in the pinned table, so nothing in the project's
  records marked them as suspect.

## What would settle it

Run 323's frozen cued negation protocol on the four current-false rows: same statement
construction, prompt, seeds and 16 attempts each. Four statements × 16 attempts is about 2-3
GPU-hours at the measured GPU-cluster rate, plus the negation bank's `sorry` compile gate and Lean
verification (order 3 Lean CPU-hours). The read is descriptive — 0 to 4 statements — and it would
answer the two questions this record leaves: whether the search reaches the Lean-semantics defects
the later audit found, and whether "10 of 62" is a miss rate or an untested denominator. The bank
construction is 323's `negation.py`; a four-row population file is all the new input.

## Files

| File | Role |
| --- | --- |
| [audit_relabel.py](audit_relabel.py) | The read: hash-checks the frozen inputs, rebuilds the 323 populations from `labels.json`, joins the two label sets, writes `analysis.json`; `--self-test` checks the flip rule and reproduces 323's 10/60 interval. |
| [freeze.json](freeze.json) | sha256 of the pinned label table, 323's read, the two external files and this module. |
| [analysis.json](analysis.json) | The one read, including every moved row's current reasoning. |

Reproduce: put the two external files at the paths in `freeze.json`
(`error_taxonomy/proofnet#/results.jsonl` and `data/archive/proofnet-verified-4.28.jsonl` from
`57c4e00`), then `python3 experiments/375-audit-relabel/audit_relabel.py analyse --out
experiments/375-audit-relabel/analysis.json`. The rebuilt populations match 323's `guard.json` and
`cued-false/bank.json` exactly; the script asserts the counts and the 51-row `q4 = none` subset.

## Compute

CPU only on the login host: two JSONL reads (367 + 367 rows), the repository's label table and
323's JSON; one analysis run of under a second. No GPU, Lean, generation, model or API call.
The two external files (139 kB and 548 kB) are a disposable copy under
`work/audit-relabel/`; remove them after the record is read.
