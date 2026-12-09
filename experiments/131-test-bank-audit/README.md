Post hoc, descriptive (computed after the sealed analyses, under the 2026-11-15 exception): 172 of the 244 miniF2F-test statements (70%) have a near-duplicate in public Lean corpora (116 exact after normalisation, mostly the informal problem text in NuminaMath-LEAN and Goedel-Pset); this is a lower bound. The oracle abort headroom on test is larger than on valid but stays below 006's GO bar (`H(4096)` Goedel 0.219, 95% 0.131 to 0.324; DeepSeek 0.168, 0.058 to 0.318; valid 0.080). On the 72 clean theorems B1 holds for both provers; B2-B3 hold for DeepSeek and fail on power for Goedel (12 never-solved; B2 lower bound −0.007).

# 131: near-duplicate audit of miniF2F-test, test abort headroom, clean-subset B1-B3

Record 131, under the recorded post hoc exception (strategy.md). Status: **done**. Record:
[plan](PLAN.md) (frozen before any overlap was computed),
dev log, [freeze](freeze.json), outputs
[overlap.json](overlap.json) (committed, before any outcome was
joined), [headroom-test-goedel.json](headroom-test-goedel.json),
[headroom-test-deepseek.json](headroom-test-deepseek.json),
[headroom-valid-check.json](headroom-valid-check.json),
[between-clean-goedel.json](between-clean-goedel.json),
[between-clean-deepseek.json](between-clean-deepseek.json).

## Question and motivation

The paper's reviewer (review-11) asked about near-duplicates of miniF2F-test in the provers' training corpora (W4) and test abort headroom, not only valid (W6/Q10); the exception also allows B1-B3 once on the outcome-blind clean subset.

## What was done

