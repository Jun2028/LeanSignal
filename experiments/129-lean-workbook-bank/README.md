A fresh sealed Lean Workbook bank for Goedel-Prover-V2-8B is acquired under a plan frozen first: 650 statements x 8 samples (202 reader-training, 448 sealed), all generated, labelled and prefilled in 24.57 GPU-h. The training part has only 25 theorems mixed at 4,096 tokens, fewer than projected. Sealed outcomes are unread; the analysis is 130.

## Question

Review W1 (review-11): the within-theorem null of
051/107 rests on a low-capacity probe fitted on 49 mixed miniF2F-valid
theorems. This task builds a fresh, sealed bank from another distribution,
so that a stronger reader can be fitted on one part and run once on the
other (130). Record 129. Plan: [PLAN.md](PLAN.md) (part 1
frozen before the pilot, part 2 before any bank sample); log:
dev_log.md.

## What was done

- **Source:** `internlm/Lean-Workbook@2e066e3` (140,214 statements). An
  outcome-blind pool of 103,087 was built by
  `lean_workbook.py`: disproved marks and
  exact duplicates were dropped, and statements were taken in hash order
  and sorry-compile checked under the pinned Lean 4.9.0 verifier.
- **Pilot** (ranks 0-103, 100 x 8, 3.54 GPU-h): pass@8 0.36 (64 never
  solved, 25 mixed, 11 always solved). 21% of theorems are mixed at risk at
  4,096 tokens; the mean trace is 8,840 tokens (pilot.json).
  The rules frozen before the pilot then gave K = 8, N = 650 and a sealed
  share of 0.7. Power is 0.93 (equivalence) and 0.95 (usefulness at 0.70)
  at about 95 sealed mixed theorems.
- **Freeze:**, merged before the first
  bank job. It contains [freeze.json](freeze.json) (hashes of
  `within_reader.py`, its imports, the
  bank and the protocol), the primary reader, the baselines, the positive
  control, the prefixes, the rule and H(p).
- **Acquisition, in the frozen order:** training part generated (jobs
  XXXXXX/XXXXXX), then the sealed part (XXXXXX/XXXXXX). The training part
  was verified as it came. Both parts were prefilled
  (`prefill_lean_start.py`, jobs
  XXXXXX/XXXXXX). The sealed part was verified last (`ls129-verify-test`, ended 2026-11-16 11:32 +08).
  No sealed solve rate, verdict summary or mixed count has been computed.

## Result

| | training part (`valid`) | sealed part (`test`) |
| --- | --- | --- |
| statements x samples | 202 x 8 | 448 x 8 |
| output tokens (mean / median) | 14.41M (8,919 / 6,663) | 31.53M (8,797 / 6,699) |
| truncated / loop / garbage (038 screen) | 4.3% / 8.2% / 3.0% | 3.7% / 8.4% / 3.1% |
| duplicate outputs / all-degenerate theorems | 0 / 0 | 0 / 1 (`lean_workbook_36043`) |
| verdicts written (016 policy) | 1,616 of 1,616 | 3,584 of 3,584, none unknown (contents unread) |
| solve counts | 381 verified; 137 never, 37 mixed, 28 always | sealed |
| mixed at risk at 4,096 / 1,024 | **25** / 37 | sealed |
| `lean_start` position present | 1,579 | 3,514 |

Health: both screens pass the 038 criteria in rate. The one all-degenerate
sealed theorem has 6 samples truncated at the cap and 2 that end at 22K
tokens. It is read as one hard theorem, not as engine corruption.

## Cost

| | |
| --- | --- |
| GPU (scheduler walltime, one H200 per job) | pilot 1:40:07 + 1:52:30; training part 3:27:57 + 3:07:20; sealed part 6:40:39 + 6:48:35; prefill 0:18:12 + 0:38:39. **Total 24.57 GPU-h** (cap 30) |
| model tokens | output 7.07M (pilot) + 14.41M + 31.53M; prefill read 14.73M + 32.22M tokens (prompt plus output). Generation prompt tokens are in the rows, not summed |
| Lean (login-2, `lean_slots.py`) | statement checks 268 s + 7,696 s CPU (pilot, pre-check of ranks 104-3,197); pilot verify 23,271 s CPU / 4,984 s wall; training verify 47,415 s CPU / 8,707 s wall; sealed verify 110,652 s CPU / 18,828 s wall (06:2x-11:32 +08, 2026-11-16) |
| CPU analysis | dry run 932 s CPU / 1,127 s wall; pilot rules 38 s user / 109 s wall (login-1) |
| storage (outside Git) | source 99 MB; bank run 0.43 GB; features 3.54 GB; pilot run about 0.1 GB; kept until 2027-01-11 |
| API | 0 paid calls |

## Interpretation

The bank exists and is sealed in the order the plan fixed. It delivers a
fresh distribution and a sealed part powered for the 051 margin rule.
It does not deliver the reviewer's "many more mixed theorems" for
training. Lean Workbook is hard for this prover (pass@8 0.36 in the
pilot, 0.32 on the training part), and long traces cost the budget. So
the reader trains on 25 mixed theorems at 4,096, against 49 for 051's
probe. A null from 130 therefore speaks to a stronger reader on a new
distribution, not to more training data. A positive result must be read
with Goedel's likely exposure to Lean Workbook in mind (PLAN reading
rules).

## Hand-off to 130

- Bank run: `data/129-lean-workbook/bank`
  (bank sha256 `893f53b7…`, protocol in this folder).
- Features: `…/129-lean-workbook/features` (`prefill-v1-lean-start`, hash
  prefix `683d9c26f243`).
- Tokenizer: `models/Goedel-LM__Goedel-Prover-V2-8B/tokenizer.json`.
- Command (study container, CPU), run once:
  `within_reader.py analyze --run <bank> --features <features> --tokenizer <tok> --pool 8 --freeze experiments/129-lean-workbook-bank/freeze.json --out <file>`.
  It refuses if any hash differs. The miniF2F dry run took about 19 min;
  this bank is larger, so expect about 1-2 h.

## Next

- 130: the one sealed run, then an independent reproduction.
- A chain launcher must treat a failed `qstat` as "still running", and must
  not overwrite a job id with a failed submission's output. The GPU cap
  guard is what prevented a duplicate job here (dev log, 2026-11-16).
- If more training data is wanted, extending the training part needs a new
  plan and budget. The sealed part must not be touched.
