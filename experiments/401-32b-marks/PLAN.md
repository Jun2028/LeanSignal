# PLAN: 401 — 32B step marks, within-theorem ranking, and prompt-state solvability (5D-CPU)

Job 5D-CPU. Goedel-Prover-V2-32B (rev 851bf85d) on saved banks only.
CPU only: no GPU, no generation, no Lean re-verification (every `lean_error`
row already carries `messages`), no API. This plan is frozen before the
analysis runs; the numbers below are exact estimands, not fitted quantities.

## Banks and coverage, checked from raw files

- `goedel32-proofnet`: ProofNet# valid, 154 theorems x 16 samples (gen 2,464,
  verify passed 255). Bank statement file `009-hard-bank/bank-20261113/bank.json`,
  sha256 `9354f352…` (the 167 symlink to it is broken in scratch; the file the
  protocol pins is used directly).
- `goedel32-minif2f`: miniF2F valid shard 0 only, 61 theorems x 16 samples
  (gen 976, passed 745). Bank file `002-rollouts-v2-20261114/bank.json`,
  sha256 `43d07030…`. The other 183 miniF2F valid theorems were never generated
  at 32B; the shard is the whole 32B miniF2F record, stated as such everywhere.
- Features `167-features-32b/{proofnet,minif2f}/valid/` (`prefill-v1`, top_p 0.95):
  per-token `logprob, entropy, top1_logprob, top20_mean_logprob, mass_above,
  nucleus_logmass` saved for the FIRST 4,096 output tokens only
  (`first_tokens` 4096 for longer outputs); `hidden` is (6 positions, 4 layers
  16/32/48/64, 5120). `prompt_last` is present for every attempt; `end` only
  when output <= 4,096; long outputs carry `cut_4096` instead. Every statistic
  says which tokens it was read over and its exact n; nothing is extrapolated
  past 4,096. There is no sealed/test 32B bank (test was never generated), so
  there is no fit/eval split and no verdict threshold: every number is a
  descriptive read with a 95% interval on development banks, reported per bank
  separately (bank-pooled figures, if shown, are descriptive only).

## Shared loader (one pass, all rows in `cases.json`)

Per bank, per attempt: gen row (`finish_reason == 'stop'`), verify row,
code restored with `rollouts.full_code` from the hashed statement, code hash
match, feature file present, `token_ids_sha256` in `index.jsonl` matches a
hash of the gen `token_ids` (same convention as `index.jsonl`), logprob
length equals `min(output_tokens, 4096)`. Every skipped attempt is counted
under one exact reason (`not_stop`, `no_verdict`, `no_code`, `hash`,
`no_feat`, `tid_mismatch`, `length_mismatch`). A body or proof that starts
past the saved 4,096 is a feature miss, not an attempt skip: each feature
missing on an attempt is missing for that feature only (`confidence_body`
needs >= 20 body tokens inside 4,096; `worst_*` needs >= 1 proof line
ending inside 4,096; `end_norm` needs `end`; `length` needs the body span;
`text5` needs only the code text). Body span is `body_confidence.body_span` (last fenced Lean block,
guarded by the tokenizer byte table of Goedel-Prover-V2-8B, the family
tokenizer the saved features were extracted with); line grid is
`failure_map.line_records`. `text5` is the 395 definition (mean Jaccard of
proof-body 5-word shingles against the theorem's loaded siblings; full code
text, so unaffected by the 4,096 truncation).

Per-attempt features (label-free):
- `body_tokens`: full body-span length; `length` score is its negative.
- `confidence_body`: mean `logprob` over body tokens within the saved 4,096
  (requires >= 20 such tokens, else the feature is missing for that attempt).
- `worst_min` / `worst_p10`: min / 10th percentile over grid lines whose span
  ends <= 4,096 of the per-line mean `logprob` (395 definitions; an attempt
  with < 5 such lines still contributes its min, p10 then equals the min).
- `end_norm`: L2 norm of `hidden['end']` at the deepest saved layer, only
  when `end` is saved (complete attempts, output <= 4,096); else missing.
- `prompt_norm`: L2 norm of `hidden['prompt_last']` per saved layer, one per
  theorem (per-theorem mean over samples; the cache's prompt state varies by
  up to ~35 norm units across a theorem's samples in batching numerics, so
  the loader records the deviation and the mean is used).

## Part I: step-level refused-line token marks

Failure population (per bank): failed, code restored, `messages` present,
`failure_map.align` succeeds (first-printed error line convention),
refused line span ends <= 4,096. Class of the first printed header via
`failure_class_gap.class_of_printed`: `tactic-failed` and `unsolved-goals`
are the two reported classes; all other classes are pooled as `other` and
reported alongside, never folded into the two.

