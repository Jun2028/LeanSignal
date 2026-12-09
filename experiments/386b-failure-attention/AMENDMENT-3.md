# Amendment 3: the sibling rule the frozen pairs actually use

**Written 2026-11-27 04:41 SGT (2026-11-26 20:41Z), before any attention weight was read:
`features-printed/` holds no array and PBS `XXXXXX` is still `Q`.** It changes no population,
module, classifier, freeze or number. It states the sibling-selection rule the frozen pairs were
built with, because [PLAN.md](PLAN.md) gives the band and the count but not the cap (drift).

## The plan's sentence and the builder's rule

PLAN: "the passing siblings are one to two passing attempts of the same theorem with a line
boundary within **±2%** of the failed target's relative position".

`error_states.bank_pairs`, the builder this record freezes through `pairs`, selects:

```python
for s2 in passed.get(name, [])[:2]:
```

That is the **first two passing samples in the generation file's row order** (not sorted by
sample id). Each is kept only if it is an un-truncated proof (`finish_reason == 'stop'`), has a
line grid, and its nearest line boundary lies within ±2% of the failure's relative position. A
sample that fails any of those is skipped and **not replaced**, so a failure gets 0–2 plants and
a third passing attempt inside the band is never considered. The token map (386) instead sorts
passing samples by id and scans until it has two in-band plants (`failure_map.bank_pairs`,
`SIBS = 2`).

## What that explains

The 721 of 1,905 shared failures that [AMENDMENT-2](AMENDMENT-2.md) reports as planted at a
different set of attempts (162 plant attempts appear only here, 346 only in the map) are the
consequence of these two rules, not rounding: the map looks past a first two that miss the band,
and sorts the two it keeps.

## What it costs, and what it does not touch

Nothing in the pairing: the frozen pairs are the population, the selection is outcome-blind (no
attention value chooses a plant), and failure and plant are compared at the same relative
position on their own outputs. It does mean the two channels' cells compare different plant sets
on those rows, which is why AMENDMENT-2 compares them cell by cell and never pools them.

How much a third pass can move a hard-bank read is priced on the ProofNet#-test analogue in
 (stacked): for `proofnet_Rudin_exercise_1_17` a third eligible pass (sample 14)
sits inside the band for all 10 alignable failures, and adding it moves that record's pooled
token gap from +0.150 (153 failures / 254 plants) to +0.133 (163/264). That record states its own
first-two cap; this one now states it too.

## Reproduction

`pairs.json` (digest `ce1d0292…`) carries the selected siblings; `leansignal/features/error_states.py`
at this record's freeze commit carries the selection; `leansignal/analysis/failure_map.py` carries
the map's rule. No attention weight, feature array or Lean call is involved.

**Compute.** CPU only, no GPU, Lean, generation or API call; this is text.
