# Experiment 051: confirmatory miniF2F-test analysis of the dissociation

Status: **frozen** 2026-11-14 before any test outcome, feature or trace was opened; the freeze is the four script hashes in [freeze.json](freeze.json) plus the merge commit. **Amended five times**, each before its test data was read: B3, public-solutions, B4 (086), the loop-rate rule and the engine check, the last two at their merge commits.

## Question

Does the dissociation found on miniF2F-valid hold on the sealed miniF2F-test split, every model fitted on valid and every rule fixed here?

1. **Within theorems, no useful signal** (C4 as equivalence): the two 025 primaries do not say which attempt fails.
2. **Between theorems, a strong signal**: the prompt-only hidden state says which theorems will never be solved, before any attempt, beyond length and source.
3. **Declared secondary** (C11): below one draw per theorem, prompt-signal allocation beats round-robin and failed-draw lengths.

Development: 025 within AUROC 0.459 and 0.490 (49 mixed at risk); 045 prompt-only 0.94 against statement 0.83.

## Inputs

- **Training (valid, all fitting):** `002-rollouts-v2-20261114` valid, 016 labels (`early_abort.load_bank`, pool 16), features `002-features-v2-20261114/bank/valid` (`prefill-v1`, hash prefix `3b05d7f2f5a4`).
- **Evaluation (test, read once):** miniF2F-test, 244 theorems x 16 samples from the same run and frozen protocol (`protocol.json`: Goedel-Prover-V2-8B, 40,960-token cap, per-sample seeds, vLLM 0.8.5 V0), 016 labels, features `002-features-v2-20261114/bank/test`. The script refuses a missing sample, verdict, feature file, token-id mismatch or unseen verifier policy.
- **Margin evidence:** 025's label-only planted simulation ([simulation-clean-valid.json](../025-internal-signals/simulation-clean-valid.json)).
- Twelve `gen/test/*.jsonl` files from `gen-test-asc-1` exist unopened; generation completes the rest, nothing regenerated or selected.

## Part 1: within-theorem null as equivalence (C4)

