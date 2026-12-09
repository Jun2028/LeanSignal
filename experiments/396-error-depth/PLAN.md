# 396: error-depth, cascade and repairability from the saved failure maps (Job 4)

## Objective (verbatim Job 4)

- **4A.** On the saved 361/386/386b/386p datasets, test whether initial/first-error token,
  state, or attention marks predict failure mode (tactic-failed vs unsolved-goals), how far the
  proof survived, or multi-error cascade (386p), and check whether hidden-state shifts also
  repeat at later error lines wherever saved boundary states cover them (stating exact data
  coverage honestly).
- **4B.** Join 319's 826 failed Goedel attempts with their existing saved 386/361/386b
  signals. Test whether sharper token, state, or preamble-attention marks at the refused step
  predict which failures Lean's error message rescues (Own arm) vs leaves unfixable.

This is a CPU-only read of already-saved outputs. No GPU, no generation, no Lean call, no new
bet, no tuning on test labels. 319's population is development banks; scope is stated
honestly. Nulls are reported plainly.

## Prior reads this builds on (not contradicted, not silently repeated)

- 369: resample yield collapses with failed-check depth `k`; false share barely moves. That
  depth is check count, not survival distance. Here depth is survival distance (`rel =
  target/n`) and `n_tokens`.
- 379: the first printed header is the first error; under it the 386 map reads tactic-failed
  64% / unsolved-goals 14%. Class labels here use the first printed header (386c's
  `class_of_printed`), in 360's six-class vocabulary.
- 386c: the failure-minus-plant token gap at the line is −0.095 to −0.134 nats for
  tactic-failed and −0.005 to +0.021 for unsolved-goals; the next line carries a candidate
  unsolved-goals mark. Those are paired gaps. Here the estimand is inside-failure only (no
  plant), so class prediction is not the plant contrast.
- 386l: the hidden-state shift at the refused step moves 5.9–20% above the plant while the
  summary line does not separate; on Goedel the excess survives a ±2-token length match, on
  DeepSeek it is unresolved. Banks are never pooled; length (line tokens, `n_tokens`) is
  reported beside every mark.
- 386p: later refused steps carry a token dip of −0.079 nats (word) / −0.031 (line) against
  their own accepted same-command lines, on 2,786 multi-site attempts; 1,726 later refused
  steps, 286 cascades. Tokens only. Whether saved boundary states cover later lines is an
  exact coverage question answered before any comparison.

## Populations and join keys (proven in `read.py`, never assumed)

- **4A population.** The frozen 386 map failures: 1,969 unique (`bank`, `theorem`, `sample`)
  with `role=failure` in `work/leansignal-386-printed/table.csv` (pairs digest
  `6f0b673e…`, table sha256 `825ce2ed…` from `token-table-meta.json`). Prove by recounting
  unique keys and checking `map.json` population sums (385/533/416/635). Classes come from
  verify messages under the 386 BANKS runs via `class_of_printed` on the first printed header.
- **4A cascade.** `work/leansignal-386p/population.json` attempts (2,786; sites
  9,269, later 6,483). Join on (`bank`, `name`, `sample`). Multi-error = present in 386p
  (all have ≥2 sites); robustness splits independent-only vs any cascade site
  (`encloses`/`inside`/`same-block`). Single-error comparator = 386 failures absent from
  386p (mostly `one_site` by 386p's own counts; the composition is reported, not hidden).
- **4B population.** `experiments/319-rloop/population.json` (826 = 278 `goedel-minif2f` +
  548 `goedel-proofnet`; digest `cdfdd12b…` recomputed in code from the ordered rows). Join to
  386 on (`bank`, `theorem`, `sample`) with sample stringified. `goedel-proofnet` has no
  table bank, so its table coverage is zero by construction. Outcomes: Own-arm `passed` from
  `work/p319-reduced/work/verify-goedel-*.jsonl` (prove 826/826 present);
  secondary Own-only rescue (`Own=1, Proof=0`) and Proof/Filler contrasts. Diagnostic class
  from `diag-goedel-*.jsonl` (`diagnostic_class`, first-message E vocabulary), mapped to
  360 (`tactic_failure→tactic-failed`, `unsolved_goals→unsolved-goals`,
  `unknown_identifier→unknown-name`, `parse_error→parse`, else `other`).
- **4B signals.** Token = 386 `line` mean `logprob` (and `entropy`). State = 386
  `hs_shift_l4` at `line_index=0` (shift arriving at the target line; `−1`/`+1` secondaries).
  Attention = 386b npz deepest-layer preamble mass (`prompt_pre`, group 0) and entropy at
  `dec` and `0`, via `work/leansignal-386b-attention/data-printed/pairs.json`
  `qlines` on the 2,058 failures shared with 386. `n_tokens`, `rel`, `line_tokens` are
  length descriptors, not marks. Any shortfall is reported as coverage and never imputed or
  silently dropped.

## Frozen statistics (descriptive; no threshold, bar, or verdict is searched)

- Per-bank 95% theorem-clustered bootstrap intervals (2,000 replicates, seed 396; theorems,
  never attempts) for every cell. Banks kept separate.
- 4A-mode: per-bank difference (tactic minus unsolved) of inside-failure mark means for
  `line_logprob`, `line_entropy`, `hs_shift_l4@0`, `att_preamble_dec`, `att_entropy_dec`
  (attention only on the shared 2,058; minimum 20 failures per class per bank, else n only).
- 4A-depth: Spearman `rho` of each mark vs `rel` per bank with clustered interval; plus a
  median-`rel` split reporting both halves' means. Descriptors `n_tokens`, `line_tokens`
  are reported alongside; no length-adjusted claim is made unless a matched cell is stated.
- 4A-cascade: per-bank difference (multi-error minus single-error) of first-error marks;
  within multi-error, cascade vs independent-only. Exact later-state coverage is counted as
  (386p later sites with a saved boundary row) / (later sites) and (386p later token spans
  with a saved `hs_shift` row); the expected answer is zero saved boundary states for later
  sites (failure npz have one `target`; table has one `target_token` per failure), proven by
  enumeration, with 386p's token dip cited rather than re-measured.
- 4B-mode: Own-arm pass rate by diagnostic class on the full 826 with Wilson intervals
  (per bank and pooled over 826); Own-only rescue as secondary. This subtest needs no signal
  join and carries the class question.
- 4B-signal: on the joined subset, Own pass rates by median-split and Spearman/AUROC of each
  mark vs Own rescue with clustered intervals; rates with Wilson intervals. With the expected
  coverage (~100 attempts, ~6% base rate) intervals will be wide; the read does not select a
  mark, tune a cut, or claim usability. No classifier is fit.

## Reproducibility and guardrails

- Script: `experiments/396-error-depth/read.py` from the repository root
  (`self-test` drives the join, class mapping, AUROC/Spearman and bootstrap on synthetic
  fixtures; `analyse` writes `analysis.json`). It refuses a table/pairs/population sha or
  count mismatch before reading any signal; run folders stay outside Git and are named in
  code ticks, never linked.
- Unit tests: `experiments/396-error-depth/test_error_depth.py` (join normalisation, digest,
  AUROC/Spearman/bootstrap fixtures). `bash tests/run.sh` must pass on the branch.
- CPU only. Any measurement that does not exist (e.g. a
  second prover's 319 arm) is marked unavailable, not zero.
