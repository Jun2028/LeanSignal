# Experiment 214 (N): DeepSeek non-CoT on held-out miniF2F-test

Status: **frozen** by the commit that adds this file and [freeze.json](freeze.json),
before any N draw is generated. Record 214.
This is a confirmation check of the strongest positive result in the
repository (F2, 178), on the split 107 established the prover did not train on.

## Question

Does DeepSeek-Prover-V2-7B's native non-CoT mode still beat fresh CoT sampling
and blind re-formalisation (U) at equal generated tokens on **miniF2F-test**?

F2 found N − U = +3.00 pp (95% +1.15 to +5.28) and N − Fresh = +3.42 pp on
miniF2F-**valid**, a bank the prover trained on (curriculum learning, 054).
F1 (176) already has Fresh and U rows for DeepSeek on miniF2F-test. The open
question is therefore one GPU-light arm plus its Lean verification.

## What is held out, exactly

- **The prover's curriculum does not include miniF2F-test.** 054's plan quotes
  DeepSeek-Prover-V2's paper: "We reserve the miniF2F-test set exclusively for
  evaluating model performance, while the miniF2F-valid problems are
  incorporated into curriculum learning with subgoal decomposition". 054 built
  both banks with the same frozen protocol, verified the test bank under 016 and
  **sealed** its verdicts; 107 opened them once, under a frozen analysis, for a
  different question.
- **The split is not pristine.** 051 lists 84 of its 244 theorems with public
  solutions and warns that a prover pretrained on public code may have memorised
  them; 131 audits statement exposure; 051, 107, 122, 131 and F1 have read
  miniF2F-test outcomes before. F1's Fresh and U rows are themselves read, and
  are reused read-only here.
- **What is tested.** The contamination F2's valid result ran into is the
  prover's own curriculum and expert iteration. A positive test result is a
  generalisation check against that pipeline, not a claim of unseen statements.

## What was read before this plan

- F1's published plan, record, `analysis.json`, sample, boundaries, text-free
  block rows and verdict rows, and 054's test bank and 016 verification rows
  (statements, prompts and the model's own attempts). These are the comparators.
- The bank's prompts and protocol, to check that F2's non-CoT prompt is the
  test CoT prompt minus its plan instruction (it is; every prompt ends with
  F2's `COT_SUFFIX`).
- **No N draw exists.** No candidate of this arm has been generated or verified.
  The pre-freeze dry run used fabricated N labels (mock), as F2's did.

## Sample (frozen; F1's)

- **Theorems.** F1's DeepSeek miniF2F-test sample: the 159 theorems not solved
  16/16, both strata — 94 mixed, 65 never-solved. The 85 always-solved theorems
  never spend a candidate in any replay and score 1 for every policy; N scores
  them as Fresh (exactly, at budget 16).
- **Fresh.** The bank's own 16 CoT attempts per theorem, from
  `054-second-prover-test-20261114`, read-only.
- **U.** F1's 4 final-Lean blocks per in-scope attempt (5080 text-free rows in
  `work/f1/blocks/blocks-deepseek-minif2f-test.jsonl`), read-only.
  No U block or Fresh attempt is regenerated.

## Arms

| arm | candidates | generated | prefix charged |
| --- | --- | --- | --- |
| Fresh | the bank's 16 CoT attempts | no | 0 |
| U (F1) | 4 final blocks after the full reasoning, in-scope attempts 0-7 | no (F1's rows) | full reasoning |
| R (F1) | the attempt's own 4 blocks | no (F1's rows) | full reasoning |
| N | DeepSeek non-CoT whole attempts, 64 per in-scope theorem | yes | 0 |

### N (frozen; F2's arm unchanged)

- **Prompt.** F2's `reformalise_f2.noncot_prompt`: the bank's CoT prompt
  (`DeepSeekCoTHandler.prover_inference`) without its plan instruction
  (`COT_SUFFIX`), rendered with the model's own chat template. This is the
  DeepSeek-Prover-V2 paper's appendix A.1 non-CoT input.
- **Draws.** d = 0-63 per in-scope theorem: 159 × 64 = **10,176 draws**.
- **Engine.** `max_model_len` 8,192, `max_num_seqs` 28, temperature 1.0,
  top-p 0.95, prefix caching off, no preemption; a draw that reaches the cap is
  truncated and fails. Seed `sha256("f2/<arm>/<theorem>/<draw>/0")[:8]`, as F2.
- **Order.** F2's: draws 0-15 of every theorem, then 16-31, 32-47, 48-63;
  theorems in the seeded order `sha256("f2-order/<arm>/<theorem>")`.

## Replay and reading (frozen; applied once, after every draw is verified)

- **Replay.** F2's (`reformalise_f2.sequences` / `theorem_scores`, 200 seeded
  orderings per theorem). N is the theorem's 64 draws in a seeded random order,
  then its 16 CoT attempts in Fresh's order; a draw costs its generated tokens,
  a CoT attempt its generated tokens, and a U block its own generated tokens
  plus 0.3 × its prefix tokens.
  - **Budgets** 4 and 16 fresh-sample equivalents (the theorem's mean CoT
    attempt length is the unit); **charges** 0, 0.1, 0.3, 1.0.
  - **Primary:** N − U at **budget 16, charge 0.3**, F2's PRIMARY.
