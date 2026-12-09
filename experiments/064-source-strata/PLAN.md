# 064: is the prompt state's edge over statements present within miniF2F sources?

Record 064. Exploratory, development data (miniF2F-valid outcomes were read
in 045 and 053). Not a confirmation. Test is never opened. This plan is
committed before any number in it is computed.

## Question and evidence

053 found the prompt-only hidden state H (`H:pca`, layer 27) separates
never-solved from solvable theorems at AUROC 0.939, against 0.885 for the
best statement-only baseline (`STE:cv`: length + source + TF-IDF + MiniLM,
inner-CV logistic), +0.054 (paired 95% 0.008 to 0.101). miniF2F-valid mixes
sources of very different difficulty (mathd problems, AMC, AIME, IMO). If
H's edge comes from ranking sources, a statement baseline that sees source
should already cover it, and "the model knows" reduces to "the source
shows". Hypothesis to test: H's edge over `STE:cv` persists in pairs of
theorems from the same source.

## Strata (fixed here, from theorem names only)

- **Fine strata** (primary): `early_abort.family(name)`, the 8 families
  that `S` already encodes: mathd_algebra (70 theorems), mathd_numbertheory
  (60), amc12 (45), imo (20), algebra (18), aime (15), induction (8),
  numbertheory (8). Theorem counts are from names alone.
- **Coarse strata** (sensitivity): mathd (mathd_algebra, mathd_numbertheory;
  130), competition (amc12, aime, imo; 80), custom (algebra, numbertheory,
  induction; 34).

## Scores

053's out-of-fold scores in `statement.json` (no refit): `H:pca` (and
`H:cv`), `STE:cv`, `S:cv` (length + source; within a stratum only length
varies), `T:cv`, `E:pca`. Labels: never = 0 of 16 verified under 016;
pass rate s/16. Loaded with `early_abort.load_bank` from the clean valid
bank `002-rollouts-v2-20261114` and checked against 053's input hashes.

## Measures

1. **Within-stratum AUROC (primary)**: concordance over never/solvable
   pairs from the same fine stratum (`early_abort.auroc_split`), i.e. the
   pair-weighted average of per-stratum AUROCs. Also the between-stratum
   part (pairs from different strata) for the same scores.
2. **H minus `STE:cv` within strata**: paired, theorem bootstrap
   resampling within strata (2,000 resamples, seed 0), 95% percentile
   interval. Same for H minus `S:cv`.
3. **van Elteren-style weighting** (secondary): per-stratum AUROC weighted
   by n_never * n_solvable / (n + 1).
4. **Per-stratum AUROC** for strata with at least 5 never and 5 solvable
   theorems; smaller strata are listed with their counts only.
5. **Within-stratum Spearman** of score with pass rate: per-stratum
   Spearman averaged with weights n - 3, strata with at least 8 theorems and
   non-constant pass rate; paired H minus `STE:cv` with the same bootstrap.
6. Measures 1-2 repeated on coarse strata.
7. **Stability of 0.939 and of the margin**: refit `H:pca` and `STE:cv` with
   053's code (`scripts/dissociation.py` functions, unchanged) under 5
   alternative theorem-fold assignments (`fold_of('foldseed<j>:' + name)`,
   j = 1..5, inner folds likewise), reporting the range of pooled AUROC,
   pooled margin and within-stratum margin; and bootstrap seeds 1-5 on 053's
   own scores for the interval bounds. The encoder is re-downloaded at 053's
   revision into a disposable directory and accepted only if every file's
   sha256 matches 053's `encoder.files_sha256`; otherwise only `H:pca` is
   refit and the record says so.

## Reading (fixed before numbers)

- **Edge within sources**: within-stratum H minus `STE:cv` has a positive
  point estimate and lower 95% bound above 0 → the pooled B3 of is
  adequate as specified; no stratification needed.
- **Edge between sources only**: within-stratum lower bound at or below 0
  and point estimate under half of the pooled +0.054 → recommend
  that B3 also be reported as a within-stratum (source-stratified) AUROC
  difference, declared before test labels.
- Anything between: inconclusive; recommend the stratified B3 as a declared
  secondary (not a gate), since it costs nothing and answers the reviewer.
- Also report whether H's within-stratum AUROC alone stays above 051's
  0.75 bar.

## Budget and limits

CPU only (login-2 user systemd units, container as in 053); about 2 h
of agent time, minutes of CPU. No GPU, no Lean, no API, no new model
features. Encoder (88 MB) in `work/tmp64`, removed at close.
