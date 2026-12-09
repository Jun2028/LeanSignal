# 394: do the three marks at Lean's refused line coincide?

**Status: pre-registration, written before any attention weight on this population is
read.** Observation only: this record describes whether three step-level signals mark the
same failure/sibling pairs. It declares no threshold, usability bar or decision rule for a
prover; the one decision it pre-registers is the vocabulary for calling the channels partly
shared or not detectably dependent (below; amended before the read, [AMENDMENT.md](AMENDMENT.md)).

## Question

The [386 map](../386-failure-map/README.md) describes three signals at the line Lean rejects:

- the **token mark** — the model's probability of the rejected line's own tokens, below a
  passing sibling's aligned line by 0.078–0.103 log units on the paired population;
- the **state mark** — its hidden state moving more across the rejected line than its passing
  sibling's moves across the matched one, 8.3–15.2% larger at the deepest layer;
- the **attention mark** — at the rejected line it looks more at the prompt preamble (the chat
  template and instruction before the theorem) and less at its own distant proof, +0.008 to
  +0.023 of attention over the preamble.

[389](../389-rejection-cases/README.md) crossed the first two pair by pair: both marks are
present in 44–50% of pairs against 43–50% expected if they were independent. That near-product
joint share is not evidence of separateness: with each mark present in only 62–76% of
refused-step pairs, one shared cause seen through two imperfect detectors would also co-occur
at the product of the marginals
The attention channel has only
aggregate cells, and those are on a different pair population
([386b](../386b-failure-attention/README.md)'s sibling rule), so it has never been crossed
with the other two. This record asks how often the attention mark falls on the same pairs as
the token and state marks, against what their own rates predict, and whether any such
agreement survives the line's length and the attempt's own prefix length (389's open control).

## Population

The 386 map's corrected first-printed pairs (digest `6f0b673e…`): **1,969 failures, 3,579
passing siblings, 2,897 unique attempts**, four miniF2F banks — Goedel-ProVer-V2-8B and
DeepSeek-ProVer-V2-7B, valid and sealed. Nothing is re-aligned or regenerated:
[`pairs_from_map.py`](pairs_from_map.py) copies the map's own line grid and target line for
every failure and sibling, asserts that every target is the grid boundary before its line,
and rebuilds the 386b query frames from the map's compact non-empty line indices. All 1,969
failures and 3,579 siblings enter (0 lost); the result is 210,663 query frames.

The extraction is the **386b frozen method**, not a new one: same query sets (the first 16
tokens of lines −2, −1, 0, +1 and the `dec` token before line 0), same six-group key
partition, same quarter-depth layers and heads, same module bytes. Its plan and module hashes
are pinned in [`freeze.json`](freeze.json) unchanged; only the pairs digest is new
(`98a940dc…`). The map's line indices count non-empty raw-block lines, so the −2/−1/+1
frames are the nearest non-empty proof lines; the line's own frame — the one the primary cell
reads — is the rejected line itself and is identical under either convention.

## The three marks

A **pair** is one failed attempt and one of its passing siblings, exactly as the map stores
it. The three quantities use that pair's own rows:

- **Δ (token mark)**: mean log-probability of the failure's target-line tokens minus the
  sibling's aligned line, from the map's joined table — [389's construction](../389-rejection-cases/cases.py),
  imported rather than re-derived. Negative = the failing line is less likely.
- **D (state mark)**: log hidden-state shift across the rejected line minus the mean of the
  attempt's own three preceding line boundaries, failure minus sibling — 389's construction.
  Positive = the rejected line is a larger spike in the failure's own movement than the
  matched line is in the sibling's.
- **A (attention mark, primary)**: at query set 0 (the line's first 16 tokens), deepest
  quarter-depth layer, mean over heads, the attention mass on the prompt preamble, failure
  minus that pair's sibling's. Positive = the failure looks more at the prompt preamble
  while writing the line. A failure with two passing siblings contributes two pair rows, one
  per sibling, exactly as 389 stores its population; the bootstrap clusters by theorem.

Secondaries, same cells, declared now: the same A on the line's own mass (A_own; 386b reads a
loss), on the attention entropy (A_ent; 386b reads a drop), and on the `dec` query set. A
pair enters a cell when all three of its quantities are measurable; n is reported per bank and
no row is imputed.

## Analysis

Per bank: n; the shares with Δ<0, D>0 and A>0; the joint shares; the **excess** = joint share
minus the product of the marginals, with a theorem-clustered bootstrap 95% interval (2,000
replicates, seed 394); Pearson r with the same clustering; and the partial r controlling (i)
the log ratio of the failure's and its siblings' own-prefix lengths (generated tokens before
the query) and (ii) the line token-count difference. The headline class is `tactic-failed`
(386c's convention); all classes in the JSON. Every cell prints both marginal shares beside the
joint share and the excess's interval, whose half-width is the excess the cell could have
detected, so a near-product result is reported with its size, never as an equality.

**Decision rule, declared before the read and amended before it ([AMENDMENT.md](AMENDMENT.md)).**
The channels are called **partly shared** for a cell when the lower bound of its excess is above
zero in all four banks: the marks then fall on the same pairs more often than their own rates
predict. They are reported as **no detectable dependence** when that lower bound is at or below
zero in at least three of the four banks, with each marginal share beside it and the half-width
of the excess's interval as the size of the dependence the cell could have detected. That outcome is *not* a claim that the channels are separate: a single shared cause
seen through two imperfect detectors produces the same near-product joint share as two causes
whose rates multiply, so the record states what it did not detect, never that no
dependence exists. Anything else is **not resolved**. The primary cell is A against Δ; A against
D and the three secondaries are descriptive and carry no multiplicity-corrected claim.
`cross.py analyse` applies the rule to the four headline cells and writes the outcome and its
four lower bounds (`partly shared`, `no detectable dependence`, or `not resolved` with the
reason) into `analysis.json`; it is not for a human to apply after seeing the intervals.

The 386b aggregate cells are also re-run on this population (`analyse`, CPU only) as a
consistency check: they are not a second test of the claim.

## What a null would bound

A near-product joint share bounds the excess at the interval half-widths the cells report: it
says how large a dependence the read would have seen, not that the channels have separate
causes. It also does not bound other heads or layers, a signal that needs Lean's goal state (the
model never sees goals in whole-proof generation here), or any usability claim. Nothing is
intervened on: every quantity is read after generation.

## Reproduce

From the repository root (the map and the 386b statements are outside Git). The queued
extraction reads the data built at `work/leansignal-394/data`; a reproduction
builds its own population and freeze into fresh paths, because `build` refuses to overwrite
an existing `pairs.json` (the queued extraction's data is not rebuilt in place):

```
python3 experiments/394-attention-cross/pairs_from_map.py self-test
python3 experiments/394-attention-cross/pairs_from_map.py build \
    --data /var/tmp/394-repro/data \
    --freeze /var/tmp/394-repro/freeze.json
python3 -m leansignal.features.failure_attention extract \
    --data /var/tmp/394-repro/data \
    --features /var/tmp/394-repro/features \
    --freeze /var/tmp/394-repro/freeze.json \
    --model models/Goedel-LM__Goedel-Prover-V2-8B \
    --deepseek-model models/DeepSeek-Prover-V2-7B
python3 -m leansignal.features.failure_attention analyse \
    --data /var/tmp/394-repro/data \
    --features /var/tmp/394-repro/features \
    --freeze /var/tmp/394-repro/freeze.json \
    --out /var/tmp/394-repro/observations.json
python3 experiments/394-attention-cross/cross.py self-test
python3 experiments/394-attention-cross/cross.py analyse \
    --data /var/tmp/394-repro/data \
    --features /var/tmp/394-repro/features \
    --freeze /var/tmp/394-repro/freeze.json \
    --out /var/tmp/394-repro/analysis.json
```

`cross.py analyse` re-hashes this record's own plan against `record_plan` in the freeze before
reading, so editing the pre-registration after the freeze is refused rather than silently
accepted; the one pre-read amendment was re-frozen this way ([AMENDMENT.md](AMENDMENT.md)), and
the reproduction's freeze is the one it just built.

## Compute

Population build: CPU only on the login node, under two seconds (pure JSON; no model,
tokenizer, GPU, Lean or generation). Extraction: free `auto_free` GPU queue on the GPU cluster, one A40-class GPU, 2,897
teacher-forced passes over the saved attempts at the map's line frames (386b's 2,847 passes
took 54 GPU-minutes; this request is 2.5 h and resumes by index if it is short). Analysis: CPU
only, minutes.
