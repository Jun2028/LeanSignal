# 372: where the refutation search reaches

**Exploratory read of saved rows; no new sample.** On 323's frozen negation arm (60
audited-false ProofNet# statements, 16 draws each, 43 Lean-verified disproofs over 10
statements), most *failed* draws break near the start: 70% at or before the first fifth
of the proof, 0.6% in the last tenth. The best known failed draw passes
halfway for only 44% of the 50 uncertified statements. Certified statements have shorter
formal signatures (AUROC **0.68**, 95% 0.48-0.86, interval reaches chance) and truncate
far less (median per-statement share 6.2% against 18.8%; AUROC 0.29, 0.13-0.46). The
audit's defect relation points the same way — 8 of 25 "incomparable" statements refute
against 2 of 31 "stronger" (Fisher p = 0.017, exploratory) — but cannot be separated
from the textbook at ten events (without Ireland–Rosen 4/21 against 1/30, p = 0.15). The
audited-true guard is the control: its failed draws reach at least as far (AUROC
0.41-0.47, exploratory), so the record reads reach as a script property, not a statement
signal. No early-stopping rule survives.

## Question

323's cued negation search certifies a minority of the audited-false statements it is
asked about, and 370 showed the spend is heavy-tailed. The question is where the concentration comes
from: five of the ten refuted statements are Ireland–Rosen, from seven of the 60 rows
(5/53 without that book). Does the search's *reach* — how much of a candidate Lean
accepted before its first error — explain it, or the audit's defect class, or the
statement's size?

## Design in one paragraph

The candidate is rebuilt with the verifier's own `rollouts.full_code`, so the assembled
prefix (comment-stripped) and proof line count are known, and Lean's first error gives
its line. *Reach* is the accepted fraction
before the first error: the error line is not accepted and does not count, so a failed
draw never reaches 1.0 while a verified draw is 1.0. A truncated, silenced or
unassembled draw has no reach and is reported as its own status, never as zero. The
verifier saves only the last 4,000 characters of Lean output, so a draw whose message
is at that cap may have lost its first error header and is `message_cut`, excluded from
every reach number rather than read as a later error. Statement-level
reach is the best failed reach in the first `k` draws; a statement with no failed reach
is dropped and counted, never imputed. Reach is a first-error position, not a distance
to a counterexample. The concentration was reported first and the explanations here
were formed in an exploratory pass over the same rows, so the frozen arithmetic makes
the numbers reproducible, not the hypotheses pre-registered; the p-values are labelled
exploratory.

## Status tally (960 draws)

| verified | failed, first-error line known | message cut at 4,000 chars | truncated at the 40,960 cap | Lean silence (300 s) |
| ---: | ---: | ---: | ---: | ---: |
| 43 | 693 | 66 | 153 | 5 |

Message-cut draws are excluded; the guard arm has 23.

## Reach of the 693 failed draws with a known first-error line

| quantile | 5% | 10% | 25% | 50% | 75% | 90% | 95% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| reach | 0.000 | 0.000 | 0.042 | 0.097 | 0.250 | 0.481 | 0.620 |

| share at or below | 0.1 | 0.2 | 0.5 | 0.8 | 0.9 |
| --- | ---: | ---: | ---: | ---: | ---: |
| failed draws | 51.8% | 70.0% | 91.5% | 98.1% | 99.6% |

Split halves agree: median 0.098 valid (372 failed draws), 0.094 test (321). A failed
attempt is usually a script that broke near its start. The statement level is better but
not close: the best known
failed draw on the 50 uncertified statements has median reach **0.472**, and only 44%
pass the halfway point. Reach is a per-draw position; the cells below test it rather than
deploy it.

## What co-varies with certification (exploratory)

| covariate | certified vs uncertified | statistic |
| --- | --- | --- |
| formal signature characters, median | 104 vs 141.5 | AUROC 0.68 (0.48-0.86), shorter refutes |
| truncated draws per statement, median | 6.2% vs 18.8% | AUROC 0.29 (0.13-0.46), fewer truncations refutes |
| relation `q2` = incomparable | 8/25 refuted vs stronger 2/31 | Fisher p = 0.017 |
| relation `q2` without Ireland–Rosen | 4/21 refuted vs stronger 1/30 | Fisher p = 0.15 |

