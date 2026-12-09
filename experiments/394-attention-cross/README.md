# 394: do the three marks at Lean's refused line coincide?

**Status: read.** The attention extraction on the map's own pairs is complete (2,897/2,897, below) and the frozen `cross.py analyse` has run. By the pre-registered rule the primary cell (attention against the token mark) is **not resolved** across the four banks; the descriptive state–attention cell is **no detectable dependence**. No attention weight on this population was read before the plan and its one pre-read amendment ([AMENDMENT.md](AMENDMENT.md)).

**Plan:** [PLAN.md](PLAN.md) **Results:** [analysis.json](analysis.json)

## The question

The [386 map](../386-failure-map/README.md) reads three signals at the line Lean rejects: the **token mark** (the rejected line's tokens are less probable than a passing sibling's aligned line, 0.078–0.103 log units less), the **state mark** (the hidden state moves 8.3–15.2% more across it), and the **attention mark** (more attention to the prompt preamble while writing it, +0.008 to +0.023). [389](../389-rejection-cases/README.md) crossed the first two pair by pair and found near-independent co-occurrence, which with 62–76% marginal rates does not separate one shared cause from two ('s caveat). The attention channel had only aggregate cells on a different pair population ([386b](../386b-failure-attention/README.md)), so it had never been crossed with the other two. This record asks, on one population: how often does the attention mark fall on the same pairs as the token and state marks, against what their own rates predict, and does any agreement survive line and prefix length?

## Population and extraction

The map's corrected first-printed pairs (digest `6f0b673e…`): **1,969 failures, 3,579 passing siblings, 2,897 unique attempts**, Goedel-ProVer-V2-8B and DeepSeek-ProVer-V2-7B miniF2F, valid and sealed. [`pairs_from_map.py`](pairs_from_map.py) copies the map's line grid and target line for every failure and sibling, asserting each target is the grid boundary before its line. Nothing is re-aligned or regenerated: all pairs enter, with 210,663 distinct query frames.

The extraction is the **386b frozen method** ([`freeze.json`](freeze.json) pins its plan and module unchanged; only the pairs digest is new). One teacher-forced pass per saved attempt. PBS `XXXXXX` (paid `auto`, one A40) finished exit 0 on 2026-11-29 18:52 SGT.

**Completeness, from the raw files.** The unique attempts named by `pairs.json` are 2,897 (Goedel 1,571, DeepSeek 1,326). `work/leansignal-394/features/` holds exactly those 2,897 `.npz` arrays — 0 missing, 0 extra — and each family's `index.jsonl` lists the same 2,897. Goedel's 1,571 are 1,400 from `XXXXXX` (1,842 s) plus 171 already done; DeepSeek's 1,326 were already done when `XXXXXX` started (1,356 s, job `XXXXXX`). The analysis itself agrees: it joined 2,987 pairs and excluded none for missing attention.

## The three marks

A pair is one failed attempt and one passing sibling, as the map stores it. Δ is the rejected line's mean log-probability minus the sibling's aligned line ([389's construction](../389-rejection-cases/cases.py), imported); D is the log hidden-state shift across the rejected line minus the attempt's own three preceding boundaries, failure minus sibling; A is, at the line's first 16 tokens, deepest quarter-depth layer, heads averaged, the prompt-preamble attention mass, failure minus sibling. Δ<0, D>0 and A>0 are the three marks. A pair enters a cell only when all three are measurable (592 pairs lack a measurable D and are excluded, reported per bank in the JSON); no row is imputed. Secondaries: the line's own attention mass, attention entropy, and the `dec` token (the token before the line, whose row predicts its first token). Headline class is `tactic-failed`; every class's cell is in `analysis.json`.

## What the read shows

Headline `tactic-failed` cells; intervals are theorem-clustered 95% (2,000 replicates, seed 394). Excess is the joint share minus the product of the marginals. r and partial r correlate the raw Δ with A, so a **negative** r is agreement (a lower Δ is a stronger token mark).

| bank | n | Δ<0 | D>0 | A>0 | Δ∩A obs. / exp. | Δ–A excess [95%] | r [95%] | partial r [95%] |
| --- | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| Goedel valid | 380 | 74% | 64% | 60% | 49.5% / 44.4% | +0.051 [+0.022, +0.077] | −0.325 [−0.397, −0.248] | −0.338 [−0.412, −0.260] |
| Goedel sealed | 617 | 74% | 68% | 61% | 50.7% / 45.5% | +0.053 [+0.033, +0.072] | −0.281 [−0.355, −0.208] | −0.278 [−0.355, −0.206] |
| DeepSeek valid | 388 | 70% | 62% | 61% | 44.1% / 42.3% | +0.018 [−0.010, +0.046] | −0.105 [−0.219, +0.042] | −0.102 [−0.223, +0.040] |
| DeepSeek sealed | 546 | 71% | 64% | 55% | 39.0% / 39.0% | +0.000 [−0.024, +0.024] | −0.014 [−0.167, +0.156] | −0.015 [−0.168, +0.152] |

For state–attention the excess is +0.018 [−0.007, +0.045], −0.006 [−0.029, +0.016], −0.019 [−0.045, +0.013] and −0.002 [−0.028, +0.024] in the same bank order, with r +0.051, −0.017, −0.110 and −0.019.

1. **Primary cell: not resolved.** Partly shared needs the excess lower bound above zero in all four banks; no detectable dependence needs it at or below zero in at least three. The Goedel banks each have a lower bound above zero (+0.022, +0.033) and the DeepSeek banks do not (−0.010, −0.024), so neither rule fires. The pooled excess is +0.035 [+0.024, +0.046], but pooling is reading only, never the claim.
2. **State–attention: no detectable dependence** (descriptive). All four lower bounds are at or below zero; the interval half-widths (0.02–0.03) are the dependence this read could have detected. That is not a separateness claim, for the reason in the question.
3. **Length and prefix length do not explain the Goedel token–attention agreement.** Partial r controlling the own-prefix length ratio and the line token-count difference is −0.338 and −0.278 on the Goedel banks (intervals exclude zero) and −0.102 and −0.015 on DeepSeek (include zero); state–attention partials are −0.105 to +0.045 and every interval includes zero.

Secondaries: the line's own mass is positive in 40–48% of pairs and its r with Δ is +0.22 to +0.38 (a lower Δ goes with lower own mass, the aggregate 386b loss read pair by pair); entropy r is −0.15 to +0.20 and `dec` r is −0.03 to +0.08.

The aggregate consistency check (`failure_attention analyse`, same arrays and pairs) reads deepest-layer preamble mass +0.011 to +0.024 across banks, as 386b read on its population.

## What this does not cover

Other heads or layers, a signal needing Lean's goal state (the model never sees goals in whole-proof generation here), and any usability claim are outside this read; nothing is intervened on, every quantity is read after generation.

## Reproduce

From the repository root (the map and the 386b statements live outside Git):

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
python3 experiments/394-attention-cross/cross.py self-test
python3 -m leansignal.features.failure_attention analyse \
    --data /var/tmp/394-repro/data \
    --features /var/tmp/394-repro/features \
    --freeze /var/tmp/394-repro/freeze.json \
    --out /var/tmp/394-repro/observations.json
python3 experiments/394-attention-cross/cross.py analyse \
    --data /var/tmp/394-repro/data \
    --features /var/tmp/394-repro/features \
    --freeze /var/tmp/394-repro/freeze.json \
    --out /var/tmp/394-repro/analysis.json
```

A reproduction builds its own population into fresh paths: `build` refuses to overwrite an existing `pairs.json`. The read above used the queued job's data at `work/leansignal-394/data` (digest `98a940dc…`, unchanged) and features, with this folder's `freeze.json`; `cross.py analyse` re-hashes `PLAN.md` against the freeze before reading and applies the decision rule itself. The `observations.json` from the consistency check is 1.07 MB, over the 1 MiB tracked-file cap, so it is not committed; re-running the command above reproduces it. One-line migration, made before the read: changed 389's `load_table` to also return line/prefix lengths, so `cross.py` now unpacks three values and discards the third (its two controls come from the map grids, not that table). The frozen population, marks, intervals and decision rule are unchanged.

## Compute

Extraction: paid `auto` queue on the GPU cluster, one A40-class GPU, 2,897 teacher-forced passes (Goedel 1,842 s over 1,400 + 171 prior, DeepSeek 1,356 s over 1,326; 1.3 GB of arrays outside Git). Analysis: CPU only on the login node — `failure_attention analyse` 70 s wall, `cross.py analyse` 269 s wall (4m29s), self-tests seconds; no Lean, generation or API call.
