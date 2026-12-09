# Experiment 224 (C): the verifier currency of F1's re-formalisation gain

Status: **frozen** by the commit that adds this file and `freeze.json`, before the analysis is
run. Record 224, related to 176 and 215. The replay, arms, seeds, orderings and bootstrap
are F1's (176); the only change is the budget currency and the per-candidate price.

## Question

Does F1's held-out re-formalisation gain survive when Fresh and U get the same verifier budget?

F1 read U − Fresh at **16 fresh-sample token equivalents** and a 0.3 prefix charge: +2.93 pp on
the sealed ProofNet# test bank (95% +0.73 to +5.65), the bank that carried the PARTIAL verdict.
A re-formalised block is about a quarter of a fresh attempt in generated tokens but is a separate
Lean check, so at equal tokens U performs about 1.7x the kernel calls. 215 re-priced the records
as aggregate rates per solved theorem (U = 1.58x Lean CPU per solved theorem on the sealed bank)
and marked a true budget-matched replay non-recomputable from its own inputs. It is recomputable
from the bank runs' `verify/` rows: they carry per-attempt `cpu_seconds` and `kind`, and the draw
order is the seeded F1 replay.

## What was read before this plan

- F1's `PLAN.md`, `README.md`, `freeze.json`, `analysis.json`, `sample-counts.json` and reduced
  block rows; 215's evidence pack and README (the `not_recomputable` entry).
- The three banks' `gen/test` and `verify/test` rows (statements, attempt verdicts, kinds and
  compile CPU) to check the join; their counts only, not any new outcome contrast.
- **No new label.** F1 read the sealed ProofNet# test verdicts already; this record re-uses them
  post hoc and is descriptive only. It changes no confirmatory claim.

## Data (sha256 in `freeze.json`)

| bank key | prover | bank run | split | theorems |
| --- | --- | --- | --- | ---: |
| `goedel-proofnet-test` | Goedel-Prover-V2-8B | `145-proofnet-test` | test, **sealed** | 156 |
| `goedel-minif2f-test` | Goedel-Prover-V2-8B | `002-rollouts-v2-20261114` | test, read before | 244 |
| `deepseek-minif2f-test` | DeepSeek-Prover-V2-7B | `054-second-prover-test-20261114` | test, read before | 244 |

- The attempt rows are the banks' own 16 attempts per theorem (`gen/test`, `verify/test`).
- The four U blocks per in-scope attempt are F1's reduced rows
  (`work/f1/blocks/blocks-*.jsonl`), which keep generated tokens, prefix tokens,
  pass, compile CPU and finish reason but no text.
- Goedel pooled = the first two banks (400 theorems), F1's pooled population.

## Replay (F1's, unchanged)

- `seed_of("f1-replay", bank, theorem)` per theorem, 200 orderings; policies Fresh, R and U are
  F1's `sequences`: Fresh walks the 16 attempts; after a failed in-scope attempt a two-to-four
  block slot opens whose blocks are drawn from a seeded permutation of the theorem's in-scope
  attempts (U) or from the failed attempt itself (R). Blocks inside a slot are permuted.
- Per theorem and ordering the walk stops at the **first item that would exceed the budget** and
  scores 1 iff a passing item was reached. Score = mean over the 200 orderings.
- Interval: theorem-clustered paired bootstrap, 2,000 replicates, 95% percentile, stratified by
  bank; seeds `seed_of("currency-boot", label, currency, budget, arm_a, arm_b)`.

## Currencies and budgets

