# 371: can the prover's own confidence route the refutation search?

**Read taken 2026-11-28: the prover's own confidence does not route its own refutations at this
bank's resolution — read 1 NOT DETECTED, read 2 NO ROUTING DETECTED.** After a
failed Lean check, a loop can spend a *refutation check*: ask the prover for a proof of the
negation, and let Lean certify it (record 323: 43 verified disproofs over 10 of 60 audited-false
ProofNet# statements, 960 attempts). Generation is the expensive part of a check, so a loop that
has already generated a batch has one choice left: which attempt to hand to Lean. This record asks
the signal question behind that choice — does the prover's own chosen-token confidence, read over
the exact Lean proof body (record 365's statistic), rank the attempts Lean will accept above the
ones it will reject? — and reports the ordering read beside it as a usability check, with its
small absolute saving stated (it saves Lean checks, not generation). The pre-registered design, verdict rules and power are in [PLAN.md](PLAN.md); the
frozen input hashes are in [freeze.json](freeze.json); the run trail is dev_log.md.

## Why this is the next measurement

Record 365 read the same statistic on the original proof attempts: 0.543 (95% 0.514-0.573)
within a theorem, above chance but level with counting the proof's length and below the usable
bar. The refutation arm is a different task with a sound label: Lean either accepts the
counterexample or not, and the verdict is the label. If confidence routes the check, the loop can
generate a batch and verify the most confident attempt first, spending fewer Lean checks for the
same certificates; if it does not, the natural self-confidence signal is not a routing signal in
the one setting where the label is machine-checked. Both outcomes bound the signal, and the
second is a real null at a population where a useful router would have been seen.

## Design in one paragraph

Population: 323's frozen `cued-false` arm, 60 statements x 16 samples, no new generation. Labels:
the frozen 016 verify rows (43 verified attempts over 10 statements). Feature: one teacher-forced
`prefill-v1` forward pass per saved attempt (same 8B model, exact reconstructed prompt and saved
token ids), then `confidence_body` = mean chosen-token log-probability over the final Lean block's
proof body, with `body_tokens`, `code_frac` and `output_tokens` as free baselines. Read 1 ranks
verified against failed attempts within a statement (pair-weighted AUROC, statement-clustered
bootstrap). Read 2 is the decision: at `m` Lean checks per statement in confidence order, how many
of the 60 statements are certified at `m = 1`, against the exact Poisson-binomial null that the
checked `m`-subset is uniform over the statement's aligned attempts. The verdict rules are
USABLE / ABOVE CHANCE / NOT DETECTED for read 1 and ROUTES / NO ROUTING DETECTED for read 2,
fixed before the feature existed.

## Read

Taken 2026-11-28 from the frozen module and plan against both feature jobs' complete output
(`analysis.json`).

- **Population.** 960 attempts over the 60 statements of record 323's cued-false arm; 43 verified
  attempts over 10 statements; 822 attempts defined (113 have no aligned proof body, 25 a body
  shorter than the registered minimum).
- **Read 1 — does confidence rank the attempts Lean accepts?** The within-statement AUROC of
  proof-body confidence is **0.594 (95% 0.463-0.708)** over 342 verified/unverified pairs on 10
  statements: **NOT DETECTED**, because the interval crosses 0.50 (ABOVE CHANCE needs a lower bound
  above 0.50, USABLE 0.55). Free baselines: proof length 0.605 (0.512-0.704), output length 0.488,
  code fraction 0.383. Confidence does not beat length: the paired gain over length is **-0.012
  (95% -0.221 to +0.170)**.
- **Read 2 — does confidence order save the first Lean check?** Ordering each statement's attempts
  by confidence and checking one, **5 of 60 statements are certified**, against a null mean of 2.82
  and one-sided p 0.088; the pre-registered ROUTES threshold is 6 (P(N≥6) = 0.018, written in the
  plan before the features existed). **NO ROUTING DETECTED.** Sample order certifies 1 (p 0.984).
  At 2, 4 and 8 checks the counts are 6, 7 and 9 against means 4.46, 6.45 and 8.54 (descriptive).
- **Secondaries.** The first-fifth-of-body mean is 0.635 (0.540-0.717), the whole-output mean 0.503
  (0.364-0.654); the first verified attempt is the statement's most confident in 1 of 10.

**What the read says.** Both point estimates lean the useful way, and neither clears its bar. The
plan predicted this: at 10 refutable statements an AUROC of about 0.6 reads NOT DETECTED, and the
one-check count sits one short of the threshold. The read bounds this router on this bank and this
8B prover.

**What it leaves open.** Whether a larger refutable population, or another statistic over the same
saved numbers (the entropy or margin of the proof body, a per-token worst-case rather than the
mean), would clear a bar at that larger size. The effective sample here is the 10 refutable
statements, so the null is the designed reading at this size rather than a verdict on confidence
as a signal on larger banks.

## Scope

- The label is Lean's verdict on attempts at a cued-false statement, for one audited bank and one
  8B prover; it does not speak to the uncued plain-false contrast (record 323 measures the cue).
- It measures a saving of Lean checks after a batch is generated, not the cost of generation.
- The 10 refutable statements are the effective sample; the 60 statements include the 50 with no
  verified attempt, which the null counts but which cannot certify anything.

## Files

| File | Role |
| --- | --- |
| [PLAN.md](PLAN.md) | The pre-registered question, population, statistic, verdict rules and power. |
| [freeze.json](freeze.json) | Module, plan, bank, protocol, generation and verify digests. |
| dev_log.md | The dated run trail, including the feature jobs and their measured cost. |
| `analysis.json` | The one read (taken 2026-11-28); the frozen analysis output, 177 KB. |

## Compute

- **Features** (GPU, paid `auto` queue): two teacher-forced prefill jobs, one per split, 2.5
  GPU-hours requested each (5 GPU-hours booked against the 200-hour window; record 368 has 80
  booked). Measured: jobs `XXXXXX` (valid) and `XXXXXX` (test) on A40 nodes, 13,397,087 tokens,
  4,695 s of wall (1.30 GPU-h by wall; GPU utilisation is not metered), 960 feature arrays,
  730 MB. The per-job tokens, wall time and GPU name are in `analysis.json`.
- **Read** (CPU): the frozen analysis over saved arrays and verify rows; no GPU, Lean, generation
  or model call. Measured 25.9 s wall, 14.1 s process CPU, recorded in `analysis.json`.
- Storage: the feature arrays (about 0.7 GB) stay outside Git under
  `work/leansignal-371/features-<split>`; no other cache is created.
