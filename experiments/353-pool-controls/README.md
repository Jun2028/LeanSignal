# 353: what carries the pool's agreement signal — length, generic proof style, or theorem-specific consensus?

**A declared descriptive control read on the three already-sealed pools, not a new frozen
confirmation.** It asks a question the frozen records could not answer: 340/344 report `text5`
(proof-text agreement with the theorem's sibling attempts) at AUROC 0.623 / 0.669 / 0.621, but they
never read it *controlling for* proof length, nor against **other theorems'** proofs. Both controls come out informative:

| bank | `text5` (raw) | after length adjustment (residual) | length-matched pairs | agreement with other theorems | within − cross (95%) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Goedel miniF2F-test (sealed, 16 samples) | 0.623 (0.574–0.671) | **0.590** (0.552–0.629) | **0.585** (0.534–0.634; 1,289 pairs) | 0.495 (0.452–0.539) | **+0.128** (+0.073, +0.184) |
| DeepSeek miniF2F-test (sealed, 16 samples) | 0.669 (0.619–0.718) | **0.629** (0.587–0.673) | **0.624** (0.566–0.680; 1,321 pairs) | 0.470 (0.429–0.514) | **+0.199** (+0.138, +0.262) |
| Lean Workbook (sealed, 8 samples) | 0.621 (0.559–0.680) | 0.524 (0.469–0.577) | 0.551 (0.472–0.629; 285 pairs) | 0.518 (0.453–0.583) | **+0.103** (+0.028, +0.178) |

Read within a theorem (0.5 = chance ranking); intervals are 95% theorem-clustered bootstraps (4,000
replicates).

**The short answer.** The agreement signal ranks attempts **beyond proof length**: on the two sealed
miniF2F banks it falls only from 0.623 to 0.590 and from 0.669 to 0.629 after a within-theorem linear
adjustment on log body length, and holds on pass/fail pairs whose proof bodies are within 25% of each
other (0.585 and 0.624). It is **theorem-specific consensus, not generic proof style**: against 16
proofs of *other* theorems the same instrument scores 0.495 and 0.470 (intervals include 0.5), while
the within-minus-cross difference is +0.128 and +0.199. **At the decision level length adds nothing**:
an equal-weight rank sum of agreement and shortness solves 81 / 62 / 45 mixed theorems against
agreement's 80 / 67 / 52, and shortest alone is harmful (-3.8 / -5.3 / -2.8 pp, all unresolved). The
eight-sample Lean Workbook bank is the honest exception: its length-adjusted signal attenuates to
0.524 (residual) and 0.551 (matched).

## Question and why it matters

The open question is *why* the pool's agreement works. Since longer proofs may agree less with
their siblings and also pass less often, a reader asked whether `text5` is length in disguise
("omitted length control"); and since it compares only within a theorem, a proof that looks like a
typical Lean proof could score high. 345's ablations change *which tokens* are compared.

## Population and features

The identical loaded-attempt populations of 340 and 344 (all saved
generation and verifier rows; no GPU, Lean, generation, API or model call):

| bank | run folder | record |
| --- | --- | --- |
| Goedel miniF2F-test | `data/002-rollouts-v2-20261114` | 340 sealed |
| DeepSeek miniF2F-test | `data/054-second-prover-test-20261114` | 340 sealed |
| Lean Workbook | `data/129-lean-workbook/bank` | 344 sealed |

Loaded attempt = 144's rule (`finish_reason == stop`, restorable code whose sha256 equals the
verifier row's `code_sha256`); mixed theorem = at least one pass and one failure. **121** Goedel,
**94** DeepSeek and **85** Lean Workbook mixed theorems.

- **`text5`** — 340's instrument: mean Jaccard of the attempt's proof-body 5-word shingles with each
  sibling's (proof body = code after the theorem header; statement excluded).
- **`body`** — proof-body whitespace-token count, read as a negative-length signal (shorter higher).
- **`text5_cross`** — the same instrument against a **fixed reference set of 16 attempts from other
  theorems** of the same bank: `random.Random(353)` draws 16 distinct mixed theorems (sorted names),
  taking each one's lowest sample id; every attempt faces the same reference proofs (minus the one
  that may belong to its own theorem), and the references' verdicts are never used.
- **`text5_specific`** = `text5 − text5_cross`; the decision read is the paired within-minus-cross
  AUROC difference, which is scale-free.

## Reads (declared in [PLAN.md](PLAN.md) before the run)

1. **Reproduction gate (hard).** Recompute 340/344's `text5` and `body` AUROCs and keep-max-`text5`
   solved counts, requiring an exact match (1e-9) to the committed records: 0.623024… / 0.577424… /
   80 of 73.549; 0.669403… / 0.561713… / 67 of 56.969; 0.620725… / 0.569430… / 52 of 44.339. All
   three pass (`analysis.json` `banks.<bank>.text5`, `body`, `policy_text5`).
