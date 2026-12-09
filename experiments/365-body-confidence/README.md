# 365: the prover's confidence ranks attempts when it is read on the Lean proof itself

**ABOVE CHANCE, NOT BEYOND FREE STRUCTURE.** On the sealed miniF2F-test banks, the mean
chosen-token log-probability over the **exact Lean proof body** ranks a passing attempt above a
failing one of the same theorem at AUROC **0.543 (95% CI 0.514-0.573)** — pooled over two 7-8B
provers, 215 mixed theorems, 3,410 attempts in those theorems and 8,336 pass/fail pairs. That is
above chance and below the pre-declared 0.55 bar for a usable ranker; against the free proof-length
baseline the
paired gain is **-0.030 (-0.083 to +0.022)**, so the parameter signal is not distinguishable from
counting how long the proof is. The same attempts read over the **whole output** stay at chance
(0.508), so the line "the prover's own confidence is at chance within a theorem" is true of the
output and too strong for the proof.

| sealed bank | mixed th. | attempts | body AUROC (95%) | gain over proof length | whole-output AUROC |
| --- | ---: | ---: | --- | --- | --- |
| Goedel-ProVer-V2-8B | 121 | 1,914 | 0.535 (0.493-0.580) | -0.037 (-0.113, +0.045) | 0.494 |
| DeepSeek-ProVer-V2-7B | 94 | 1,496 | 0.553 (0.511-0.594) | -0.021 (-0.081, +0.046) | 0.525 |
| **Pooled** | **215** | **3,410** | **0.543 (0.514-0.573)** | **-0.030 (-0.083, +0.022)** | **0.508** |

The two provers disagree on whether their own bank resolves the signal: Goedel's interval includes
0.50 while DeepSeek's excludes it. The pooled read is the claim, and only the DeepSeek bank alone
clears the pre-declared above-chance rule.

**Where in the proof the signal is.** The read was pre-registered on the body mean, with the
opening window (first max(20, 20%) body tokens) declared as a secondary with no verdict. On the
sealed banks the opening is the stronger region: **0.583 (0.556-0.612)** against the body's 0.543
and the whole output's 0.508. The body-minus-whole contrast (post-hoc; the plan pre-registered the
opening window as a secondary with no verdict, not this contrast) is +0.035
(-0.002 to +0.072), not resolved,
so "the opening is stronger" is post-hoc. The opening's gain over proof
length is +0.011 (-0.028 to +0.050, post-hoc, not detected); over the free block-share feature it
is +0.111 (0.067 to 0.157, post-hoc). So the model's own numbers do carry a small attempt-level
signal, it sits where the proof is opened rather than over the chatter, and it is about as good as
counting the proof's length — worth no check on its own.

**Not the selection signal.** 340's sibling agreement `text5`, recomputed here on the same
attempts with 340's proof body and its mean-of-per-peer estimator, is **0.643 (0.610-0.679)**;
the body read is 0.101 below it (paired body-minus-text5 -0.101, -0.149 to -0.055). The parameter
channel is real and second.

## Why this read

 asked for signal from the numbers the model itself emits. An open puzzle recorded that the
**whole-output** mean log-probability is at chance within a theorem (0.478 / 0.505 development;
0.472 / 0.542 sealed, 051/107) while the mean over the **proof body** is not (0.571 / 0.549 /
0.558 development). That difference was never tested on sealed data, and the synthesis's claim that
every model-internal candidate is at chance rests on the whole-output read. This record freezes the
body statistic, reads it once on the sealed miniF2F-test banks, and places it beside the free
structural baselines computed from the same attempts.

- **Statistic.** `confidence_body` = mean of the saved per-token `logprob` over the tokens of the
  final Lean block from just after the main theorem's `:= by` to the end of the block, the byte
  boundaries mapped to token ids through the tokenizer's byte pieces. The pre-registered rule:
  **ABOVE CHANCE** iff the pooled 95% interval's lower bound is > 0.50; the 0.55 bar and the
  free-baseline gain are reported beside the verdict, not folded into it. Full design, population,
  power and the development numbers: [PLAN.md](PLAN.md).
