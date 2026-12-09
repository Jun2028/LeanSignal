# 130 repro: independent recomputation of the frozen within-reader analysis

**Done.** `repro.py` was written from [129 PLAN Part 2](../../129-lean-workbook-bank/PLAN.md),
[freeze.json](../../129-lean-workbook-bank/freeze.json), the 129 dev log and the 025/051/006 plans;
the only code it is based on is listed in [LOOKUPS.md](LOOKUPS.md). `scripts/within_reader.py`,
`../train_only.py` and the frozen outputs were not opened.

## Comparison tolerances (fixed before any sealed number)

- Deterministic quantities (counts, rows, mixed counts, DeepConf AUROC, text AUROC, headroom point)
  must agree to 1e-3.
- Bootstrap bounds must agree within 0.02.
- Fitted scores (reader, probe, control) are an independent fit: the point estimate must be within
  0.03 of the frozen one and the verdict must match.

## How to run

Runs through `w130-run.sh` (4 threads) on login-2. Set `L=data/129-lean-workbook`,
`O=data/130-within-reader/repro`,
`T=models/Goedel-LM__Goedel-Prover-V2-8B/tokenizer.json`.

    # dev: training part split by sha256('repro130-dev/'+name)[:8] mod 2 (0 train, 1 eval)
    repro.py --run $L/bank --features $L/features --tokenizer $T --train-split valid --dev --out $O/dev.json
    # sealed (only when authorised; --sealed is required to read the test split)
    repro.py --run $L/bank --features $L/features --tokenizer $T --train-split valid --eval-split test --sealed --out $O/sealed.json

JSON has `eval_counts`/`train_counts`, `conditions.<c>` (rows, mixed theorems, inner-CV
table and chosen setting, within AUROC with 90%/95% intervals, paired `reader_minus_*`, rule flags,
`by_public_proof` for p4096), `primary`, `headroom`, `inputs` and `compute`.

## Readings of the plan, and the ambiguities resolved

1. **Bank and labels.** A theorem enters only if all 8 samples (0-7) are generated; others are counted. Success is `passed is True`; if a sample has several verify rows, the last
   wins; a missing verdict is an error. Every sample is checked against the feature index (token-id hash, length, marker count).
