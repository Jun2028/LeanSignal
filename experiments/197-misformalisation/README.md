# 197: does a failed check reveal that the statement is false?

**NO DETECTABLE SEPARATION: the check's failure signature transfers at AUROC 0.534 (95% 0.415–0.647)
on 29 audited-false vs 125 audited-true hard statements, so the 0.70 bar is ruled out at this power
(detection floor 0.648); the statement text alone reaches 0.617 (0.505–0.717) and the signature adds
no detectable advantage over it (−0.082, −0.240 to +0.079).** On this population a failed check is a verdict about the
proof, not a signal about whether the claim is false — and one of the 60 audit-false rows is in fact
provable (10/16 samples verify), so the label source is fallible too. The full design is
[PLAN.md](PLAN.md); the read-once output is [analysis.json](analysis.json); the label table is
[labels.json](labels.json); the frozen hashes are [freeze.json](freeze.json). This record closes the
check-side arm of record 197 (detect a false or mis-formalised
statement rather than a hard one).

## Question

ProofNet# carries an external audit: 61 of its 367 audited statements are **provability-false**, and
60 of those have a true informal claim. Among statements a fixed prover fails at 16 samples, does the
check's failure signature — the mix of Lean error kinds and error classes — separate the 60
mis-formalised statements from the 248 audited-true hard ones?

## Population (frozen; built by [labels.py](labels.py))

| class | valid | test | total |
| --- | ---: | ---: | ---: |
| mis-formalised (audit `q3=false`, `q1 != nl_wrong`) | 31 | 29 | **60** |
| audited-true, unsolved at 16 samples | 123 | 125 | **248** |
| audited-true, solved (excluded) | 28 | 29 | 57 |
| unaudited, kept in the 009 bank (excluded) | 3 | 2 | 5 |
| audit rows that disagree with themselves | 0 | 1 | 1 |

**Label provenance (corrected 2026-11-24 21:45 SGT).** Of the 61 `q3=false` rows, the audit's own
`reasoning` field records a Lean negation proof for **58** and "negation ❌ (missing)" for **3**
(`proofnet_Axler_exercise_6_2`, `proofnet_Axler_exercise_6_7`, `proofnet_Dummit_Foote_exercise_8_3_6b`);
the audit's later released taxonomy on `main` has 63 false / 47 ✅, not the pinned 61 / 58. The project
pins `marcusm117/ProofNet-Verified@1604143`, so the primary's disproof evidence covers 57 of 60. The
later taxonomy is not only a count change: it moves 7 of the 366 jointly labelled rows, including
4 of this record's 248 hard-true rows to false and 2 of the 60 primary rows to true;
[375](../375-audit-relabel/README.md) measures what that does to the counts. No 197 read is
recomputed here. The explicit test in 323
reports this 57/3 split and treats a verified disproof on a "missing" row as a new Lean label.

The 61 audit-false rows are the rows the 009 bank builder drops; they are **outside** the sealed
156-theorem ProofNet#-test bank. Kept-row 16-sample outcomes are the merged 038/145 rows, read-only.
The audited-true class fails 16/16 by construction; the audit-false class was expected to fail 16/16,
and the one valid row that does not is kept and reported in the frozen design rather than dropped.

## Design in one paragraph

Build a false-statement bank from the 61 audit-false rows with the 009 builder and its `sorry`
compile check (new `hard-bank --audit unprovable` mode, default behaviour unchanged), generate 16
samples per row under 038/145's *unchanged* protocol, verify under the frozen 016 policy, and test
whether a frozen failure-signature feature vector (kind mix, first-error-class mix, error count)
predicts the audit label out of sample: train on valid, read once on test, with length, TF-IDF,
length+TF-IDF and textbook-prior baselines. The reading is frozen: HELPS at AUROC ≥ 0.70 with a
lower bound above 0.50; NO DETECTABLE SEPARATION if the upper bound is below 0.70; otherwise
INCONCLUSIVE. Power: 29 test positives vs 125 negatives give an AUROC SE of ≈ 0.06 and an 80%-power
detection floor of ≈ 0.65.

## Result

Primary, trained on 31/123 valid and read once on 29/125 test (2,000-replicate theorem bootstrap):

| score | test AUROC | 95% |
| --- | ---: | --- |
| **signature** (frozen model) | **0.534** | 0.415–0.647 |
| kind only | 0.628 | 0.526–0.727 |
| class only | 0.540 | 0.427–0.646 |
| statement length | 0.569 | 0.439–0.686 |
| TF-IDF | 0.622 | 0.510–0.723 |
| TF-IDF + length | 0.617 | 0.505–0.717 |
| textbook prior | 0.616 | 0.504–0.716 |