| currency | item cost | budget |
| --- | --- | --- |
| `tokens` | generated tokens + charge × prefix tokens (F1's rule) | 16 × the theorem's mean attempt output tokens |
| `calls` | 1 if the candidate produced a checkable block (`kind != truncated`), else 0 | 4, 8, 16 Lean checks |
| `cpu` | the candidate's measured compile `cpu_seconds` | 16 × the theorem's mean fresh-attempt CPU (its 16-attempt sum / 16) |

- **Missing CPU**: a checkable row without a measured CPU (a cache hit) is priced at the bank
  population mean of recorded CPU in its population (fresh attempts or blocks). Counts are
  reported; the zero-price alternative is a sensitivity in `currency.json`.
- **Truncated rows** produced no closed block and cost no Lean check and no CPU; their generated
  tokens are still counted in the spend columns.
- **Token control**: charge 0.0 and charge 0.3 are both run. Charge 0 must reproduce F1's
  published totals exactly (a pass/fail join check); charge 0.3 is the reproduction of the
  headline.
- `spend` records, for every budget, the mean generated tokens, Lean checks and Lean CPU the
  policy spends per theorem. It makes the exchange rate visible: a policy can buy solved theorems
  with either resource.

## Contrasts and the frozen reading

- Every contrast is U − Fresh (primary), R − Fresh and U − R, on six configurations: the four
  labels (pooled Goedel, sealed ProofNet# test, Goedel miniF2F-test, DeepSeek miniF2F-test) × the
  six currency/budget points. All are reported.
- **Primary: sealed ProofNet# test, U − Fresh at 16 kernel calls**, against F1's own CONFIRMED
  bar. `SURVIVES` iff the point estimate is ≥ +1.0 pp and the 95% lower bound is > 0; otherwise
  `DOES NOT SURVIVE`. The token-currency value at charge 0.3 (+2.93, lower +0.73) is the control
  that shows the bar is the one F1 met.
- This is post hoc and descriptive. No other label is attached, and no threshold is tuned.

## What this cannot say

- It is not a joint-cost optimum: the three currencies are reported side by side, not combined
  into one price. A deployment that values a kernel call at some number of generated tokens must
  pick the crossing itself from the spend columns.
- The banks hold 16 attempts per theorem; a call budget of 16 lets Fresh reach all of its attempts
  but lets U reach only part of its pool. Budgets above 16 calls would compare U with a Fresh arm
  that does not have 32 attempts, so they are not run.
- The call count is the policy's verifier load (one check per checkable candidate), not a
  measured wall-clock queue cost; the CPU column is the measured compile time and is the better
  seconds proxy.
- No generation, no Lean compile and no label read happens in this record. CPU only.

## Compute

CPU only, login node, system Python 3.9 + numpy 1.23.5: no GPU, no Lean, no API. Wall and CPU
time are recorded in the README after the run. Storage: `currency.json` (text, under 1 MiB).

## One command

```
python3 experiments/224-verifier-currency/currency.py run --out experiments/224-verifier-currency/currency.json
```

## Amendment 2026-11-24 — revision 2

An independent verifier re-derived every contrast from the raw rows and found two **implementation**
defects in `currency.py`; the design is unchanged.

1. `load_blocks` did not carry a block row's `kind`, so `checkable('stop', finish_reason)` was
   always true: 132 sealed and 48 Goedel-miniF2F truncated blocks (plus 44 DeepSeek
   `search_tactic` blocks and 29 fresh DeepSeek no-code rows) paid a Lean call and CPU for a
   compile that never ran. The plan's rule is "one call per candidate that produced a checkable
   block"; a no-code row is not one. Revision 2 carries `kind` and pays a call/CPU only for the
   four kinds that log a real compile (`verified`, `lean_error`, `cpu_limit`, `silence`).
2. `sequences` advanced the RNG only through Fresh/R/U. F1's `reformalise_f1.sequences` also
   draws the U4 and C arms, so every ordering after the first used different permutations. That is
   the +2.98-vs-+2.93 control gap and the 0.13/0.31-theorem residual reported in revision 1.
   Revision 2 consumes F1's exact draw stream; the extra draws are unused but advance the RNG.
3. The **Missing CPU** bullet above promised a zero-price CPU sensitivity in `currency.json`.
   Neither revision wrote one. Revision 2 does not add it either: the record states the gap here,
   and the README's "does not carry" bullet repeats it, rather than implying the row exists. The
   verifier checked the choice in revision 1 (missing-CPU rows priced at mean, then 0, then
   dropped) and no interval changed sign; revision 2 keeps the mean imputation and has **not**
   recomputed that row, so no exact zero-price number is claimed.

The frozen question, arms, currencies, budgets, bootstrap and reading are unchanged. A new hard
`reproduction_gate` asserts F1's five published held-out totals to < 1e-6 theorem before any
output; it passes with delta 0.0. The primary reading does not change: sealed at 16 calls is
+0.88 pp (−0.67, +2.59), below the +1.0/lower > 0 bar → DOES NOT SURVIVE.
