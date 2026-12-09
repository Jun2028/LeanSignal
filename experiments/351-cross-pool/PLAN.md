# 351: is the pool's agreement signal about the proof, or about the sampler?

**Pre-registered 2026-11-25, frozen before the first cross-model score is computed.** One read; its
result is final.

## Why

340/344/347 established the pool signal: among the attempts of one theorem, keeping the attempt
whose proof text agrees most with its *siblings* solves more mixed theorems than a uniform pick
(within-theorem AUROC 0.623 on the Goedel sealed bank, 0.669 on the DeepSeek sealed bank, 0.621 on
the eight-sample Lean Workbook bank, 0.665 on ProofNet#). Every one of those pools is **single-model**:
sixteen samples from one prover.

Two explanations fit that evidence equally well:

1. **The proof.** A passing proof tends to be written the way the statement forces — the same
   Mathlib lemmas, the same tactic skeleton. Then agreement measures how canonical an attempt is,
   and any competent prover's attempts can serve as the reference pool.
2. **The sampler.** Sibling similarity measures one sampler's idiom consistency (its boilerplate,
   its argument style), which happens to correlate with correctness for that sampler. Then the
   signal would not transfer to a pool written by a different model family.

The current paper's claim ("the pool is legible") is consistent with both, and the third sealed bank
(Lean Workbook) does not discriminate between them because it is one prover. This read separates
them, using the two sealed miniF2F-test banks that contain **the same 244 theorems** from two
different model families (Goedel-ProVer-V2-8B and DeepSeek-ProVer-V2-7B). No new generation, no
Lean, no GPU: every number comes from proof texts and verifier verdicts that already exist.

## Population

The sealed miniF2F-test banks 340 read (`002-rollouts-v2-20261114` and
`054-second-prover-test-20261114`, split `test`); loaded attempt and mixed theorem exactly as 340
defines them. The intersection is 244 theorems. The target population of a direction is the theorems
whose **target** pool is mixed and whose **reference** pool has at least one loaded attempt.

| direction | ranked pool | reference pool | mixed targets |
| --- | --- | --- | ---: |
| Goedel | Goedel-ProVer-V2-8B | DeepSeek-ProVer-V2-7B | the read reports it |
| DeepSeek | DeepSeek-ProVer-V2-7B | Goedel-ProVer-V2-8B | the read reports it |

All bank and theorem counts are plumbing (the population), not outcomes; the module prints them
before any score is computed.

## Signals (all label-free, all within one theorem)

- **`within`**: 340's `text5` — mean Jaccard of the attempt's 5-word shingle set with each sibling
  of its **own** pool. The body starts after the theorem's `:= by`; the shared statement is excluded.
- **`cross`**: the same statistic against every attempt of the **other** model's pool, and nothing
  else. This is the new question: can a pool written by a different model family rank this model's
  attempts? It uses no verdicts: all reference attempts are used, passing or not.
- **`pooled`** (secondary): the same statistic against every attempt of both pools except the attempt
  itself (description of what sampling two models would buy).

## Reads and decision rule

- **AUROC**: within-theorem pass/fail pair AUROC, ties 1/2, pooled over theorems weighted by pair
  count, 95% theorem-clustered bootstrap (4,000 replicates, seed 351).
- **Policy**: for each mixed target theorem, keep the attempt with the highest score and count it
  solved if it passed; subtract the theorem's own pass rate (the expected solved count of a uniform
  pick). Reported as solved / expected and as a gain in pp with its theorem-clustered interval.
- **Paired contrast** (the discriminating read): `cross − within` on the *same* theorems, the same
  bootstrap weights for both AUROCs, so theorem difficulty and pair structure cancel.
- **P1 CROSS-RANKS**: on the Goedel direction, `cross` AUROC point ≥ **0.60** with 95% lower bound
  > **0.55** (the 340 bar).
- **P2 TRANSFERS**: on the Goedel direction, the paired `cross − within` AUROC 95% lower bound
  > **−0.10** (the paper's pre-declared equivalence margin): a cross-model pool is not materially
  worse than the same-model pool.
- **Verdict**: `PROOF-LEVEL` iff P1 and P2; `PARTIAL` iff P2 only; `UNRESOLVED` otherwise. The
  DeepSeek direction is a replication under the same rule and is reported separately; the two
  directions are never pooled.
- **Sensitivity (pre-declared)**: the same points on the 72 sealed test theorems with no public
  near-duplicate (131's `clean` set), because a memorised-template explanation would predict the
  cross-model signal to be contamination-driven. No new primary, no GO; a small-subgroup point
  cannot override P1/P2.
- Every null reports its smallest detectable effect (the 80% interval half-width of the same
  bootstrap), and "not detected" is never written as "absent".

## What it cannot say

- Two 7-8B provers, one benchmark family, 16 samples per theorem. Nothing about larger models,
  other benchmark families, or pools of other sizes.
- This is a re-analysis of sealed banks that 340/344/347 already read; it is **descriptive**, not
  a new sealed confirmation. It adds one statistic to the same population, not a new population.
- A cross-model positive does not prove the canonicality mechanism: the two banks share the same
  statements and both provers were trained on overlapping Lean corpora. It does show that the
  signal is not specific to one sampler's idiom, which is the operational claim the paper needs.
- It prices no check: the policy read keeps one attempt and spends one check, as 340 did; the
  fail path (350) and the check-ordering prices (236/268/346) are elsewhere.
- A cross-model null does not kill the within-model signal or agreement features elsewhere; it
  bounds the cross-model channel at this prover pair and pool size.

## Frozen files and commands

- Module: `leansignal/analysis/cross_pool.py` (self-test registered in `tests/test_self_tests.py`).
- Freeze: `freeze.json` — this module, this plan, both banks' `bank.json` and `protocol.json`, and a
  digest over every `gen/test` and `verify/test` file read.
- Read: `python3 -m leansignal.analysis.cross_pool analyse --freeze experiments/351-cross-pool/freeze.json --out experiments/351-cross-pool/analysis.json`
- Compute: CPU only; no GPU, Lean, API, generation or model call. Runs read-only against
  `data/`.
