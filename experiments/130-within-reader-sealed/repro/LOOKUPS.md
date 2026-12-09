# Code lookups made while writing repro.py (record 130)

Everything else in `repro.py` comes from the plan text (129 PLAN Part 2, freeze.json, and the
025, 051 and 006 plans). Every function read is listed here with the reason. `scripts/within_reader.py`,
`experiments/130-within-reader-sealed/train_only.py` and the frozen analysis outputs were not opened.

| file | function / constant | why |
| --- | --- | --- |
| `scripts/early_abort.py` | `TEXT_FEATURES`, `LEAN_FEATURES`, `HESITATION`, `TACTICS`, `max_repeat`, `prefix_features`, `sample_features` | the plan's text baseline is "early_abort's 20 text and Lean-structure prefix features"; `sample_features` gives the prefix text cut and the Lean-marker token count |
| `scripts/early_abort.py` | `byte_decoder`, `Detokenizer` | to decode token ids the way the features are defined (special tokens skipped) |
| `scripts/early_abort.py` | `fold_of` | the plan's "5-fold theorem-grouped inner CV" with folds as in 025/051 (122 showed the text "sha256 mod 5" is imprecise) |
| `scripts/early_abort.py` | `load_bank`, `Sample`, `Theorem` | the plan says incomplete theorems are left out "by `early_abort.load_bank`"; read for the exclusion rule, label rule (`passed is True`) and last-row-wins verify reading |
| `scripts/early_abort.py` | `headroom`, `no_abort`, `length_cap`, `oracle`, `trajectory`, `replay`, `tokens_at`, `target_count`, `cap_envelope`, `CAPS`, `PREFIXES`, `TARGETS`, `HEADLINE_TARGET` | the plan defines H(p) as "`early_abort.headroom`, 006's code unchanged"; re-typed, not imported. (`random_abort`, `budget_stats`, `outcome_class`, `gate` were seen in passing; not used.) |
| `scripts/internal_signals.py` | `confidence_features`, `WINDOW` | the plan's DeepConf is `deepconf_lowest_group` (025's table names it; the 025 text was enough, the code confirmed the 2,048 window and sliding groups) |
| `scripts/internal_signals.py` | `demean`, `group_ids`, `PCA_DIM` | callees of `probe_fit` |
| `scripts/dissociation_test.py` | `probe_fit`, `probe_score`, `at_risk`, `L2`, `PREFIX` | the plan's old probe is "`dissociation_test.probe_fit`, refitted on the training part"; read for its training rows (all at-risk rows, not only mixed) and centring of evaluation rows |
| `scripts/allocation.py` | `pca_fit`, `pca_apply` | callees of `probe_fit`: PCA by eigen-decomposition, components standardised on the training rows |
| `scripts/early_abort.py` | `fit_logistic`, `predict_logistic` | callee of `probe_fit` (IRLS, intercept unpenalised); also used for the text baseline's "L2 logistic" (006's fit) |

Seen incidentally while locating these: the head of `dissociation_test.within_interval` (a few
lines: it uses `isg.group_ids` and `isg.group_u`) and the tail of `dissociation_test.equivalence_verdict`
(verdict strings). Neither was used to write the code; the verdict and the bootstrap follow the 129 plan text.

Data-format checks (not code): `token_ids_sha256` in `index.jsonl` is sha256 of `json.dumps(token_ids)`
(found by trying encodings); `lean_start` equals the marker token count of `early_abort.sample_features`
on every sample (checked on 320 valid samples, and asserted for every sample at load time).
