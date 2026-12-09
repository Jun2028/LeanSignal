# Experiment 050: ProofNet# valid analysis suite (frozen plan)

Status: **frozen 2026-11-14 before any ProofNet# verdict was read**; record 050. Before freeze only text and lengths had been read as 038 allows (dev log); no `verify/` file, pass count or Lean outcome was opened. Every dry-run number is miniF2F-valid, whose outcomes 006, 025, 036 and 045 had read.

## Question

Do the frozen miniF2F-valid analyses (primary-bank rule, early-abort gate, within-theorem C4/C5, allocation) replicate on a harder bank, and does a loop detector, revived because ProofNet# truncates far more, save tokens against the best length cap?

On miniF2F-valid the oracle aborter saves 8% (006 NO-GO), within-theorem signals are null at power 1.00 for AUROC 0.70 (025), allocation is KILL with headroom near the MDE (045), and ProofNet# traces are longer (mean about 12K tokens), 14% truncated against 2.3%.

## Inputs (all hashed by the scripts)

- **Run**: `data/038-proofnet-valid-20261114` (`bank.json` is the 009 hard bank, sha256 `9354f352…6885`); rows with `family == "proofnet"` and `split == "valid"`: **n = 154**. Every command passes `--family proofnet` (excluding 171 MathOlympiadBench valid rows); test is sealed.
- **Theorems and labels**: all 16 samples generated; the last row per sample in `verify/valid/` under the frozen 016 policy (`--heartbeats 400000 --cpu-limit 300 --timeout 3600`) and 038's extraction rule. Fewer than 16 excludes a theorem. Success iff `passed is True`; truncation, Lean errors and timeouts fail (006's rule); no analysis starts until every included sample has a verdict.
- **052 extraction check**: 4 of 1,139 failed miniF2F-valid samples verify an earlier draft block, and no never-solved theorem becomes solved ([052](../052-other-blocks/README.md)); no amendment.
- **Features**: `prefill-v1` of this run by `scripts/prefill_features.py` as in [007](../007-prefill-features/README.md), at `<PF>/bank/valid`; another version, a hash prefix other than `3b05d7f2f5a4` or a token-id mismatch stops it. Gate: its `compare-valid.json`, else `002-features-v2-20261114/compare-valid.json`.
- **Code**: the four frozen scripts (`early_abort.py`, `internal_signals.py`, `allocation.py`, `loop_abort.py`) plus [primary.py](primary.py); only the `--family` filter and section 4's additions are new; the dry runs reproduce 006, 025 and 045 exactly.

## Order of runs

Each step runs once on the complete labels as a login-2 systemd unit (CPU only), writing small JSON; steps 1, 2, 4's `simulate` and 5 need no features, 3 and the full allocation wait for the prefill. `P` = the run, `PF` = its feature directory, `TOK` = `models/Goedel-LM__Goedel-Prover-V2-8B/tokenizer.json`, `X` = `experiments/050-proofnet-analysis`.

### 1. Primary-bank rule (036, unchanged)

    python3 experiments/038-proofnet-valid/screen.py --run P > X/screen-final.json
    python3 scripts/internal_signals.py simulate --run P --family proofnet --out X/simulation.json
    python3 X/primary.py --sim X/simulation.json --screen X/screen-final.json --out X/primary.json

036 section 3: ProofNet# valid becomes primary for the 006 gate and C4/C5 if it passes **conditions 2-4 on its own simulation** — floor `F <= 0.90`, `P(F, M) >= 0.80`, `P(0.70, M) >= 0.80` with `M` its at-risk mixed theorems at 4,096 (025's lookup) — and its own corruption screen. miniF2F-valid already failed (no floor; [036](../036-clean-valid-health/README.md)); if both fail, the larger `P(0.70, M)` is primary (ties to miniF2F), C4 underpowered on both.

The screen is **038's stop rule**, not 036's: truncation alone does not trigger it; it fails on an all-16 degenerate theorem or more than 10% garbage samples, and a triggered screen passes only with the 038 record's clean eye inspection (`--inspected-clean`).

### 2. Early-abort gate (006, unchanged)

    python3 scripts/early_abort.py --run P --split valid --family proofnet --features \
      --tokenizer TOK --gpu-seconds-per-token G --out X/early-abort.json

[006](../006-early-abort/PLAN.md), frozen 2026-11-13 with additions. Gate on the oracle at 4,096 at 0.95 of solvable theorems: GO if `H >= 0.30` and lower bound `>= 0.15`, NO-GO if `H < 0.15`, WEAK otherwise; 2,000-resample theorem-clustered bootstrap, seed 0; `S* = ceil(0.95 S_max)`. `G` = PBS walltime x GPUs of every ProofNet# valid generation job (`qstat -x`) / output tokens, from job records before any label is read.

### 3. Within-theorem signals, C4 and C5 (025, unchanged)

    python3 scripts/internal_signals.py analyze --run P --family proofnet \
      --features PF/bank/valid --compare <compare json> --tokenizer TOK \
      --simulation X/simulation.json --out X/internal-signals.json

