# 357: whose read orders the checks? A base model's prompt state recovers most of the allocation gain

**At 355's deployed unit, an untrained Qwen3-8B reading the identical prompt orders the Lean
checks almost as well as the prover's own hidden state: it recovers +30.11 of the prover score's
+34.11 solved theorems (88% of the gain) at 122 checks per bank, and it still adds +9.00 solved
theorems over a free prompt-length order (95% +2.00 to +16.02). The prover's unique part over the
base read is +4.00 solved (-1.00 to +10.00), not detected at 244 theorems. The free length order
alone gets 21.11 (+13.04 to +27.19).** So the allocation gain is mostly a read of the problem that
does not require prover training, but a model's read does add over length: the gain is not only
the statement's length. This is the policy-level version of 051's base control (Qwen3-8B's
never-vs-solvable AUROC 0.912 against the prover's 0.920 on this bank).

Descriptive follow-up to 355/356 on a bank they already opened; no new sealed confirmation and
no frozen claim moves. Pre-registered in [PLAN.md](PLAN.md) and frozen before the committed read
([freeze.json](freeze.json)). The gate passed: the replayed **PROVER - RR** equals 355's Goedel
`A8`, 34.11, before any base-model number is written.

## Question

The submission's positive policy sentence is the deployed allocation read: ordering theorems by
the pre-attempt hidden-state score and checking the first attempt solves 220 of 488 at 122 Lean
checks per bank, against 148.6 for the plain loop. 356 showed a free prompt-length order gets
65% of that gain pooled. The next question is attribution: **is the score's gain a prover-specific
read, or a statement read that any model recovers?** 051 showed the same prompt's never-vs-solvable
AUROC is nearly equal for Qwen3-8B (0.912) and the prover (0.920). This record asks whether that
equality survives at the unit the loop actually decides on.

## Design (fixed by 355; nothing new is loaded or generated)

- **Population.** Goedel-ProVer-V2-8B, sealed miniF2F-test, 244 theorems, the first eight
  generations, sample id 0 checked once for each checked theorem, `b = 0.5` (122 checks), the 200
  seeded round-robin orders of 236/355. Loaded attempts are 144's population.
- **PROVER.** 268's transfer score: Goedel's prompt state (`prompt_last`, layer 27), 236's
  stage-1 pipeline (PCA 32, L2 logistic, C = 1) fitted on the valid bank's fractional pass rates,
  applied to the sealed bank. The reference cell and the gate.
- **BASE.** The same pipeline and the same valid-bank labels on **Qwen3-8B's** prompt state for the
  identical Goedel-rendered prompt (086's files; no prover training). Same transfer direction.
- **LEN.** Ascending `prompt_chars`, the parameter-free statement-length order of 356.
- **Contrasts.** Each `RANK - RR`; `BASE - PROVER`, `BASE - LEN`, `LEN - PROVER`; the full budget
  sweep is reported, not selected on. Intervals are theorem-clustered paired bootstraps (2,000
  replicates), recomputing every order on the resampled theorems.

## Result at the primary budget (b = 0.5, 122 checks, solved of 244)

| policy | solved | RANK - RR (95%) | AUROC never vs solvable | Spearman with pass rate |
| --- | ---: | --- | ---: | ---: |
| `PROVER` (the prover's state) | 112 | **+34.11** (28.13, 39.75) | 0.920 (0.878, 0.951) | 0.847 |
| `BASE` (Qwen3-8B, same prompt) | 108 | **+30.11** (22.98, 35.80) | 0.912 (0.866, 0.948) | 0.749 |
| `LEN` (ascending prompt length) | 99 | **+21.11** (13.04, 27.19) | 0.734 (0.650, 0.813) | 0.516 |

| paired contrast | point | 95% | 80% MDE |
| --- | ---: | --- | ---: |
| `BASE - PROVER` (what prover training adds) | **-4.00** | -10.00, +1.00 | 8.5 |
| `BASE - LEN` (what a base read adds over length) | **+9.00** | **+2.00, +16.02** | 10.6 |
| `LEN - PROVER` (what the prover adds over length) | **-13.00** | -21.00, -7.00 | 10.4 |

The base read reproduces **88.3%** of the prover-score gain (ratio of points; the paired
`BASE - PROVER` interval is the uncertainty that matters). Across the budget sweep the ordering is
stable: at `b = 0.25` the three gains are 21.16 / 19.16 / 13.16, at `b = 0.75` 24.45 / 25.45 /
11.45; `BASE - PROVER` stays inside a noise band (-2.00 to +1.00 across those budgets) while
`BASE - LEN` grows from +6.00 to +14.00.

## Reading

- **The allocation gain is mostly not the prover's.** A model with no proving training recovers
  88% of it from the same prompt, and its never-vs-solvable ranking is within 0.008 AUROC of the
  prover's. That supports the submission's thesis at the decision unit: the odds are a property of
  the problem, readable by an untrained reader.
- **But a free length order is not enough.** The base read adds +9.00 solved over ascending prompt
  length, resolved at this power, and beats it at every budget read. Of the prover's +13.00 over
  length, the base recovers +9.00; the remaining +4.00 is not detected. So "79% of the gain is
  length" is true of the *check budget*, and not the end of the story: a model's read of the
  statement is a real, separable improvement over length.
- **The prover's own state is not detectably better than a base read** at 244 theorems. This is not
  a claim that it is worthless: the interval allows a prover advantage as large as +10.0 solved
  (29% of its gain), and the point estimate is a 4-theorem deficit. What the record rules in is the
  reading "the signal is a fine-tuned prover's self-knowledge"; what it leaves open is how much of
  the remaining +4 is real.

## What it cannot say

- **One bank, one base model.** Only Goedel miniF2F-test is read; no Qwen prompt states exist for
  the DeepSeek template, so the second bank is out of scope.
- **"Untrained" means no prover training.** Qwen3-8B may share pretraining data with the prover,
  and the same statements are in its corpus; the result is about the *read*, not about
  contamination-free generalisation.
- **Checks only.** The unit is the check budget at the first attempt with eight saved generations;
  no generation or Lean CPU is priced and this is not an end-to-end loop.
- **Descriptive.** Both banks were opened by 355/356/268; no number here is a new sealed
  confirmation. The talk and paper must say "descriptive" if they use one.
- **A statement-text reader is a different free control**, measured at this unit in 358 (87.4%
  of the two-bank allocation gain, with the learned score +9 over it). The base read is
  model-internal, not text-only.

## Files

- Module: `leansignal/analysis/base_allocation.py`, self-test registered in
  `tests/test_self_tests.py`.
- [PLAN.md](PLAN.md): pre-registration; [freeze.json](freeze.json): module, plan, helpers, bank
  manifests and the base-model feature hashes; [analysis.json](analysis.json): the read.
- dev_log.md: runs, including the first read's summary-print failure and the
  re-freeze.

## Compute

CPU only; no GPU, Lean, API, generation or model call; model input/output tokens: none used. The
committed read: **73.1 s wall, 79.9 s CPU, 148 MB peak RSS**, one login-node process, banks warm.
Storage: `analysis.json` 35 kB, `freeze.json` 2 kB in Git; the sealed banks are read in place and
not copied.
