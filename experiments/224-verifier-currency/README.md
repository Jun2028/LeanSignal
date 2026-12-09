**The sealed-bank gain does not survive a matched verifier budget. Re-priced at 16 Lean checks
instead of 16 fresh-token equivalents, F1's U − Fresh on the sealed ProofNet# test bank falls from
+2.93 pp (95% +0.49 to +5.71) to +0.88 pp (−0.67 to +2.59), missing the +1.0 pp / lower > 0 bar
that the sealed token reading met; pooled over the two Goedel banks it falls from +1.36 pp
(−0.27 to +2.97) to −0.33 pp (−1.72 to +0.98), and at 8 checks it is already −1.77 pp (−3.04 to
−0.48). At equal generated tokens re-formalisation reaches the same early success with 0.67–0.77x
the tokens but 1.52–1.85x the Lean checks; at equal checks it spends 0.48–0.58x the tokens for
1.04–1.17x the CPU. Which policy is cheaper depends on which resource binds.**

# Experiment 224 (C): the verifier currency of F1's re-formalisation gain

- **Question.** F1 (176) read U − Fresh in generated tokens: +2.93 pp on the sealed ProofNet# test
  bank at the 0.3 prefix charge. Does the gain survive when both arms get the same number of Lean
  checks, or the same measured Lean CPU? (Record 224; related 176, 215, 240.)
- **Status.** Done, **revision 2** (2026-11-24). Frozen before the run
  ([PLAN.md](PLAN.md), [freeze.json](freeze.json)); one analysis ([currency.json](currency.json));
  log in dev_log.md. Revision 2 repairs two implementation defects found by an
  independent verifier; the frozen question, primary, bars and reading are unchanged.
- **What is new.** 215 re-priced the records as *rates per solved theorem* and marked a true
  budget-matched replay non-recomputable; the bank runs' `verify/` rows carry per-attempt
  `cpu_seconds` and `kind`, and the draw order is F1's seeded replay, so the replay is
  recomputable. This runs it under three currencies with every other moving part fixed.

## What ran

- **Arms and replay.** Fresh, R and U with **F1's exact draw stream**
  (`reformalise_f1.sequences`, including the U4/C draws that advance the RNG between orderings);
  `seed_of("f1-replay", bank, theorem)`, 200 orderings per theorem; the walk stops at the first
  item that would exceed the budget; score = share of orderings solved.
- **Data.** The three test banks of F1: Goedel miniF2F-test (244), Goedel ProofNet# test (156,
  sealed) and DeepSeek miniF2F-test (244) — the banks' own `gen/test` and `verify/test` rows plus
  F1's text-free reduced block rows. Inputs are hash-pinned in `freeze.json` (1,288 bank files and
  four block files).
