**Inconclusive under the frozen reading (development banks, Goedel-Prover-V2-32B, 16 samples): every signal-use ceiling at 32B stays at or below what an 8B world with the same solvable set and pass rate predicts (8 of 8 comparisons, each near its predicted median), but DeepConf's within-theorem AUROC at 4,096 tokens is 0.571 (90% 0.513-0.630, 33 mixed theorems): not inside the null's [0.40, 0.60], and not above the 0.55 boundary bar.** On ProofNet# valid, the ceilings roughly double from 8B: recombination (pass@16 − pass@8) goes from 2.7 to 5.4 theorems, oracle allocation over round-robin from 6.9 to 14.9 at 20% of budget. The prediction model says this follows from the solvable set growing from 28 to 40 theorems, not from new headroom inside attempts. Abort headroom H(4096) falls from 0.210 to 0.061.

## Question and how it bears on the goal

Does the within-theorem null and the small ceilings of the 8B ledger hold at
Goedel-Prover-V2-32B, or does a boundary appear where signals pay (record 167)? [PLAN.md](PLAN.md) was frozen by merge
before any 32B sample existed; dev_log.md has gates, smoke,
prediction-model choice and the run; numbers are in [ledger.json](ledger.json).

## Result

Frozen sentence, as `ledger.reading` wrote it: "Inconclusive at 32B: DeepConf
90% interval 0.513-0.630 is not inside [0.40, 0.60]. Neither the null nor a
boundary is claimed."

**Ceilings.** These are the observed 32B values against the primary
(two-part) prediction. UB is the one-sided upper bound at 1 − 0.05/8. "8B"
is the same quantity on the 8B bank of the same theorems.

| bank | quantity | 32B | 8B | predicted median (95%) | UB | matched-count median |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| ProofNet# valid (154) | H(4096) | 0.061 | 0.210 | 0.215 (0.003-0.436) | 0.480 | 0.227 |
| | pass@16 − pass@8 | 5.38 | 2.75 | 5.92 (3.60-8.54) | 9.20 | 5.43 |
| | oracle − U at 20% | 14.89 | 6.85 | 14.12 (10.29-18.25) | 19.40 | 15.09 |
| | oracle − U at 30% | 10.84 | 4.97 | 10.59 (7.24-14.33) | 15.40 | 11.10 |
| miniF2F-valid, shard 0 (61) | H(4096) | 0.112 | 0.170 | 0.065 (0.000-0.276) | 0.332 | 0.046 |
| | pass@16 − pass@8 | 0.04 | 0.85 | 0.22 (0.00-1.01) | 1.28 | 0.04 |
| | oracle − U at 20% | 1.78 | 3.22 | 2.23 (0.60-4.64) | 5.42 | 1.61 |
| | oracle − U at 30% | 0.55 | 1.99 | 1.03 (0.10-2.67) | 3.23 | 0.50 |

**Banks.**

| bank | 32B: pass@1, solvable/theorems, classes (never/mixed/always) | 8B: pass@1, solvable |
| --- | --- | --- |
| ProofNet# valid | 0.103, 40/154, 114/37/3 | 0.095, 28 |
| miniF2F shard 0 | 0.763, 52/61, 9/25/27 | 0.740, 52 |

