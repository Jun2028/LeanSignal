# Experiment 165 (R0): the prover's own `sorry`'d sketch as a verifier-grounded signal

Status: **frozen** by the merge that adds this file and `freeze.json`, before
any bank sketch is compiled and before any outcome is joined to a feature.
Record 165. The rule is
the issue's, copied below with its open points fixed.

## What was read before this plan

- The banks' saved generations (development parts only), for label-free
  counts of code blocks, sketches, `have`s and `sorry`s (`sketch_signal.py
  plan`; below).
- 144's lemma table (`work/ls144/work/lemma-rows.jsonl`,
  read-only): only its label counts per bank, not joined to attempts.
- Verifier rows: only their field names. No verdict was joined to a feature.
- The analysis code was dry-run once on **fake, random outcomes** and random
  compile results, to test the code paths; that output was deleted.
- Toy Lean files written for this task (self-test): a `sorry`'d sketch
  elaborates, the full toy proof is complete, a sketch with an unknown
  identifier does not.
- An earlier published redundancy check (Jaccard 0.17-0.19 never solved,
  0.33 mixed).
- Nothing from 145, miniF2F-test, ProofNet# test or the sealed Lean
  Workbook part.

## Question and hypothesis

Both provers write analysis, then a Lean sketch with `sorry`s, then a final
Lean block; only the final block is verified. Every signal tested so far
inside a theorem (token confidence, hidden states, lemma agreement) was near
chance. Is the sketch, checked by Lean, a different kind of signal: does an
attempt whose sketch type-checks, or whose final block keeps its sketch's
lemmas, succeed more often than its siblings?

