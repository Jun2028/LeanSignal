# AMENDMENT: what a near-product joint share means

**Status: pre-read amendment, 2026-11-28 12:05 SGT.** No attention weight on this population
has been read: PBS `XXXXXX` is still `Q` on the free `gpu` queue and
`work/leansignal-394/features` does not exist. What changes is this record's own
plan text and the vocabulary `cross.py` writes; the population, the query frames and the
extraction method do not.

## What was wrong

The plan froze a decision rule that calls the channels **separate traces** when the excess's
lower bound is at or below zero in at least three of the four banks. That is a failure to
detect dependence read as evidence of separateness. The caveat posted on
 at 2026-11-28T02:20Z, after this
plan was frozen, shows why that inference does not hold on this population:

> A missing correlation is evidence of separateness only if each mark is measured reliably on
> its own. Both marks are noisy: the token mark fires in 71–76% of refused-step pairs and the
> state shift in 62–68% (389). Because every pair in the population is a refused line — the
> failure event is present by construction — two independent noisy detectors of that *one*
> event would co-occur at the product of their marginal rates … The near-independent joint
> share is therefore consistent with one shared cause seen through two imperfect detectors as
> well as with two causes.

So the frozen rule would have written "separate traces" — a causal claim — on exactly the
pattern that one shared cause also produces. The record would then have contradicted its own
caveat paragraph in `README.md` (added).

## What changes

1. **Vocabulary.** A cell is **partly shared** when the excess's lower bound is above zero in
   all four banks (positive excess is evidence of dependence, and the rule keeps that call);
   **no detectable dependence** when it is at or below zero in at least three (reported, not
   called separateness); otherwise **not resolved**. `cross.py` writes these strings.
2. **Reported quantities.** Every cell already prints each mark's marginal share, the observed
   joint share, the expected product and the excess's theorem-clustered interval. The plan now
   says explicitly that these are printed together and that the interval's half-width is the
   size of the excess the cell could have detected, so a near-product result carries its size.
3. **No separateness sentence.** Neither the plan nor the record may infer two causes from a
   near-product joint share. The question the record can answer becomes: how often do the
   three marks fall on the same pairs, against what their rates predict, and does any agreement
   survive the length and prefix-length controls.

## What does not change

- **Population, frames, extraction.** `freeze.json`'s `pairs`, `plan` (`386b`'s frozen method),
  `module`, `classifier`, `min_class` and `tokenizers` fields are untouched; only this record's
  own `record_plan` field is re-hashed to the amended plan. `pairs_from_map.py self-test` and
  the extraction's coverage requirement are unchanged.
- **The decision rule's data.** The excess, its interval, its lower bounds and the four-bank
  application are unchanged; only their names and the inference drawn from a null change.
- **The queued extraction.** It runs from its staged copy of the freeze, whose `record_plan`
  still names the pre-amendment plan. `failure_attention.check_freeze` does not read
  `record_plan`, and `cross.py analyse` re-hashes the amended plan against the re-frozen field
  in the repository, so the extraction is unaffected and the read stays frozen against the
  amended text.

## Reproduce the re-freeze

The freeze is rebuilt from the existing population rather than hand-edited:

```
python3 - <<'PY'
import json, pathlib, sys
sys.path.insert(0, '.')
sys.path.insert(0, 'experiments/394-attention-cross')
import pairs_from_map as p
spec = json.loads(pathlib.Path('work/leansignal-394/data/pairs.json').read_text())
freeze = p.make_freeze(spec, p.HERE / 'PLAN.md')
with open('experiments/394-attention-cross/freeze.json', 'w') as f:
    json.dump(freeze, f, indent=1)
    f.write('\n')
PY
```

Every other field of `freeze.json` is byte-identical to the submitted freeze (same order, same
values); `record_plan` and `freeze_sha256` are the only changed lines.
