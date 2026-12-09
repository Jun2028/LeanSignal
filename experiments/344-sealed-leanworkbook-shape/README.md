# 344: does the sealed pool-agreement signal replicate on Lean Workbook?

**It replicates, and the decision-value read is resolved at eight samples.** On the sealed half of
the 129 Lean Workbook bank (448 theorems x 8 samples, 85 mixed), keeping the attempt whose proof
text agrees most with its siblings ranks attempt success at AUROC **0.621** (95% 0.560-0.679) and
solves **52** of 85 mixed theorems against **44.3** expected from a uniform pick: **+9.0 pp, 95%
1.5-16.5**. This is the first sealed, non-miniF2F read of the fifth signal family; the bank's sealed
half entered neither 339's development read nor 340/340b's miniF2F reads.

- **Question (open question 2).** 340/340b measured text agreement only on sealed
  miniF2F-test. Is the pool signal a property of that benchmark family? This read runs the identical
  label-free feature and the identical two reads once on a different generator and distribution.
- **Plan and freeze.** [PLAN.md](PLAN.md) frozen before any verdict of this bank was joined to a
  feature; [freeze.json](freeze.json) pins the module, the plan, the three helper modules, the bank
  manifest/protocol and a digest over all 896 `gen/test` + `verify/test` files. One run; no re-read,
  no subgroup, no pooling with miniF2F, no tuning.
- **Population.** 129's Lean Workbook Plus sealed split: 3,453 loaded attempts of 3,584 (131 length
  stops skipped, the same rule as 340), 0 code-hash disagreements with the verifier rows; 85 mixed
  theorems. This is the bank and mixed count 130 reports, read there for the dormant reader; the
  text5 feature was not evaluated on it.
- **Definition.** `text5(a)` = mean Jaccard between the 5-word shingle set of attempt `a`'s proof
  body (after the theorem's `:= by`, statement excluded) and each sibling's. Label-free.

## Frozen result

| read | value | 95% interval | frozen verdict |
| --- | ---: | --- | --- |
| `text5` within-theorem AUROC (primary) | **0.621** | 0.560-0.679 (965 pairs) | **REPLICATES** |
| keep max-`text5`, solved / expected | **52 / 44.3** | +9.0 pp, 1.5-16.5 | **RESOLVED** (secondary) |

Secondaries on the same 85 theorems, descriptive:

| | `support` | `jacc` | `body` (shorter is better) |
| --- | ---: | ---: | ---: |
| AUROC | 0.550 | 0.567 | 0.569 |
| keep-the-best policy, solved / 44.3 | 41 | 46 | **31** |

The lemma-based statistics are near chance or weak, as on the sealed Goedel bank (`support` 0.506
there); the raw proof text carries the signal. Proof-body length ranks above chance (0.569, shorter
passes more often); the `policy()` helper keeps the **maximum** raw body value, i.e. the longest
attempt, which solves 31 of 85 against 44.3 expected, while the shortest solves 42 of 85 (-2.8 pp,
-12.2 to +6.4, unresolved). **Corrected 2026-11-25:** earlier versions called 31 the
"keep-the-shortest" number; see [348](../348-length-policy-correction/README.md). The
ranking-is-not-decision-value caution stands for the extreme against the signal, not for the
signal's own direction.

## What it means

- **The pattern is not a miniF2F artifact.** The fifth family now replicates on a third sealed bank
  from a different benchmark family, at the practical eight-sample pool size that 341 prices. The
  package's "two 7-8B provers, sealed miniF2F-test" scope for this family can become "three sealed
  banks, two provers, four benchmark splits" — with the same modest size (0.62-0.67) and the same
  dependency on a completed pool.
- **Decision value at eight samples.** 341 found eight samples capture the miniF2F gain; this bank
  is directly an eight-sample read, and its policy gain is resolved here (+9.0 pp). That is
  consistent with the Goedel 16-sample bank's unresolved +5.3 and the DeepSeek +10.7, not a new
  claim about pool size.
- **Mechanism stays open.** Lean Workbook Plus rows are synthetic and may share idioms with the
  prover's training data; this bank has no 340b-style clean subgroup, so the read cannot separate
  shared idioms from correct reasoning. It also cannot say why agreement works.

## Caveats

- **The AUROC verdict is close to its floor.** The 95% lower bound is 0.560 against the frozen 0.55
  floor (0.010 of margin). The point estimate (0.621) is the informative number; a stricter floor
  would not confirm on this bank. The policy read is the one that is clearly above zero.
- **85 mixed theorems.** The intervals are theorem-clustered (4,000 replicates, seed 344) but the
  bank is smaller than the 121/94 miniF2F banks; the policy interval spans 1.5-16.5 pp.
- **One prover (Goedel-ProVer-V2-8B), one pool size (8), one synthetic benchmark family.** Nothing
  about scale, other provers, or other banks; a difference from 340 can be a pool-size effect.
- **No causal mechanism.** Shared proof idioms, memorised templates and correct reasoning remain
  entangled here.

## Reproduce

```bash
python3 -m leansignal.analysis.attempt_shape_lw pilot
python3 -m leansignal.analysis.attempt_shape_lw freeze --out experiments/344-sealed-leanworkbook-shape/freeze.json
python3 -m leansignal.analysis.attempt_shape_lw analyse \
  --freeze experiments/344-sealed-leanworkbook-shape/freeze.json \
  --out experiments/344-sealed-leanworkbook-shape/analysis.json
```

The bank tree is read-only at `data/129-lean-workbook/bank/`.

**Compute.** CPU only; no GPU, Lean, API, generation or model call. Wall: pilot 1m40s, freeze 25s,
the one analysis 1m46s (896 files re-hashed and re-read), about 6 min total on the GPU cluster's login node;
about 40 CPU-s of feature computation and the rest NFS I/O. Storage: this record (a few KB). The
3.7 GB bank was built and verified by 129/130 and is not created or modified here.