- Within-attempt gap (386g): refused-line mean `logprob` minus the mean over
  the 20 tokens immediately before the line start. Requires line start >= 20
  (else undefined, counted). Secondary signals read identically: `entropy`,
  `top20_mean_logprob` (means with intervals, no further analysis).
- Paired delta (389): refused-line mean `logprob` minus the mean over the
  theorem's passing attempts of their mean `logprob` on the grid line at the
  same line index (the failed line's rank in its own grid; the sibling line
  must itself end <= 4,096). This is the 389 delta with the plant at an equal
  line index rather than at a matched relative position: 386's plant needs
  full-length arrays, which the 32B cache does not hold past 4,096, so the
  relative-position plant is not reproducible here. Shares per attempt: share
  with delta < 0, median, q10/q90.
- Length cells: line-length terciles computed over each bank's failure
  population from line token counts only (the cut points are written to
  `analysis.json`; no outcome enters them). Every gap/delta is reported per
  bank x class x tercile cell, plus the class and bank marginals.
- Length-controlled read: per bank x class, partial Pearson correlation of
  the within-attempt gap and the paired delta after linear residualisation on
  [1, line tokens, prefix tokens (target token + 1)] (the 395 Part D
  covariates), beside the raw correlation, with clustered intervals. The
  token-vs-state partial correlation of 389/395 is NOT computed: no per-line
  hidden states are saved at 32B.

Intervals: theorem-clustered bootstrap (2,000 replicates, seed 401) over
attempts clustered by theorem, for every mean. A bank x class cell with
fewer than 30 attempts is reported as insufficient coverage (n and interval
only), never as a finding. `tactic-failed` vs `unsolved-goals` gaps are
compared within the same bank with a paired (theorem-clustered) difference;
that difference is the headline class contrast.

## Part II: within-theorem attempt ranking

Population: mixed theorems only (at least one pass and one failure among
loaded attempts); each feature over the attempts where it is defined (exact
n per feature, so `end_norm` covers only complete attempts). Per bank per
feature (`length`, `confidence_body`, `worst_min`, `worst_p10`, `end_norm`,
`text5`): within-theorem pair AUROC (ties 1/2) with 95% theorem-clustered
bootstrap intervals (2,000, seed 401), and the m=1 keep-max policy solved
count against the uniform expectation (395 definitions). Orientation:
higher confidence/worst/`text5` = more pass-like; `length` shorter =
pass-like; `end_norm` is reported with higher = pass-like and the readout
states which way it points (no sign is fitted: there is no split here to
fit it on, so the sign is a reported fact, not a tuned knob). No
combination is fitted and no selection rule is claimed: Part II is the
single-feature 395 Part A table at 32B, nothing more.

## Part III: prompt-state theorem solvability

Population: all bank theorems with a `prompt_last` state (all loaded
theorems; prompt prefill does not depend on the sample). Label per theorem:
solvable = >= 1 pass among loaded attempts; pass rate = fraction passed.
Per bank: AUROC of `prompt_norm` for solvable-vs-never (higher = solvable)
per saved layer, Spearman correlation of `prompt_norm` with pass rate,
theorem bootstrap 95% intervals (2,000, seed 401). Secondary only: an L2
logistic probe on the standardised deepest-layer `prompt_last` vector
(5,120 dims), 5-fold theorem-grouped cross-validation, fixed lambda chosen
a priori (C = 1.0, standardisation on the training fold), out-of-fold
AUROC for solvable-vs-never with a theorem-clustered bootstrap interval over the
out-of-fold scores (2,000 replicates); this reuses
no hyperparameters from any 8B fit and selects nothing. Statement-length
and prompt-token-count correlations are reported beside the norm AUROCs so
a norm that only tracks length is visible as such.

## Stop and honesty rules

- If any bank's loaded attempt count, pass count, or mixed-theorem count
  disagrees with the raw gen/verify counts above, the run aborts as a
  loader bug before any number is written.
- No number is reported without its exact n. Missing features skip the
  attempt for that feature only and are counted in `cases.json`.
- The old 167 ledger (`167-analysis/ledger.json`, DeepConf prediction-model
  read, inconclusive) is not this study: it is neither re-run nor cited for
  any number here. Bank solvable/mixed counts below are recomputed from
  gen/verify and are the only headroom figures used.
- `freeze.json` is not written: nothing is fitted on a split and there is
  no sealed read to guard. The freeze equivalent is this plan plus the
  per-attempt `cases.json` (one row per attempt, hash-checked inputs).

## Reproduce and compute

```
python3 -m leansignal.analysis.marks_32b self-test
time python3 -m leansignal.analysis.marks_32b describe > experiments/401-32b-marks/describe.json
time python3 -m leansignal.analysis.marks_32b analyse --cases experiments/401-32b-marks/cases.json --out experiments/401-32b-marks/analysis.json
```

CPU only; expected wall under one hour on the login node. Generations are priced in
054/145; 32B generations were made under 167's protocol.
