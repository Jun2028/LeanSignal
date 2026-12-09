# 362: after 16 failed checks, resample the original or search its negation?

**Pre-registration (frozen 2026-11-26, before any fresh sample at indices 16-23 existed).** A
statement has just failed all 16 original proof checks. At an **equal budget of 8 further Lean
checks**, does a **fresh sample of the original statement** (A) or a **sample of its negation** (B,
the 323 search) return more statements with at least one verified result? The negation arm is
read-only from 323; the original arm is the only new generation. The answer is the payoff matrix
for routing the refutation search and the equal-budget cost comparison the submission needs.

- **Question and why.** 323 measured B alone on 60 audited-false ProofNet# statements (10/60
  disproofs at 16 samples, exact 95% 8.3-28.5) and 60 audited-true-hard controls (0/60). It did not
  compare that action with the default a proving loop takes after a failed check: draw another
  sample of the original. The paper's "after a failed check, change the question" has no
  equal-budget comparison with that default. This experiment supplies it.
- **Population.** Exactly 323's frozen 120: 60 audited-false (31 valid / 29 test) and 60
  audited-true-hard guard statements (30 / 30, 323's `sha256('negation-guard/'+name)` sample).
  119 of the 120 failed all 16 existing original checks; the 120th,
  `proofnet_Ireland_Rosen_exercise_2_21`, is the known audit-label error (10/16 verified) and is
  kept by the frozen labels, with a pre-declared sensitivity excluding it.
  The 60 false rows are the complete eligible audit-false stratum, not a sample; the 60 true-hard
  rows are a hash sample of the audited-true failures. Both strata come from the same audited
  ProofNet# 16-check failure stream (60 false and 248 audited-true failures, 197), so the
  audited **19.5%** false share is that stream's own prevalence and the two arm rates are its
  stratum rates. The counts therefore combine into the stream's expected payoff by the rule in
  [DECISION.md](DECISION.md) without importing a foreign base rate; what stays outside this
  design is the bank, the prover and the check budget, not the prevalence.
- **A: fresh resample.** 8 draws per statement at **sample indices 16-23** (0-15 are the 16 failed
  draws), seed `sha256(name/sample)[:8]`, the exact bank `prompt` the 16 existing draws used,
  Goedel-ProVer-V2-8B, T=1.0, top-p 0.95, 40,960 context, `--max-num-seqs 4` on the GPU cluster's free
  queue; verified under the frozen 016 policy against the original statement. 960 draws.
- **B: saved 323 search.** `cued-false` samples **0-7** (first 8 in the frozen sample-index order)
  and the `cued-true` 8 samples, read-only; per-row and file hashes are frozen. No new generation,
  no re-verification. 960 checks. The negation prompt carries the 323 one-sentence cue, so the
  comparison is between two deployment packages, not the statement change alone.
- **Primary read.** At 8 checks per statement, per class, pooled and by split: statements with at
  least one verified result for each arm, exact Clopper-Pearson 95% intervals, the paired 2x2, the
  exact McNemar p and a statement-level paired bootstrap interval, the **class-routed oracle at 8
  checks**, and the **union at 16 checks**. Secondary: the same at 4 checks, B at 16 (323's
  primary), cost per verified result in tokens, GPU-minutes and Lean CPU-seconds, the known-row
  sensitivity, and any anomalous success (an A proof on a "false" row is an audit-label finding; a
  B disproof on a "true" row is a soundness finding). No test-label tuning, no
  outcome-dependent 8-sample subset, no partial read. Frozen in `PLAN.md`.
- **Status.** Design frozen (the commit that adds `freeze.json` and the run
  bank); the freeze was **re-issued before any fresh sample** (2026-11-26 02:05 SGT, module
  `2bd09aa8…` → `779efebc…`, plan and all 15 inputs unchanged) to fix a zero-hit-arm crash in the
  reading, and **re-taken again at 03:59 SGT before any sample** (`779efebc…` → `4558eea5…`, the plan
  and the other 14 inputs unchanged) after the first queued job was found to carry a case-wrong local
  model path and was cancelled before it started; see dev_log.md and `freeze.json`.
  The only new generation is one 1-GPU job on the GPU cluster's free queue, **PBS `XXXXXX`**,
  submitted 2026-11-26 03:59 SGT (48 h requested). **It was cancelled while
  queued at 11:33 SGT on 2026-11-26 (0 GPU spent, no row), so the study is postponed, not
  concluded:** the freeze and design are intact and the same frozen job can be resubmitted after
  the deadline. `ls-362-finish` is stopped and reads no partial folder. When it runs, that finish
  unit polls the generated rows, drains verification, resubmits the same frozen command
  up to twice if short, runs the frozen reading only on a complete population (960/960 generation
  and 960/960 verification) before the fixed deadline **2026-12-01 12:00 SGT**, commits
  `analysis.json` and `RESULT.md` on the record branch and posts the read. The deployment decision
  the read feeds — the false share at which negation beats resampling, and what this design can and
  cannot certify — is pre-declared in [DECISION.md](DECISION.md) before any sample.
- **Read.** `PENDING` (postponed before any sample) — the finish unit writes `RESULT.md` and
  replaces this line with the verdict.
- **Resample arm, 188 of the 248.** The remaining audited-true statements are measured by
  [368](../368-resample-population/README.md): 1 of 188 yields a verified proof in 8 fresh draws
  after 16 failures (0.5%). At the audited 19.5% false share the pre-declared posterior puts the
  negation search ahead (0.969) while the frozen conservative rule stays unresolved; this record's
  own 60-statement guard arm is still unmeasured, and the combined 248 read waits on it.
- **What a null bounds.** One prover, one 120-statement audited population, one decoding
  configuration and 8 checks per arm: a null bounds the difference below the intervals' resolution
  (a paired difference needs at least 6 discordant statements one way for two-sided exact
  p < 0.05) and does not establish equality, a universal routing policy, or the result for a
  stronger prover, a larger budget, another cue, or a proving queue's base rate. The false-class
  resample cell is label-constrained by construction; the informative cell for routing is the
  true-hard resample rate against the negation arm's zero there.
- **Files.** [PLAN.md](PLAN.md) (full pre-registration, power, adjudication, pre-freeze amendments),
  [freeze.json](freeze.json) (module `leansignal/studies/resample_refute.py`, plan, source banks,
  run bank, protocol, saved 323 rows and
  compile gate), [DECISION.md](DECISION.md) and [decision.py](decision.py) (the deployment decision
  and its resolution, fixed before the read; the script's `--check` fails if a constant moves),
  `analysis.json` and `RESULT.md` (written by the finish unit). The work folder
  `work/leansignal-362` stays outside Git and holds the draws, proofs and records.

## Compute

- **Bank build** (CPU, login host): 120 original statements reconstructed and compile-gated with
  `sorry` under Lean 4.9.0/Mathlib `f0957a7`; 120/120 passed (`bank-summary.json`).
- **Generation** (GPU, 1 job): 960 fresh draws, Goedel-ProVer-V2-8B on the GPU cluster's free queue
  (NVIDIA A40), `--max-num-seqs 4`, 48 h walltime requested, `--max-seconds 169200`. The measured
  A40 rate from 323's saved test-tail job is 81.5 tok/s, and the 16 existing draws average 13,496
  tokens, so the estimate is ~12.95M tokens ≈ 44 GPU-hours; the 48 h job and a frozen resume cover
  it. **PBS `XXXXXX`**, `auto_free`, submitted 2026-11-26 03:59 SGT,
  was **cancelled while it was queued (11:33 SGT, 0 GPU-hours, no row)**, so total
  generation so far is 0. The earlier `XXXXXX` was cancelled before it started because its
  `--model` carried the case-wrong local path; it generated no rows either.
- **Verification** (Lean CPU): 0 so far; the frozen run will verify 960 candidates under the 016
  policy, six host-wide workers on the shared pinned cache `/var/tmp/leansignal-lean49-cey2ibk_`;
  CPU-seconds from the verify rows.
- **Analysis** (CPU): the frozen reading; no GPU, no model tokens.
- **Negation arm**: no new compute; its 960 saved checks are 323's (generation already recorded
  there), and only their Lean CPU seconds are re-read at 8 checks.