The signature's upper bound 0.647 < 0.70, so the frozen verdict is **NO DETECTABLE SEPARATION**; the
80%-power detection floor at this population is 0.648, so a ≥ 0.70 signal would have been detected.
Paired contrasts at the same read: signature − TF-IDF+length **−0.082 (−0.240, +0.079)**, signature −
textbook **−0.081 (−0.243, +0.085)**, signature − kind only **−0.094 (−0.208, +0.010)**; the full
signature does not beat its own subsets. Secondaries: pooled out-of-fold 0.558 (0.478–0.634),
valid-only 0.543 (0.433–0.643), test-only 0.575 (0.457–0.684), reverse direction 0.515 (0.412–0.618).

**What the failures actually look like** (test split, false vs audited-true hard): truncated 19.6% vs
14.7%, `lean_error` 80.2% vs 85.3%; first-error class `type_mismatch` 21.1% vs 23.7%,
`unknown_identifier` 11.2% vs 22.8%, `unsolved_goals` 14.7% vs 10.1%; mean captured errors 5.57 vs
6.12. The one axis with a visible gap is **truncation** — a *generation* outcome, not a verifier
verdict — and kind only reaches 0.628 (0.526–0.727), still below the bar.

**The audit contradiction.** `proofnet_Ireland_Rosen_exercise_2_21` (valid) verifies 10 of 16
samples. Its hypotheses are inconsistent: `hl : ∀ p n, p.Prime → l (p^n) = log p` at `n = 0` forces
`l 1 = log 2` and `l 1 = log 3`, so the theorem is vacuously true and the prover's `exfalso` proofs
are correct. The audit's `q3=false` is wrong for this row (its own `q4` already names the missing
implicit premise). The frozen design keeps it in the primary population and `analysis.json` lists it
under `audit_contradictions`; no population, feature or reading was changed after seeing it.

## What this means for the loop

- **A failed check does not supply a resolved statement flag.** With A1 ([197-prompt-state](../197-prompt-state/README.md): same-books 0.713, leave-one-book-out 0.583, increment over text unresolved), the check rules out a ≥0.70 separator and the prompt-state arm is INCONCLUSIVE; neither supplies a resolved book-general statement flag, and the explicit statement test is open (323).
- **The trust gap stands.** Repeated failure is evidence about the proof, not the claim; deciding
  whether to abandon a claim needs an explicit statement test — negation search is the audit's own
  method (FormalMATH's prior art), and LLM faithfulness judges are weak (precision 0.24–0.30,
  2606.29493 / 2606.16541) — not the checker's error text.
- **The audit is an artifact, not ground truth.** A 10/16 proof on an "unprovable" row is reported
  here, not repaired.

## Compute

- **Bank build**: two builds 2026-11-24 11:20–12:02 SGT, 61/61 statements compile with `sorry`, 0
  dropped; ~3 Lean CPU-min on login-2.
- **Generation**: PBS `XXXXXX` (valid) and `XXXXXX` (test), 1 H200 each, 8 h wall reserve.
  Valid: 496 draws, 7,468,533 output tokens, 18,320 s engine time, **5.1075 GPU-h billed**;
  test: 480 draws, 7,206,302 output tokens, 16,085 s, **4.4856 GPU-h billed**; total **9.5931 GPU-h**
  and 14,674,835 output tokens of the 200-GPU-h window. Both jobs were submitted outside
  `compute_guard` and registered in the ledger after the fact; the ledger now carries these numbers.
- **Verification**: frozen 016 policy, six workers, login-2. Valid: 496 samples / 415 unique Lean
  candidates, 605.6 s wall, 3,391.5 child CPU-s; test: 480 / 379, 847.7 s wall, 3,132.5 CPU-s; total
  **6,524.0 Lean CPU-s (1.81 CPU-h)**, 24.2 min wall.
- **Analysis**: 7.5 s wall, 4.1 s CPU, 199.5 MB peak RSS; no GPU, no API. Inputs and hashes are in
  `analysis.json` `inputs`.
- **Lean cache**: disposable cache `/var/tmp/leansignal-lean49-f7rsrnl6` staged on login-2
  (3.41 GB, 4,752 files); removed after the analysis.

## What this does not say

Not a deployment detector (the 16.7% base rate is the audit's, not a proving queue's) and not a claim
that the check cannot tell — the 95% upper bound 0.647 rules out a ≥0.70 separator at this power, not
any signal; scope is development-style ProofNet# statements only, Goedel-ProVer-V2-8B, 16 samples,
one audit, with `truncated` a generation outcome and the one provable "false" row included by design
and reported, not removed.

## Next

The two passive channels are tested: the check's output rules out a ≥0.70 separator at this power
(0.534; upper 0.647), and the prover's prompt state (A1) is INCONCLUSIVE — 0.724 test, +0.108 over
text (−0.025 to +0.250), with 0.583 leave-one-book-out as the declared descriptive secondary. That
does not close the statement question: the explicit test (a judged audit, or a
negation/counterexample search) is open in 323, with the audit's 1-of-60 false-label error as a
known limit. No such run is queued; the reusable artifacts are the 61-row false-statement bank and
the frozen signature module.
