**No useful signal on the sealed Lean Workbook part, and an independent reproduction agrees.** The frozen stronger reader (MLP on four layers) ran once on 448 sealed theorems x 8. Within theorems at 4,096 tokens it reads 0.487 (90% 0.430-0.547) on 65 mixed theorems, inside the ±0.10 margin. The end-state positive control passes (0.585, 95% lower bound 0.529). The reader trained on only 25 mixed theorems, so this weakens W1's capacity explanation but does not settle the "few training theorems" half.

Record 130. Plan and freeze: [129 PLAN part 2](../129-lean-workbook-bank/PLAN.md), [freeze.json](../129-lean-workbook-bank/freeze.json),; bank [129](../129-lean-workbook-bank/README.md); log dev_log.md.

## Question

The within-theorem null of 025/051/107 rests on a centred PCA-32 logistic probe fitted on 49 mixed theorems (review W1). Does a stronger reader say which attempt of a theorem fails, at a 4,096-token prefix, on a fresh distribution it never saw?

## What was done

1. **Training-only tuning, before any sealed read** ([`train_only.py`](train_only.py)). The frozen `tune_reader` ran on the training part alone; settings were recorded and pushed before 129 closed (dev log), and the sealed run recomputed that choice for every condition.
2. **The one sealed run.** `scripts/within_reader.py analyze --run …/129-lean-workbook/bank --features …/129-lean-workbook/features --tokenizer …/Goedel-Prover-V2-8B/tokenizer.json --pool 8 --freeze experiments/129-lean-workbook-bank/freeze.json --out …/130-within-reader/sealed.json`; script and inputs unchanged, `check_freeze` passed. Run once 2026-11-16 11:38 +08 after 129 closed; no rerun, no deviation. Output outside Git (sha256 `962b56dc…`); compact copy in [sealed-summary.json](sealed-summary.json).
3. **Independent reproduction** ([repro/](repro/README.md)). A fresh, independent implementation `repro.py` was written from the PLAN text and freeze.json, reading only the cited definition functions, each logged in [LOOKUPS.md](repro/LOOKUPS.md), not `within_reader.py`; it developed on a training-part split, then ran sealed. Tolerances fixed before any sealed number: deterministic to 1e-3, bootstrap bounds within 0.02, independently fitted readers within 0.03 with the same verdict.

## Results (sealed part; frozen code)

Bank: 448 sealed theorems x 8. 305 never solved, 85 mixed, 58 always; pass@1 0.228, pass@8 0.319; 131 truncated samples; none excluded. Training part: 202 theorems; 137 / 37 / 28; pass@8 0.322.

| condition | score | within AUROC | 90% | 95% | mixed theorems (pairs) | frozen reading |
| --- | --- | --- | --- | --- | --- | --- |
| **p4096 (primary)** | **reader** (PCA 256, L2 1e-2; 25 train theorems) | **0.487** | **0.430-0.547** | 0.421-0.560 | 65 (519) | **no useful signal** |
| p4096 | text baseline | 0.574 | 0.511-0.640 | 0.499-0.650 | 65 | inconclusive |
| p4096 | DeepConf (old primary) | 0.505 | 0.440-0.574 | 0.427-0.583 | 65 | no useful signal |
| p4096 | centred L27 probe (old primary) | 0.445 | 0.393-0.501 | 0.382-0.511 | 65 | inconclusive |
| p1024 | reader (64, 1e-2) | 0.539 | 0.495-0.584 | 0.485-0.593 | 85 (978) | no useful signal |
| p1024 | text | 0.530 | 0.486-0.577 | 0.475-0.584 | 85 | no useful signal |
| lean start | reader (64, 1) | 0.589 | 0.540-0.637 | 0.532-0.645 | 85 (971) | detected, usefulness undetermined |
| lean start | text | 0.577 | 0.532-0.620 | 0.523-0.628 | 85 | detected, usefulness undetermined |
| **end (control)** | **reader** (64, 1) | **0.585** | 0.537-0.630 | **0.529**-0.637 | 85 (965) | **control passes** |
| end | text | 0.589 | 0.544-0.633 | 0.534-0.643 | 85 | detected, usefulness undetermined |

Reader minus the other score, paired (95%): p4096 minus text −0.087 (−0.204 to 0.030), minus DeepConf −0.017 (−0.136 to 0.099), minus probe +0.042 (−0.049 to 0.140); p1024 minus text +0.009 (−0.063 to 0.081); lean minus text +0.012 (−0.053 to 0.080); end minus text −0.003 (−0.068 to 0.061).

Pooled AUROC at p4096: reader 0.512, DeepConf 0.755 (theorem difficulty, as before).

