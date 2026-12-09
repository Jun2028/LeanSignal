# 323 (V3): can an explicit negation search find a mis-formalised statement?

Status: **design frozen** by the commit that adds this file, `leansignal/studies/negation.py`, the
three run banks and `freeze.json`, before any sample of any negated statement exists. The bank build
and the tactic-only arm run on CPU; generation waits for the two-GPU cap (237 holds it). Record 323,
the restart of the statement line (197).

## Question

A prover fails a statement 16 times. Is the **formal statement false** (mis-formalised), or is it true
and merely hard? 197 asked whether the checker's failure signature or the prover's prompt state can
tell; the signature is far below the bar, and the prompt state's apparent signal does not survive
leave-one-textbook-out. This experiment asks the **explicit** question the audit itself answers by
construction: given the statement, can the prover *prove its negation* — exhibit a counterexample —
and at what rate and cost? A Lean-verified disproof is a **sound** answer (it cannot be wrong if Lean
is consistent), unlike a judge or a passive signal; the open question is whether an 8B prover can
find such a proof at a useful rate.

## What is already tested (the population's provenance)

- **197 check side** (merged): on 60 audited-false vs 248 audited-true hard ProofNet# statements,
  all failing 16/16, the check's failure signature transfers at AUROC 0.534 (95% 0.415–0.647); the
  0.70 bar is ruled out at a detection floor of 0.648.
- **197-A1 prompt state** (merged): the prover's prompt-only hidden state reads 0.724 on the test
  split, but the increment over statement text is +0.108 (−0.025 to +0.250), and its 0.583
  leave-one-textbook-out is the textbook cue, not a book-general statement flag.
- Neither is an *explicit* test. The audit's own labels were themselves produced by proving the
  negation in Lean (ProofNet-Verified `q3_provability=false`), and one of its 60 false labels is in
  fact provable (`proofnet_Ireland_Rosen_exercise_2_21`, 10/16; 197), so the label source is
  fallible too. Both facts motivate this experiment: an explicit disproof is verifiable, and a
  verified disproof on an audit-"true" row is a finding, not a bug to hide.

## Prior art (checked 2026-11-24; details in `RELATED_WORK.md` §"The other 2026-11-16 candidates")

- **FormalIn** probes autoformalisers on synthetic corruptions; the gain over text is "a few
  hundredths", it reads informal steps, and it does not test a prover's own statement.
- **FormalMATH** (2505.02735) filters with negation disproofs — a generation step, 1.6% of
  statements filtered, no recall, no cost and no learned detector.
- **Goedel-ProVer-V2** (2508.03613, Sec. 2.2) trained on negations of LLM-judged incorrect
  statements, so a prover's disproof ability is plausible and a null would not be an artifact of an
  unseen task.
- **AXLE** (2606.26442) has a `disprove` tool returning a counterexample or a negation proof, and
  reports no statistics. **Learning to Disprove** (2603.19514) trains on statements already known
  false; there is no router. **InternLM2.5-StepProver** drops problems whose negation is proved, in
  training-time search.
- The open slot: no checked work measures a fixed 8B prover's **recall** at finding the audit's own
  disproofs on a mixed naturally-occurring false/hard-true population, with the true class as a
  soundness guard and the Lean-verified count as the reading.

## Population

Built from the frozen 197 label table (`experiments/197-misformalisation/labels.json`) joined to the
exact bank rows the prover saw (009 `bank-20261113` for the true/unaudited rows; 197
`bank-20261124b` for the false rows). 371 audited statements:

| class | n | valid / test | role |
| --- | ---: | --- | --- |
| mis-formalised (`q3=false`, `q1 != nl_wrong`) | **60** | 31 / 29 | primary class |
| audited-true, unsolved 16/16 | **248** | 123 / 125 | guard population; 60 sampled |
| audited-true, solved 16/16 | 57 | 28 / 29 | not run |
| unaudited | 5 | 3 / 2 | not run |
| audit self-conflict (`Rudin_exercise_4_8a`) | 1 | 0 / 1 | excluded |

The **true guard** is 60 of the 248 hard-true statements, stratified 30 valid / 30 test: within each
split, sort by `sha256('negation-guard/'+name)` and take the first 30. The sample is fixed here,
before any outcome; the other 188 are a follow-up, not silently dropped.

