# 395: worst-step aggregates and internal-plus-pool selection (frozen plan)

**Pre-registered 2026-11-28, frozen before the sealed read.** All features are
computed from saved generations, verifier verdicts and saved feature arrays only:
no new generation, no Lean call, no GPU. The local marks at the refused line
(token log-probability down, state movement up, preamble attention up) are
established by the 386 map and its follow-ups; this record tests whether
oracle-free extrema over an attempt's own lines rank its attempts, and whether
internal signals add anything to pool agreement for one-check selection.

## Coverage finding (checked before freezing)

- `leansignal-386-printed/table.csv` is a **window only**: 20 tokens before
  Lean's first-error line, the line tokens, 20 after, and hidden-state
  boundaries at line index -2..+2 (`failure_map.py`, `failure_state_shift.py`
  `LINE_BEFORE=3, LINE_AFTER=2`). The 386b attention arrays likewise hold only
  the target line's query tokens. A hidden-state or attention extremum over
  "the attempt's own lines" therefore cannot be computed oracle-free from the
  saved windows: which window exists depends on Lean's error line. Those
  extrema are reported as **window-conditional diagnostics** (Part C), never
  as a deployable ranker and never inside the combined score.
- Per-token `logprob` arrays for **every** loaded attempt are saved in full
  (`data` features, read by body_confidence as `z['logprob']`), and the
  line grid of any attempt can be rebuilt without Lean (`failure_map.line_records`
  from `g['text']` and token ids). Whole-attempt, oracle-free worst-line
  log-probability aggregates are therefore computable.
- The same feature files store `hidden` at positions `prompt_last`,
  `prefix_512`, `end` and the `end` state is oracle-free; its L2 norm is the
  end-state feature. No probe is trained.

## Population and splits

Loaded attempts exactly as body_confidence (finish `stop`, restorable code,
verifier hash match, body span >= 20 tokens), mixed theorems only (at least one
pass and one failure). Fit banks: `goedel-minif2f` and `deepseek-minif2f`
(miniF2F valid). Sealed banks, read once: `goedel-minif2f-test` and
`deepseek-minif2f-test` (miniF2F test). ProofNet# (`goedel-proofnet` valid,
`proofnet-test`) is descriptive AUROC only, no selection weight is fitted on it
and no verdict uses it. Attempts missing a feature file or a line grid are
skipped and counted; an attempt with fewer than 5 grid lines still contributes
its min (p10 then equals the min). No `target_line`, `offset` or any Lean
error position is used as a feature anywhere.

## Features (all label-free, computed before the verdict is read)

- `length` = proof-body token count (body_confidence span); score is its
  negative (shorter passes more often, per 365).
- `confidence_body` = mean `logprob` over the body span (365 definition).
- `worst_min` / `worst_p10` = minimum / 10th percentile over grid lines of the
  per-line mean `logprob` (tokens `st..en-1` of `line_records`); score is the
  value itself (higher = more likely to pass, following the local mark).
- `end_norm` = L2 norm of `hidden['end']` at the deepest saved layer; its
  orientation sign is fitted on valid only (Part B).
- `text5` = mean Jaccard of proof-body 5-word shingles with each sibling
  (340/365 definition via body_confidence `add_text5`).

## Part A: single-feature ranks

Per bank: within-theorem pair AUROC (ties 1/2) with 95% theorem-clustered
bootstrap intervals (2,000 replicates, seed 395), and the m=1 keep-max policy
solved count against the theorem's own pass rate (uniform expectation), for
each oriented feature above. Baselines in the same table: `length` and
`confidence_body` (mean confidence), as briefed.

## Part B: combined selection (fit on valid, one sealed read)

Within-theorem rank percentiles (label-free ranks among one theorem's loaded
attempts, ties averaged) for the five features; `end_norm` oriented by the sign
with higher pooled valid AUROC. The combined score is the weighted mean of the
rank percentiles over the 5-feature simplex in steps of 0.25 (126 combinations,
including each single feature). The frozen combination maximises the total
number of solved valid mixed theorems across both valid banks at m=1;
ties break to fewer non-zero weights, then to larger `text5` weight. Its
weights, sign and valid result are written to `freeze.json` before any sealed
file is opened. Nothing is refitted on sealed.

Sealed evaluation (once, per bank, banks never pooled for the verdict):
m=1 solved for the frozen combination and for `text5` alone; paired gain
(combination minus `text5` alone) with theorem-clustered bootstrap 95%
intervals; combined-score AUROC. **CONFIRMED** on a bank iff the 95% lower
bound of the paired gain over `text5` alone is > 0. Otherwise NOT CONFIRMED
(reported as a null with its interval, not as a closure). Pooled sealed numbers
are descriptive. If the valid argmax is `text5` alone, the sealed comparison
is identically zero and the same rule applies.

## Part C: window-conditional diagnostics (not deployable, not in the score)

From `table.csv` (digest-checked pairs, failures plus planted siblings):
`hs_window_max` = max `hs_shift_l4` over the saved line-boundary rows of one
attempt-role; from the 386b arrays: `attn_window_max` = max head-mean
`prompt_pre` mass (deepest layer) over the saved frames of one attempt-role.
Per bank: paired AUROC of failure vs sibling (higher = more failure-like for
`hs_window_max`/`attn_window_max`). Placement uses Lean's error line (or the
plant at the matched relative position), so these cells bound what the
windowed extrema would say, and are labelled as such.

## Sidecar (Part D): partial correlations (the 389 gap)

Same frozen pairs and table as cases.py (pairs digest `6f0b673e…`, classes
`failure_class_gap.class_of_printed`, token mark `delta`, within-attempt spike
`D` as in 389). Per bank, on `tactic-failed` pairs with a measurable `D`:
partial Pearson correlation of `delta` and `D` after linear residualisation on
[1, failure-line token count, failure prefix token count (`target_token`+1,
output-relative)], with theorem-clustered bootstrap 95% intervals (2,000,
seed 395); the raw Pearson r is reported beside it and must reproduce 389
within 0.02 per bank (loader check). Pooled across the four banks is
descriptive. `tactic-failed` is primary; all-class is descriptive.

## Stop rules and null handling

Before any sealed number is trusted: sealed mixed counts must be 121/94,
sealed `text5` AUROC 0.623/0.669 within 0.01, and Part D raw r must match 389
within 0.02 per bank; any mismatch aborts as a loader bug. Missing features
skip the attempt (counted in `analysis.json`); an unmeasurable `D` excludes
the pair from Part D only. A null interval is reported verbatim.

## Reproduce and compute

```
python3 experiments/395-worst-step/worst_step.py self-test
python3 experiments/395-worst-step/worst_step.py fit --out experiments/395-worst-step/freeze.json
python3 experiments/395-worst-step/worst_step.py evaluate --freeze experiments/395-worst-step/freeze.json --out experiments/395-worst-step/analysis.json
```

CPU only; expected wall under 20 minutes total. Generations are priced in 054/145. All paths named in the script.
