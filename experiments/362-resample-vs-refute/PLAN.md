# 362: after 16 failed checks, resample the original or search its negation at an equal 8-check budget?

Status: **design frozen** by the commit that adds this file, `leansignal/studies/resample_refute.py`,
the run bank, the saved 323 8-check read and `freeze.json`, before any sample at indices 16-23 of
any statement existed. The negation arm is read-only from 323; the original arm is the only new
generation. The pre-freeze design review and the compute amendment are in
[Pre-freeze review](#pre-freeze-review-and-amendments). One GPU job on the GPU cluster's free queue runs the
generation; one finish systemd unit owns verification, the frozen reading, the record commit and
the issue comment (see [Compute](#compute)).

## Question

A proving loop has just spent 16 Lean checks on a formal statement's proof attempts and every one
failed. The next check is a choice between two actions:

- **A (resample).** Draw another sample of the **original** statement and check it as a proof.
- **B (refute).** Draw a sample of the statement's **negation** and check it as a disproof.

At an **equal budget of 8 further Lean checks per statement**, which action returns more statements
with at least one verified result, on which class of statement, and at what cost? The answer is the
payoff matrix a router needs for the refutation search, and the equal-budget cost comparison the
submission is missing. 323 measured B alone (10 of 60 audited-false statements disproved at 16
samples, 0 of 60 audited-true-hard controls); it did not compare B with the default action A.

## What is already established (the frozen inputs)

- **323** (record `experiments/323-negation/`): Goedel-ProVer-V2-8B, given the negation of a
  statement that failed 16/16, produced Lean-verified disproofs for **10 of 60** audited-false
  ProofNet# statements at 16 samples (16.7%, exact 95% 8.3-28.5; valid 7/31, test 3/29) and **0 of
  60** audited-true-hard controls at 8 samples (exact upper 6.0%). The false rows' 16 samples are
  `cued-false`; the guard's 8 are `cued-true`. Both arms were verified under the frozen 016 policy.
- **197** (record `experiments/197-misformalisation/`): the 16/16 failures of the false rows and
  the audit labels; one false row, `proofnet_Ireland_Rosen_exercise_2_21`, is provable on the
  original (10/16 verified in the saved 16 draws), a known audit-label error.
- **038/145** (records `experiments/038-proofnet-valid/`, `experiments/145-lemma-consensus/`):
  the 16 original proof attempts that selected the hard-true guard rows; the 009 hard bank holds
  the statements and the official prompt.

The saved rows give B at 8 checks directly (first 8 of 16 for the false class, all 8 for the guard);
A has never been sampled at indices 16-23, so its 8-check yield is the open quantity.

## Population (exactly 323's 120 statements, no re-selection)

| class | n | valid / test | role |
| --- | ---: | --- | --- |
| audited-false (`q3=false`, `q1 != nl_wrong`) | **60** | 31 / 29 | the class B was built for; A is label-constrained here |
| audited-true, unsolved 16/16 | **60** | 30 / 30 | the 323 guard sample; the informative A cell |

The guard is 323's frozen sample: within each split, sort the 248 hard-true rows by
`sha256('negation-guard/'+name)` and take the first 30. The population is reconstructed by
`leansignal.studies.negation.master_rows()` / `guard_sample()` from the frozen
`experiments/197-misformalisation/labels.json` joined to the exact bank rows the prover saw (197
`bank-20261124b` for the false rows, 009 `bank-20261113` for the guard rows). The run bank re-checks,
per statement, that the 16 original draws exist with samples 0-15 and that **119 of 120 have zero
verified original draws**; the known row has 10 verified. A verified proof on an audited-false row is
therefore an audit-label finding, reported separately from the routing read (see
[Adjudication](#adjudication-and-findings)).

## Arms, budget and provenance

Both arms cost **8 Lean checks per statement**. The 16 checks that selected the population are
already spent and are not part of either budget: A draws 8 new samples after the failure, B uses the
first 8 of the post-failure negated samples 323 saved.

### A: resample the original (new generation)

| item | frozen value |
| --- | --- |
| samples | 8 per statement, **indices 16-23** (indices 0-15 are the 16 existing failed draws) |
| seed | `sha256(name/sample)[:8]` for `sample` in 16..23 |
| prompt | the bank `prompt` field: the official `DeepSeekCoTHandler.prover_inference` prompt the 16 existing draws used |
| statement | the original `lean4_code` (197 bank for false rows, 009 bank for guard rows) |
| model | Goedel-ProVer-V2-8B, local BF16 copy |
| decoding | T=1.0, top-p 0.95, `max_model_len` 40,960, `max_tokens = 40,960 - prompt tokens` |
| engine | vLLM 0.8.5.post1 V0, `enable_prefix_caching=false`, `--max-num-seqs 4` (GPU-cluster A40) |
| verification | frozen 016 policy against the original statement, axiom check on the original name |

The seeds are new and distinct from the 16 existing seeds for every statement (checked at the bank
build; a collision is a construction error, not data). The host differs from the historical H200
runs (the GPU cluster's free queue is an A40); decoding and the per-request seed are unchanged, and batching
width is throughput, not sampling. The bank `prompt` field is verified equal to
`GOEDEL_PROMPT.format(statement=lean4_code.split(':= by')[0] + ':= by sorry')`, and the saved 16
draws' generation rows carry `sample_seed(name, s)` for s = 0..15 (checked for all 120 statements).

### B: search the negation (read-only 323)

| item | frozen value |
| --- | --- |
| false class | `cued-false` **samples 0-7** of the saved 16 (first 8 in the frozen sample-index order) |
| true-hard class | `cued-true` **all 8** saved samples |
| prompt | the 323 cued prompt: the bare Goedel prompt plus one sentence saying the theorem is the negation of a statement that failed and a proof is a counterexample |
| verification | frozen 016 policy; `kind == 'verified'` is a verified disproof |
| generation | none |

The 8-sample subset is the **first 8 sample indices**, fixed before any outcome and identical to
the frozen 323 analysis's `cued_at_8`; it is never selected by outcome. The extraction freezes a
per-row record (sample, kind, code hash, CPU seconds) and the SHA-256 of every source verify and
generation file, so a moved input invalidates the freeze. At the bank build the saved rows have no
gaps: 16/16 false samples and 8/8 guard samples for all 120 statements, and every compiled row
carries the frozen 016 policy.

The two arms differ in more than the target statement: B carries the 323 one-sentence cue and A
uses the official prompt. That is the right comparison for **deployment** (the loop's refutation
action is the cued search), but the cue is not isolated here; 323's bare-prompt `plain-false` arm
is the cue contrast, not this record. The claim is about these two prompt+target packages, not
"the statement alone".

## Primary read (frozen before generation; descriptive)

At **k = 8 checks per statement**, per class (false, true-hard), pooled, and per split:

1. **A yield:** statements with at least one verified proof / n, with an exact Clopper-Pearson 95%
   interval.
2. **B yield:** statements with at least one verified disproof / n, exact 95% interval.
3. **Paired 2x2:** both / A-only / B-only / neither; the exact McNemar p (two-sided, on the
   discordant pairs) and a statement-level paired bootstrap interval for B - A (10,000 reps, seed
   20261126). The paired counts are the primary evidence; the intervals are exact per arm.
4. **Union:** statements caught by either arm over 8+8 checks, exact interval. The union is the
   16-check ceiling, not an equal-budget arm; it is reported next to B@16 (323's 16-sample number)
   and the class-routed oracle.
5. **Router quantities:** the **class-routed oracle at 8 checks** (pick the better action per class
   using the observed per-class yields), the two **no-signal** policies (A on everyone, B on
   everyone) and the union. The record gives the payoff matrix; it does not claim a router exists
   (the 360 judge is the router candidate).

**Outcome labels** (a description of the point estimates at n = 60, not a confirmatory gate):
`CLASS-CONDITIONAL (search negation on false, resample on true-hard)` when B > A on false and A > B
on true-hard; `NEGATION WEAKLY DOMINATES` when B >= A on both with a strict gain; `RESAMPLE WEAKLY
DOMINATES` symmetrically; `MIXED` otherwise; `NEITHER ACTION YIELDS` when all four cells are zero.
The exact intervals and paired counts are the inferential content; no threshold decides "works".

No test-label tuning: nothing is fitted or selected on outcomes; the test half is reported beside
the valid half and pooled, and its labels were already read in 197 (this question is not sealed on
them).

## Secondary (pre-registered, descriptive)

- **At 4 checks:** the same per-class cells for both arms (A's first 4 fresh samples, B's samples
  0-3), showing how front-loaded each yield is.
- **At 16 checks:** B's frozen 323 primary (10/60 false, 0/60 guard). A has only 8 fresh samples,
  so it has **no 16-check cell**; the 16 known-failed draws are not re-counted as new budget.
- **Cost per verified result:** output tokens, GPU-minutes and Lean CPU-seconds per verified
  statement, pooled and per class, read from the run records. A's GPU time is the measured engine
  time on the A40; B's is an **A40-equivalent estimate** from its exact token count at the measured
  81.5 tok/s, because 323's recorded GPU hours are mostly H200 and are not comparable raw. B's Lean
  CPU time is exact for its first-8 verify rows. A class with no verified statement reports "no
  verified result", not infinity.
- **Known audit-label error (`proofnet_Ireland_Rosen_exercise_2_21`, 10/16 originals verified):**
  kept in the primary by the frozen labels; the pre-declared sensitivity excludes it from the false
  class (n = 59) and the pooled table (n = 119). Its A and B outcomes are reported separately.
- **By split:** both classes' valid/test cells, descriptive.
- **Any B success on an audited-true row** is investigated row by row (candidate proof, statement,
  audit label, axiom list) and reported as a finding, never silently counted as a routing win.

## Adjudication and findings

- **A verified proof on an audited-false row** is an audit-label finding. The frozen primary counts
  it (the labels are not changed after the fact); the record lists every such row and its samples,
  and the pre-declared sensitivity excludes the one known row. A second such row would be a new
  label finding, reported separately; it is not removed from the primary.
- **A verified proof on an audited-true-hard row** is the resample recovery the true class exists
  to measure; it is counted and listed.
- **B verified disproof on an audited-true-hard row** is a soundness finding (a true statement
  cannot have a counterexample); it is investigated as in 323 AMENDMENT/AMENDMENT-2 and reported,
  not dropped.
- **Timeout, silence, CPU-limit and truncated draws count as failures** under the frozen policy; a
  missing row is an incomplete population, and the reading refuses it. No row is re-verified unless
  it is missing; the negation arm is never re-verified.

## Power and what the intervals can say

With n = 60 per class the exact intervals are wide: 0/60 is [0, 6.0%], 1/60 [0.04, 9.2%], 8/60
[5.9, 24.6%], 10/60 [8.3, 28.5%]. A paired difference carried entirely by discordant statements
needs **at least 6** discordant statements one way for a two-sided exact McNemar p < 0.05 (5 gives
p = 0.0625). The experiment is a capability/payoff comparison at this n, not a precise rate; a null
means the difference is below the interval's resolution, not that the actions are equal.

## Compute

The brief estimated 960 fresh draws at about 3.5 GPU-hours and a 6-hour job. That is the 323
**H200** rate; the GPU cluster's free queue is an **NVIDIA A40**. The measured A40 rate from 323's saved
test-tail job is 2,129,650 output tokens in 26,136 s = **81.5 tok/s** aggregate at
`--max-num-seqs 4` (job `XXXXXX`, `resources_used.walltime` 7:17:26). The 16 existing draws of
these 120 statements average 13,496 output tokens per draw, so 960 fresh draws are about
**12.95M tokens ≈ 44 GPU-hours**. A 6-hour job would generate roughly 130 draws and could only
produce a partial read.

**Amended compute plan (design unchanged):** one 1-GPU job on `auto_free`, **walltime 48 h** (the
`gpu` queue's maximum), `--max-seconds 169200` (47 h of generation, leaving model load and cleanup),
`--max-num-seqs 4`. The engine fits 4 full-length sequences in the 184,448-token KV cache and
refuses preemption; there is no faster width on this host. If the job stops short, the finish unit
resubmits the **same frozen command** for the missing `(theorem, sample)` pairs (the generator
resumes by row), up to two resumes, before the fixed read deadline **2026-12-01 12:00 SGT**. If the
population is still incomplete at that instant, the unit posts an incomplete-population status and
**no partial verdict**; the read refuses a partial population.

- Generation: one job, 1 GPU, 48 h requested; actual PBS accounting from the job id, engine time
  from the `generate-*.json` records, tokens from the saved draws.
- Lean verification: 960 candidates under the frozen 016 policy, six host-wide workers, on the
  login host's shared pinned cache `/var/tmp/leansignal-lean49-cey2ibk_` (Lean 4.9.0/Mathlib
  `f0957a7`, archive SHA-256 `d48db361...`); CPU-seconds from the verify rows.
- Bank build: 120 original statements compile-gated with `sorry` on CPU (`bank-summary.json`).
- Analysis: CPU only; no GPU, no model tokens.
- Storage: the work folder `work/leansignal-362` (outside Git) holds the draws, proofs
  and records; no new Lean/Mathlib install is created.

## Pre-freeze review and amendments

A read-only design review of the brief (without repository access, so the file-level provenance
checks below were done separately) and a self-review found these points; all are incorporated above and none changes the comparison after
any sample, because no sample exists yet.

1. **Compute (the substantive amendment).** 3.5 GPU-h / 6 h was the H200 rate; the measured A40
   rate makes the arm ~44 GPU-h. Changed to one 48 h job with a frozen resume and a fixed deadline;
   the design, population, arms and read are unchanged.
2. **Cue optionality.** An optional `plain-false` cue sensitivity was dropped: reading it only "if
   complete by read time" would make the analysis depend on an arm still generating. The record
   states instead that the comparison is between two deployment packages and that the cue is not
   isolated here.
3. **The false-class A cell is label-constrained.** 119/120 statements failed 16/16; A on the false
   class can only find audit errors. The plan states this and pre-registers the adjudication and the
   known-row sensitivity; the informative cell is the true-hard A rate against B's zero there.
4. **The union and the class oracle are different quantities.** The union is a 16-check ceiling; the
   class-routed oracle picks the better action per class at 8 checks. Both are reported, separately
   labelled.
5. **B has already been observed.** The 8-check subset is the first 8 sample indices, with per-row
   and file hashes frozen before A exists; no gaps (16/16 false, 8/8 guard) were verified at the
   bank build.
6. **Fresh and same-action provenance.** The exact bank prompt, seed formula and 16 existing draws
   were re-checked per statement (prompts equal the official prompt string; seeds equal
   `sha256(name/sample)[:8]`; no fresh/old seed collision); the only changed condition is the host,
   stated above.
7. **Conditioning, power and scope.** A estimates P(a verified proof in 8 further draws | 0/16); the
   McNemar detection threshold and exact interval widths are stated; the "What a null bounds"
   paragraph below is the scope.
8. **No partial read.** The finish unit reads only a complete 960/960 generation and 960/960 verify
   population before the fixed deadline; otherwise it posts the incomplete status.

## What a null or a positive bounds

This is one prover (Goedel-ProVer-V2-8B), one 120-statement audited ProofNet# population, one
decoding configuration and 8 checks per arm. It compares two deployment packages, not the statement
change alone: the negation arm carries the 323 cue and the resample arm the official prompt; the
cue is not isolated here. The resample arm is conditioned on the 16/16 failure, so it estimates the
marginal value of more samples after a failure, not a general resample rate. The class labels are
the audit's, read in 197: a verified proof on an audited-false row is a label finding, and a
verified disproof on an audited-true row would be a finding, not a routing win. At n = 60 a null
bounds the difference below the interval's resolution (a paired difference needs at least 6
discordant statements one way to reach a two-sided exact p < 0.05); it does not establish equality,
a universal routing policy, or the result for a stronger prover, a larger budget, a different cue,
or a proving queue's base rate. The false-class resample cell is label-constrained by construction;
the informative cell for routing is the true-hard resample rate against the negation arm's zero
there.

## Order of work

1. Bank build: reconstruct the population, join the original statements and prompts, extract and
   hash the saved 323 8-check rows, compile-gate the 120 originals (CPU/Lean, no GPU).
2. Freeze: `freeze.json` hashes the plan, module, source labels/banks, run bank, protocol, negation
   read, 323 banks/guard and the compile gate; `check-freeze` against the staged work folder.
3. Submit one 48 h GPU job from the freeze commit; record the job id in the record and on the live
   board.
4. Arm the finish systemd unit: poll the generated rows, drain verification with the frozen policy,
   resubmit the same command if short, run the frozen `analyse` only on a complete population,
   commit `analysis.json` and `RESULT.md` on the record branch, and post the read.
5. One change with the record, plan, module, freeze and evidence; no paper or `strategy.md` edit.

## What this cannot say

- Not a deployment detector or a router: it measures the payoff of two actions on one audited
  population; the router itself is the 360 judge candidate, not measured here.
- Not the cue's causal effect: both arms carry different prompts by design for deployment.
- Not a general resample rate: the population is conditioned on 16/16 failure.
- Not "the negation search is a universal policy": one prover, one bank family, 8 checks.
- Contamination is not ruled out: the statements are public and the prover was trained on
  negations.
- A verified disproof says the formal statement is false, not which informal claim was
  mis-formalised; a verified proof on a "false" row says the audit label is wrong, not that the
  informal claim is true.