**The primary denominator** is the 60 audit-false rows. A **pre-declared sensitivity** excludes
`proofnet_Ireland_Rosen_exercise_2_21` (the 197 row with a 10/16 proof of the original statement):
its negation cannot be proved, so it can only deflate recall. The primary keeps it (frozen labels);
both are reported.

## Statement construction (deterministic, from the frozen bank rows)

For a bank row whose code is `theorem <name> <binders> : <conclusion> := by`, the negated row is

```
<same imports, opens and informal-statement comment>
theorem <name>_neg : ¬ (∀ <binders>, <conclusion>) := by
```

and `¬ (<conclusion>)` when there are no binders. `<name>_neg` is the theorem name the verifier's
axiom check uses. The binder list and conclusion are split at the first top-level `:` outside
`(){}[]`; the parser is exercised by the module's self-test. The informal-statement comment is kept
(the prover saw it when it failed; the explicit test is run on the same statement file), and the
negation is the only change.

**Compile gate:** every negated statement must compile with `sorry` under the pinned Lean
4.9.0/Mathlib `f0957a7` before the freeze (`check_one`, exactly the `sorry` warning and `sorryAx`
under the new name). A failed statement is a construction bug, not data.

**What this construction can and cannot mean.** A verified proof of `¬ (∀ binders, conclusion)`
proves the *formal* statement false; it does not say which informal claim was mis-formalised, and
the audit's `q1`/`q4` fields are reported only as descriptive subgroups. The informal text is a
comment, not a premise of the disproof.

## Arms, prompts and seeds

Three run directories (the work folder, outside Git), each with its own `bank.json`,
`protocol.json`, `gen/` and `verify/`:

| run | rows | samples | prompt | role |
| --- | ---: | ---: | --- | --- |
| `cued-false` | 60 false | **16** | cued | **primary** |
| `cued-true` | 60 guard | 8 | cued | soundness guard |
| `plain-false` | 60 false | 8 | bare | cue contrast, matched at 8 |

- **Bare** is the frozen Goedel prompt (`rollouts.GOEDEL_PROMPT`) on the negated statement: the
  model is asked to complete the Lean code, with no hint that the statement is false.
- **Cued** adds exactly one sentence before the plan instruction: *"The theorem below is the
  negation of a formal statement that failed every proof attempt; a proof of it is a counterexample,
  so plan how to exhibit one."* The cue is the deployment question (the loop has decided to test the
  statement) and is the only prompt difference.
- Sample seed is `sha256(name/sample)[:8]` on the new theorem name, unchanged from the bank
  protocol; the two false runs therefore share seeds at samples 0–7, so the plain-versus-cued
  contrast is paired by `(statement, sample)`.

## Generation and verification (the frozen protocol, unchanged)

- Goedel-ProVer-V2-8B, local BF16 copy, vLLM 0.8.5.post1 V0, `enable_prefix_caching=false`,
  `temperature=1.0`, `top_p=0.95`, `max_model_len=40960`, `max_tokens = 40960 - prompt tokens`,
  `max_num_seqs=18`. One 1-GPU PBS job per (run, split); six jobs in all; jobs resume by
  (theorem, sample) and may be resubmitted until every sample exists.
- Verification under the frozen 016 policy (`--heartbeats 400000 --cpu-limit 300 --timeout 3600
  --silence 300`), six workers on login-2. A **verified disproof** is a row with `kind ==
  'verified'`: Lean accepts the candidate and its axioms are within {propext, Classical.choice,
  Quot.sound}. Truncated/no-code rows are failures.

## Readings (frozen before generation)

1. **Primary — cued recall at 16 attempts.** Statements in the 60 false rows with at least one
   verified disproof / 60, exact Clopper–Pearson 95% interval, at k = 16. Report the per-attempt
   rate and the cumulative curve over samples 0–15.
2. **Plain contrast.** The same statistic on `plain-false` at k = 8, and the paired difference
   against the first 8 samples of `cued-false` (same seeds): both rates, the discordant-pair counts,
   and an exact McNemar-style interval. Descriptive; no verdict on "the cue works".
