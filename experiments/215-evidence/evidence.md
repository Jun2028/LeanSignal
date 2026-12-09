# Evidence pack S (215): signal ceilings and the Lean-CPU cost ledger

Every number comes from a merged record or a read-only reduced row file; nothing was re-run or tuned. Input paths and sha256s are in [evidence.json](evidence.json).

## Table 1. Signal ceilings, exactly as each record states them

| record | frozen rule | number | verdict |
| --- | --- | --- | --- |
| [006-early-abort](../006-early-abort/README.md) | gate needs H >= 0.30 and lower bound >= 0.15 | H(4096) = 0.080, theorem-clustered 95% interval 0.007 to 0.254 | **NO-GO** |
| [045-allocation-kill-test](../045-allocation-kill-test/README.md) | no M beats U and S on any of the four statistics with a Bonferroni-20 lower bound > 0 | best: prompt-only +0.7 theorems at 20%, 95% −4.5 to 5.0 | **KILL** |
| [051-test-confirmation](../051-test-confirmation/README.md) | C4 null (both upper 90% bounds < 0.60); B1 prompt AUROC lower bound > 0.75 | DeepConf 0.472, 90% 0.419-0.526; probe 0.465, 0.425-0.503; 77 mixed theorems; 0.920, 95% 0.881-0.952 | **Confirmed** |
| [107-deepseek-test](../107-deepseek-test/README.md) | C4 null (both upper 90% bounds < 0.60); B1 prompt (layer 23) lower bound > 0.75; Power rule (detection at AUROC 0.70 on test's own labels >= 0.80) | DeepConf 0.542, 90% 0.489-0.594; probe 0.532, 0.481-0.580; 58 mixed theorems, power 1.00; 0.933 (0.896-0.966) | **Replicated** |
| [130-within-reader-sealed](../130-within-reader-sealed/README.md) | inside the ±0.10 margin | 0.487 (90% 0.430-0.547) on 65 mixed theorems | **No useful signal** |
| [144-lemma-consensus](../144-lemma-consensus/README.md) | at or below the frozen kill line of 0.55 | On lemmas the automation portfolio does not close, it reaches 0.546 (0.532-0.559); 0.535 (95% 0.527-0.544) for proved vs not proved | **KILL** |
| [154-false-lemma-census](../154-false-lemma-census/README.md) | the significance claim is flagged if fewer than 3% of failed Goedel attempts contain a refuted `have` **and** the tokens after the first refuted `have` are under 3% of failed-attempt tokens | only 1.5% of failed attempts (1.1% instance-level) contain a "live" refuted `have`, and the tokens generated after it are 0.28% of failed-attempt tokens | **Few genuine false conjectures** |
| [160-splicing](../160-splicing/README.md) | frozen bar 24, kill line 10; bar 10, kill line 5 | solves 7 of 305 never-solved Goedel-Prover-V2-8B theorems; splice@8 solves 229.35 theorems against pass@16's 230 | **KILL** |
| [165-sketch-signal](../165-sketch-signal/README.md) | s1 is below 0.60 and its lower bound below 0.55 | whether the sketch type-checks (s1) has a within-theorem AUROC of 0.507 (95% 0.495-0.520) | **seventh ceiling** |
| [166-reformalise](../166-reformalise/README.md) | (a) Goedel ≥ +1.5 pp, lower bound > 0; (b) DeepSeek > 0, lower bound > 0; (c) charge 0.3 keeps at least half; (d) R ≥ U; (e) near-copies < 50% | +2.46 pp of theorems at 16 fresh-sample equivalents (95% +1.17 to +4.02; 9.8 of 398 theorems), and +1.82 pp when the prefix is charged at 0.3 | **Descriptive** |
| [176-f1-replication](../176-f1-replication/README.md) | CONFIRMED: charge 0.3 ≥ +1.0 pp; with 95% lower bound > 0; and positive in each bank at 0.3; PARTIAL: pooled charge-0 lower bound > 0 | the gain is +2.21 pp (95% +0.36 to +4.02) when the prefix is free; At the primary prefix charge of 0.3 it is +1.36 pp (−0.25 to +3.00); The sealed ProofNet# test bank, never read before, carries the result: +2.93 pp at charge 0.3 (+0.73 to +5.65); At full re-prefill (charge 1.0) the gain is gone (−0.31) | **PARTIAL** |
| [178-f2-cheap-candidates](../178-f2-cheap-candidates/README.md) | The best contrast is −0.71, below −0.5, but no upper bound is below 0; The best contrast is N − U at +3.00. | beats re-formalising the full reasoning (U) by +3.00 pp (95% +1.15 to +5.28); the cut arms trail U4 by −0.71 and −0.73 pp (intervals −2.0 to +0.5) | **CHEAP CANDIDATES / NOT RESOLVED** |
| [167-ledger-32b](../167-ledger-32b/README.md) | Inconclusive at 32B: DeepConf 90% interval 0.513-0.630 is not inside [0.40, 0.60]. Neither the null nor a boundary is claimed. | DeepConf's within-theorem AUROC at 4,096 tokens is 0.571 (90% 0.513-0.630, 33 mixed theorems) | **Inconclusive** |

**Charges 0 / 0.3 / 1.0** (U or R minus Fresh, pp, 95% interval, budget 16). 166 has no charge-1.0 run; 176 sealed is ProofNet# test; pooled is 400 theorems.

| record | contrast | charge 0 | charge 0.3 | charge 1.0 |
| --- | --- | --- | --- | --- |
| 166-reformalise | R − Fresh, Goedel pooled (398) | +2.46 (+1.17, +4.02) | +1.82 (+0.53, +3.33) | not run: 166 froze charges 0 / 0.1 / 0.3 |
| 176-f1-replication | U − Fresh, pooled (400) | +2.21 (+0.36, +4.02) | +1.36 (−0.25, +3.00) | −0.31 (−1.69, +1.05) |
| 176-f1-replication | U − Fresh, sealed ProofNet# test (156) | +3.93 (+1.23, +7.14) | +2.93 (+0.73, +5.65) | +0.98 (−0.77, +2.90) |

## Table 2. Cost ledger and the equal-Lean-budget reading

Record replay at 16 fresh-sample equivalents, prefix charge 0.3. Lean CPU-s price each reached candidate at the measured rate of its arm; `~` marks an estimated candidate count; U4 and c25 rows are in `evidence.json`.

| bank | policy | Lean candidates | generated tokens | CPU-s / candidate | solved | solved / 1,000 Lean CPU-s | GPU-s / solved |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| goedel-proofnet-test | Fresh | 2,097.8 | 25,242,092 | 5.03 | 30.00 | 2.8 | 1,581.9 |
| goedel-proofnet-test | U | 3,556.9 | 19,329,606 | 5.39 | 34.58 | 1.8 | 1,071.5 |
| goedel-proofnet-test | cut | 3,194.0 | 21,721,025 | 5.30 | 31.23 | 1.8 | 1,327.4 |
| goedel-minif2f-test | Fresh | 1,066.2 | 12,027,437 | 11.64 | 199.00 | 16.0 | 113.6 |
| goedel-minif2f-test | U | 1,572.2 | 9,153,933 | 13.81 | 199.86 | 9.2 | 88.1 |
| deepseek-minif2f-test | Fresh | 1,334.7 | 8,954,073 | 13.04 | 179.00 | 10.3 | 79.7 |
| deepseek-minif2f-test | U | 2,065.1 | 6,029,181 | 17.19 | 181.48 | 5.1 | 57.8 |
| goedel-minif2f | Fresh | 947.9 | 10,648,540 | 7.80 | 202.00 | 27.3 | 88.9 |
| goedel-minif2f | U~ | 1,447.8 | 7,558,028 | 10.55 | 206.83 | 13.5 | 61.1 |
| goedel-minif2f | cut~ | 1,125.1 | 9,472,190 | 9.95 | 203.00 | 18.1 | 78.4 |
| goedel-proofnet | Fresh | 2,085.7 | 26,136,330 | 6.02 | 28.00 | 2.2 | 1,629.6 |
| goedel-proofnet | U~ | 3,726.0 | 19,811,049 | 5.69 | 30.95 | 1.5 | 1,094.0 |
| goedel-proofnet | cut~ | 2,650.9 | 23,567,514 | 5.68 | 28.66 | 1.9 | 1,424.5 |
| deepseek-minif2f | Fresh | 1,098.6 | 6,241,525 | 10.89 | 193.00 | 16.1 | 46.6 |
| deepseek-minif2f | U~ | 1,708.7 | 4,307,808 | 13.87 | 194.03 | 8.2 | 31.5 |
| deepseek-minif2f | cut~ | 1,333.5 | 5,495,618 | 11.93 | 195.62 | 12.3 | 40.3 |
| deepseek-minif2f | N~ | 3,602.8 | 4,907,134 | 11.11 | 201.36 | 5.0 | 22.5 |

**Equal-Lean-budget reading.** Per 1,000 Lean CPU-s Fresh solves 1.53–2.02 times as many theorems as U (6 banks), 1.17–1.54 times as many as cut, and 3.21 times as many as N on the DeepSeek bank. The sealed ProofNet# test bank has no always-solved skip and reads 1.58 for U; the other banks’ Fresh mean includes skipped always-solved theorems, and pricing every skipped attempt at zero CPU still leaves the U ratio at 1.32–1.58. Per GPU-second U costs 0.67–0.77 times Fresh’s GPU-s per solved theorem, N 0.48. This is a re-pricing, not a re-run: a Lean-CPU-budget replay cannot be rebuilt from these inputs (`not_recomputable`); `sensitivity` keeps the single-rate bound for every `~` row.

## What cannot be recomputed, and why

- **A true equal-Lean-budget replay (re-running the draw order under a CPU budget):** the fresh attempts and the replay draw order are not in the reduced rows; only per-policy aggregates are.
- **Fresh Lean CPU-s per reached candidate:** fresh attempts are not in the rows; a bank-level mean over all 16 attempts is used.
- **The selection in Fresh Lean CPU-s:** the bank total covers all 16 attempts, including always-solved theorems the replay skips; the T/(T-skipped) bound is in every row's `cpu_basis`.
- **Fresh/new candidate counts in a 178 policy basket:** 178 stores a token split, not a count split; the single-rate price is kept as the other bound.
- **Per-policy GPU-seconds:** the rows have no GPU timestamps; these are the records' token-rate model, not a measurement.
- **Lean CPU-s of the U arm at charge 1.0:** 176 stored the candidate split only at charges 0 and 0.3.
- **The 32B ledger and the nine ceiling records:** their rows are not in this pack; their numbers are quoted record values, hash-pinned.
- **Rows without a recorded CPU (truncated or cached):** no compile, no CPU; they sit in the denominator at zero and are excluded from `compiled` (counts per arm in `evidence.json`).

## Reproduce

```
python3 experiments/215-evidence/build.py
```

CPU only; no GPU, no Lean. The build checks the 18 input sha256s and every quoted record sentence.
