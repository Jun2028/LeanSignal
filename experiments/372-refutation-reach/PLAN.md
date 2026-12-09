# 372 plan: where the refutation search reaches

**Status: exploratory, frozen before its one read.** This record does not use a new
sample. It reads 323's frozen cued-negation rows — 60 audited-false ProofNet#
statements, 16 draws each, 43 Lean-verified disproofs over 10 statements — and asks
where the *failed* draws stop.

**Provenance, stated plainly.** The concentration this record explains was reported
in before this read (5 of the 10 certificates are Ireland–Rosen, from 7 of the
60 rows; 5/53 without that book). The candidate explanations below were formed in an
exploratory pass over the same saved rows and the audit's labels, so this is a
description with a frozen, reproducible arithmetic, **not** a pre-registered
confirmation. No hypothesis gets a p-value that could have been earned by moving the
estimand after the look; where a p-value is reported it is labelled exploratory.

## Question

370 measured the channel's spend: the first refutation check on a statement returns
a disproof 4.48% of the time, the eighth 0.66%, and the hits are heavy-tailed (10
statements carry all 43). The question is where the concentration comes from. Two broad
answers are possible and separable with the saved rows:

1. **The statement's defect kind.** The audit labels each false row with its relation
   to the informal claim (`q2`: incomparable / stronger / weaker) and with an error
   type. If the search refutes one kind of defect and not another, recall is a
   property of the defect taxonomy.
2. **The search's reach.** If the failed draws mostly stop early in the proof, the
   channel's recall is a property of how far the prover gets, and the audit taxonomy
   only correlates with it.

## Measure

Each failed draw carries the first Lean error's line. The assembled candidate is
rebuilt with `rollouts.full_code` (the same function the verifier used), so the
statement's prefix and the proof's line count are known. *Reach* is the fraction of
the proof's lines that Lean accepted before the first error:

    reach = (error_line - prefix_lines - 1) / (total_lines - prefix_lines), clipped to [0, 1]

The line that carries the error is not accepted, so it does not count. A verified
draw has reach 1.0; a failed draw that errors on the last proof line has reach just
below 1.0 and is never confused with a verified one. A draw whose generation was
truncated at the 40,960 cap, whose Lean run hit the silence timeout, or whose output
cannot be assembled, has no reach, is reported as its own status, and is never read
as zero. The verifier saves only the last 4,000 characters of Lean output, so for a
draw whose saved message is at that cap the first error header may have been cut off;
such a draw is reported as `message_cut` and excluded from every reach number rather
than read as a later error. The assembled prefix is the comment-stripped one (a doc
comment can collapse lines), not the raw bank code's. Reach is a **first-error position**, not a distance to a
counterexample: a shotgun script can fail late for reasons unrelated to the target,
so reach is not read as "closeness" beyond what the tables show.

Statement-level reach is the best reach among the failed draws in a statement's
first `k`; a statement with no failed reach in the window is dropped from that cell
and counted, never imputed. Samples are seeded i.i.d. draws, so index order is
arbitrary; this record uses index order and does not tune it.

## Readings, fixed before the read

- **Primary (descriptive).** The status tally (verified / failed / message cut /
  truncated / silence / no error line), the reach distribution of failed draws (quantiles and
  the shares at or below 0.1, 0.2, 0.5, 0.8, 0.9), and the best reach of the 50
  unrefuted statements (no-reach statements dropped and counted).
- **Secondary (exploratory).** Reproduce the concentration table and its
  any-book Monte Carlo (200,000 draws of 10 of 60 rows, seed 553). Cross-tabulate
  refutation by `q2`, with Fisher exact pooled and without Ireland–Rosen. Report the
  formal-signature AUROC (shorter refutes) and the truncated-draw share by
  refutation, each with a statement bootstrap.
- **Control (added after the first exploratory look, so also descriptive).** The
  60 audited-true-hard guard statements carry the same cued-negation prompt at 8
  draws each and no verified draw. Compare the best reach of each arm's first k
  *failed* draws with a known position, k = 4 and 8, so the two arms are compared at
  equal failed-draw budgets (the false arm's verified draws do not consume slots the
  guard does not have); report the AUROC that the false arm ranks above the guard
  with a statement bootstrap, and the truncation shares. If reach ordered the false
  arm above the guard, reach would carry information about the statement; if it does
  not, reach is a property of the script the prover writes.
- **Null (with its event count).** For `k` in 1, 2, 4, 8: among statements with no
  verified draw in the first `k` *checks*, does the best reach in that window predict a
  verified draw later?
  Report the unresolved count, how many are dropped for no reach, the number of
  eventual events, and the AUROC with its bootstrap (replicates with one outcome
  class are dropped, since the AUC is undefined there; at k = 8 that is most). This is the cell that would license an early-stopping rule; at these
  counts it cannot, and the record says so instead of proposing a rule.

## What would change the view

- A second audited-false bank, or a larger budget on a pre-declared stratified
  sample of the 50 unrefuted rows, showing recall follows the statement's reach
  rather than its book or defect class.
- A fresh-bank test of the stopping cell with enough events to estimate the rule.
- Evidence that reach and refutation are independent at a usable sample: then the
  concentration needs a different explanation.

## What this cannot say

No new generation, Lean or model call; no causal claim; no router and no allocation
policy (difficulty-based allocation is kept out of new experiments). It cannot separate the textbook from the audit relation at 10 events,
and it cannot estimate a queue's recall: the population is the audit's 60 false
rows, not a proving queue.