- **Currencies.** `tokens`: generated + 0.3 × prefix tokens, budget 16 × mean attempt tokens
  (F1's rule; charge 0 as the join control). `calls`: one per candidate whose compile actually
  ran (`kind` in `verified`/`lean_error`/`cpu_limit`/`silence`), else 0; budget 4, 8, 16. `cpu`:
  measured compile `cpu_seconds` per candidate; a no-code row costs 0; budget 16 × the theorem's
  mean fresh-attempt CPU. A checkable row with no measured CPU (a cache hit: 52 sealed blocks, 97
  Goedel miniF2F, 36 DeepSeek) is priced at the bank population mean; the counts are in
  `coverage`.
- **Revision 2.** A block row's `kind` was not carried, so truncated blocks were charged a call
  and CPU for a compile that never ran; the replay also skipped F1's U4/C draws, so every ordering
  after the first diverged. Both are fixed; the `reproduction_gate` now asserts F1's five published
  held-out totals to < 1e-6 theorem **before any output is written**, and all five pass exactly
  (delta 0.0).
- **Intervals.** Theorem-clustered paired bootstrap, 2,000 replicates, 95% percentile, stratified
  by bank; a currency-specific seed (so the control interval is not F1's published one; point
  totals are compared below).
- Post hoc and descriptive. F1 already opened the sealed verdicts; nothing here is confirmatory.

## Result: U − Fresh, pp of theorems (95% interval)

| currency, budget | sealed ProofNet# test (156) | pooled Goedel (400) | Goedel miniF2F-test (244) | DeepSeek miniF2F-test (244) |
| --- | --- | --- | --- | --- |
| tokens, 16 equivalents, charge 0.3 | **+2.93 (+0.49, +5.71)** | +1.36 (−0.27, +2.97) | +0.35 (−1.70, +2.49) | +1.02 (−0.84, +2.98) |
| tokens, 16 equivalents, charge 0 | +3.93 (+1.07, +7.20) | +2.21 (+0.42, +4.09) | +1.11 (−1.09, +3.57) | +1.57 (−0.34, +3.63) |
| **calls, 16** | **+0.88 (−0.67, +2.59)** | **−0.33 (−1.72, +0.98)** | −1.10 (−3.03, +0.78) | −0.14 (−1.97, +1.66) |
| calls, 8 | −0.88 (−2.71, +0.76) | −1.77 (−3.04, −0.48) | −2.33 (−4.20, −0.54) | −0.79 (−2.44, +0.78) |
| calls, 4 | −0.94 (−2.20, +0.25) | −1.97 (−2.88, −1.04) | −2.63 (−3.97, −1.26) | −1.76 (−3.08, −0.44) |
| Lean CPU, 16 fresh-attempt CPU | +0.59 (−1.10, +2.34) | −0.71 (−2.09, +0.65) | −1.54 (−3.65, +0.27) | −0.49 (−2.46, +1.51) |

**Frozen reading.** Sealed bank, U − Fresh at 16 kernel calls, against F1's numeric CONFIRMED
bar (+1.0 pp, lower bound > 0): **DOES NOT SURVIVE** (+0.88, lower −0.67). The sealed token
reading met that same numeric bar (+2.93, lower +0.49 here; F1's lower was +0.73); F1's overall
verdict was PARTIAL only because its *pooled* reading did not. On the pooled Goedel population
the token reading (+1.36, interval crossing 0) becomes −0.33 and, at 8 checks, −1.77 with an
interval below 0.

### The same budget, two different bills

Mean spend per theorem up to the first success (the budget cap if unsolved), at 16 calls:

| bank | policy | generated tokens | Lean checks | Lean CPU-s |
| --- | --- | ---: | ---: | ---: |
| sealed ProofNet# test | Fresh | 161,808 | 11.5 | 72.0 |
| sealed ProofNet# test | U | 86,764 | 13.5 | 84.3 |
| Goedel miniF2F-test | Fresh | 49,293 | 4.1 | 96.9 |
| Goedel miniF2F-test | U | 28,672 | 4.6 | 104.3 |

The sealed point gain at 16 calls (+1.375 theorems) costs 1.17x the Lean checks and CPU, for 0.54x
the tokens. At the equal-token budget the same U arm needs 1.85x the checks and 1.84x
the CPU for 0.77x the tokens on this bank (1.52–1.55x checks and 1.59–1.65x CPU on the two
miniF2F-test banks). The CPU column is measured compile time.

### Secondary contrasts

- **R − Fresh, at 16 calls:** sealed +0.43 (−1.29, +2.35), pooled −0.79 (−2.26, +0.58).
- **U − R, at 16 calls:** sealed +0.46 (+0.01, +1.00), pooled +0.46 (+0.19, +0.77). At equal
  calls the failed attempt's own blocks carry a small nominal edge over a random own attempt's —
  not the token-currency R − U ≈ 0 of F1 (176, −0.01 pp); the two contrasts price different
  budgets, and the edge here is 0.7 theorem on the sealed bank.
- **Reproduction gate:** F1's published totals are reproduced exactly — sealed U/R at 16|0
  (36.125 / 35.975) and 16|0.3 (34.575 / 34.21), Goedel miniF2F U at 16|0.3 (199.855); all
  `reproduction` deltas 0.0. Revision 1's 0.13 / 0.31-theorem residual was the missing U4/C
  draws, not a text-free-row artefact.

## What this says, and what it does not

- **Says.** F1's held-out gain is priced in generated tokens. Matched on the resource that the
  Lean loop is usually short of — verifier calls — the sealed-bank gain is within 0.9 pp of zero
  and the pooled gain is negative. The paper's sentence must be currency-qualified, not just
  "re-formalisation beats fresh sampling".
- **Does not say** that Fresh dominates: at 16 calls U spends about half the tokens, so a
  deployment must price a kernel call against tokens and read the crossing from `spend` (Q 240).
- **Does not run** call budgets above 16 (the banks have 16 attempts) or measure the queue.
- **Does not carry** the zero-price CPU sensitivity the PLAN's *Missing CPU* bullet promises: the
  52/97/36 code rows without a measured CPU are priced at the bank mean, and revision 2 has not
  recomputed the dropped-check variant, so the row is absent rather than implied (PLAN amendment
  item 3).

## Compute

CPU only; login node; Python 3.9.25 + numpy 1.23.5; no GPU, no Lean, no API, no new generation.
- **Revision 2 recorded run:** 6 min 51.2 s wall, 22.4 CPU-s user + 1.8 s sys, peak RSS 1.02 GiB,
  5% of one core over the wall time (the shared login node descheduled it). The run is
  deterministic: a second invocation produced a byte-identical `currency.json`.
- Revision 1 recorded run: 2 min 26 s wall, 19.4 CPU-s user + 1.0 s sys, peak RSS 1.02 GiB
  (1,288 JSONL files, ~200 MB read). Three earlier revision-1 invocations crashed before writing
  anything; they are in the dev log and counted there.
- Output: `currency.json`, 26,012 bytes; nothing else retained.

## Reproduce

```
python3 experiments/224-verifier-currency/currency.py run --out experiments/224-verifier-currency/currency.json
python3 experiments/224-verifier-currency/currency.py self-test
```

The self-test checks the three cost functions, the "no code, no call" rule, and that this replay
consumes exactly F1's draws. The run refuses to write output unless the reproduction gate passes.