At `p = 4096`, samples longer than `p` are at risk; label = `passed is True` (006's rule). Signals unchanged from 025: `deepconf_lowest_group` (no fitting) and the layer-27 `prefix_4096` probe, PCA to 32 components and an L2 = 1 logistic (IRLS) **fitted once on all 1,174 valid at-risk samples**, applied unchanged to test; score = log-odds.

**Statistic.** Within-theorem AUROC (Mann-Whitney pairs inside each theorem, pooled), theorem-clustered percentile bootstrap, 2,000 resamples, seed 0.

**Margin 0.10** (equivalence 0.40 to 0.60): on valid a true 0.60 saves 1.8% over a useless signal. Power (500 draws, 1,000 bootstraps; [power.json](power.json)): one-sided at 49 mixed theorems 0.94 at 0.49, 0.92 at 0.50, 0.06 at 0.60.

**Claims.** Primary null iff **both** primaries have upper 90% bounds < 0.60 (one-sided 0.05 each, intersection-union). Stronger null: both 90% intervals inside (0.40, 0.60); on valid DeepConf's (0.399 to 0.521) misses by 0.001, why the one-sided form is primary. C4 supported iff either primary is a useful signal (Bonferroni-2 outside 0.40-0.60).

## Part 2: between-theorem difficulty

**Signal.** `prompt_last` layer 27 (as 045), before any attempt; stage 1 fitted once on all 244 valid theorems (PCA 32, L2 = 1 logistic on s/16), score = minus log-odds. **Statement baseline:** 045's features (log prompt characters, the 8 `early_abort.FAMILIES` indicators), standardised on valid, same logistic.

**Statistic.** AUROC of never-solved (0/16) versus solvable (≥ 1/16) test theorems, theorem bootstrap 2,000 (seed 1), paired prompt-minus-statement difference.

**Rules** (fixed sequence, two-sided 0.05): **B1** lower 95% bound of prompt AUROC > **0.75**; **B2**, only if B1, prompt minus statement > 0. **The dissociation is confirmed iff part 1's null and B1 both hold**. Power: out-of-fold 0.939 prompt, 0.834 statement; B1 1.00 at 244, 0.96 at 122; B1+B2 0.97, 0.72. **B3** (amendment 1) tests prompt minus `STE:cv` > 0 after B2.

## Part 3: declared secondary, allocation below one draw

Replay as 045: 500 orders per theorem (seed 0), stop after first proof, cost = output tokens, cost-aware index q/c; every model fitted on valid (first 50 orders), applied to test. Policies: U (round-robin = cap curve), S+L (statement plus failed-draw lengths), M1 (statement plus the prompt signal, 045's `M1_prompt_l27`; valid rows out-of-fold, test rows fitted on all valid), O (oracle). **Statistic:** solved theorems at 10% of the test bank's all-16 cost, theorem-paired bootstrap 2,000 (seed 0). **Rules:** **A1** lower bound of M1 minus U > 0; **A2**, only if A1, M1 minus S+L > 0; 20% and 30% reported. Power: A1 0.43 (gain 19.6, SE 11.0), A2 0.07 (gain 2.9, SE 6.4).

## Order of operations

1. Generate the rest with the frozen protocol (GPU) and run 036's text-only corruption screen before any verdict; amendment 4 decides a loop-rate-only failure via `loop_rule.py test`; only "proceed" runs steps 2-3.
2. Verify every sample under 016 (`rollouts.py verify --heartbeats 400000 --cpu-limit 300 --timeout 3600`, Lean only via `scripts/lean_slots.py`).
3. Extract `prefill-v1` test features with the same model and version into `002-features-v2-20261114/bank/test`.
4. Run once on a CPU host:

    python3 scripts/dissociation_test.py --self-test
    python3 scripts/dissociation_test.py analyze --run R --features R_FEAT/bank/valid --encoder MINILM --eval-run R --eval-features R_FEAT/bank/test --eval-split test --freeze experiments/051-test-confirmation/freeze.json --exclude experiments/051-test-confirmation/public-solutions.json --base-features Q/qwen3-8b-minif2f-valid.npz --eval-base-features Q/qwen3-8b-minif2f-test.npz --out experiments/051-test-confirmation/test.json

with `R = 002-rollouts-v2-20261114`, `R_FEAT = 002-features-v2-20261114`, `MINILM` the B3 encoder copy, `Q` the base directory `086-prompt-states`. The script refuses test unless the five scripts match `freeze.json`, the encoder holds the frozen files, `--exclude` is the pinned list and both base-state hashes match. Nothing from test is inspected before step 4; a post-run fix needs a logged amendment reporting both outputs.

## Dry runs (valid as if test; not evidence)

`--dry-run insample` (all valid, optimistic) and `--dry-run holdout` (folds 0-2 to 3-4, the closest preview): dry-run-insample.json, dry-run-holdout.json; power [power.json](power.json).

## Compute: cost and retention

CPU only (login-2 systemd units), no GPU, Lean or API; the run reads about 2 GB of features and takes minutes. Small JSON here; features and rollouts outside Git under 007's and 038's retention.

## Amendment 1: B3, the strong statement-text baseline

Logged 2026-11-14. **Baseline:** 053's `STE:cv` (S, Lean-token TF-IDF, mean-pooled MiniLM, encoder `all-MiniLM-L6-v2` revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, sha256s in `freeze.json`), fitted on 244 valid with inner 5-fold C and applied unchanged; score = minus predicted pass rate. **B3:** only if B1+B2, prompt minus `STE:cv` lower bound > 0 (bootstrap 2,000, seed 1). Power 0.63 at 244, 0.42 at 122; valid's margin +0.054 is thin. **Freeze:** five scripts and encoder; re-pinned after.

## Amendment 2: sensitivity without publicly solved theorems

Logged 2026-11-14; only theorem names were read. miniCTX counts 84 of 244 test problems with public full solutions. **List** ([public-solutions.json](public-solutions.json), sha256 `ac38e7735381a097963486d5205ce59923f7875ef7d2ae93e567b84841c15ecb`, by [public_solutions.py](public_solutions.py)): no `sorry` in the theorem's `openai/miniF2F@4e433ff` Lean block, or in the matching IMO file of mathlib4 `Archive/Imo` (`604cb36`) or Compfiles (`2e30db8`); **84 test theorems** (72 + 12 IMO), **91 valid** (82 + 9). **Sensitivity** (`--exclude`; no headline change): fit on 244 valid; rerun parts 1-2 on the 160 unlisted, not part 3. Power on 160: B1 0.99, B1+B2 0.98, B3 0.92. **Freeze:** hash `41a50df3a0b3…`, `exclude_sha256`.

## Amendment 3: B4, the base-model control (086)

Logged 2026-11-14. **State:** `prompt_states.py extract`, one prompt-only forward pass, last token layer 27, bf16 CPU; valid `qwen3-8b-minif2f-valid.npz` (`76d3b3a7…`), test `qwen3-8b-minif2f-test.npz` (`cc30e81e…`), on `Qwen/Qwen3-8B` (`b968826d9c46…`), pinned as `base_sha256`. **B4** (secondary, outside B1-B3): part 2's model on the base state; prompt minus base; **prover above base** (lower > 0), **base above prover** (upper < 0), else **not resolved**. Power 0.45 at 244, 0.34 at 160, 0.30 at 122, so an interval. **Freeze:** `eef05a185423…`, `base_sha256`.

## Amendment 4: deciding a loop-rate screen failure

036's test screen failed only its loop-rate check (> 5%); no test rate had been read, sealed output `ecb3adb7…`. Clean valid loops at 3.9%, ProofNet# at 11.3%, the corrupted first bank at 40.8%; shape checks separated them more than 7x. **Rule** (`loop_rule.py test`, text only, [loop-rule-reference.json](loop-rule-reference.json)): proceed if rate <= 0.1128 (278/2,464), concentration <= 0.25, onset <= 0.20; regenerate if concentration or onset fails; investigate if only rate fails (no verdict; decided separately). **Freeze:** `loop_rule.py` sha256 `214666cf7cda…`, reference output `00b0c95a35ac…`; merge commit.

## Amendment 5: a same-seed engine check before regenerating test

Amendment 4 returned **regenerate** on concentration alone: 77 of 240 loops (0.321) in 7 theorems with >= 8/16, above 0.25; rate 0.061, onset 0.142, truncation 2.3%. **Design:** `051-engine-check-20261114` beside `R`, never inside `R/gen`: the 7 clustered theorems (77 loops) plus 7 zero-loop controls (first by sha256(name)), 14 entries; `engine_check.py prepare` requires 7 theorems and 77 loops. Test jobs' model, protocol, config and engine (XXXXXX, XXXXXX); `rollouts.py` sha256 `42b1d937…`, `--window 512 --max-num-seqs 18`. One GPU job: **arm S** (samples 0-15, all 14), **arm F** (samples 16-31, clustered, report-only). **Rule on arm S** (77 loops in 112 samples): **keep** if >= 56 of 112 loop, >= 5 of 7 theorems >= 8/16, onset <= 0.20, controls <= 12 of 112, no preemption; **engine fault** if <= 19 of 112 loop and <= 1 theorem >= 8/16 with controls/preemption passing; else regenerate. 0.182 of the 77 loops start before token 2,000, so 0.20 is close (disclosed). Outputs are never analysed. **Freeze:** `engine_check.py` sha256 `ba65dd868938…`; merge commit.
