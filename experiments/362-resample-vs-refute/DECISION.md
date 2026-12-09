# The deployment decision, pre-declared before the read

**What this is.** The frozen read answers the equal-budget question on a case-control population
(60 audited-false / 60 audited-true-hard statements). A proving loop never sees that 50/50 mix: it
sees some false share *p* of its failed statements. This page fixes, before any fresh sample is
read, how the measured rates become a decision, and what the design can and cannot certify. The
arithmetic is [decision.py](decision.py); `--check` fails if a constant below moves.

## The rule

At 8 further checks per failed statement, counting a verified disproof and a verified proof
equally:

- **always search the negation:** *p* × *b*_f statements get a sound verdict that the statement is
  false;
- **always resample the original:** (1 − *p*) × *q*₈ statements get a verified proof.

*b*_f is the negation search's 8-check statement rate on the false class, 8/60 = 13.3% (95%
5.9-24.6, 323's saved first eight); *q*₈ is the resample rate on the true-hard class, the one
number 362 generates. The actions return the same number of statements with a verified result at

> ***p*\\* = *q*₈ / (*b*_f + *q*₈)**.

Two things the rule does not price. It counts a disproof and a proof as one each; a disproof also
stops a loop that would otherwise keep spending checks on a statement that cannot be proved (if a
disproof is worth *w* proofs, replace *b*_f by *w*·*b*_f, which lowers *p*\\*). And the false
resample rate is zero by the audit's labels, so a verified proof on a "false" row is a label
finding, not a routing win.

## At the audited false share

The audit puts **60 false among 308** audited 16-check failures: *p* = 19.5% (95% 15.2-24.4).
At that share negation beats resampling iff ***q*₈ < 3.23%** (1.44-5.95% across the 95% interval of
*b*_f). The break-even false share by *q*₈:

| *q*₈ | 1% | 2% | 3.23% | 5% | 10% |
| ---: | ---: | ---: | ---: | ---: | ---: |
| *p*\\* | 7.0% | 13.0% | 19.5% | 27.3% | 42.9% |

## What the design can resolve

The A arm is **60 true-hard statements × 8 fresh draws**. If every fresh draw misses (A = 0/60),
the exact 95% upper bound on *q*₈ is **6.0%** — above 3.23%, so a zero result cannot certify that
negation beats resampling at the audited share. Certifying negation would need a *q*₈ upper bound
below 1.44%, about **255 zero-hit statements** (2,040 draws), and even a zero result certifies
negation only above a **50.1%** false share. The read can certify the opposite: A ≥ 9/60 (15.0%)
puts *q*₈'s lower bound at 7.1%, above *b*_f's upper-bound break-even 5.95%.

| A result | 0/60 | 1-8/60 | ≥ 9/60 |
| --- | --- | --- | --- |
| decision at *p* = 19.5% | unresolved | unresolved | **resampling certified** |

The audit's own interval moves those thresholds too: over *p* = 15.2-24.4% the certification bounds
are 1.06-1.91% (negation) and 4.41-7.92% (resampling), so the negation conclusion is unchanged and
the resampling row holds up to *p* ≈ 22%.

So the read measures *q*₈, but it cannot certify the negation default at this base rate at any
outcome; it can only leave the question open or certify resampling. That is a property of the
frozen design, not of the data still to come, and the write-up must not present the point estimate
as a resolved decision. A larger true-hard arm would narrow the band; no reinterpretation of these
60 can.

**Reproduce.** `python3 experiments/362-resample-vs-refute/decision.py --check` prints the table
above; with `analysis.json` present it also prints the measured decision line. No GPU, Lean or model
call: a CPU read of committed counts.

**Compute.** None beyond the CPU arithmetic of this page and its script: no GPU, Lean, generation
or model call.
