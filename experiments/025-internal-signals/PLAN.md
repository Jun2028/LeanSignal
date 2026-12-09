# Experiment 025: model-internal signals, within-theorem decision rule

Status: frozen 2026-11-13, before any `prefill-v1` feature was read next
to a Lean label (job XXXXXX had written nothing under
`002-features-20261113/`). Strategy bets 1 and 2, paper claims C4 and C5,
record 025.

## Question

Can token confidence and hidden-state probes on the first `p` output tokens
say *which attempt* of a theorem fails, not only which theorem is hard, and
save generated tokens against the best length cap?

In the 006 pilot (41 short-biased valid theorems) text and Lean-structure
prefix features had within-theorem AUROC 0.39-0.54 and did not beat the best
length cap; they ranked theorem difficulty
(dev log). A within-theorem rule fixed before
the join can decide C4.

## Inputs (hashed by the script)

- Rollouts and first-pass labels: the 006 run directory, valid only
  (`scripts/early_abort.py` `load_bank`; refuses `--split test`).
- Features: `002-features-20261113/bank/valid/` (`index.jsonl` and one `.npz`
  per sample), version `prefill-v1`, hash prefix `3b05d7f2f5a4`; stops on
  another version or a token-id hash mismatch.
- Consistency: `002-features-20261113/compare-valid.json`.
- Baseline: 006's frozen text and Lean-structure features, refitted by the
  same CV (prover `tokenizer.json`, hashed).

## At-risk sets and outcomes

At prefix `p` only samples with length `L > p` are at risk. Outcomes:
`any_failure` (headline; frozen 006 label, success iff `passed is True`);
`reaches_cap` (stops before the 40K cap, not `truncated`);
`lean_given_completed` (at risk if not truncated; success iff verified).

## Signals

**Confidence** (no fitting), from per-token arrays of the first `p` tokens:
`C_i = -top20_mean_logprob_i` (DeepConf Eq. 2, k = 20); groups are overlapping
2,048-token windows (the whole prefix when `p < 2048`).

| Feature | Definition |
| --- | --- |
| `deepconf_lowest_group` | lowest group confidence (DeepConf Eq. 6) |
| `deepconf_tail` | mean `C_i` of the last 2,048 prefix tokens |
| `deepconf_bottom10_group` | mean of the lowest 10% of group confidences |
| `mean_logprob` | mean full-distribution log-probability of sampled tokens |
| `neg_mean_entropy` | minus mean entropy |
| `neg_frac_outside_nucleus` | minus share of tokens with `mass_above >= 0.95` |

**Probes.** Hidden states at layers 9/18/27/36 at `prefix_p`; 006's 5 theorem
folds (sha256 of theorem name mod 5); PCA to 32 components fitted and
standardized on the training fold, L2 logistic (006's IRLS, penalty 1.0,
intercept unpenalized, no tuning), score = out-of-fold log-odds. `pooled` =
raw; `demeaned` = centred within theorem over at-risk samples at `p`
(label-free, but not deployable as is), so only within-theorem variation
remains.

**Relative score (deployable):** `(s - mean of s over the theorem's
earlier-drawn at-risk samples) / SD_w`, earlier = lower sample index (006
replay order), `SD_w` = pooled within-theorem SD at `p` (label-free); defined
only with at least 2 earlier samples at `p`, else undefined (never aborts).
Computed for the primaries, pooled layer-27 probe and baseline.

## Multiplicity: two primaries, everything else secondary

Primaries: `deepconf_lowest_group` at `p = 4096`; `demeaned` probe, layer 27,
at `p = 4096`. C4 uses Bonferroni 97.5% intervals. Everything else is
secondary: for `any_failure`, a max-statistic permutation test permutes labels
within strata (theorem x number of prefixes passed), statistic
`|within AUROC - 0.5|` maximized over the family; 1,000 permutations for the 36
confidence tests, 200 for the 48 probe tests (PCA reused, logistic refitted).
Other outcomes are exploratory.

## Within-theorem AUROC and intervals

Within-theorem AUROC pools Mann-Whitney success/failure pairs from each
theorem's at-risk samples; only theorems mixed at `p` contribute.
Intervals: 2,000 theorem-clustered bootstrap resamples (seed 0) of per-theorem
pair counts and U statistics, scores fixed.

## Labels

Headline: frozen 006 rule (first-pass verify; timeouts fail). Sensitivity:
`--recheck` replaces each first-pass `timeout` with its 016 re-check verdict
(last attempt per code hash in `verify-recheck/valid/checks.jsonl`; re-checks
with no verdict leave it a failure). If 016 merges a different final-label rule, it replaces
this before the full-bank rerun, and the change is logged.

## Consistency gate (fixed before `compare-valid.json` is read)

