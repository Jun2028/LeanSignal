# 368: the resample rate on the full audited-true-hard failure population

**Pre-registration, written before any sample at indices 16-23 of any of the 188 statements
existed.** Related to (the 362 equal-budget bet); it extends the resample (A) arm of
[362](../362-resample-vs-refute/PLAN.md) to the statements 362 does not cover.

## Why

The deployment decision (362's [DECISION.md](../362-resample-vs-refute/DECISION.md)) needs
*q*₈, the share of audited-true-hard statements that yield a verified proof in 8 fresh draws
after failing 16. At the audited 19.5% false share a negation search beats resampling iff
*q*₈ < 3.23%; **certifying** negation under the frozen rule needs *q*₈'s 95% upper bound below
1.44%, which takes about **255 zero-hit statements**. The audited population has **248**
audited-true 16-check failures, so the frozen conservative rule can never certify negation at
that base rate; a zero result over all 248 bounds *q*₈ at 1.48%, 0.04 points short. 362's 60
statements bound it at 6.0% — uninformative. Measuring the remaining 188 makes *q*₈ precise
enough to state the decision as a posterior probability over the measured rates, which is the
reading this record pre-declares alongside the frozen rule.

## Population (frozen before any sample)

The 248 audited-true ProofNet# statements that failed all 16 original checks under
Goedel-ProVer-V2-8B (197's frozen labels: audit `q3 = true`, `solved16 = false`), minus 323's
60-statement guard, whose rule is `sha256('negation-guard/' + name)` within each split, first 30
per split. The remaining **188** (93 valid, 95 test) are selected by complement of a hash rule
fixed before any outcome; no statement is chosen by its result. Every row's 16 existing draws
are re-checked to be 0/16 at bank build, and the row's prompt is asserted to be the exact bank
prompt the 16 existing draws used.

## Arm and protocol (identical to 362's resample arm)

- **Generation.** Goedel-ProVer-V2-8B, the official Goedel prompt, `temperature 1.0`, `top_p
  0.95`, `max_model_len 40960`, samples **16-23**, seed `sha256(name/sample)[:8]`, engine width
  4. Four `rollouts generate --shard K/4` jobs share the work folder; a draw that reaches the cap
  is a failed check. No negation generation: this record measures *q*₈ only, and reads *b*_f from
  323's frozen 8/60.
- **Verification.** The frozen 016 policy (`--heartbeats 400000 --cpu-limit 300 --timeout 3600
  --silence 300`) against the **original** statement, axiom check on the original theorem name,
  via `rollouts verify`.
- **Compute.** ≈64 A40 GPU-hours on the GPU cluster's **paid** `auto` queue (four 18 h shards; the free
  queue's two slots are held by 362, 319 and 337), meter to the `gpu` 200 GPU-hour budget;
  ≈3 Lean CPU-hours (an original-statement refusal costs ~5 CPU-s, not the 146 of a negation).

## Read (frozen)

- **Primary.** *q*₈ = share of the 188 statements with at least one verified result in 8 fresh
  draws; exact Clopper–Pearson 95% interval.
- **Combined (pre-declared decision read).** The same statistic over 248 statements: this
  record's 188 plus 362's frozen 60-statement true-hard arm, read from its `analysis.json` when
  it lands. Disjoint statement sets, same population, same protocol; no outcome-dependent
  pooling. If 362 is not read, the 188-statement primary is complete on its own and is reported
  alone.
- **Decision reading, pre-declared now.** (a) 362's conservative rule at the audited false
  share, at 60, 188 and 248 statements; (b) the **posterior probability that a negation search
  beats resampling**, P(*p*·*b*_f > (1 − *p*)·*q*₈), with uniform priors *p* ~ Beta(61, 249)
  (60/308 audited failures), *b*_f ~ Beta(9, 53) (8/60) and *q*₈ ~ Beta(*k*+1, *n*−*k*+1),
  20,000 draws, seed 368; (c) the break-even *q*₈* = *p*·*b*_f/(1 − *p*) at the point estimates.
  The posterior is the decision the paper states; the measured rate is the primary, and the
  frozen conservative rule is reported beside both so no reading is hidden.
- **Outcome map.** For *k* = 0…12 of 248, the conservative verdict and the posterior, computed
  in advance of the data.

## What the read can and cannot say

One prover, one audited ProofNet# population, one decoding configuration, 8 further checks per
statement, conditioned on the 16/16 failure: it estimates P(verified in 8 further draws | 0/16),
not a general resample rate, not another prover, and not a proving queue's base rate. The
conservative rule cannot certify negation at 19.5% even with all 248 statements; the posterior
reading is a statement about the measured rates under stated priors, not a frequentist
certificate. The design has no negation arm, so it cannot speak to the negation cue.

## Read discipline

A partial folder is never read as a verdict: `analyse` refuses unless every one of the 188
statements has its 8 generation and 8 verification rows, the bank and protocol match the freeze,
and the module and plan match the freeze. One read; the finish unit writes `analysis.json`,
`RESULT.md` and the comment on the record branch.