"Formal signature" is the declaration after the theorem name, comments and preamble
removed. The `q2` contrast is incomparable vs stronger only
(the four "weaker" rows refute 0/4). The concentration itself
reproduces: six of the ten textbooks contribute at least one refuted statement and
Ireland–Rosen contributes five from seven rows; an any-book Monte Carlo over 200,000
draws of 10 of the 60 rows gives p = 0.030 (seed 553 reports the same p at seed
371). The two covariates are consistent with one mechanism — a short statement whose
cued scripts complete is one the prover can carry to a counterexample — but the book,
the defect class and this mechanism cannot be separated here.

## Control (exploratory): reach does not read as a statement signal

The same cued-negation prompt ran on the 60 audited-true-hard guard statements (8 draws
each, 480 draws, 0 verified; 23 message-cut excluded). Both arms use their first k failed draws with a
known position (a cap: a statement with fewer contributes fewer). If reach
carried information about the statement, the false arm's failures should reach further
than the true arm's. They do not:

| k | false arm median | guard median | AUROC false above guard (95%) |
| ---: | ---: | ---: | --- |
| 4 | 0.282 | 0.375 | 0.413 (0.31-0.52) |
| 8 | 0.380 | 0.414 | 0.473 (0.37-0.58) |

The guard arm also truncates more (24.6% vs 15.9%). This is a null on a capped-budget
60-versus-60 comparison, not a fixed-n one; it does not support reading reach as a sign of
falsity. Reach measures how far the prover carries a script; the certificate adds the
occasional script that closes.

## No early-stopping rule at this sample (exploratory)

Among statements with no verified draw in the first `k`, does the best reach so far
predict a verified draw later? Statements with no failed reach in the window are
dropped and counted:

| k | unresolved | dropped, no reach | eventual events | AUROC (95%) |
| ---: | ---: | ---: | ---: | --- |
| 1 | 59 | 8 | 9 | 0.59 (0.32-0.85) |
| 2 | 55 | 1 | 5 | 0.45 (0.11-0.78) |
| 4 | 55 | 0 | 5 | 0.64 (0.25-0.93) |
| 8 | 52 | 0 | 2 | 0.645 (0.46-0.81) |

The k = 1 cell is not repeated at k = 2, and two to nine events cannot estimate a rule;
the record proposes none. Bootstrap intervals drop one-class replicates (AUC
undefined; most at k = 8).

## What this does and does not do

- **Does:** reproduce the concentration and its Monte Carlo; measure the reach of
  every failed draw whose saved message carries the first error; show certification
  co-varies with formal-signature size, completion and the audit's `q2` relation, while
  both stay entangled with the book at ten events; give no evidence that reach separates
  false from true statements; and report the stopping cells with their events.
- **Does not:** add a sample, claim a cause, offer a router or an allocation policy, or
  estimate a proving queue's recall. The population is the audit's 60 false rows, not a
  queue. The channel's ceiling needs a second audited-false bank or a larger budget on a
  pre-declared stratified sample; both are outside this read.

## Files

| File | Role |
| --- | --- |
| [PLAN.md](PLAN.md) | The frozen design, the readings and what would change the view. |
| [analysis.json](analysis.json) | The one read: statuses, reach, concentration, relations, control, stopping cells. |
| [freeze.json](freeze.json) | Module, plan and every input's sha256, taken before the read. |
| `leansignal/analysis/refutation_reach.py` | `freeze` / `analyse` / `self-test`; CPU only. |

## Compute

CPU only, on gpu-login. The read takes **7.8-8.4 s wall and 7.3-7.7 s CPU** across
runs (`/usr/bin/time`; one run 7.78 s wall, 7.30 s CPU = 7.05 user + 0.25 sys),
including the Monte Carlo and eight bootstraps; the self-test takes under a second. It reads the frozen 323 work folders
(`work/leansignal-323/{cued-false,cued-true}/{bank.json,gen,verify}`) and two
committed JSON files (`experiments/197-misformalisation/labels.json`,
`talk/refutations/index.json`), all hashed in `freeze.json`; it stores 5.2 KiB of
`analysis.json` and no generated text. No GPU, Lean, generation, vLLM engine, API or
model call.