**Headroom H(4096)** at 95% of solvable theorems (006's code), descriptive: sealed 0.393 (lower bound 0.109), WEAK; training 0.306 (0.055), WEAK.

**Descriptive split, p4096 reader:** public-proof theorems 0.372 (6 mixed theorems, 47 pairs; 95% 0.138-0.659); others 0.499 (59; 0.431-0.570).

## Reproduction

| number | frozen | independent | status |
| --- | --- | --- | --- |
| sealed counts 305 / 85 / 58; pass@1 0.228, pass@8 0.319; training 137 / 37 / 28 | | same | exact |
| mixed theorems at p4096 / p1024 / lean / end | 65 / 85 / 85 / 85 | same; pairs same | exact |
| DeepConf p4096 | 0.505 (90% 0.440-0.574) | 0.505 (0.436-0.571) | reproduced |
| probe p4096 | 0.445 (0.393-0.501) | 0.445 (0.391-0.500) | reproduced |
| **reader p4096** | **0.487 (0.430-0.547), no useful signal** | **0.486 (0.432-0.541), no useful signal** | reproduced (chosen 256/1 vs 256/1e-2) |
| reader p1024 | 0.539 | 0.513 | within 0.03, same verdict |
| reader lean | 0.589 | 0.570 | within 0.03, same verdict (chosen differs) |
| reader end (control) | 0.585, lower 0.529 | 0.609, lower 0.550 | within 0.03, both pass |
| text, all conditions | 0.574 / 0.530 / 0.577 / 0.589 | same, under the mixed-rows reading | exact (see below) |
| H(4096) sealed / training | 0.393 / 0.306 | same | exact |
| public true / false (p4096) | 0.372 / 0.499 | 0.660 / 0.468 | **differs** (explained below; descriptive only) |

Every headline number and verdict reproduces. Two plan readings were settled only by code, labelled post hoc ([repro README](repro/README.md#comparison-diagnostics-post-hoc)): the text baseline is fitted on mixed theorems only, not all training rows (the mixed-rows variant matches exactly); and the frozen reader whitens the PCA components and caps PCA at rows − 1, which the plan's "standardised, PCA" omits. That explains the inner-CV table (in folds of about 123 rows, PCA 256 becomes about 122 whitened components) but not the sealed overall: both preprocessings give 0.46-0.50 over five seed triples. Only the 6-theorem public-proof row depends on it (0.37-0.49 frozen against 0.57-0.72, seed noise 0.12-0.15 inside each) and is too small to read.

## Compute

- **Sealed run:** login-2, `ls130-sealed`, study container, 4 threads: 5:33 wall, 1,100 CPU-s, 4.5 GB peak RSS.
- **Training-only tuning:** `ls130-train-only`, 204 s wall, 859 CPU-s.
- **Reproduction:** dev runs `ls130-repro-dev`, `ls130-repro-dev2`, about 2 min wall and 470-479 CPU-s each; sealed `ls130-repro-sealed`, 4:45 wall and 952 CPU-s; diagnostics `ls130-repro-diag`, 4:05 wall and 913 CPU-s.
- **Not used:** GPU 0 (no reservation), Lean 0 (verdicts from 129), model tokens 0, paid API 0.
- **Storage:** under 1 MB, outside Git in `leansignal/130-within-reader/`, kept until submission.
- Bank acquisition cost (24.57 GPU-h) is in [129](../129-lean-workbook-bank/README.md).

## Interpretation (under the frozen reading rules)

- **Primary: no useful signal, and the control passes.** By the plan's rule the within-theorem null extends to a stronger reader, a 16,384-input MLP with tuned PCA, on a second distribution with 65 sealed mixed theorems; W1's capacity explanation is weakened. Old primaries replicate the null: DeepConf 0.505, probe 0.445 (upper bound 0.50).
- **What it does not show.** The sealed part has 65 mixed theorems at 4,096, against the ~95 projected for power 0.93/0.95; the equivalence verdict holds anyway (90% interval 0.430-0.547). The reader trained on 25 mixed theorems (154 rows), not "many more" than 051's 49, so W1's "few training theorems" point stays open. The control passes only modestly (0.585, no better than text 0.589): the pipeline can read something, but this does not prove it could detect a moderate prefix signal.
- **Secondary, descriptive.** At the Lean-block start both reader and text are detected but small (0.58-0.59); the reader never beats text in any condition. The p4096 text baseline (0.574, 95% lower bound 0.499) is the largest prefix number but inconclusive and secondary. Lean Workbook was very likely in Goedel's training data: that threatens a positive reading (recall, not judgement), not a null.
- **Headroom:** early abort is WEAK on this bank too (0.39, lower bound 0.11), so the gate is not GO.

## Next

- For the paper: one sentence-level claim (null with a stronger reader on a fresh sealed bank, control passes) plus the 25-training-theorem caveat; the headline does not change.
- Plan text should state reader preprocessing (whitening, PCA caps, text-fit rows): code alone settled two readings.
- More training theorems need a new budget and bank; the sealed part here is spent.