- On ProofNet#, the mean pass rate among solvable theorems is 0.398.
- The abort gates are NO-GO on both banks. Bootstrap intervals for H:
  0.011-0.460 (ProofNet#) and 0.000-0.289 (miniF2F).

**DeepConf within a theorem** (at risk: samples longer than 4,096 tokens).

| | AUROC | 90% interval | mixed theorems at risk |
| --- | ---: | --- | ---: |
| pooled (the decision) | 0.571 | 0.513-0.630 | 33 |
| ProofNet# | 0.532 | 0.443-0.617 | 17 |
| miniF2F shard 0 | 0.598 | 0.514-0.680 | 16 |

- The pooled 95% interval is 0.502-0.640.
- The Bonferroni-2 interval (0.487-0.650) includes 0.5, so 051's label is
  "inconclusive": nothing detected.

## Interpretation

- **The ceilings scale with the solvable set, not with something new inside
  attempts.** More 32B theorems sit in ProofNet#'s low-count band, so
  recombination and oracle allocation have about twice the 8B headroom — what
  the frozen model predicts from the never/solvable split and pass rate alone;
  the matched-count model, holding the whole histogram, agrees within 0.3
  theorems. Scale opens nothing beyond the larger solvable set, and abort
  headroom even shrinks.
- **DeepConf is not settled at 32B.** At 8B on miniF2F-valid it read 0.459; at
  32B it leans the other way (0.571 pooled, 0.598 on the miniF2F shard), but
  the interval reaches 0.513, and two-sided equivalence needs more than 33
  mixed theorems. A 32B within-theorem signal of about 0.55-0.6 is neither
  excluded nor shown; even at 0.60, 051's planted-signal arithmetic gave a
  fifth of the perfect aborter's saving, and 32B abort headroom is smaller.
- **For the paper:** the "saturated 8B" objection is answered for the
  ceilings, which move only as the pass-rate distribution predicts; it is not
  answered for the within-theorem null, inconclusive with a positive lean.

## What this does not show

- Only one miniF2F shard (61 of 244 theorems) fitted the 60 GPU-h budget; the
  rest was not generated (frozen budget rule, dev log). These are development
  banks the 8B ledger was built on; 32B contamination is unknown, and there is
  one temperature, one context length, and DeepConf is the only
  within-theorem reader at 32B.
- **Labels.** 16 compiles hit 144's 300 s watchdog twice and count as failures
  (`silence`): 3 on ProofNet#, 13 on miniF2F, all under 300 CPU-s. Under the 8B
  policy (3,600 s wall, 300 CPU-s) some might have verified; not rechecked.
- The miniF2F labels were rebuilt once: the verifier cache was emptied mid-run
  by an unknown process, making 971 compile verdicts read "Mathlib.olean does
  not exist". They were moved to `invalid-cache-gone/` and relabelled under the
  same policy with a fresh cache, before any ceiling was read (dev log,
  2026-11-20). ProofNet# verdicts carry no such error.

## Config, commands, machine

- **Model.** `Goedel-LM/Goedel-Prover-V2-32B` at revision `851bf85d` (BF16,
  SHA-256 checked).
- **Engine.** vLLM 0.8.5.post1 V0, prefix caching off, `max_num_seqs` 6 (the
  KV cache fits 6.70 x 40,960). Temperature 1.0, top-p 0.95, context 40,960,
  16 samples per theorem.
- **Generation.** `scripts/rollouts.py generate --shard k/4`,
  through `scripts/submit_study.py`, on H200 nodes.
- **Run directories** (outside Git):
  - `data/167-proofnet-32b`
  - `data/167-minif2f-32b`
  - features in `.../167-features-32b`
  - analysis in `.../167-analysis`
- **Labels.** `rollouts.py verify --heartbeats 400000 --cpu-limit 300
  --timeout 3600 --silence 300` on login-2, as systemd units through the
  Lean slots, with 3 workers.
- **Features.** `prefill_features.py extract --first-tokens 4096`.
- **Analysis.** `ledger.py analyse` exactly as in the plan. It ran from the
  snapshot `<167-proofnet-32b>/jobs/gen-s0-a/source` on
  login-2, with 4,000 draws, seed 0, 16 workers. `ledger.json` sha256 is
  `b067f797…0e30`.

## Compute

| | |
| --- | --- |
| GPU | 53.34 GPU-h of scheduler walltime (allocated = used, one H200 per job, cap 60). Smoke 0.46 + prefill smoke 0.02. ProofNet# shards 11.45 + 9.62 + 11.74 + 10.79 and prefill 0.51. miniF2F shard 0 8.58 and prefill 0.17. Jobs XXXXXX, XXXXXX, XXXXXX, XXXXXX, XXXXXX, XXXXXX, XXXXXX, XXXXXX, XXXXXX. |
| Tokens | Output: ProofNet# 25,657,058 (2,464 samples, mean 10.4K, 43 truncated); miniF2F shard 0 5,353,178 (976, mean 5.5K, 5 truncated); smoke 237,130. Prompt tokens are per sample in the rows, not summed. Generation ran at 157-176 tok/s per job. |
| Lean (login-2) | ProofNet# 12,325 s wall and 18,583 CPU-s over 171 passes. miniF2F relabel 5,084 s and 14,505 CPU-s. Invalid miniF2F passes 36 s and 62 CPU-s. Smoke 1,620 s and 624 CPU-s. Total 19,065 s wall, 33,774 CPU-s. Gate `sorry` compiles: 30 s, not summed exactly. |
| CPU analysis | `ledger.py analyse` 610 s wall, 248 CPU-s (main process; workers not recorded). Calibration and prediction tables: a few CPU-minutes each on login-2, not summed. |
| Storage (outside Git) | Weights 65,540,298,069 bytes; samples and labels 271 MB (ProofNet#) + 64 MB (miniF2F); features 1.8 GB; smoke 34 MB. Two disposable verifier caches of 3.4 GB each, both removed. |
| API | 0 paid calls. |

Retention:

- Samples, labels and features are kept until the paper is submitted, so the
  numbers can be checked.
- The weights are removed after this record merges unless kept
  (plan).

## Status and next

Done; the reading was applied once. (The first attempt stopped on the invalid
miniF2F labels before writing any number.)

- **The DeepConf lean.** The rest of miniF2F-valid (183 theorems) would give
  about 3x the mixed theorems, for about 26 GPU-h at the measured rate — the
  cheapest way to decide whether 0.57 is real.
- **Harness guard.** The verifier should refuse to label, rather than write
  `lean_error`, when `Mathlib.olean` is missing from its cache, and should
  check the cache before each pass; 971 wrong verdicts here came from that gap.
- **Silence verdicts.** The 16 `silence` verdicts could be rechecked alone on a
  quiet host; they are a known, small label difference from 8B.
