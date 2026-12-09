# 129 A fresh Lean Workbook bank for a stronger within-theorem reader

Status: **part 1 (pilot) frozen 2026-11-15**, before any sample of this source was generated. Part 2 (bank, reader, outcomes, decision rules) is written after the pilot and frozen on 2026-11-15 before any bank sample: [freeze.json](freeze.json) holds the script, `bank.json` and `protocol.json` hashes and records the merge commit (129, 130). Record 129; the analysis is 130. Log: dev_log.md.

## Question

The within-theorem null of 025/051/107 rests on a theorem-centred PCA-32 logistic probe fitted on 49 mixed theorems (review W1). Does a stronger reader, fitted on many more mixed theorems from a fresh distribution, say which attempt of a theorem fails at a 4,096-token prefix, on a sealed part it never saw?

## Source and statement rules (frozen, outcome-blind)

- `internlm/Lean-Workbook@2e066e310b2c6d2c27616927ae131f82901c8f1c`, `lean_workbook.json` (sha256 `577430f8…7a7b0c`, 140,214 rows) and the `id`/`status` columns of `wkbk_1009.parquet` (sha256 `80275c48…f2c663f2`) as JSONL (sha256 `2694de0f…5a910e91`). Outside Git.
- Statement: the row's `formal_statement` after `rollouts.HEADER`, `:= by sorry` replaced by `:= by`; official Goedel-Prover-V2 prompt (`rollouts.GOEDEL_PROMPT`). No natural-language statement, answer, tag or reference proof enters a prompt (those fields sometimes include solutions).
- Excluded: `disproved` rows (3,083); exact duplicate statement bodies (34,044, first in hash order); unrestorable statements (0). Sorry-compile failures under the pinned Lean 4.9.0 / Mathlib `f0957a7` verifier (as 009) are skipped; misformalised statements that compile count as never or always solved.
- Order: `sha256('lw-order/' + name)`; 103,087 eligible statements (pool hash `f202b8fd…`). Code: `scripts/lean_workbook.py`. Pilot ranks start at 0; the bank after the pilot's last, so they never share a statement.

## Part 1: the pilot

- **Statements:** the first 100 that compile, ranks 0-103; 57 Plus, 8 public-proof marks; bank sha256 `d68aefc0…20e354dc`.
- **Samples:** 8 per theorem (0-7), seeds `sha256(name/sample)`, protocol as the clean miniF2F bank (protocol-pilot.json: temperature 1.0, top-p 0.95, 40,960-token cap, vLLM 0.8.5 V0, no prefix caching, 18 sequences); two one-GPU jobs, shards 0/2, 1/2, 3 h limits.
- **Labels:** `rollouts.py verify --heartbeats 400000 --cpu-limit 300 --timeout 3600` (016 policy), through `lean_slots.py`.
- **Measured (only these):** token statistics, truncation, 038's screen, per-theorem successes and, at 1,024 and 4,096, still-running samples and successes among them: the mixed rate and **mixed-at-risk rate at p**, overall and by public-proof mark. Pilot statements never enter the bank; their outcomes are read in full.

### Decision rules fixed now, applied to the pilot numbers

1. **Budget.** `G = 30 − pilot GPU-h − prefill estimate − 1.5 reserve`, prefill scaling 007's 27 GPU-min for 3,904 samples of 4.7K mean tokens by projected tokens; `N = floor(G × 3600 × r / (K × L))`, `r` the pilot's tok/s per GPU and `L` its mean output tokens, rounded down to a multiple of 50.
2. **Samples per theorem K ∈ {8, 16}.** `m(K) = s × N(K) × q(K)` is the projected sealed mixed-at-risk count at 4,096, with `q(8)` the pilot's rate and `q(16)` resampling each theorem's 8 pairs to 16 (mean of 200 draws); K = 16 only if `m(16) > 1.1 × m(8)`.
3. **Sealed share s.** 0.6, raised to 0.7 if the power below is under 0.9 at 0.6.
4. **Power** at `m`: resample the pilot's mixed-at-risk theorems to `m`, plant a score with within-theorem AUROC `a` and 025's `planted` theorem effect (τ = 1), apply the frozen rule with 2,000-draw theorem-cluster bootstraps (500 replications); power ≥ 0.9 for equivalence at 0.50 (90% interval inside 0.40-0.60) and usefulness at 0.70 (95% lower bound above 0.60).
5. **Stop.** Power under 0.9 at s = 0.7, or the pilot's mixed-at-risk rate at 4,096 under 10%: stop, record it, close 129 without the bank.
6. **Clock.** If projected generation on two GPUs would end after 2026-11-17 06:00 +08, N is reduced to fit, before the freeze.

## Part 2: the bank and the analysis (frozen before any bank sample)

### Bank