2. **Condition rows.** At risk means strictly longer than the prefix (`L > p`). `p4096`/`p1024` use
   the states at `prefix_p`; `lean` takes every sample containing the first ` ```lean4 ` marker
   (truncated samples are kept; the plan does not say whether they stay in); `end` takes
   `finish_reason == stop`, the same set as verify `kind != truncated` on valid.
3. **Reader.** Hidden states of layers 9/18/27/36 at the condition position, concatenated (16,384
   values), centred within theorem. Fitted on training rows of mixed theorems only. Pipeline
   `StandardScaler`, `PCA(dim, svd_solver='full')`, `MLPClassifier`; MLP constants from freeze.json
   (`random_state` 0/1/2); score is the mean over 3 seeds of the exact output logit. Ambiguities:
   PCA is not whitened; `dim` is capped at the number of rows; with fewer than 256 rows sklearn
   clips `batch_size` to full batch.
4. **Inner CV.** Five folds over training mixed theorems by `early_abort.fold_of(name)`. Scaler/PCA/MLP refit per fold.
   Criterion: within AUROC of pooled out-of-fold scores; highest wins, exact ties to the simpler
   setting in GRID order (dim 64 before 256, larger L2 first).
5. **Evaluation rows** are centred within each eval theorem over all its condition rows (label-free);
   all rows are scored, only mixed theorems contribute pairs.
6. **Text baseline.** `early_abort`'s 20 `prefix_features`, cut at p tokens (`lean_start` for `lean`,
   full output for `end`), centred within theorem and standardised on training rows, fitted with
   006's IRLS L2 = 1 and an unpenalised intercept. `prompt_chars` is constant within a theorem. Ambiguity: training rows — I use all training condition rows as
   `probe_fit` does; the mixed-only fit is reported as `text_mixed_rows_fit` (a diagnostic, not the
   baseline).
7. **DeepConf** (p4096) is the minimum of the 2,048-token sliding means of `-top20_mean_logprob`
   over the first 4,096 tokens.
8. **Probe** (p4096) follows `dissociation_test.probe_fit`: layer 27 at `prefix_4096`, all training
   at-risk rows, centred within theorem, PCA 32 with standardised components, IRLS L2 = 1; eval rows
   centred within their own theorem.
9. **Within AUROC and bootstrap.** Mann-Whitney U over success-over-failure pairs inside each
   theorem, ties 0.5, pooled as sum U / sum pairs. 2,000 multinomial theorem-weight vectors
   (`numpy.default_rng(0)`); all scores share draws within a condition, so differences are paired;
   percentile intervals (90%: 5-95, 95%: 2.5-97.5). Ambiguity: which theorems are resampled — I
   resample the condition's **mixed** eval theorems; 122 found the earlier code resampled every
   theorem with an at-risk row, which may move bounds slightly. The public-proof split draws its own
   weights (seed 0).
10. **Differences.** Reader pooled AUROC minus the other score; interval is the 95% percentile of
    paired draw differences. At p4096 the reader is compared with text, DeepConf and the probe; at
    other conditions with text only.
11. **Rule.** "useful signal" if the 95% lower bound is above 0.60; else "no useful signal" if the
    90% interval lies strictly inside (0.40, 0.60); else "detected" if the 95% interval excludes
    0.50; else "inconclusive". If "no useful" and "detected" both hold, the label says "no useful" and both flags are reported. The control passes if the `end` reader's 95%
    lower bound is above 0.50.
12. **Headroom** re-typed from `early_abort.headroom`: samples in index order, a theorem stops at
    its first success, caps 1,024-40,960 step 1,024, the oracle aborts failing samples longer than
    4,096 at 4,096, S* = ceil(0.95 S_max), H = 1 - T_oracle(S*)/min_c T_cap(S*). Eval and train;
    only the point estimate is deterministic.

## Dev run (training part only; code check, not evidence)

login-2, unit `ls130-repro-dev2` (script sha256 `75a7b4b7...`). Split: 94 train / 108 eval
theorems. Eval half: 71 never, 19 mixed, 18 always; pass@1 0.253, pass@8 0.343.

| condition | eval rows | eval mixed | (dim, L2) | reader (95%) | text | rule |
| --- | --- | --- | --- | --- | --- | --- |
| p4096 | 645 | 12 | 64, 1e-2 | 0.385 (0.260-0.518) | 0.504 | inconclusive |
| p1024 | 839 | 19 | 64, 1e-2 | 0.580 (0.490-0.677) | 0.481 | inconclusive |
| lean | 845 | 19 | 256, 1e-2 | 0.634 (0.521-0.743) | 0.441 | detected |
| end (control) | 830 | 19 | 256, 1e-2 | 0.653 (0.526-0.755) | 0.516 | passes |

p4096 DeepConf 0.581, probe 0.521; headroom H(4096) 0.230 eval, 0.111 train. With 12-19 mixed theorems these say nothing about the bank; the run only shows the code works end to end.
Compute: CPU only, wall 2:01, CPU 470 s (309 user + 161 system), peak RSS 1.0 GB; GPU 0, Lean 0,
model tokens 0, API 0. Storage `$O/dev.json` and `dev.log`, under 100 KB outside Git.

## Sealed run (2026-11-16, after 129 closed)

Unit `ls130-repro-sealed`; same script sha256, trained on all 202 training theorems, evaluated on
the 448 sealed theorems with 0 exclusions; token-hash, length and stop-versus-kind checks found 0
mismatches. No frozen output and no `within_reader.py` had been read when this ran. Sealed counts: 305 never, 85 mixed, 58 always; pass@1 0.228, pass@8 0.319.

| condition | eval rows | mixed (pairs) | (dim, L2) | reader 90% / 95% | text (95%) | rule |
| --- | --- | --- | --- | --- | --- | --- |
| p4096 | 2,687 | 65 (519) | 256, 1 | 0.486, 0.432-0.541 / 0.423-0.552 | 0.532 (0.467-0.595) | **no useful signal** |
| p1024 | 3,522 | 85 (978) | 64, 1e-2 | 0.513, 0.467-0.556 / 0.458-0.565 | 0.534 (0.482-0.584) | no useful signal |
| lean | 3,514 | 85 (971) | 256, 1e-2 | 0.570, 0.525-0.615 / 0.516-0.623 | 0.567 (0.511-0.623) | detected |
| end (control) | 3,453 | 85 (965) | 64, 1 | 0.609, 0.560-0.657 / 0.550-0.667 | 0.599 (0.545-0.656) | **control passes** (lower 0.550) |

p4096: DeepConf 0.505 (90% 0.436-0.571; 95% 0.424-0.583); probe 0.445 (0.391-0.500 / 0.382-0.510).
Paired reader-minus-other (95%): minus text -0.046 (-0.138 to 0.045), minus DeepConf -0.019
(-0.112 to 0.069), minus probe +0.040 (-0.033 to 0.110); p1024 minus text -0.020 (-0.092 to 0.047);
lean minus text +0.002 (-0.068 to 0.066); end minus text +0.010 (-0.057 to 0.070). Inner CV: every p4096 setting is below 0.5 out of fold (0.376-0.401). **Verdict: the primary reading is "no useful signal"
(90% interval inside 0.40-0.60) and the control passes**; the within-theorem null extends to a
stronger reader. Headroom H(4096): sealed 0.393 (95% 0.109-0.455; S_max 143, S* 136), training 0.306
(0.055-0.414; S_max 65, S* 62).

Compute: CPU only, wall 4:45 (282 s in-script), CPU 952 s (630 user + 321 system), peak RSS 2.7 GB;
GPU 0, Lean 0, model tokens 0, API 0.

## Comparison diagnostics (post hoc)

Post hoc; `diag.py` (unit `ls130-repro-diag`), output `$O/diag.json`.

**Cause of the inner-CV gap at p4096.** The fold assignment, batch size and centring match. The
frozen `Reader` differs in three ways: (a) standardises the PCA components on the training rows
(`/ zsd`) before the MLP; (b) caps PCA at `rows - 1` with `svd_solver='randomized',
random_state=0` (mine caps at `rows` with the full solver); (c) takes the logit of the clipped
`predict_proba` (mine takes the exact output logit). Inner-CV AUROC by grid point (64/1, 64/1e-2,
64/1e-4, 256/1, 256/1e-2, 256/1e-4): mine 0.386, 0.376, 0.376, 0.401, 0.401, 0.396; (a) only 0.371,
0.342, 0.347, 0.475, 0.490, 0.485; (b) only 0.371, 0.391, 0.391, 0.431, 0.441, 0.436; (c) only
identical to mine; (a)+(b)+(c) 0.356, 0.356, 0.356, 0.587, 0.594, 0.594, **the frozen table exactly**. The cause is (a) together with (b); (c) has no effect. The training part has 154 mixed
rows in 25 theorems, so an inner fold trains on about 123 rows.
