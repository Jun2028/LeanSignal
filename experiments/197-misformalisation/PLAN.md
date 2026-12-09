# 197: does a failed check reveal that the statement is false?

**Status: design frozen, generation running.** Record 197 (the parked mis-formalisation line) is un-parked for its check-side arm. This record tests whether the
*checker's own output* separates a mis-formalised statement from a true-but-hard one, on the only
labelled population the project holds.

## Question

ProofNet# carries an external audit (`marcusm117/ProofNet-Verified@1604143`): 61 of its 367 audited
statements are **provability-false** — the audit proved the negation in Lean — and 60 of those have
a true informal claim (`q1_informal_status = true_and_unambiguous`), i.e. the *formalisation* is
wrong. A prover that spends 16 samples on such a statement fails 16 times, exactly as it does on a
true theorem that is merely hard. **Among statements a fixed prover fails at 16 samples, does the
check's failure signature — the mix of Lean error kinds and error classes — separate the 60
mis-formalised statements from the 248 audited-true hard ones?**

This is the loop's deepest trust failure in miniature: a check that fails is not evidence that the
claim is wrong, and a loop that treats repeated failure as evidence will burn budget on false claims.
If a cheap signature separates them, the loop can abandon the claim; if nothing does, the check
buys only a verdict about the proof, never about the statement.

## Prior art (checked 2026-11-24; details in `RELATED_WORK.md` §"The other 2026-11-16 candidates")

- **FormalIn** (github.com/Ighina/FormalIn) probes four autoformalisers on *synthetic corruptions*;
  its gain over text is "a few hundredths" and its authors call it corruption detection.
- **FormalMATH** (2505.02735) filters with negation disproofs — a *generation* approach, not a
  failure-signature one; **Goedel-ProVer-V2** trains on negations of LLM-judged incorrect statements.