Confidence is used only if, over regenerated samples, generation-time versus
teacher-forced nucleus log-probability difference has median `<= 0.05` nats,
mean `<= 0.10` nats, and at most 1% of sampled tokens outside the
teacher-forced nucleus. Else no confidence result is reported (family skipped)
and offsets/chat template checked before probes are read as more than
provisional.

## Practical floor: planted-signal power simulation (no real feature)

`simulate` uses only real lengths and labels. At `p = 4096` each at-risk
sample gets `d * y + u_theorem + e`, `e ~ N(0,1)`, theorem effect
`u ~ N(0, tau^2)` independent of labels, `d = sqrt(2) * Phi^-1(a)`, so the
within-theorem AUROC is `a` in {0.50, 0.55, ..., 0.95} (grid extended from
0.50-0.80 before freeze). Each draw runs the scored policy (abort at 4096
below a threshold; 19 thresholds at score quantiles 0.05-0.95) in the 006
replay; realized headroom is in-sample best saving against the best cap
at `S*` (optimistic, measured by the `a = 0.50` row). 100 draws per `a`,
`tau = 1` and `tau = 0`. Secondary *signal + cap* (abort below threshold at
4096, else the best cap if above 4096) is reported; it does not set the floor.

- **Floor** = smallest `a > 0.5` with mean realized headroom (signal alone,
  `tau = 1`) at least 0.15; if none at `a <= 0.95`, no floor and C4 can at
  most be "detected, below practical floor".
- **Power:** at-risk mixed theorems resampled to 6, 18, 50, 100; share of 200
  draws with Bonferroni lower bound (500 bootstrap resamples) above 0.5.

Floor and power are bank-dependent: pilot on the pilot bank; full-bank run on
full valid labels before that join. Both are label-only and deterministic
(seed 0), fixed before features.

## Decision rules (full valid bank only)

**C4 (trace-state signal).** For each primary at `p = 4096`, `any_failure`:
*supported* if the Bonferroni lower bound is above 0.5 **and** the point
estimate is at least the floor; *detected, below practical floor* if only the
first holds; *inconclusive (underpowered)* if the lower bound is not above 0.5
and the simulated power at the floor, for the bank's at-risk mixed theorems
(nearest simulated size), is below 0.8; *not supported* otherwise.
C4 holds if either primary is *supported*.

**C5 (internal beats text and DeepConf).** The primary probe's within-theorem
AUROC minus that of `deepconf_lowest_group`, and minus that of the text + Lean
baseline, paired on the same at-risk rows, theorem-clustered 95% interval:
supported only if both lower bounds are above 0. If DeepConf's lowest-group
score matches or beats the probe, the contribution is a replication of
DeepConf on formal proving.

Savings (`T(S*)` against the best length cap) of the scored, signal + cap,
relative and theorem-level policies are reported; thresholds chosen on valid
make them development figures, not evidence.

## Fallback arm: theorem-level policy

Samples are drawn in index order without aborts; when the second drawn sample
reaches 4096 tokens (or finishes, if shorter) and the theorem is unsolved, it
is abandoned if the mean primary score of its first two samples that reached
4096 is below the threshold (the second is aborted at 4096). Theorems with no
score are never abandoned. Swept over the same 19 quantiles; `T(S*)` against
the best length cap.

## Pilot first, then the unchanged rerun

The first run uses valid theorems with all 16 samples verified and extracted
(`--verified-only`). **It is a pilot: descriptive only, no C4 or C5
verdict**; on about 46 short-biased theorems the at-risk set at 4096 has few
mixed theorems (6 of 41 in the 006 pilot). The full valid bank then runs
unchanged, without `--verified-only`. Any later script change is a logged bug
fix with its pilot effect, or it voids "frozen".

Commands (`R` = the 006 run directory, `F` = `002-features-20261113`):

    python3 scripts/internal_signals.py --self-test
    python3 scripts/internal_signals.py simulate --run R [--verified-only] --out experiments/025-internal-signals/simulation-<bank>.json
    python3 scripts/internal_signals.py analyze --run R [--verified-only] \
      --features F/bank/valid --compare F/compare-valid.json \
      --tokenizer <prover>/tokenizer.json --simulation <simulation json> \
      --out experiments/025-internal-signals/<bank>.json
    (same with --recheck for the label sensitivity)

## Cost and retention

CPU only on the login node (no GPU, no Lean, no API); the script records
wall/CPU time and peak memory. Full-bank hidden states load about 1.5 GB.
Features stay outside Git under `002-features-20261113/` (retention decided in
the 007 record); this folder holds only small JSON summaries.

## What this does not show

On valid, a within-theorem AUROC above 0.5 ranks attempts of the same theorem;
it does not say a policy saves compute on test. One prover, one benchmark; 16
samples per theorem cap replay. Thresholds and `p` chosen on valid need
freezing before any test run.