2. **Length.** Within-theorem Spearman of `text5` on log body; within-theorem OLS residual of
   `text5` on log body, then the residual's pair AUROC; pair AUROC restricted to pass/fail pairs
   whose body ratio is inside `[0.8, 1.25]`.
3. **Cross-theorem.** Pair AUROC of `text5_cross`; theorem-clustered paired bootstrap of
   `auroc(text5) − auroc(text5_cross)` on the same pair set.
4. **Policies.** Keep-max-`text5` (gate), keep-shortest, and an equal-weight within-theorem rank sum
   `rank(text5) + rank(−body)`, each scored as solved mixed theorems against the theorem's own pass
   rate, theorem-clustered bootstrap (4,000, seed 353).

Pre-declared words for the sealed miniF2F pair: **SURVIVES LENGTH** if the residual and matched
points are at least 0.55 with 95% lower bounds above 0.50 on both banks; **THEOREM-SPECIFIC** if
`text5_cross` is below 0.55 and the within-minus-cross lower bound is above 0 on both banks. Both
words are descriptive; the workbook bank is reported beside them, never pooled.

## Results

All numbers are in [`analysis.json`](analysis.json); the top table is the summary.

- **Length is part of the raw score's level, not its ranking.** Within-theorem Spearman between
  `text5` and log body is **−0.410** (Goedel, 121 theorems), **−0.237** (DeepSeek, 94) and
  **−0.443** (Lean Workbook, 85): longer proof bodies agree less with their siblings. Adjusting for
  length removes signal on every bank, but on the two 16-sample miniF2F banks the ranking stays well
  above the project's 0.55 floor (0.590 and 0.629), and on length-matched pairs 0.585 and 0.624.
  Only 27–36% of pass/fail pairs are length-matched, so the matched read is a subpopulation (110 of
  121 and 86 of 94 theorems).
- **Other theorems' proofs do not rank this theorem's attempts.** `text5_cross` is at chance on both
  sealed miniF2F banks (0.495 and 0.470; both intervals include 0.5). The within-minus-cross
  difference is +0.128 (+0.073, +0.184) and +0.199 (+0.138, +0.262). On Lean Workbook the cross score
  is 0.518 (0.453–0.583) and the difference +0.103 (+0.028, +0.178).
- **Length does not add at the decision level.** Keep-max-`text5` solves 80 / 67 / 52 (gains +5.3 /
  +10.7 / +9.0 pp, the first unresolved, the other two resolved). Keep-shortest solves 69 / 52 / 42
  (−3.8 / −5.3 / −2.8 pp, all unresolved). The equal-weight rank sum solves 81 / 62 / 45 (+6.2 /
  +5.4 / +0.8 pp, all unresolved): equal on Goedel (81 vs 80) but *worse* than agreement alone on
  DeepSeek (62 vs 67) and Lean Workbook (45 vs 52). The keep-max-cross policy solves 70 / 52 / 48
  (−2.9 / −5.3 / +4.3 pp, all unresolved), so generic similarity is not a usable selector either.

## What it means

The pool row is not a length proxy on the two sealed miniF2F banks and not generic proof scenery: the
mechanism question moves from "length or consensus" to "theorem-specific consensus, source unknown",
and *why* attempts of the same statement agree more when they pass is still open. On the eight-sample
Lean Workbook bank a larger share of the ranking tracks length despite the resolved +9.0 pp policy
gain, so "not one bank's quirk" stays scoped. 340/344's frozen verdicts are untouched (the gate
reproduces them exactly); 345's token ablations and 351's cross-*model* reference are different
axes. This read is post hoc and descriptive and may not be quoted as a frozen result.

## What it cannot say

- **Not a confirmation.** The banks were already read; the read is post hoc and moves no frozen
  claim, and SURVIVES LENGTH / THEOREM-SPECIFIC apply to the two sealed miniF2F banks — the workbook
  bank weakens the first.
- **Not a mechanism proof.** Theorem-specific agreement can still be shared idioms, memorised
  templates of that theorem, or the correct argument wants a non-synthetic, non-miniF2F bank.
- **Not a measured notion of "generic", and not a policy recommendation.** The cross score uses 16
  fixed, label-free references, so a different pool could move it, and the rank-sum comparison is a
  coarse equal-weight combination.

## Compute

CPU only; no GPU, Lean verification, generation, API or model call. The freeze hashed the module,
plan and three bank digests over 936 generation and 936 verify files (1,872 total) in **3.3 s** wall. The read
loaded the three banks, computed body/token shingles and features, and ran 4,000-replicate
bootstraps in **28.6 s** wall (**1 m 37 s** user CPU; peak memory not recorded). Output: this
record, [`PLAN.md`](PLAN.md), [`freeze.json`](freeze.json) and [`analysis.json`](analysis.json)
(11 KB) — under the 1 MiB per-file limit. The saved banks live outside Git at the paths above (the Goedel run folder is 167 MB,
read-only).