Risks: sketches repeat within a theorem (about half of them are textually
identical to a sibling's), so s1 ties a lot; the sketch has few `have`s
(median 1-2); and a type-checking sketch may only mark easy statements, which
the within-theorem AUROC removes.

## Data (development only)

Banks and paths are 144's (`lemma_labels.BANKS`, `split == valid` guard):
Goedel-Prover-V2-8B on miniF2F-valid (244 × 16), ProofNet# valid (154 × 16)
and the Lean Workbook development part (202 × 8); DeepSeek-Prover-V2-7B on
miniF2F-valid (244 × 16). Attempt outcomes are the banks' own verifier rows
(016 policy).

Label-free planning counts (attempts that stopped normally; `plan`):

| bank | stopped | with ≥ 2 blocks | sketch restored | sketch has a typed `have` | no `sorry` | distinct sketches |
| --- | --- | --- | --- | --- | --- | --- |
| Goedel miniF2F | 3,816 | 3,816 | 3,744 | 3,603 | 13 | 2,062 |
| Goedel ProofNet# | 2,151 | 2,149 | 1,995 | 1,822 | 25 | 1,184 |
| Goedel Lean Workbook | 1,546 | 1,546 | 1,495 | 1,267 | 5 | 1,046 |
| DeepSeek miniF2F | 3,904 | 3,904 | 3,843 | 3,739 | 12 | 1,926 |

No sketch is textually identical to its final block. Unrestored sketches
have no `theorem` line the verifier's rule finds (72 / 154 / 51 / 60), plus
one DeepSeek sketch with a search tactic.

## Method (frozen with this plan)

Code: `scripts/sketch_signal.py` (self-test included), reusing the verifier's
statement restoration and policy (`rollouts.py`), 144's extractor and
normaliser (`lemma_extract.py`) and the within-theorem statistics of 025
(`internal_signals.within_stats`, `paired_within_diff`). Hashes in
`freeze.json`.

- **Population.** Every development sample that stopped normally and has two
  or more Lean code blocks (blocks found with the patterns of
  `rollouts.extract_code`, the first pattern that matches). Truncated samples
  are left out (the final block is not verified for them).
- **Sketch.** The first block, its statement restored exactly as the verifier
  restores the final block (`rollouts.full_code`'s rule applied to that
  block). The final block is the last block, i.e. the verified code.
- **Compile.** Each distinct restored sketch once, under the 016 policy: Lean
  4.9.0, Mathlib `f0957a7`, the header's `maxHeartbeats 0` replaced by
  400,000, a 300 CPU-second limit, through `scripts/lean_slots.py`, with 144's
  300 s silence watchdog (killed and retried once alone; a second silence is a
  failure).
- **Features**, all computed without outcomes; higher means "predicted to
  pass":
  - **s1** = 1 if the sketch elaborates: return code 0 and no `error` line
    (`sorry` warnings and other warnings allowed). 0 for a Lean error, a
    heartbeat error, the CPU limit, two silences, or a sketch that could not
    be restored.
  - **s2** = the share of the sketch's typed line-start `have`s whose
    normalised statement (144's normaliser) is among the final block's
    normalised `have` statements. Undefined (left out of s2's AUROC) when the
    sketch has no typed `have` or is not restored.
  - **s3** (secondary, not in the rule) = the share of the sketch's typed
    `have`s whose (theorem, normalised statement) 144 labelled `proved`
    (`s3_proved`), `refuted` (`s3_refuted`), or either (`s3_labelled`).
    Caveat: 144's `proved` label can come from the attempt's own lemma proof
    compiling, which happens in every passing attempt, so s3 carries outcome
    information and is reported only as a description.
- **Baselines.** Length: minus the attempt's output tokens. Confidence:
  DeepConf's lowest 2,048-token group confidence over the whole trace (025's
  primary, `confidence_features` at all output tokens), from the banks'
  prefill features.
- **Statistic.** Within-theorem AUROC for attempt success (pass vs fail pairs
  inside each theorem, ties half), with a theorem-clustered bootstrap (2,000
  replicates, 95% percentile). Differences s1 − baseline and s2 − baseline on
  the same rows, paired, same bootstrap. **Goedel pooled** = the three Goedel
  banks together, theorems keyed by bank.

## Frozen rule (development banks)

This is a measurement; no GPU decision depends on it.

- **Signal kept** for the paper if s1 or s2 reaches, on Goedel pooled, a
  within-theorem AUROC of at least **0.60** with the 95% lower bound above
  **0.55**, and beats both length and confidence: the paired point difference
  against each is above 0.
- **Otherwise** it is reported as a **seventh ceiling** of the headroom ledger.

Fixed here before any outcome: "beats" is the point difference (its interval
is reported); s1 counts unrestored sketches as not elaborating; DeepSeek is
reported, not in the rule.

## Reported, not in the rule

- Per bank: AUROC of s1, s2, s3, length and confidence, with intervals; the
  differences; how many sketches elaborate, are complete proofs (axioms
  within the standard three), hit heartbeats, the CPU limit or silence.
- Sensitivity: Goedel pooled on restored sketches only.
- A per-attempt feature table without proof text
  (`sketch_features.jsonl.gz`), so 166's worker can read salvageability
  against s1-s3 after R1 runs (issue: "read by 166's worker").
- **Redundancy (descriptive).** Mean pairwise Jaccard of typed-`have` sets
  (exact normalised text) among failed attempts that stopped normally,
  averaged within each theorem and then over theorems, by stratum (never
  solved, mixed), for final blocks and for sketches. Pairs whose sets are
  both empty are skipped.
- Lean seconds (CPU and wall, all compiles).

## Shrink rule

Banks compile in the order Goedel miniF2F, Goedel ProofNet#, Goedel Lean
Workbook, DeepSeek miniF2F, with three workers (the six host slots are shared
with 166 and 167; 166 has priority). Expected Lean time: about 6,200
compiles at 3-10 s each, 2-6 h of wall. If the 16 h Lean budget is reached,
uncompiled sketches count as not elaborating and are reported; a bank not
started is left out of the pooled analysis and the rule is read on what ran
(label-independent).

## Compute and limits

No GPU and no paid API. Lean only through `scripts/lean_slots.py` on
login-2 (login-1 gives this account one CPU), as a systemd user unit.
One disposable cache from the pinned archive:
`/var/tmp/leansignal-lean49-ey0csapj` (3,410,287,001 bytes, 9.8 s to stage,
archive sha256 `d48db361…` checked), removed after the run. Work files with
proof text stay in `work/s165/work`, outside Git.

## Commands

```sh
python3 scripts/sketch_signal.py plan # done before the freeze; inputs hashed in freeze.json
S165_PROJECT=/var/tmp/leansignal-lean49-ey0csapj python3 scripts/sketch_signal.py compile --workers 3
python3 scripts/sketch_signal.py analyse # once, after every compile
```
