ProofNet# valid is generated and verified in full: 154 theorems x 16 samples (2,464) from Goedel-Prover-V2-8B with the clean engine, every sample labelled under the frozen 016 policy and none left as a timeout. Traces are about 2.4x longer than clean miniF2F valid (mean 11.2K, median 6.7K output tokens, 12.7% truncated at the 40,960 cap). The text-only screen passes: no all-degenerate theorem, 7.4% garbage. Done; no solve rate is read here.

## Question

A harder dev bank, generated now, so that the 006 gate and
the 025 analysis are not limited by miniF2F saturation. Record 038; the
statements were frozen in [009](../009-hard-bank/README.md). Protocol frozen
before any sample: [PLAN.md](PLAN.md), [protocol.json](protocol.json)
Log: dev_log.md.

## What was done

- Run directory `data/038-proofnet-valid-20261114/`:
  `bank.json` is a symbolic link to the 009 bank (sha256 `9354f352...6885`,
  checked), `protocol.json` is this folder's copy (sha256 `759b7a17...a7bb`).
- Generation: `rollouts.py generate --split valid --family proofnet
  --samples-start 0 --samples-end 16`, decoding and
  engine as the clean miniF2F run. Three jobs: XXXXXX (ascending, 7 h, ran to
  its 24,300 s limit), XXXXXX (`--descending`, 12 h) and XXXXXX (ascending
  resubmission). When all 2,464 samples existed, XXXXXX and XXXXXX were
  deleted (15:14 +08); they were regenerating samples the duplicate guard
  would discard. Resubmission scripts: `work/leansignal-wt/resubmit38.sh`
  and `submit38.sh` (outside Git).
- Verification: verify_loop.sh on login-2 as the
  systemd user unit `ls-verify-proofnet`, `--heartbeats 400000 --cpu-limit 300
  --timeout 3600`, six workers, Lean through the shared slots, existing
  verifier cache `/var/tmp/leansignal-lean49-jdf3o39d` (no new cache). 15
  passes; the last at 15:19 left nothing pending. The unit is stopped.
- Screen: [screen.py](screen.py) on all 154 theorems, output
  [screen.json](screen.json) (counts only, no text).

## Result

| | ProofNet# valid (this run) | clean miniF2F valid, partial snapshot |
| --- | --- | --- |
| theorems x samples | 154 x 16 | 180 x 16 |
| output tokens mean / median / p90 | 11,198 / 6,746 / 40,680 | 4,668 / 2,157 / 10,940 |
| truncated at the cap | 313 (12.7%) | 56 (1.9%) |
| loop / garbage (005 definitions) | 278 / 182 (7.4%) | 95 / 59 (2.0%) |
| degenerate (any) | 499 (20.3%) | 152 (5.3%) |
| duplicate outputs, all-degenerate theorems | 0, 0 | 0, 0 |
| labelled under the 016 policy | 2,464 of 2,464 | (036) |

The miniF2F column is the 05:58 snapshot in the dev log, for scale only; 036
owns that bank's screen.

## Cost

| | |
| --- | --- |
| GPU | 3 jobs, one H200 each: 6:45:57 + 6:14:58 + 0:39:02 = 13.67 GPU-h scheduler walltime (allocated); the plan budgeted one 7 h job before the allotment was raised to two GPUs for the full bank |
| tokens | 27,591,730 output tokens in the bank; prompt tokens per sample are in the rows, total not summed. XXXXXX's own record: 1,267 samples, 13.9M tokens in 24,300 s (573 tok/s). XXXXXX and XXXXXX were deleted before writing their records; their duplicate work is not recorded |
| Lean | 14,840 CPU s and 3,121 s wall over 15 verify passes (sum of `verify-valid-*.json`), login-2 |
| storage | 246 MB in the run directory (239 MB samples, 4.4 MB verdicts), outside Git; kept until the paper is submitted |
| API | 0 paid calls |

## Interpretation

The bank is complete and clean by the frozen screen, and its traces are much
longer than miniF2F's: a quarter of the samples run past 12K tokens and one
in eight hits the cap. Garbage and loops are three to four times as common,
but they are spread over theorems (no theorem is all degenerate) and start
late (median garbage onset 6.9K tokens), unlike the first bank's corruption.
The 005 garbage detector also fires on symbol-heavy algebra, so part of the
7.4% may be legitimate text; this was not inspected.

What this does not show: how hard the bank is. No solve rate was read; the
bank's analyses are frozen in [050](../050-proofnet-analysis/PLAN.md) before
any label is read.

## Next

- Run 050's frozen analyses on these labels (primary-bank rule, 006 gate,
  025 analysis, allocation, loop-detector abort).
- Prefill features (007) on this bank: 27.6M output tokens plus prompts.
- A repetition-detector abort has more material here: 313 truncated
  samples.
- `qstat` fails on login-2 (`pbsconf error`), and processes started over
  ssh there die when the session closes; long-running loops on that host must
  run as systemd user units.