- **Free baseline.** `body_tokens` (the body's token count, oriented so that a shorter proof passes
  more), the strongest free structural baseline on the development banks (0.624 / 0.583 / 0.580),
  fixed before the sealed read.
- **Distribution-free of labels.** The statistic uses the saved token probabilities and the token
  ids only; the Lean verdict enters as the label, never as a feature.

## Third bank (descriptive)

On the hard ProofNet#-test bank (Goedel, **26** mixed theorems, 408 attempts) the same read points
the same way and cannot resolve it: body **0.557 (0.476-0.648)**, opening 0.591, whole output
0.438, proof length 0.605 oriented, block share 0.364. On the bank where passes are the sparse
side the parameter read is the same size as on the saturated one, so the miniF2F result is not a
saturation artifact; there the body-minus-length gain is -0.048 (-0.204 to +0.112), not resolved
either way. The file is rebuilt without a verdict field: it is descriptive, not a decision.

## What it bounds and what it does not

This is one readout (saved per-token log-probability) at two 7-8B provers on miniF2F-test. It does
not bound attention, the hidden state before the failing tactic ([361](../361-step-states/README.md),
queued), a read conditioned on Lean's goal states (the model never sees them in whole-proof
generation), or larger models. It does mean the paper cannot say "no model-internal signal ranks
attempts within a theorem" without the region qualifier.

The record was renumbered from 364 after `experiments/364-difficulty-audit` landed on main;
the freeze was re-taken and the statistic replayed, and `analysis.json` is unchanged.

**Plan:** [PLAN.md](PLAN.md) **Result:** [analysis.json](analysis.json) (sealed read),
[third-analysis.json](third-analysis.json) (descriptive), [dev-analysis.json](dev-analysis.json)
(development arm) **Freeze:** [freeze-correction.json](freeze-correction.json) (the operating
freeze for the shipped sealed read: the corrected secondary definitions on the frozen inputs); the
development and third reads carry `freeze-correction-dev.json` and `freeze-correction-third.json`.
**Module:** `leansignal/analysis/body_confidence.py`

## Correction after cold verification

A cold verifier recomputed the read and found three **secondary** features mis-labelled:
`code_frac` was the share of tokens before the body, `confidence_chatter` was taken over
before-the-body rather than before-the-block tokens, and `text5` shingled the restored code
including the theorem statement instead of 340's proof body. The definitions now match their
names and the three analysis files were rebuilt on the same frozen inputs (the three correction
freezes pin them). The first-read `freeze.json` pinned the pre-correction module and would fail
`check_freeze` against the shipped reads; it is dropped here and remains in Git history. The
pre-registered primary is unchanged to the last digit — 0.542826 with interval
0.513592-0.572580, and the primary block of `analysis.json` is identical to the first read — so
this is a corrected secondary read, not a second decision. The numbers above are the corrected
ones. Two further corrections: the development arm reproduces the pilot to 3 decimals, not 4
(DeepSeek 0.5498 against the pilot's 0.5494; Goedel and ProofNet# match), and `PLAN.md`'s two
provenance sentences are corrected in place for that and for the development `code_frac` values
(which were the pre-body share; the corrected block-share values are 0.397 / 0.469 / 0.432, still
below `body_tokens` 0.624 / 0.583 / 0.580, so the `body_tokens` choice is unchanged). The plan's
design text is not changed, and the correction freezes pin the edited plan.

## Compute

CPU only: no GPU reservation, no generation, no Lean verification, no API call. Development arm
about 2 min wall on the login node; the sealed read under two minutes; the freeze hashes 7,808 saved
per-token arrays and 976 generation/verifier files in 53 s; the correction rebuilt the three
reads in about 4 min. The generations are priced in the records that made them (054, 145). Storage outside Git: the
three analysis files and three freeze files, under 1 MB.

