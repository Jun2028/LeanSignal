# 388: the per-head attention read (Lookback-style split, per head)

**Pre-registration, frozen before any per-head number is read.** Decision on
 (2026-11-26T23:59Z): the frozen extractor kept per-frame, per-layer,
per-head masses, but the frozen `analyse` means over heads, so the per-head
descriptive read — Lookback Lens's context-vs-own split reported per head, no
classifier, no bar — was deferred. This is that read. The raw material already
exists: 1.3 GB of per-attempt arrays from PBS `XXXXXX` (5,668 role instances);
a CPU aggregation over the saved arrays is the whole job. No GPU, no new forward
pass, no Lean call.

## Question

Does any single head of the prover carry, on its own, the failure-vs-plant
attention difference that the head-averaged read (386b) reports as a diffuse
shift — a Lookback-Lens per-head pattern (context versus own-generated) that the
head average dilutes? The read reports `mass`/`sub`/`entropy`/`top1` per head
(the same ten values as 386b, per quarter-depth layer), and the derived ratio
`(prompt_pre + statement + prompt_post) / (own_far + own_recent + own_line)`,
log-transformed. Descriptive, no AUROC, no usability bar.

## Design

- **Population:** byte-identical to 386b's printed pairs (`data-printed/pairs.json`
  in the 386b run folder, sha `ce1d0292…` below) and the same 2,847 attempts'
  saved arrays. Same query labels (`dec`, `-2`, `-1`, `0`, `+1`), same pairs,
  same plants. The only change from `failure_attention.attempt_values` is that
  the head axis is kept, not averaged.
- **Cells:** per bank × query label × layer × head × metric, failure minus mean
  plant, theorem-clustered intervals (`BOOT`/`SEED` of the module: 4,000,
  seed 386). Primary: deepest layer (layer index 3), labels `0` and `dec`.
  All five labels × four layers are reconciliation-checked first; labels `0`/`dec` hold the full per-head cells in the JSON and labels `-2`/`-1`/`+1` hold the per-head Lookback-ratio cells only — the README reads
  the primary cells first.
- **Length control:** the deepest-layer primary cells repeat on the ±10%
  own-prefix-matched pairs (same rule as 386b's `length_matched`).
- **Reconciliation check (must pass before any reading):** for every bank,
  label, layer and metric, my per-head values averaged over the 32 heads
  reproduce 386b's published `observations.json` cells within 5e-3 (float16
  arrays read as float32; means over frames and heads commute). A mismatch
  stops the read; it is not hand-waved.
- **No selection:** all 32 heads of both provers are reported in the JSON;
  which heads separate is reported, never chosen, with no correction beyond
  the interval itself. A claim that a head is "lookback-like" needs its
  interval separated in the same direction in ≥2 banks on the Lookback ratio.
