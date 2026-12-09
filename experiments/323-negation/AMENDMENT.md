# Amendment — 2026-11-24 21:45 SGT, before any sample

**Trigger.** A prior-art/validity check of the audit's released taxonomy found that the audit's own
`reasoning` field does not record a Lean negation proof for every `q3_provability=false` row. The
pinned source (`marcusm117/ProofNet-Verified@1604143 error_taxonomy/proofnet#/results.jsonl`, the
project's `009-hard-bank/sources/audit.jsonl`) has 367 rows, **61** `q3=false`: **58** record
`1. negation ✅` and **3** record `1. negation ❌ (missing)` —

| row | split | audit `q4` | the audit's own words |
| --- | --- | --- | --- |
| `proofnet_Axler_exercise_6_2` | valid | misunderstanding_of_lean | "negation ❌ (missing) … the wrong formalization puts redundant type classes … Not sure if the original statement is strictly wrong." |
| `proofnet_Axler_exercise_6_7` | valid | misunderstanding_of_mathlib | "negation ❌ (missing proof) … Notational di…" |
| `proofnet_Dummit_Foote_exercise_8_3_6b` | test | misunderstanding_of_lean | "1. negation ❌ … The propositional equality doesnt give R a quotient stru…" |

All three are in the 60-row primary class. The audit still labels them `q3=false`; what is missing is
the audit's *Lean disproof*, not the label. Separately, the audit's **later** released taxonomy on
`main` has 63 false rows and 47 ✅, not the pinned 61/58 — the audit's provenance changed after the
pin. The project uses the pinned commit, hashes it in the freeze, and records the difference here
rather than resolving it.

**What changes.** Nothing in the population, bank statement, prompt, protocol, seeds or generation:
the primary remains the 60 audit-false rows at 16 samples, the guard 60 of the 248 hard-true rows,
and the USABLE / LOW-RECALL / NONE reading still uses the frozen 60-row primary (so the bar does not
move after the freeze). The analysis adds three **pre-declared descriptive cuts**:

1. **by negation status** — recall on the 57 rows whose audit reasoning records a Lean negation
   proof, and on the 3 marked missing;
2. **clean subset (56)** — the 57 minus `proofnet_Ireland_Rosen_exercise_2_21`, whose original
   statement is provable 10/16 (197), so its audit negation proof is not a valid disproof target;
3. **new labels** — a verified disproof on any of the 3 "missing" rows is a **new Lean label** the
   audit did not have. It is reported separately and is not counted as a recall failure.

**Provenance wording.** The 197 record's "the audit proved the negation in Lean" is qualified to
**57 of the 60** for this population. The audit's label is unchanged (`q3=false` for all 60); the
missing evidence is a provenance fact, not a relabel. The correction is recorded in
`experiments/197-misformalisation/README.md`.

**Freeze.** Re-issued before any sample with the amended module, the audit source and index as
hashed inputs, and this amendment as a hashed input; the plan is unchanged. `check-freeze` re-hashes
every input. The superseded freeze is in git history and no sample existed at
either freeze.

**Also checked.** The three rows' negations are now in the bank and compile with `sorry` (all 120
statements pass the gate); the tactic floor and prompt-length gate are unchanged. No model sample of
any negated statement exists.
