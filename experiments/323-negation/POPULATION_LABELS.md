# What kind of "false"? The audit's own labels for 323's populations

Pre-sample descriptive (2026-11-25, before any test-split sample). Source: the audit's four
questions, read from the frozen 197 label table; the populations are rebuilt through
`leansignal.studies.negation` (`master_rows`, `guard_sample`), the same code that built the banks.
No sample, proof or outcome is read here. Reproduce with `python3
experiments/323-negation/population_labels.py check`; the machine record is
[population_labels.json](population_labels.json).

| population | n | q1 informal status | q2 faithfulness | q4 error type |
| --- | ---: | --- | --- | --- |
| **primary** (audited "false") | 60 (31 valid / 29 test) | `true_and_unambiguous` **60** | `stronger` 31, `incomparable` 25, `weaker` 4 | `misunderstanding_of_mathlib` 19, `missing_implicit_premise` 18, `misunderstanding_of_informal_statement` 13, `misunderstanding_of_lean` 7, `missing_premise` 3 |
| **guard** (audited true, hard) | 60 (30 / 30) | `true_and_unambiguous` 58, `nl_ambiguous` 2 | `faithful` 51, `weaker` 3, `incomparable` 2, `stronger` 2, `nl_ambiguous` 2 | `none` 51, `misunderstanding_of_mathlib` 5, `nl_ambiguous` 2, `misunderstanding_of_lean` 1, `misunderstanding_of_informal_statement` 1 |
| true-hard universe | 248 | `true_and_unambiguous` 242, `nl_ambiguous` 6 | `faithful` 216, `weaker` 11, `stronger` 8, `incomparable` 7, `nl_ambiguous` 6 | `none` 216, non-none 32 |

- **q2's direction.** The audit's `q2_faithfulness` compares the **original formal statement**
  against the audit's corrected ground truth, not against the informal claim: its summary is headed
  "Compared against golden ground truth `proofnet_verified/`" and its examples read "OG is stronger
  than GT" (OG = the original formalisation, GT = the corrected one). `weaker` therefore means the
  original formalisation is weaker than the faithful one. The four `weaker` primary rows are
  `Rudin_4_15` (test), `Axler_6_2`, `Ireland_Rosen_2_21` and `Ireland_Rosen_4_5` (valid); a
  refutation of a weaker original is still a sound refutation of the statement as written, but it is
  a weaker kind of evidence that the intended claim is false. None of the four is resolved here; the
  clean subset of 56 ([AMENDMENT.md](AMENDMENT.md)) **includes** `Rudin_4_15` and
  `Ireland_Rosen_4_5` (`Axler_6_2` is one of the 3 missing-negation rows and `Ireland_Rosen_2_21`
  is the 1 provable row). The "60/60 mis-formalisation" is the audit's **q1** label
  (`true_and_unambiguous` for every primary row), not a classification this record re-derived.

- **The primary is entirely mis-formalisation.** All 60 rows are the audit's
  `true_and_unambiguous`: the *informal* claim is true and the *formalisation* is what the audit
  refutes. The one `nl_wrong` false row (`Rudin_exercise_4_8a`, the audit's own conflicting entry)
  is not in the class. That is why the study asks whether a search can find a *mis-formalised
  statement*: a verified disproof here is a sound verdict on the formal statement as written, not
  evidence that the mathematical claim is false.
- **The audit refuted 57 of these 60 itself** (58 of the 61 `q3=false` rows; 3 record "negation
  missing"), so the primary measures an 8B's recall at 16 samples against a population the audit
  selected by refuting it — not the base rate of mis-formalisation in ProofNet#. The 57/60 is the
  audit agent's yield, not a fair-compute baseline.
- **The guard is mostly faithful, but not entirely.** 51 of the 60 guard rows carry no audit error
  type; the other 9 are rows the audit already calls non-faithful. A verified guard disproof
  therefore has a ~15% prior on a row whose formalisation the audit already flags, and on the other
  51 it would be a new Lean label; the frozen design hand-reads every guard hit for this reason.
