**INCONCLUSIVE: on held-out miniF2F-test, DeepSeek's native non-CoT arm is N − U −0.08 pp (95% −1.87 to +1.73) at the frozen 16-equivalent / charge-0.3 budget — the lower bound is below 0 and the upper bound above it, so the frozen rule reads INCONCLUSIVE; the interval excludes F2's +3.00 pp, and at a 4-equivalent budget the arm is below blind re-formalisation (−2.94 pp, −5.76 to −0.36).**

# Experiment 214 (N): DeepSeek non-CoT on held-out miniF2F-test

- **Question.** Does DeepSeek-Prover-V2-7B's native non-CoT mode still beat fresh CoT sampling
  (Fresh) and blind re-formalisation (U) at equal generated tokens on **miniF2F-test**, the split
  DeepSeek's curriculum does not include? F2 (178) found N − U +3.00 pp (95% +1.15 to +5.28) and
  N − Fresh +3.42 pp on miniF2F-**valid**, a bank the prover trained on. This record is the held-out
  check, one GPU-light arm plus its Lean verification, reusing F1's Fresh and U rows read-only.
- **What is held out, exactly.** DeepSeek-Prover-V2's paper (arXiv 2504.21801v2 §3.1) reserves
  miniF2F-test for evaluation and puts miniF2F-valid in curriculum learning; the test set is not in
  the prover's curriculum. It is **not pristine**: 84 of its 244 theorems have public solutions and
  the split was read before (051, 107, 122, 131, F1). This is a generalisation check against the
  prover's own training pipeline, not a claim of unseen statements.
- **Status.** Done. Frozen before any draw; generation job `XXXXXX` produced 10,176/10,176
  draws (0 truncated); verification complete (10,176 rows, 9,062 compiled); one recorded analysis
  ([analysis.json](analysis.json)). The frozen analysis gate passed before the reading: Fresh
  reproduces F1's 16-equivalent totals exactly at every charge, and the replayed U total at 16/0.3 is
  181.245 against F1's 181.485 (−0.24 theorems, inside the pre-declared 1.0 tolerance). `analyse` ran
  the frozen `check_freeze` first (scripts, PLAN, F1 rows, bank gen/verify manifests, theorem list):
  it passed. The reading and coverage rule were frozen before generation; nothing here tunes on the
  test split.

## Frozen design (PLAN.md, freeze.json; frozen before any N draw)

- **Draw population.** F1's 159 not-16/16 miniF2F-test theorems (94 mixed, 65 never-solved);
  **64 non-CoT draws each = 10,176 draws**. The 85 always-solved theorems score 1 in every policy
  and spend no candidate, so the *replay* population is all 244 bank theorems.
- **Arm N.** F2's `noncot_prompt` (the bank's CoT prompt minus its plan instruction), same protocol
  as F2: `max_model_len` 8,192, `max_num_seqs` 28, T=1.0, top-p 0.95, prefix caching off, seeds
  `sha256("f2/<arm>/<theorem>/<draw>/0")[:8]`. A draw that reaches the cap is truncated and fails.
- **Comparators.** F1's Fresh and U rows from `work/f1/blocks/...` read-only; no Fresh
  or U regeneration. Replay: F2's `sequences`/`theorem_scores`, 200 seeded orderings; budgets 4/16
  fresh-sample equivalents, charges 0/0.1/0.3/1.0; **primary N − U at 16, charge 0.3**.
- **Analysis gate (fatal, before the reading).** Fresh must reproduce F1's published 16-equivalent
  totals **exactly** at every charge, and the replayed U total at 16/0.3 must be within **1.0
  theorem** of F1's published total (the known −0.24-theorem permutation offset). A mismatch stops
  the analysis; it never becomes a reading.
- **Frozen reading.** CONFIRMED if the primary's 95% lower bound > 0; NOT CONFIRMED if the upper
  bound < 0; INCONCLUSIVE otherwise. 2,000-replicate theorem-clustered paired bootstrap, 95%
  percentile. Coverage: all 159 theorems must have 64 generated and verified draws; nothing is
  dropped.

## Result

**Primary (N − U at 16 fresh-sample equivalents, charge 0.3, 244 theorems): −0.078 pp (−0.19
theorems), 95% −1.87 to +1.73 pp.** The frozen rule reads this as **INCONCLUSIVE** — the lower bound
is below 0 (not CONFIRMED) and the upper bound is above 0 (not NOT CONFIRMED).

