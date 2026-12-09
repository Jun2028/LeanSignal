# 351: is the pool's agreement signal about the proof, or about the sampler?

**The primary direction is UNRESOLVED under its pre-registered rule; the replication is
PROOF-LEVEL.** Ranking one model's attempts by how much their proof text agrees with a **different
model's** attempts of the same theorem ranks them above chance in both directions — within-theorem
AUROC **0.561** (95% 0.510-0.610) on the Goedel bank against a DeepSeek reference pool, and **0.648**
(0.601-0.695) on the DeepSeek bank against a Goedel reference pool, against **0.623** and **0.669**
for each model's own siblings. The pool signal is therefore **not specific to one sampler's idiom**.
It is weaker than the same-model pool in the direction whose reference pool is weaker (paired
difference **−0.062**, 95% **−0.107 to −0.014**; the pre-registered equivalence margin was −0.10 and
is missed by 0.007), and essentially equal where the reference pool is stronger (−0.021, −0.066 to
+0.026). The signal's strength tracks the reference pool's strength.

- **Question.** Every pool in 340/344/347 is **single-model**, so agreement may measure how
  canonical the proof is (then any competent prover's attempts can serve as reference) or one
  sampler's idiom consistency (then it would not transfer across families). This read separates them
  on the two sealed banks holding **the same 244 theorems** from two model families.
- **Plan and freeze.** [PLAN.md](PLAN.md) frozen before the first score; [freeze.json](freeze.json)
  pins the module (`56348d5e…`), the plan, both banks' `bank.json` and `protocol.json`, and a digest
  over all 976 `gen/test` and `verify/test` files. One read; no re-read, no subgroup selection.
- **Population.** 340's population, unchanged: loaded attempt = `finish_reason == "stop"`, code
  restorable through `full_code`, sha256 equal to the verifier row's `code_sha256`; mixed theorem = at
  least one pass and one failure among its loaded attempts. Goedel bank (`002-rollouts-v2-20261114`):
  3,813 loaded attempts, 244 theorems, **121 mixed**. DeepSeek bank (`054-second-prover-test-20261114`):
  3,875 loaded attempts, 244 theorems, **94 mixed**.
- **Signals.** `within` is 340's `text5`: mean Jaccard of an attempt's 5-word shingle set with each
  sibling of its own pool; `cross` against every attempt of the other model's pool; `pooled` against
  both. All three are **label-free**.

## Frozen result

Goedel direction: 121 mixed Goedel theorems ranked against the DeepSeek pools (4,682 pass/fail pairs).

| score | within-theorem AUROC (95%) | solved / expected | gain (95%) | mean score |
| --- | --- | ---: | --- | ---: |
| `within` (340's text5) | **0.623** (0.574-0.670) | 80 / 73.5 | +5.33 pp (−1.66, +12.08) | 0.157 |
| `cross` (other model's pool) | **0.561** (0.510-0.610) | 78 / 73.5 | +3.68 pp (−2.76, +9.84) | 0.142 |
| `pooled` (both pools) | 0.607 (0.559-0.654) | 84 / 73.5 | +8.64 pp (+2.35, +14.85) | 0.149 |

Paired on the same theorems: `cross − within` AUROC **−0.062** (−0.107, −0.014); `pooled − within`
**−0.016** (−0.047, +0.016); policy `cross − within` −1.65 pp (−9.09, +5.79), `pooled − within`
+3.31 pp (−2.48, +9.09). The reference (DeepSeek) pools solve 54.2% of their own attempts.

DeepSeek direction: 94 mixed DeepSeek theorems ranked against the Goedel pools (3,654 pairs), a replication under the same pre-registered rule.

| score | within-theorem AUROC (95%) | solved / expected | gain (95%) | mean score |
| --- | --- | ---: | --- | ---: |
| `within` | **0.669** (0.620-0.718) | 67 / 57.0 | +10.67 pp (+3.81, +17.21) | 0.194 |
| `cross` (other model's pool) | **0.648** (0.601-0.695) | 62 / 57.0 | +5.35 pp (−2.17, +13.09) | 0.148 |
| `pooled` (both pools) | 0.667 (0.621-0.715) | 67 / 57.0 | +10.67 pp (+3.83, +17.36) | 0.170 |

Paired: `cross − within` **−0.021** (−0.066, +0.026); `pooled − within` −0.002 (−0.024, +0.020); policy `cross − within` −5.32 pp (−14.89, +4.26), `pooled − within` 0.00 pp (−7.45, +7.47). The reference (Goedel) pools solve 69.2% of their own attempts.

Verdict under the pre-registered rule (`cross` AUROC ≥ 0.60 with 95% lower > 0.55; paired `cross − within` 95% lower > −0.10):

| direction | P1 cross ranks | P2 transfers | verdict |
| --- | --- | --- | --- |
| Goedel (primary) | no (0.561, lower 0.510) | no (−0.107 vs margin −0.10) | **UNRESOLVED** |
| DeepSeek (replication) | yes (0.648, lower 0.601) | yes (−0.066) | **PROOF-LEVEL** |

The smallest detectable paired difference at 80% is 0.030 AUROC in both directions, so the primary direction detects a gap of −0.062 but cannot place it firmly inside the equivalence margin.

**Clean-subset sensitivity (pre-declared, not a new primary).** On the 72 sealed test theorems with no public near-duplicate (131): Goedel direction, 30 mixed clean theorems, `cross` **0.562** (0.452-0.676) against `within` 0.647, difference −0.085 (−0.203, +0.024); DeepSeek direction, 21 mixed clean theorems, `cross` **0.622** (0.543-0.697) against `within` 0.690, difference −0.069 (−0.190, +0.060). No sign the cross-model signal is driven by duplicated statements, though the subgroups are too small to decide it.

**Validity check.** The `within` column reproduces 340 exactly: 0.623 and 80 of 73.5, and 0.669 and 67 of 57.0. Intervals differ only in the third decimal: 4,000 bootstrap replicates, seed 351 here (2,000, seed 340 there).

## What it means

- **The pool signal is a property of the proof, not of one sampler.** Both directions rank attempts above chance when every reference proof came from the other model family, so "the pool is legible" does not depend on the pool being drawn from the same prover.
- **Its strength tracks the reference pool, not the target model.** The same-model statistic is 0.623/0.669; but the *cross-model* statistic loses 0.062 where the reference pools solve 54% of their attempts and 0.021 where they solve 69%. Target hardness is equal (uniform-pick pass rate 0.607 and 0.606), so the difference is on the reference side.
- **Pooling two models does not hurt, and may help the policy read (descriptive).** `pooled` equals the within-model score on DeepSeek (0.667 vs 0.669; 67 solved both) and is higher on Goedel (0.607 vs 0.623 AUROC but **84 vs 80** solved). The increment over `within` is not resolved (+3.31 pp, −2.48 to +9.09; MDE ≈ 5.9 pp), a direction for a pre-registered test, not a result.

## Open puzzle

Both directions are above chance, so "sampler idiom" is not the whole story, but the reference pool's *quality* matters. Two candidates remain unseparated: more passing attempts means a better target to agree with, or a stronger prover's proofs are more canonical. Separating them needs a third prover or a degraded reference pool, pre-registered. A labelled variant scoring only the reference pool's *verified* attempts would price bad references, but uses a verdict the label-free rule does not have.

### Post-hoc descriptive (not pre-registered; changes no verdict)

`posthoc.py` (output `posthoc.json`) reads the same banks after the frozen read. Mean proof-body tokens 605 (Goedel ranked) vs 387 (DeepSeek ranked); mean `within` consensus 0.158 vs 0.194; mean `cross` agreement 0.142 vs 0.148; reference pools solve 54.2% vs 69.2%; corr(per-theorem `cross` AUROC, reference solved share) **0.434** (0.274-0.581) vs 0.191 (−0.029, 0.402).

Within the Goedel direction, theorems whose reference pools solve more of their own attempts are the ones where the cross-model score ranks better; the DeepSeek direction has little reference-quality variance left (its interval includes zero), consistent with "weak references dilute the cross-model score", the first candidate above. The banks also differ in proof length and self-consistency, so canonicality is not excluded; the per-theorem AUROC is noisy (SD 0.28 and 0.23), making this a hypothesis for the next frozen design, not evidence.

## What it cannot say

- Two 7-8B provers, one benchmark family, a 16-sample pool; nothing about other families, larger models, benchmarks or pool sizes.
- A **descriptive re-analysis** of 340/344/347's already-read sealed banks: one statistic on the same population, not a new sealed confirmation.
- A positive cross-model read does not prove the canonicality mechanism; the clean-subset points are consistent with no contamination effect but too small to test it.
- It prices no check: one attempt, one check, exactly as 340; the fail path (350) and check-ordering prices (236/268/346) are elsewhere.
- The UNRESOLVED verdict is about this bar at this power, not evidence the channel is absent; the DeepSeek replication shows it present.

## Compute

CPU only; no GPU, Lean, API, generation or model call. The frozen read took **25.5 s wall** (50.7 s user, 0.9 s system) with a **150 MB** peak resident set, reading 976 generation/verifier files from the sealed bank trees (read-only, outside Git). The bootstrap is 4,000 theorem-clustered replicates per direction; no storage beyond the 12 KB `analysis.json`.

## Reproduce

```bash
python3 -m leansignal.analysis.cross_pool self-test
python3 -m leansignal.analysis.cross_pool freeze --out experiments/351-cross-pool/freeze.json
python3 -m leansignal.analysis.cross_pool analyse \
  --freeze experiments/351-cross-pool/freeze.json --out experiments/351-cross-pool/analysis.json
```

Module and plan hashes are checked before the read; the bank digest covers every `gen/test`/`verify/test` file it reads.