1. **Audit.** `scripts/near_duplicates.py` (new) normalises formal statements (comments stripped, spelling table, bound names renamed `v0, v1, …`, token 3-grams) and informal ones (lowercase, LaTeX noise and miniF2F's "show that it is" clause removed, token 5-grams), then computes exact Jaccard `J` and containment `C` against every corpus statement passing a lossless prefix filter. Frozen tiers: formal near `J ≥ 0.70` or `C ≥ 0.90`; informal near `J ≥ 0.50` or `C ≥ 0.80`. A theorem matched near or exactly, formal or informal, in any corpus is *flagged*; the rest are *clean*. Corpora: Lean Workbook + Plus (140,214 rows), Goedel-Pset-v1 (1.73 M), DeepSeek-Prover-V1 (27,503), STP `STP_Lean_0320` (3.26 M) and NuminaMath-LEAN (104,155); each file's sha256 equals its Hugging Face LFS oid ([freeze.json](freeze.json)), with extraction counts in the dev log.
2. **Test headroom.** `scripts/early_abort.py` unchanged (`424031bc…`): `load_bank(…, 'test', 16, sealed_ok=True)` then `headroom(boot=2000)` on 051's and 107's banks; on valid the same call reproduces 006's `valid-clean.json` headroom exactly.
3. **Clean-subset B1-B3.** `scripts/dissociation_test.py` unchanged (`d6e3b247…`; `check_freeze` against 107's `freeze.json` passed): frozen loading and fits, then `part_between` on the clean subset as `part_public` does for unlisted theorems. On the full bank it reproduces every B1-B3 number in 051's and 107's `test.json` exactly; only B1-B3 keys are kept.

Wrapper: [posthoc.py](posthoc.py). Machine: login-2, units `ls131-*`, study container (`pytorch_2.6.0_cuda_12.8.sif` + study venv), CPU only.

## Results

### Audit (a lower bound)

Theorems with a match, per corpus (of 244):

| corpus | formal exact | formal near | informal exact | informal near | flagged (either, near or exact) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Lean Workbook + Plus | 6 | 20 | 5 | 16 | 28 |
| Goedel-Pset-v1 | 17 | 46 | 26 | 66 | 94 |
| DeepSeek-Prover-V1 | 4 | 21 | n/a | n/a | 21 |
| STP (`STP_Lean_0320`) | 3 | 9 | 0 | 0 | 9 |
| NuminaMath-LEAN | 14 | 33 | 74 | 94 | 103 |
| **any corpus** | **29** | **80** | **103** | **140** | **172** |

"Near" counts include the exact matches. At the loose tier, reported only, 206 theorems match. DeepSeek-Prover-V1 has no informal field.

What drives the 172 flags: 116 theorems have an exact match (formal or informal), 29 more an informal near match, 27 only a formal near match. A look at 10 random near pairs found about half to be the same problem (e.g. `aime_1997_p9`, `imo_1992_p1`), the rest same-template statements with other constants (e.g. `mathd_numbertheory_185`: `2 * n % 5` in test, `7 * n % 5` in Goedel-Pset). The formal near tier thus over-flags short templated statements, which makes the clean subset conservative (smaller), not contaminated; the rule was frozen. The clean 72 are mostly `mathd` (39) and `algebra` (11); nearly every AMC problem is flagged (43 of 45). Named lists behind these counts and the best matching corpus statement (`J`, `C`, text) per theorem are in [overlap.json](overlap.json).

### Test abort headroom (006's code and definitions)

Target 0.95 of `S_max`, 2,000 theorem-bootstrap resamples, seed 0. At 4,096 tokens `H(p)` is 0.080 (0.007 to 0.254) on valid, 0.219 (0.131 to 0.324) on Goedel test and 0.168 (0.058 to 0.318) on DeepSeek test; the other `p` rows and metadata are in [headroom-test-goedel.json](headroom-test-goedel.json), [headroom-test-deepseek.json](headroom-test-deepseek.json) and [headroom-valid-check.json](headroom-valid-check.json).

Test traces are longer: no-abort needs 3,202,304 tokens at `S*` for Goedel and 2,685,329 for DeepSeek against valid's 1,398,195, and the oracle at 4,096 tokens spends 2,179,481 and 2,183,098 against best caps of 25,600 (2,790,027) and 8,192 (2,622,500). 006's gate label, for reference only: NO-GO on valid, WEAK on both test banks. A random abort at the oracle's 4,096 rate reaches `S*` in 0.22 of 200 Goedel seeds (1.00 valid, 0.99 DeepSeek).

### Clean-subset B1-B3 (72 theorems; 051's rules, fixed sequence)

| | Goedel clean | Goedel full (051) | DeepSeek clean | DeepSeek full (107) |
| --- | --- | --- | --- | --- |
| never / solvable | 12 / 60 | 45 / 199 | 19 / 53 | 65 / 179 |
| prompt state AUROC | 0.936 (0.872-0.982) | 0.920 (0.881-0.952) | 0.941 (0.884-0.985) | 0.933 (0.896-0.966) |
| S (length + source) | 0.814 | 0.828 | 0.818 | 0.810 |
| `STE:cv` | 0.882 | 0.859 | 0.889 | 0.850 |
| B1 (lower > 0.75) | **holds** | holds | **holds** | holds |
| B2 prompt − S | +0.122 (−0.007 to 0.280): **fails** | +0.091 (0.032 to 0.157) | +0.124 (0.036 to 0.228): **holds** | +0.124 (0.080 to 0.173) |
| B3 prompt − `STE:cv` | +0.054 (−0.021 to 0.149): not reached (fixed sequence), interval includes 0 | +0.061 (0.011 to 0.113) | +0.053 (0.006 to 0.110): **holds** | +0.083 (0.047 to 0.123) |

By subtraction from the full banks, the 172 flagged theorems hold 33 of Goedel's 45 never-solved and 46 of DeepSeek's 65; that is a count, not a test.

## Interpretation

- **The test split is widely exposed in public data.** 70% of miniF2F-test statements, formal or informal, have a near-duplicate in at least one public corpus and 48% an exact one, mostly via the informal text that NuminaMath (source of Goedel-Pset and NuminaMath-LEAN) shares with MATH and AMC. Goedel-Prover-V2's exact-match decontamination covers formal statements, yet the audit finds 17 exact formal matches in Goedel-Pset after renaming; whether they were in the training mix is unknown. A lower bound, since n-grams miss re-formalisations and the provers' own data are unreleased: a match shows availability, not training.
- **The between-theorem signal is not carried by the exposed theorems.** On the 72 clean theorems the prompt-state AUROC matches the full bank for both provers (0.936, 0.941), with similar margins over the statement baselines (+0.05 to +0.12); DeepSeek's B1-B3 hold, while Goedel's B2-B3 lose significance with 12 never-solved theorems, as stated in advance, though their point estimates do not shrink. A sensitivity reading, not a confirmation.
- **The test bank has more abort headroom than valid** (about 2.7x at 4,096 tokens for Goedel, 2.1x for DeepSeek), because test traces are longer. Under 006's frozen gate this reads WEAK, not GO (point estimates below 0.30, lower bounds below 0.15), so valid's NO-GO understated test; but even a perfect aborter saves at most about a fifth over the best length cap, and the within-theorem null (C4) means no tested signal recovers that. The gate was not applied to test as a decision.

What this does not show: exposure through pretraining or the provers' unreleased data, or whether near-duplicates change solve rates; the exception allows no such comparison and none was run.

## Compute

CPU only, login-2. Units: 5 extraction units (wall 8 s to 29:53, run in parallel), one `match` (11:46), 3 headroom runs (4 s each) and 2 between runs (40 s each). CPU time, user + sys, is about 3,570 s (1.0 CPU-h); peak RSS is 2.4 GB (between). No GPU, no Lean, no API. Downloads: 2,666,852,592 bytes of corpora plus the 91,571,342-byte encoder. Derived tables: 494,858,811 bytes. All are disposable and deleted at close (dev log). Lean Workbook was read in place from 129's copy.

## Next

- For the paper: the exposure count as a limitation, the clean-subset row beside the 160 unlisted, and test headroom beside valid's 8%, all labelled post hoc.
- A tighter audit (manual adjudication of the 27 formal-near-only flags, or embeddings) or a flagged-vs-clean pass-rate comparison would need a new frozen plan.