| contrast (244 theorems) | b = 16, c = 0.3 | b = 4, c = 0 |
| --- | --- | --- |
| N − U | **−0.08 pp** (−1.87, +1.73) | **−2.94 pp** (−5.76, −0.36) |
| N − Fresh | +0.84 pp (−1.18, +3.06) | −0.53 pp (−3.50, +2.31) |
| U − Fresh | +0.92 pp (−0.84, +2.98) | +2.41 pp (+1.18, +3.82) |
| R − U | −0.01 pp (−0.11, +0.08) | −0.63 pp (−1.05, −0.25) |

Totals at 16/0.3 (of 244 rows): Fresh 179.00, R 181.21, U 181.245, N 181.055. At b = 4 the prefix
charge barely matters: N − U is −2.94 at charge 0 and −1.31 (−4.10, +1.33) at charge 0.3.

**Draws.** 10,176 generated (64 × 159 in-scope theorems), 0 truncated; 3,224 verified (31.7%): mixed
stratum 3,184/6,016 (52.9%), never-solved 40/4,160 (0.96%); mean output 579 tokens. Strata at 16/0.3
(never / mixed / always): N 4.84 / 91.22 / 85.00, U 4.93 / 91.32 / 85.00 — the extra cheap attempts do
not reach the never-solved stratum.

## Reading

F2's +3.00 pp does not carry to the held-out split. The point estimate is essentially zero and the
95% interval **excludes +3.00 pp**, while at a 4-equivalent budget the non-CoT arm is significantly
worse than blind re-formalisation. Two facts stand side by side and the record does not merge them:
F2's valid-bank result remains a valid-bank result (that bank is in the prover's curriculum, 054),
and there is no held-out evidence for the cheap-candidate advantage.

Why it fails to transfer is not identified here. The draws are short (mean 579 output tokens) and
31.7% pass Lean, so at equal generated tokens N buys many more attempts than Fresh; on the valid bank
that arithmetic won. Here the mixed stratum is already 94/94 solved by Fresh at 16 equivalents and
the never-solved stratum moves by 40 draws (0.96%), so there is little room for a cheap-attempt arm
to separate them. The 4-equivalent regression is the more informative cell: when attempts are scarce,
blind re-formalisation of the failed plan is the better cheap attempt, not a fresh non-CoT draw.

## What this does not say

- **Not "non-CoT is better".** This is a token-efficiency comparison (64 cheap draws against a few
  expensive CoT attempts at equal generated tokens); DeepSeek's paper reports CoT beating non-CoT
  per sample. A positive N result is about the cost of a solved theorem, not per-sample quality.
- **Not pretraining-clean.** miniF2F-test is curriculum-held-out, not unseen (public solutions,
  prior reads). A null would be evidence about the training pipeline, not proof that N cannot work.
- **Not a new confirmatory test of F2.** F2's valid-bank result stands; this is a different split
  under the same frozen replay and reading. No test-set tuning: the reading and coverage rule were
  frozen before generation.
- **No generation-cost comparison beyond the frozen replay.** The record reports the measured GPU
  and Lean costs; it does not price wall-clock contention, and the GPU-seconds are the records'
  measured generator rate, not a deployment model.

## Compute

- **GPU.** One job, PBS `XXXXXX`, NVIDIA H200: **2,422.3 s = 0.673 GPU-h**, 5,895,349
  output + 2,338,112 input tokens, vLLM 0.8.5.post1, `max_num_seqs` 28, `max_model_len` 8,192,
  10,176/10,176 draws, 0 truncated. Plan budget <= 6 GPU-h; 0.67 used.
- **Lean.** 10,176 verify rows, 9,062 compiled, **131,507.7 CPU-s = 36.5 CPU-h**, wall 135,229.8 s =
  37.6 h at 6 workers. The plan allowed 3 workers, 60 CPU-h and 12 h wall: the 6-worker restart and
  the wall overrun are disclosed on 214; CPU stays inside 60. Reused read-only comparator rows:
  F1's U rows (5,080 rows, 95,348.1 CPU-s) and the bank's own 16 CoT attempts (3,875 timed rows,
  51,011.1 CPU-s), not spent here.
- **Analysis.** 13.6 s CPU for the recorded run; 200 seeded orderings, 2,000-replicate
  theorem-clustered bootstrap.
- **Storage.** 18 MB outside Git at `work/n214/work`; the tracked `analysis.json` is
  15 KB. **No API**; no other compute.

## Reproduce

```
W=work/n214/work
python3 -m leansignal.studies.noncot_test analyse --work $W \
  --out experiments/214-noncot-heldout/analysis.json
```

`analyse` runs once and refuses to overwrite; the frozen unit `ls214-analyse` did the recorded run.

## Next

- A future test of cheap candidates needs a different held-out population or a different token
  accounting; do not re-tune this split. The 18 MB work folder stays outside Git for reproduction.