- **One generator change, frozen before any draw.** F2's `r1-replay/<bank>/<theorem>`
  generator becomes F1's `f1-replay/<bank>/<theorem>`, because Fresh and U are
  replayed from F1's rows and must use F1's ordering. N's own order keeps F2's
  `f2-replay/<bank>/<theorem>` rule.
  - Fresh reproduces F1's totals exactly at 16 equivalents (it is pass@16).
  - U replays to 181.245 expected theorems at 16, charge 0.3, against F1's
    published 181.485 (−0.24 theorems, −0.10 pp). The difference is F1's replay
    drawing its U4/C permutations after Fresh/U in each ordering; F1's own
    published U − Fresh is +1.02 pp, the replayed +0.92 pp, and both intervals
    include 0. N and U are compared under the same replay.
- **Analysis gate (added pre-freeze, 214 review 1).** `analyse` refuses to run
  unless Fresh reproduces F1's published 16-equivalent totals **exactly** at
  every charge, **and** the replayed U total at 16, charge 0.3 is within
  **1.0 theorem** of F1's published total. The 0.24-theorem offset above is
  known and expected; a larger one is a wrapper bug to diagnose, never a
  reading. Both checks run before `frozen_reading` and before anything is
  written.
- **Two populations, named (214 review 2).** The replay scores all **244**
  bank theorems (a theorem solved by its own 16 CoT attempts scores 1 under
  every policy and spends no candidate); the *draw* population is F1's **159**
  non-always-solved theorems. `analysis.json` carries `theorems`,
  `in_scope_theorems` and a `populations` block saying which is which.
- **Interval.** Theorem-clustered paired bootstrap, 2,000 replicates, 95%
  percentile, seeded `sha256("n214-boot/<budget>/<charge>/<A>/<B>")[:8]`.
- **Frozen reading.**
  - **CONFIRMED** if the primary's 95% lower bound is > 0 pp.
  - **NOT CONFIRMED** if the 95% upper bound is < 0 pp.
  - **INCONCLUSIVE** otherwise.
  - **Coverage.** Every one of the 159 theorems must have all 64 draws generated
    and verified (D = 64). Nothing is dropped. If that is not reached, the
    analysis does not run and the issue is commented; a smaller scope would be a
    new freeze, not a silent shrink.

## Reported, not in the reading

- N − Fresh at 16, charge 0.3; N − U and N − Fresh at every budget and charge.
- U − Fresh at 16, charge 0.3, beside F1's published row.
- Expected theorems solved at 16, charge 0.3, by stratum (never, mixed,
  always), for Fresh, U and N.
- Draw pass rate overall and by stratum; the number of never-solved theorems
  with at least one passing draw; truncations; verdict kinds.
- Copying: draws whose code is byte-identical to a bank CoT attempt, to an F1 U
  block, or to another N draw (the verifier's cache source), and repeated code
  across draws.
- Cost: generated and prefilled tokens; generator GPU-seconds per solved theorem
  (expected tokens × measured per-token rates, plus the marginal new-candidate
  cost); Lean CPU-seconds per solved theorem for the N draws and F1's U blocks;
  Lean CPU/wall and verdict-kind counts; storage.
- Per-candidate fields F2's report gives: mean output tokens, truncations,
  pass rate by stratum.

## Compute and limits

- **GPU.** One GPU at a time, at most **6 GPU-h** total (harness `submit`,
  one job at a time, source snapshot from the freeze commit). The two-GPU cap is
  shared with 213; this track never holds more than one.
- **Lean.** `systemd-run --user` on login-2, **3 workers**, one disposable
  verifier cache from the pinned archive (sha256 `d48db361…`), removed after
  use. At most **60 CPU-h** and **12 h of wall**.
- **Storage.** Generated text stays in `work/n214/work`, outside
  Git; the record and text-free `analysis.json` are tracked. Job snapshots and
  logs stay in `work/n214/jobs`.
- **Deadline.** Record ready by 2026-11-27 18:00 SGT; the abstract is due
  2026-12-01. Prefer a fully verified 64-draw arm; if blocked, comment on 214.

## Commands

```sh
W=work/n214/work
M=models/DeepSeek-Prover-V2-7B
python3 -m leansignal.studies.noncot_test freeze --work $W # before any generation
python3 -m leansignal.harness.submit --job-dir work/n214/jobs/noncot-1 \
  --module leansignal.studies.noncot_test --hours 2 -- generate --work $W --arm noncot \
  --model-key deepseek --model $M --max-seconds 6000 # login-1
ssh login-2
python3 -m leansignal.harness.lean stage --record work/leansignal-verify/214/lean-cache.json
systemd-run --user --unit=ls214-verify --same-dir python3 -m leansignal.studies.noncot_test verify \
  --work $W --project <project> --workers 3 --batch 200
python3 -m leansignal.studies.noncot_test analyse --work $W \
  --out experiments/214-noncot-heldout/analysis.json # once
```

## Freeze contents

[freeze.json](freeze.json) pins the script hashes (this wrapper and every reused
module), the test bank (`bank.json`, `protocol.json`, manifests of `gen/test`
and `verify/test`), F1's read-only rows (sample, boundary, U verdicts, text-free
blocks, `analysis.json`), the 159-name theorem list with its hash and strata,
the held-out argument with its sources, the prompt provenance, the 016 policy
constants, the replay/reading constants, the model path, the compute caps and
the exact commands. `analyse` rechecks every one of them before it runs.
