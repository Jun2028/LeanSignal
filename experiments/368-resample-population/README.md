# 368: the resample rate on the full audited-true-hard failure population

**NEGATION AHEAD by the pre-declared posterior; the frozen conservative rule stays unresolved.**
The arm 362 leaves unmeasured: the 188 audited-true
ProofNet# statements that failed 16/16 original checks and are not in 362's 60-statement guard.
The primary is *q*₈, the share that yields a verified proof in 8 fresh draws, and the same
statistic combined with 362's frozen 60 to 248 statements — the whole audited population.
**Read 2026-11-27 13:25 SGT: 1 of 188 (0.53%, exact 95% 0.013-2.93%)**, below the 3.23% at
which resampling is the better check at the audited 19.5% false share; the pre-declared posterior
that a negation search beats resampling is **0.969**.
Related to 362; extends [362](../362-resample-vs-refute/README.md)'s resample arm with the
same protocol.

- **Question.** 362 would measure *q*₈ on 60 statements and bound it at 6.0% on a zero result.
  The frozen deployment decision needs *q*₈ precise enough to place at the audited false share
  of 19.5%, where negation beats resampling iff *q*₈ < 3.23%. This record measures the remaining
  188 statements so the combined 248 give the tightest bound the audited bank admits.
- **Population.** The 248 audited-true 16-check failures (197 labels: `q3 = true`, not
  `solved16`), minus 323's 60 hash-selected guard = 188 (93 valid, 95 test). Selected by
  complement of a hash rule fixed before any outcome; each row's 16 existing draws are
  re-checked 0/16 at bank build.
- **Design.** Identical to 362's resample arm: Goedel-ProVer-V2-8B, official prompt, temperature
  1.0, top-p 0.95, 40,960 context, samples 16-23, seed `sha256(name/sample)[:8]`, engine width 4;
  frozen 016 verification against the original statement. No negation generation; *b*_f is
  323's frozen 8/60.
- **Read definition.** [PLAN.md](PLAN.md) fixes the primary (*q*₈ on 188, exact 95%), the combined
  248-statement decision read with 362, and the pre-declared posterior P(*p*·*b*_f >
  (1−*p*)·*q*₈) with uniform priors, beside the frozen conservative rule. The design's
  limit is stated up front: the conservative rule needs 255 zero-hit statements and the audited
  population has 248, so a zero result bounds *q*₈ at 1.48% against a 1.44% threshold.
- **Read.** **NEGATION AHEAD.** 1 of 188 audited-true-hard statements yields a verified proof in
  8 fresh draws after failing 16 (0.53%, exact 95% 0.013-2.93%); the one is
  `proofnet_Rudin_exercise_1_18a` (valid, sample 20). Both the point estimate and its upper bound
  sit below the 3.23% break-even *q*₈ at the audited 19.5% false share, where 323's negation arm
  certifies 8 of 60 statements (13.3%). The pre-declared posterior P(*p*·*b*_f > (1−*p*)·*q*₈) is
  **0.969** (the frozen module's 0.95 bar); per split it is 0.806 (valid 1/93) and 0.943 (test 0/95), so the 0.95
  reading is pooled, not per split. The frozen conservative rule is **unresolved**: it needs both
  arms' 95% bounds to agree and 255 zero-hit statements, and the 248-statement audited population
  cannot supply them. The combined 248 read waits on 362's frozen analysis, postponed past the
  deadline, so the 188 primary is reported alone as [PLAN.md](PLAN.md) pre-declares.
- **How the read was taken.** Generation completed 2026-11-26 21:59 SGT and verification 23:15 SGT;
  no outcome was inspected before the frozen `analyse` ran at 13:25 SGT on 2026-11-27:
  `python3 -m leansignal.studies.resample_population analyse --work work/leansignal-368`
  (8 s of CPU). The waiting `ls-368-finish.service` chain (fallback 2026-11-29 12:00) was stopped
  after the read and its staged Lean cache removed on exit.
- **What the read bounds.** One prover (Goedel-ProVer-V2-8B), one audited ProofNet# bank, one
  decoding configuration and 8 checks per statement, conditioned on the 16/16 failure; not a
  general resample rate, another prover, or a proving queue. The posterior is a statement about
  the measured rates under the stated priors; the conservative frequentist rule is the separate,
  unmet certificate.
- **Files.** [PLAN.md](PLAN.md) (pre-registration), [freeze.json](freeze.json) (module
  `leansignal/studies/resample_population.py`, plan, sources, bank, protocol, compile gate),
  [AMENDMENT.md](AMENDMENT.md) (the pre-read reporting fixes and the measured 80 GPU-hour booking),
  [robustness.py](robustness.py) (the post-read bound below), [analysis.json](analysis.json) and
  [RESULT.md](RESULT.md) (this record's frozen read). The work folder
  `work/leansignal-368` stays outside Git.

## Deployment robustness (post-read, no new sample)

The decision the packet draws from this read — after 16 failed checks the negation check is the
better next check — survives the two inputs the read does not measure. [robustness.py](robustness.py)
does the arithmetic from the committed records; nothing was generated.

- **The 60 unmeasured true survivors.** The read's 188 statements yield one verified proof (0.53%);
  the other 60 (323's guard, whose resample arm 362 never ran) are unmeasured. At the audited
  19.5% false share the decision would need those 60 to yield a verified proof in more than **12.0%**
  of eight fresh draws (10.5% at equal tokens; 370's exchangeable curve gives b(8) = 13.64% where
  the read's frozen b_f is 8/60 = 13.33%). That is an order of magnitude above the measured 0.53%,
  and at rates near the measured ones (the depth-8 true survivors read 0.8%, 369) the missing cell
  can only tighten the interval.
- **The price of a check.** A negation check costs more than a retry: 1.33x at depth 8 (377), and
  1.29x at depth 16 on the measured prices here. At that ratio eight retries' tokens leave six whole
  negation checks (6.2), and six certify 12.2% of the false statements (370's curve), so the
  equal-token margin is **+1.95** per 100 statements against +2.23 at equal checks (at depth 8 the
  same calculation moved +1.94 to +1.62, 377). The unmeasured false-retry price moves it between
  +1.77 (10k tokens) and +2.10 (25k) over the measured +1.95 (14.7k). The decision is a
  generation-cost result, not a Lean-CPU one (377).

## Compute

- **Bank build and compile gate** (CPU/Lean, login host): 188 original statements re-checked
  against the frozen 009 bank and compile-gated with `sorry` under Lean 4.9.0/Mathlib
  `f0957a7`; no GPU.
- **Generation** (GPU, paid queue): 1,504 draws, Goedel-ProVer-V2-8B, `--max-num-seqs 4`, four
  `auto` shard jobs at 20 h requested each (**80 of the 200 GPU-hours booked**); measured
  `resources_used.walltime` **62.95 GPU-hours** and **19.28M output tokens** from the
  `generate-*.json` records in `analysis.json`. 220 of 1,504 draws (14.6%) reached the context
  cap; a capped draw is a failed check under the frozen 016 policy.
- **Verification** (Lean CPU): 1,504 candidates under the frozen 016 policy, **4.52 Lean
  CPU-hours** measured on the shared pinned cache (an original-statement refusal costs ~5 CPU-s).
- **Analysis** (CPU): the frozen reading and the 20,000-draw posterior, 8 s of CPU; no GPU, no
  model call in this read.