- **Statements:** the first **650** pool statements that compile, in hash order from rank 104, by `lean_workbook.py bank --start 104 --n 650 --sealed-permille 700`.
- **Split:** `sha256('lw-split/' + name)[:8] mod 1000 < 700` -> sealed (`test`), else training (`valid`), names only; realised (no outcome): 202 training, 448 sealed, ranks 104-769, 16 compile failures; 78 public-proof marks (27/51). Bank sha256 `893f53b7…065551c1`.
- **Samples:** **8** per theorem (0 to K-1), seeds `sha256(name/sample)`; protocol as the pilot (vLLM 0.8.5 V0, no prefix caching, 18 sequences of 40,960 tokens). **Labels:** 016 policy, as the pilot, on login-2 through `lean_slots.py`.
- **Features:** `prefill_lean_start.py extract` (`prefill-v1-lean-start`, hash `683d9c26f243`): prefill-v1 (layers 9/18/27/36, prefixes 512-16,384, `prompt_last`, `end`, token arrays) plus the state after the first ` ```lean4 ` marker.

### Acquisition order (the seal)

Generate training, then sealed (two one-GPU jobs, shards 0/2 and 1/2). Verify training as generated; prefill training, then sealed (token ids only). Verify sealed last, after both prefills, verdicts to disk only: no sealed solve rate, mixed count or verdict summary is read until 130 runs `within_reader.py analyze` with this freeze. Health checks read generated text only (038's `screen.py --split test`, truncation, duplicates, verdict-row completeness). Release both GPUs after prefill.

### Analysis (for 130, run once)

`scripts/within_reader.py` `analyze` defines it; in short:

- **Primary reader:** MLP on concatenated layer 9/18/27/36 states at prefix 4,096 (16,384 inputs), theorem-centred, standardised, PCA, one 256-ReLU hidden layer, adam, 200 epochs, mean logit of 3 seeds; PCA {64, 256} and L2 {1, 1e-2, 1e-4} by 5-fold theorem-grouped CV on training rows (ties to the simpler), refitted on all mixed-theorem training rows.
- **Beside it:** DeepConf lowest-window confidence; 051's centred layer-27 PCA-32 probe refitted on training (`dissociation_test.probe_fit`); a text-only L2 logistic on early_abort's 20 prefix features; a positive control (same reader on the end-of-attempt state of normally stopped samples, truncated left out).
- **Prefixes:** 4,096 (primary), 1,024 and the Lean-block start (secondary; own inner-CV tuning).
- **Outcome:** within-theorem AUROC on sealed theorems with both outcomes; 2,000-draw cluster bootstrap (seed 0); paired reader-minus-other differences (95%).
- **Decision rule (051's margin, one primary):** "useful signal" iff the reader's 95% lower bound at 4,096 exceeds 0.60; "no useful signal" iff its 90% interval lies inside (0.40, 0.60); "detected" iff the 95% interval excludes 0.50; else inconclusive. The control passes iff its 95% lower bound exceeds 0.50.
- **Headroom:** `H(4096)` on sealed and training parts at 95% of solvable theorems against the best length cap (`early_abort.headroom`).

### Reading rules (fixed now)

- The primary verdict is the reader at 4,096 on the sealed part; old primaries, text, other prefixes and the control are secondary.
- **If useful:** a within-theorem signal on Lean Workbook for Goedel-Prover-V2-8B, which very likely trained on its statements and proofs (expert iteration; RELATED_WORK), so a reader could recall a memorised proof rather than judge an attempt; it does not overturn 051/107 on miniF2F-test. If the text baseline is equally useful, the signal is in the trace's surface.
- **If no useful signal and the control passes:** the null extends to a stronger reader on a second distribution, weakening W1's capacity explanation. **If the control fails:** the pipeline is not shown to read anything. **Inconclusive:** reported as such; the sealed result is reported whatever it shows and however late it arrives.

### Budget and clock

Applying part 1's rules to the pilot (pilot.json): pilot 3.54 GPU-h (scheduler walltime 1:40:07 + 1:52:30), mean output 8,840 tokens, 559 tok/s per GPU, mixed-at-risk rate at 4,096 0.21 (8 samples). G = 30 − 3.54 − 1.14 (prefill) − 1.5 = 23.8 GPU-h, so N = 650 at K = 8 (22.8 GPU-h of generation) against N = 300 at K = 16; m(16) = 36 < 1.1 × m(8) = 90, so **K = 8**. Power at s = 0.6 (m = 81) is 0.86 for equivalence, under 0.9, so **s = 0.7** (m = 95: 0.93 and 0.95). No stop. Projected: about 11.4 h of generation on two GPUs, so the bank ends around 2026-11-16 06:00 +08 if generation starts by 18:30, inside rule 6.

**A cost, stated before the bank:** the training part's 202 theorems give about 42 mixed-at-risk theorems at 4,096, no more than miniF2F-valid's 49, so "many more mixed theorems for training" is not delivered (traces are 1.9x as long as on miniF2F); q(16) resampling is biased low, favouring K = 8. If the study's 30 GPU-h would be exceeded, generation stops: the training part is complete (it goes first), sealed theorems without all 8 samples are left out by `early_abort.load_bank` (outcome-blind, bank order), and the record states how many.