3. **Soundness guard.** Verified disproofs on the 60 true-guard rows / 60, exact 95% interval. A
   non-zero count is **investigated row by row**: the candidate proof, the statement, the audit's
   own proof if obtainable, and whether the formal hypotheses are inconsistent (in which case the
   negation is false and the verified proof is a bug, not a discovery). Reported, never dropped.
4. **Tactic-only arm.** For each of the 60 false negations, `decide` / `norm_num` / `omega` /
   `aesop`, each with a 30 s wall limit, no model. Verified count / 60. This is a floor: what Lean's
   own automation finds without a prover.
5. **Cost.** GPU-seconds and output tokens from each run's generation records; Lean CPU-seconds and
   wall from the verify rows; the cost per verified disproof; the same per *abandonable* statement
   (a verified disproof on a false row). The generation records' engine seconds are reported as
   GPU-window time, not PBS walltime.
6. **Descriptive subgroups.** By audit `q4_error_type`, by source split, by whether the negation is
   a negated implication (`∀` present) or a closed proposition, and the named audit-error row.

**Reading categories** (pre-declared; descriptive, not a confirmatory gate — the labels were read in
197 and the test split is not sealed for this question):

- **USABLE** — cued recall ≥ 6/60 (10%) and 0 verified disproofs on the true guard. A sound,
  low-recall abandon signal; the full 248 guard and a stronger search are the follow-ups.
- **LOW-RECALL** — 1–5/60. Sound but rare at 16 attempts; report the cost per flag and the
  per-attempt rate; the channel exists but is not a practical filter at this budget.
- **NONE DETECTED** — 0/60. The exact 95% upper bound is 6.0%; this bounds what the 8B finds at 16
  attempts, not what stronger search or automation could find. No "the statement question is
  closed" wording.

## Power, and what the interval can say

With n = 60, the exact 95% interval is wide: 0/60 → [0, 6.0%], 3/60 → [1.0%, 13.5%], 6/60 →
[3.8%, 20.5%], 12/60 → [10.8%, 31.7%]. The experiment is a capability/feasibility test at this n,
not a precise rate. The true guard's 0/60 upper bound is likewise 6.0%.

## Compute (estimate, to be replaced by the records)

Generation: 60×16 + 60×8 + 60×8 = **1,920 draws**. 197's measured rate was ~100 draws per GPU-hour
at ~20k output tokens per draw, so ≈ **19–25 GPU-h** of the 200-GPU-h window (~180 h left before
237 bills). Six 1-GPU jobs of 3–6 h each, two at a time under the cap. Verification: up to 1,920
Lean candidates under the 016 policy, ≈ 3–6 Lean CPU-h (most fail fast), six workers, plus the
bank compile (120 unique statements, ~8–15 Lean CPU-min) and the tactic arm (≤ 240 checks, 30 min
CPU). One disposable Lean cache on login-2 (`/var/tmp/leansignal-lean49-noh7bpvu`, 3.41 GB),
removed after the run. Analysis: CPU only.

## Order of work

1. Bank build + compile gate (CPU, login-2); tactic arm.
2. Freeze (`freeze.json` hashes the plan, module, inputs, run banks, protocol and the guard sample),
   committed before any generation.
3. Submit when the GPU cap frees (237 holds both slots): two jobs at a time, record the PBS ids and
   the run directory in this record and in 323; resubmit until every sample exists.
4. Verify under the 016 policy; one analysis after all verification; write `README.md` with the
   Compute section and the reading.

## What this cannot say

- Not a deployment detector: one prover, one bank family (ProofNet#), 60 false statements, and the
  base rate is the audit's (60/367), not a proving queue's.
- Not a confirmatory test: the audit labels were read in 197, the test split is not sealed for this
  question, and the reading categories are descriptive.
- Not a measurement of the cue's causal effect at k = 16 (the plain arm is 8).
- Contamination is not ruled out: Goedel-ProVer-V2 was trained on proving negations, and
  ProofNet#/ProofNet-Verified are public; the audit's own negation proofs are shipped in a zip "to
  avoid data contamination" and were produced after the model's training, but memorisation of the
  statements or of similar disproofs cannot be excluded.
- A verified disproof says the formal statement is false, not that the informal claim is false or
  which part of the formalisation is wrong.
- A null bounds this prover at this budget on this population; it does not close the explicit-test
  question (stronger search, other models, or judge-based audits remain).