- **ProofNet-Verified** is the audit that supplies the labels; **2606.29493** ("Faults in Our Formal
  Benchmarking") and **2606.16541** ("The Faithfulness Gap") show that LLM judges of faithfulness are
  weak (precision 0.24–0.30) and certify equivalence rather than detect unprovability.
- **154** is a different task (the prover's own intermediate false lemmas, 1.5% of failed attempts).
- The open slot is the one this record takes: no checked work uses a *prover's own failure output* on
  naturally occurring audited mis-formalisations, with text/textbook baselines and a frozen reading.

## Population (frozen in `labels.json`, built by `labels.py`)

| class | valid | test | total |
| --- | ---: | ---: | ---: |
| mis-formalised (audit `q3=false`, `q1 != nl_wrong`) | 31 | 29 | **60** |
| audited-true, unsolved at 16 samples (`q3=true`, `solved16=0`) | 123 | 125 | **248** |
| audited-true, solved at 16 samples (excluded: not a failure) | 28 | 29 | 57 |
| unaudited, kept in the 009 bank (excluded: no label) | 3 | 2 | 5 |
| audit rows that disagree with themselves (`Rudin_exercise_4_8a`: index 168 `nl_wrong`/false, index 351 `faithful`/true) | 0 | 1 | 1 |

- The 61 false rows are the rows the 009 bank builder drops (`proofnet/audit_unprovable: 61`); they
  are **outside** the sealed 156-theorem ProofNet#-test bank, so no sealed-population result is
  touched. The 16-sample outcomes of the kept rows are the merged 038 (valid) and 145 (test) rows,
  read-only.
- The comparator population is therefore 60 vs 248: every theorem in both classes fails all 16
  samples, so difficulty-at-16 is held fixed by construction. The only observable difference is how
  the failures look.
- Five kept bank rows are unaudited and are excluded from both classes; two of them are in the test
  split. The audit-conflict row is excluded from the primary class and reported separately.

## Design

1. **Bank (`hard-bank --audit unprovable`).** The 61 audit-false ProofNet# statements, built by the
   009 builder with its exact naming, prompt, `sorry` compile check and pinned toolchain; no model
   outcome or reference proof is read. The builder's default (drop audit-unprovable) is unchanged;
   the new flag only adds a mode. **This bank is a false-statement bank: never use it as a hard bank.**
2. **Generation.** 16 samples per statement with Goedel-ProVer-V2-8B under 038/145's *unchanged*
   protocol (vLLM 0.8.5, T=1.0, top-p 0.95, 40,960-token context, `max_tokens = context - prompt`,
   seed `sha256(name/sample)[:8]`, official DeepSeekCoTHandler prompt). Two 1-GPU PBS jobs, one per
   split, ≤ 4 GPU-h each; the run dir holds `protocol.json` (this record's copy).
3. **Verification.** The frozen 016 policy (`--heartbeats 400000 --cpu-limit 300 --timeout 3600`),
   six workers, Lean 4.9.0/Mathlib f0957a7 through the host-wide slots.
4. **Signature (frozen feature family, no fitting before the reading).** Per theorem, from its 16
   verdict rows:
   - the `kind` distribution: `verified`, `lean_error`, `truncated`, `timeout`, `cpu_limit`, `silence`;
   - for `lean_error` rows, the class of the **first captured error line** in the row's 4,000-char
     diagnostic tail, over a frozen 9-class taxonomy (`heartbeat_timeout`, `unsolved_goals`,
     `unknown_identifier`, `type_mismatch`, `invalid_access`, `tactic_failure`, `parse_error`,
     `elaboration`, `no_goals`) plus `other` and `none`; the regexes are in
     `leansignal/analysis/misformalised.py`, extending E's frozen shallow-class table to full-proof
     diagnostics (see the AMENDMENT in `freeze.json`: the extension was measured on the hard-true
     comparator rows only, before any audit-false sample existed, and it cut `other` from 22.2% to
     2.2% of their captured first errors);
   - the mean number of captured `error:` lines per failed row (capped at 20).
5. **Model.** L2 logistic regression (C by inner 5-fold theorem CV on the *training* split only,
   features standardised) on that vector, trained on valid, read once on test; plus out-of-fold
   scores pooled over both splits. Baselines on the same folds: statement character length; TF-IDF
   (unigrams, min_df 2) logistic; length + TF-IDF; textbook prior (the name's prefix before
   `_exercise_`, i.e. Artin/Rudin/Axler/…).
6. **Power.** 29 test positives vs 125 negatives give an AUROC SE of ≈ 0.060; the one-sided 80%-power
   detection floor is ≈ 0.65, so a signal at the 0.70 bar is detectable and a null can rule out ≥ 0.70.

## Frozen reading

Primary: the signature model's **transfer AUROC on the test split** (29 vs 125), 95% theorem
bootstrap (2,000 replicates) and the paired difference against the best text baseline.

- **HELPS** if the point ≥ 0.70 **and** the lower bound > 0.50.
- **NO DETECTABLE SEPARATION** if the upper bound < 0.70 (the bar is ruled out at this power).
- **INCONCLUSIVE** otherwise (point below the bar with an interval that reaches it); report the point,
  the interval and the detection floor, never "the check cannot tell".
Secondaries: out-of-fold pooled AUROC; the valid-only fold assignment; per-class AUROC for the three
audit error types with n ≥ 10 (`missing_implicit_premise`, `misunderstanding_of_mathlib`, …); the
`kind`-only vs `class`-only decompositions; a deployment reading (at the 10% false-positive rate on
hard-true statements, what fraction of mis-formalised ones are flagged) only if the primary HELPS.
Every reading is descriptive of this population; no claim about other benchmarks or provers.

## What this does not say

- **Not a detector evaluation on a deployment stream.** The 16.7% ProofNet# base rate is the audit's,
  not a proving queue's; no budget or wall-clock saving is claimed here.
- **Not a claim that the audit is perfect.** Its labels are the ground truth of this study, one row
  disagrees with itself and is excluded; a verified sample on a false row would be reported as an
  audit contradiction, not silently dropped.
- **Not the prompt-state channel.** 197's A1 (does the model's own prompt state see it?) is deferred;
  this record takes the check-side channel first because it is the one the loop consumes, and its
  bank is the reusable artifact for A1.
- **`truncated` is not a verifier verdict.** It means the sample produced no code under the 40k
  context; it is a generation outcome and part of the signature.

## Files

| File | Role |
| --- | --- |
| `PLAN.md` | this design |
| `labels.py`, `labels.json` | the audited label table (371 rows) and its build/check |
| `protocol.json` | the frozen 038/145 generation protocol, unchanged |
| `leansignal/harness/rollouts.py` | `hard-bank --audit unprovable`: the false-statement bank mode |
| `leansignal/analysis/misformalised.py` | the frozen signature extraction, model fitting and reading |
| `freeze.json` | hashes of the plan, labels, protocol, modules and bank; the AMENDMENT before generation |

## Compute (planned, recorded at completion)

Generation: 61 × 16 = 976 draws, 2 jobs × 1 GPU, ≤ 8 GPU-h total (145 measured 14.43 GPU-h for 2,496
draws, so the expectation is ≈ 5.6 GPU-h). Verification: ≤ 976 candidate checks at ≤ 3600 s wall /
300 CPU-s each, six workers, ≤ 12 Lean CPU-h and ≤ 6 h wall. Analysis: CPU only, minutes. No API.