[025](../025-internal-signals/PLAN.md), frozen 2026-11-13: primaries are DeepConf lowest group and the demeaned layer-27 probe at 4,096, Bonferroni over two; verdicts are supported, detected below the floor, inconclusive (underpowered), not supported. C5 needs both paired lower bounds above 0; secondaries use the permutation max-test, floor and power from step 1's simulation; n and `M` are read from the data.

### 4. Allocation rerun (045 method, descriptive by default)

    python3 scripts/allocation.py simulate --run P --family proofnet --out X/allocation-mde.json
    python3 scripts/allocation.py run --run P --family proofnet --features PF/bank/valid \
      --phase full --rule replication --mde X/allocation-mde.json --out X/allocation.json

045's amended replay (plan with Amendment 1) unchanged: 500 orders, stop after the first proof, out-of-fold hazard, **cost-aware index** `q / c`, theorem-paired bootstrap B = 2,000; policies U (round-robin = cap curve), V, S, S+L, O, M1-M5, plus declared signal-only `M1…M5:alone`. Comparators U and S+L; `proofnet_*` maps to `other`, so S is log prompt length alone.

At **20% and 30%** of the bank's own all-16 cost: 20 comparisons (10 policies x 2 budgets), Bonferroni lower bound the 0.125% bootstrap quantile (`low_bonferroni`). Budget b is claimed only if `O - U` solved at b exceeds its **MDE** (planted-signal simulation on this bank's labels and lengths), else **DESCRIPTIVE**; where claimed, **GO** if a policy beats **both** U and S+L with lower bound > 0 and gain >= 3 each, otherwise **KILL**.

**Planted MDE** (`allocation.simulate`, label- and length-only, seed 0): 200 draws resample n theorems with replacement (n = 154) over 100 orders, planting a theorem-level score of correlation r in {0.2, 0.4, 0.6, 0.8, 0.9, 1.0} with the pass rate's standardised empirical logit; it is fit as a signal-only hazard (out of fold) and replayed with the cost-aware index. A draw is detected if its gain over U is >= 3 and `gain - z_{1-0.05/40} SE > 0` (200 theorem-bootstrap SEs, fit fixed). Power at r is the share detected; **MDE at b = the mean gain at the weakest r with power >= 0.80** (none: no MDE).

### 5. Loop-detector abort (side result)

    python3 scripts/loop_abort.py screen --run P --family proofnet --out X/loop-screen.json
    python3 scripts/loop_abort.py gate --run P --family proofnet --out X/loop-gate.json

78% of truncated miniF2F traces loop (036); a side result.

- **Detector (frozen).** A sample loops at output position c if the preceding 4,000 tokens hold fewer than 100 distinct token ids, checked at c = 4,000, 4,256, … and aborted at the first firing. A 2,000/4,000-token x 100/50/25-distinct sweep on miniF2F-valid picked 4,000/100 (at most 5% fired verified, then most tokens after firing): 129 fired, 5 verified, 2.44M tokens after firing — a development choice, not a pre-registration.
- **Policy.** Loop abort plus length cap c (006's grid 1,024…40,960), its envelope over c against the best cap alone, both chosen in sample (006's replay).
- **Gate.** `D = 1 - T_loop+cap(S*) / T_best cap(S*)` at 0.95 of solvable theorems, 2,000-resample theorem-clustered bootstrap (seed 0) recomputing both envelopes. **SUPPORTED** iff `D >= 0.10` and its 95% lower bound > 0; otherwise NOT SUPPORTED.

## Dry runs on miniF2F-valid (outcomes already read)

With 006 and the loop gate re-run identically, on `002-rollouts-v2-20261114` (244 x 16) with features `002-features-v2-20261114`.

| analysis | dry-run output | published |
| --- | --- | --- |
| 006 gate | identical JSON except compute: H(4096) 0.080 (0.007-0.254), NO-GO | [006](../006-early-abort/README.md) |
| 025 simulate / analyze | identical blocks: no floor, 49 mixed; DeepConf 0.459, probe 0.490, C4/C5 not supported | [simulation](../025-internal-signals/simulation-clean-valid.json), [analysis](../025-internal-signals/clean-valid.json) |
| 036 primary rule | "miniF2F-valid is not primary" (no floor; P(0.70, 49) = 1.00) | [036](../036-clean-valid-health/report.json) |
| 045 allocation | every policy, comparison and decision identical; KILL | [045](../045-allocation-kill-test/result.json) |
| replication rule; loop gate | DESCRIPTIVE (no MDE; signal-only variants beat U by 2.6-4.7 at 20%, not S+L); D = 0.000 at 0.95 (0.000-0.016), NOT SUPPORTED | new |

**Planted MDE at n = 154** (resampled from miniF2F-valid, [output](allocation-mde-minif2f-n154.json)): **no MDE** at either budget; even r = 1.0 gains 8.1 theorems at 20% with power 0.79 and 4.4 at 30% with power 0.37. At n = 244 the MDE is 8.4 at 20% and 7.0 at 30% ([output](allocation-mde-minif2f-n244.json)).

## Cost

CPU only on login-2 systemd units, no GPU, Lean or API. Dry runs took 2-15 minutes each (dev log), the ProofNet# run under an hour. Small JSON outputs here; `work/tmp50` is deleted at close.
