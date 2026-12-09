# 365: does the prover's token confidence rank attempts inside a theorem when it is read on the proof?

**Pre-registration, written before any sealed row is read.** The module is
`leansignal/analysis/body_confidence.py`; the run folder is outside Git at
`work/leansignal-365`. Related to the demand to read the model's own
numbers) (the open puzzle this freezes), 340 (sibling agreement, the same population) and
361 (the hidden-state read of the same junction).

## Question

The synthesis claims *every model-internal candidate is at chance within a theorem*: confidence
0.472 / 0.542, hidden-state probe 0.465 / 0.532, both sealed. Those reads average the chosen-token
log-probability over the **whole output**, which is mostly analysis chatter before the proof. A
development pilot restricted the mean to the **exact Lean proof body** and found 0.571 (Goedel
miniF2F-valid, 97 mixed theorems), 0.549 (DeepSeek miniF2F-valid, 92) and 0.558 (Goedel
ProofNet#-valid, 27), while the whole-output read on the same attempts stays at chance
(0.478 / 0.505 / 0.466). The pilot is development-only and was not pre-registered; the region was
picked after looking at the whole-output null.

> On the sealed miniF2F-test banks, does the mean chosen-token log-probability over the proof body
> rank a passing attempt above a failing one of the same theorem, beyond chance — and does it add
> anything to the free structural signals computed from the same attempts?

## Statistic (frozen)

`confidence_body` = the mean of the saved per-token `logprob` array over the tokens of the final
fenced Lean block, from just after the main theorem's `:= by` to the end of the block. The block
is the code the verifier compiled; the byte offsets of the two boundaries are mapped to token
indices through the tokenizer's own byte pieces (`token_bytes`), so nothing is re-tokenised. The
range is the half-open token interval covering exactly the body's bytes, including a token that
straddles a boundary (the pilot and 359 include one extra leading token and drop the last one;
this module does not, and reproduces the pilot's development AUROCs to 3 decimals: DeepSeek 0.5498
against the pilot's 0.5494, Goedel and ProofNet# exact). Corrected 2026-11-26 after a cold
verifier: the first version said 4 decimals, which was false for DeepSeek; the design did not
change.

Pre-declared secondaries, same construction: `confidence_early` (first max(20, 20%) body tokens),
`confidence_tail` (last 512 output tokens), `confidence_whole`, `confidence_chatter` (before the
block), and the free signals `body_tokens` (body token count), `code_frac` (the block's share of
output tokens), `output_tokens`, and `text5` (mean 5-word-shingle Jaccard with the theorem's other
attempts, 340's signal, recomputed here only to place it on the same attempts). Directions are
fixed in advance: more confidence, a larger code share and more agreement rank a pass higher; a
shorter body ranks a pass higher.

## Population

Every attempt of a bank with `finish_reason == stop`, a verifier row whose `code_sha256` equals
the restored code's, a parseable final Lean block with a `:= by` header, the saved per-token
array of the same length as its token ids, and at least 20 body tokens. Only mixed theorems (at
least one pass and one failure) enter an AUROC, which is computed over pass/fail pairs within a
theorem and pooled by weighting each theorem by its number of pairs; intervals are 95% theorem-
clustered bootstraps (2,000 replicates), so a theorem's attempts are never split across
replicates.

- Development (read; outcomes known): Goedel miniF2F-valid 97 mixed theorems / 1,543
  attempts; DeepSeek miniF2F-valid 92 / 1,470; Goedel ProofNet#-valid 27 / 415.
- Sealed primary: Goedel miniF2F-test and DeepSeek miniF2F-test (the banks 051/107/340 read),
  read once, pooled, with each bank also reported.
- Descriptive third bank: Goedel ProofNet#-test (the hard bank of 347), no verdict. It is there
  for the difficulty question: on a bank where passes are the sparse side, is the parameter read
  different?

## Free baseline that decides the read

On development the strongest free structural baseline is `body_tokens`, oriented so that a shorter
body passes more: 0.6235 / 0.5830 / 0.5795 on the three development banks, against `code_frac`
0.3974 / 0.4689 / 0.4318 and `output_tokens` 0.5491 / 0.5424 / 0.5640. (Corrected 2026-11-26: the
first version quoted 0.6076 / 0.5388 / 0.5857, which was the share of tokens before the body, not
the block's share; the `body_tokens` choice is unchanged.) It is fixed here as
`body_tokens`, chosen on development before the sealed read. The read also reports the paired
gain over it (per-theorem AUROC difference, theorem-clustered interval).

## Verdict rule (frozen)

- **ABOVE CHANCE**: the pooled sealed `confidence_body` AUROC's 95% interval lower bound is
  > 0.50. This is a claim about the synthesis's "at chance" line, and it is the primary.
- **NOT DETECTED**: that interval includes 0.50.
- Beside the verdict, two pre-declared magnitudes: is the point at least 0.55 (the development
  point rounded down, i.e. would a "usable" ranker be plausible), and is the paired gain over
  `body_tokens` positive with a 95% interval lower bound > 0. A read that is above chance but
  loses the free baseline is reported as *above chance, not beyond free structure* — not as a
  signal worth spending a check on.

Heterogeneity is reported, not collapsed: if the two sealed provers disagree in sign, the pooled
read is not a verdict for either.

## Power

At 121 and 94 sealed mixed theorems (340's counts on the same population), the development
theorem-clustered intervals are ±0.048 and ±0.054 wide at 97 and 92 theorems; the sealed read can
therefore separate a point of about 0.55 from chance, and cannot separate 0.53 from 0.50. A null
would bound this readout on two 7-8B provers and miniF2F-test; it would not bound attention, the
hidden state (361), goal-state-conditioned reads (the model never sees Lean's goals here), or
larger models.

## Compute

CPU only: no GPU reservation, no generation, no Lean verification, no API call. Reading the three
development banks takes about two minutes of wall time on the login node; the sealed read reads
saved `.npz` arrays and verifier rows only. The generations are priced in the records that made them (054, 038, 145).
