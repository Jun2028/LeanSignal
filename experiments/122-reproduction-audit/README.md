# Experiment 122: independent reproduction of the sealed-test headline numbers, and a code audit of 051/107

**Result: every headline test number of 051 (Goedel-Prover-V2-8B) and 107 (DeepSeek-Prover-V2-7B)
reproduces from the raw per-sample files. No reported number, decision or label is wrong.** The
audit found no theorem leakage, no non-theorem bootstrap, no budget-accounting error, no test
label reaching a head and no sign error. I re-implemented everything from the frozen plan texts
before reading the analysis code. Of 225 compared numbers, 212 agree within tolerance and the
other 13 are explained below. Three plan readings left open shift DeepSeek's B3 margin from
+0.083 to +0.060 (B3 holds either way); bootstrap and replay-order Monte Carlo account for the
rest. With the frozen code's random stream and preprocessing, 156 of 225 numbers match exactly.
Record 122. It computes no number the
051/107 plans did not define, except the labelled diagnostics.

## Question

Are the paper's sealed miniF2F-test numbers what the raw artifacts give? An earlier check compared the paper
with the records, so it could not catch a record that is itself wrong. Is the 051/107 code free
of leakage, clustering, budget and sign bugs?

## What was done

1. **Independent recomputation** (`load.py`, `repro.py`, `alloc.py`) from [051's PLAN](../051-test-confirmation/PLAN.md),
   [107's PLAN](../107-deepseek-test/PLAN.md) and the definitions they cite in 025, 045 and 053,
   before opening any analysis script. Inputs are the raw `gen/`, `verify/`, prefill feature files
   and Qwen3-8B prompt states. Checks: per-sample verdicts (`kind == verified` iff `passed`);
   token-id hashes and lengths of every feature file against its generation record (0 mismatches
   on all four banks); index hashes equal to the frozen outputs. **One definition was looked up in
   code:** the plans say a theorem's fold is "sha256 of the name mod 5", which puts 144 valid
   theorems in folds 0-2 rather than 148, so I read `early_abort.fold_of` (first 8 hex digits
   mod 5) and used it. Nothing else was read before step 2.
2. **Comparison** (`compare.py`) with 051's and 107's `test.json` / `test-extension.json`. Point
   estimates deterministic and within 1e-3; bootstrap bounds within 3 Monte Carlo standard errors
   of a percentile from 2,000 resamples; allocation within 3 SD over three replay-order seeds plus
   the bound tolerance.
3. **Code audit** after step 2: `scripts/dissociation_test.py`, `allocation.py`, `dissociation.py`
   (statement text, TF-IDF, heads), `early_abort.load_bank`/`family`/`fold_of`, the
   `internal_signals` functions used (`group_u`, `boot_weights`, `demean`) and
   `experiments/107-deepseek-test/ds_extension.py`.
4. **Diagnostics for the differences** (post-audit, labelled): an aligned STE:cv with the frozen
   code's three preprocessing choices, an aligned S+L scalar standardisation, and `REPRO_RNG=frozen`
   (sorted-name load order plus the frozen generator calls) so bounds compare exactly.

The per-row comparison table was generated and is not retained; `compare.py` rebuilds it, and
the headline rows are in the 051/107 records.

## Discrepancies and their causes

1. **DeepSeek B3 under my reading of the plan: +0.060 (0.029-0.097) against the frozen +0.083
   (0.047-0.123).** Goedel moves by 0.001 only. The plans leave three choices open: the statement
   text keeps `by sorry`; Lean tokens follow `[A-Za-z0-9_₀-₉.']+|[^\sA-Za-z0-9_]` (vocabulary
   2,348; mine gave 2,385); and TF-IDF vocabulary, column scaling and block scaling are fitted once
   on all 244 valid theorems before the inner CV that picks `C` (I refitted in every inner fold).
   Aligned, my code gives the frozen values: 0.8505 vs 0.8504; B3 +0.0829 (0.047-0.124); C = 0.1
   for both provers. **No frozen number is wrong**; the frozen code implements the plan's text.
   The DeepSeek B3 margin still depends on preprocessing the plan does not fix, and holds both
   ways (lower bound 0.029).
2. **Bootstrap bounds differ by up to 0.005**, e.g. Goedel's unlisted-160 prompt lower bound:
   frozen 0.841, recomputed 0.836. The cause is the resample stream: `early_abort.load_bank`
   returns theorems in sorted-name order and multiplicities are applied by position. With that
   order and the frozen generator calls the frozen bounds come out exactly; across ten other seeds
   this bound is 0.836 +/- 0.001, so the frozen value sits about 4 SD high in its Monte Carlo
   distribution. No decision is near its threshold.
3. **Allocation M1 minus S+L: Goedel at 10%, +13.5 against +14.3; DeepSeek at 30%, +1.0 (-1.4 to
   3.0) against +2.0 (-0.2 to 4.1).** Both lie outside 3 SD of my order seeds (Goedel 13.3-13.8;
   DeepSeek 0.5-1.0), with two identified sources: the frozen code standardises the mean-log-length
   scalar on rows where it exists and sets 0 where missing (the plan says only "0 with a missing
   indicator"), and the replay orders differ. With the frozen orders and standardisation, Goedel is
   +14.25 (3.6-21.6) against +14.28 (3.5-21.6), and DeepSeek at 30% is +1.90 against +1.97. The
   all-16 cost and U curve are then exact (12,156,220.11 tokens; 132.506 at 10%). The last <=0.15
   theorem probably comes from the threshold grid (400 quantiles of q/c over all positions vs over
   reachable running minima); not tested.

## Audit findings, by severity

No high or medium finding: none changes a number, a decision or a label.

**Low.** *Fold definition in the plans*: 025, 045 and 051 say "sha256 of the theorem name mod 5";
the code uses the first 8 hex digits mod 5, a different assignment (144 vs 148 valid theorems in
folds 0-2). The frozen code is the reference and the text is imprecise. *B3's under-specified
preprocessing* (discrepancy 1): `C` on DeepSeek valid flips between 0.1 and 1 and B3's margin
moves by 0.023. *Label-free statistics shared across inner folds in STE:cv*: the TF-IDF vocabulary
and scaling are fitted on all training theorems before the inner CV (`dissociation_test.ste_fit_apply`,
`ds_extension.ste_oof` inside each outer fold), so held-out inner theorems shape their own
features; no label crosses folds, and only `C` selection is affected.

**Informational.** Three-decimal bounds overstate precision by about one decimal. In 107 test one
DeepSeek sample (`mathd_algebra_17`, sample 12) has exactly 4,096 output tokens and a
`prefix_4096` feature; it is correctly not at risk. `rate_model` clips probabilities at 1e-6,
creating no ties in any test score.

**Checks that passed** (also confirmed by the independent recomputation matching). Leakage across
samples of one theorem: none; every fit is by theorem name. Bootstrap units: all by theorem
(within uses theorem-clustered multinomial weights; B1-B4 and cross-prover rows use a paired
theorem bootstrap; within-family is stratified by family; allocation is theorem-paired and
recomputes the all-16 budget per resample; contamination uses independent theorem bootstraps per
split). Mixed/at-risk sets: at risk iff output length > 4,096; a theorem is mixed iff its at-risk
samples hold both outcomes (77 Goedel, 58 DeepSeek), and the paper's "123/94 mixed" uses the other
notion correctly. Budget accounting: cost is output tokens of completed draws with stop after the
first proof, the budget is a share of the same resample's all-16 cost, and the threshold grid uses
label-free values. Test labels touching heads: none in the primary analyses; evaluation pass rates
in `ste_fit_apply` are zero placeholders never read. Signs: within scores higher = success;
between scores higher = never solved (minus log-odds, minus STE pass rate, minus Goedel's pass
rate), all confirmed by exact agreement with independently oriented code.

**Not recomputed** (outside the issue's list): 107's K-fold refit on test ("+0.006"), the
run-time power rule ("power 1.00"), the M_STE allocation rows, the contamination Fisher tests, and
the screen and loop-rule outputs.

## Interpretation

The submitted numbers stand; the paper and the record need no correction. One
robustness caveat is new: DeepSeek's B3 margin depends on statement preprocessing the plan left
open (+0.060 to +0.083; it holds both ways). This check does not cover the screen, the loop rule
or the engine check; it takes the Lean verdicts and prefill features as given, so it cannot detect
an error in the verifier or the feature extractor.

**Next.** Consider one clause on B3's preprocessing sensitivity for
DeepSeek and one on bootstrap Monte Carlo error at the third decimal. If the plans are reused,
write `fold_of` exactly (first 8 hex digits of sha256, mod 5) and B3's text and token rules.

## Config, cost, status

- Code: this folder, written (main). Script sha256 at the final run: `load.py`
  58e2fe0f..., `repro.py` 7e2f41a9..., `alloc.py` 7aa1d1f6..., `compare.py` 57aec1f6.... The
  frozen-stream and aligned modes are switched by `REPRO_RNG=frozen` and `ALLOC_ALIGNED=1`; the
  defaults are the independent code.
- Machine: login-2, systemd units `ls122-*`, study container (`pytorch_2.6.0_cuda_12.8.sif` +
  the study venv, numpy 1.26.4, scikit-learn 1.6.1, transformers 4.51.3), 4 threads. Launcher
  outside Git: `work/leansignal-agents/w122-run.sh`.
- Commands, from this folder: `load.py RUN SPLIT FEATURES LAYER cache/<prover>-<split>.npz` (four
  banks); `repro.py CACHE 086-prompt-states MINILM public-solutions.json OUT`;
  `alloc.py CACHE goedel|deepseek OUT [order seed]`;
  `compare.py WORK REPO OUT.json OUT.md [REPRO_JSON ALLOC_SUFFIX]`.
- **Compute.** CPU only, 20 units, 1,031 CPU-s (910 user + 121 system), about 10 min of unit wall
  time, peak RSS 1.5 GB. GPU 0, Lean 0, model tokens 0, API 0. Login-node checks (a few seconds
  each) were not metered.
- **Storage.** Cache `work/leansignal-agents/w122` (51 MB, derived and reproducible in
  about a minute), kept for follow-up questions; MiniLM encoder
  88 MB re-downloaded at the pinned revision (all 7 file hashes match 051's `freeze.json`),
  deleted after the runs; this folder 292 KB.
- **Status.** Done.
