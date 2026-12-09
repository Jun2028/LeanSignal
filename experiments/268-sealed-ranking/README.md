**236's check-budget ranking gain replicates on the three sealed test banks — +71.3 theorems
(95% +58.9 to +83.0; 40-shuffle placebo p = 0.024) — and it transfers across banks: the same score
fitted only on the valid counterpart bank and applied to the sealed bank gives +71.3 (95% +60.1 to
+84.7, p = 0.024). The absolute gain is not a same-bank-fitted or development-bank artifact.**

# Experiment 268: does 236's check-budget ranking replicate on sealed banks, and does the prior transfer?

- **Question.** 236 measured its +71.4-of-642 gain on the three *valid* banks
  with the score fitted out of fold on the same bank, and named "new-bank generalisation" as the
  missing test. Does the frozen policy reproduce on the three sealed test banks, and does a prior
  fitted on a *different* bank transfer to them?
- **Status.** Done. Design frozen before any outcome (`PLAN.md`, `inputs.json`, `freeze.json`;
  two pre-analysis code fixes recorded in dev_log.md, neither after a
  replay); one analysis. CPU only; no generation, no Lean, no GPU, no API.

## What ran

- **Population.** The three sealed test banks, 16 saved attempts each with their saved Lean verdicts
  and saved `prompt_last` features: Goedel miniF2F-test (244), Goedel ProofNet# test (156),
  DeepSeek miniF2F-test (244) — **644 theorem rows, 400 unique statements** (the two miniF2F-test
  banks share all 244 names), **322 pooled checks at `b = 0.5`** (122 + 78 + 122). `dropped = 0`.
- **The seal.** The test split is read only through `early_abort.load_bank(..., sealed_ok=True)` in
  this record's module, after `check_freeze.py` verified every pinned input. The freeze was
  committed before the analysis; both code fixes are in the dev log, and nothing in the design,
  banks, features, policies, budgets, placebo, bootstrap or reading changed after it.
- **Two score modes, frozen as co-primaries.**
  - **A, within bank.** 236's pipeline out of fold on the sealed bank itself (mean `prompt_last`,
    PCA-32 + L2 = 1.0 logistic on `s/16`, 5 theorem folds with inner cross-fitting). This is the
    procedure applied to unseen banks; it uses the sealed bank's own labels out of fold, exactly as
    236 did, so it is a predictiveness replication, not a deployment estimate.
  - **B, cross-bank transfer.** The same pipeline fitted on the valid counterpart bank and applied
    to the sealed bank's prompt states. No sealed-bank label enters the fit; this is the
    deployment-valid estimate for a bank with a labelled sibling distribution.
- **Policies and replay.** Identical to 236: `RR` (verifier-only round-robin over 200 seeded
  theorem orders), `RANK` (round-robin over the score-sorted order), `ORACLE` (greedy on the true
  `s/(16-j)`), `PERFECT`; the frozen per-theorem attempt permutation; budgets `b ∈
  {0.1, 0.25, 0.5, 0.75, 1, 2, 4}`; primary `b = 0.5`.

## Result

Pooled `RANK − RR` solved theorems at `b = 0.5`, statement-clustered paired bootstrap (2,000
replicates, one shared draw of the 400 unique statements per replicate) and the 40-shuffle
placebo:

| mode | RANK − RR | 95% | placebo delta / p | MDE | ORACLE headroom | capture |
| --- | --- | --- | --- | ---: | ---: | ---: |
| **A within** | **+71.31** | +58.93, +83.01 | **+70.60 / 0.0244** | 17.3 | +112.31 | 63.5% |
| **B transfer** | **+71.31** | +60.08, +84.73 | **+70.08 / 0.0244** | 17.6 | +112.31 | 63.5% |

Both co-primaries clear the frozen bar (`delta ≥ 5`, one-sided `p ≤ 0.05`; 0 of 40 shuffles reach
the real value, so `p` is at the floor). The shuffled means are 0.71 (sd 5.17) and 1.24
(sd 4.77), centred where the primary lives.

Per bank at `b = 0.5` (RR / RANK solved, plus ORACLE):

| bank | n, checks | RR | RANK (A) | RANK (B) | ORACLE | A capture | B capture |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Goedel miniF2F-test | 244, 122 | 74.9 | 106.0 (+31.1) | 109.0 (+34.1) | 117 | 73.9% | 81.0% |
| Goedel ProofNet# test | 156, 78 | 9.2 | 17.0 (+7.8) | 17.0 (+7.8) | 30 | 37.5% | 37.5% |
| DeepSeek miniF2F-test | 244, 122 | 69.6 | 102.0 (+32.4) | 99.0 (+29.4) | 119 | 65.6% | 59.5% |

Per-bank 95% intervals and the b-sweep are in `analysis.json`; the two pooled points are equal to
2 dp by coincidence of the per-bank sums (31.12 + 7.80 + 32.39 = 34.12 + 7.80 + 29.39), not because
the scores coincide: they order the banks differently.

**The b-sweep matches 236's shape** (A / B, pooled): 0.5 +71.3 / +71.3; 1 exactly 0 / 0
(structural: every theorem checked once); 4 +1.7 / +0.7 — the full sweep is in `analysis.json`. The
gain is a first-round effect again.

**Score transfer diagnostics.** AUROC (never-solved vs solvable at draw 0) and Spearman with the
pass rate: A 0.908 / 0.819, 0.912 / 0.577, 0.940 / 0.800; B 0.920 / 0.847, 0.943 / 0.615,
0.933 / 0.761. The transferred score is as predictive as the within-bank one; ProofNet# is the
limit case for both.

**Robustness.** A second within-theorem attempt permutation (`k = 1`) leaves the pooled RANK count
225 → 223 (A) and 225 → 224 (B): the primary is not an attempt-order artifact. Truncated attempts
count as failed draws under 236's convention.

## What this says

- **The absolute gain reproduces on banks never used to fit or tune 236** — +71.3 on 644 sealed
  rows against 236's +71.4 on 642 development rows — so the `b = 0.5` result is not a
  same-bank-cross-fitting or fold artefact.
- **The prior transfers.** Fitting on the *valid* bank and applying to the *test* bank gives the same
  +71.3 with an interval as tight as the within-bank one and AUROCs as high or higher: prompt-state
  geometry carries the signal across disjoint theorem sets.
- **The oracle share is smaller (63.5% vs 76%) because the sealed banks have more headroom, not
  because the gain shrank.** Pooled ORACLE headroom is +112.3 here against 236's +94.4. The
  abstract's "76%" stays a development-bank number; state the sealed replication as an
  **absolute-gain** replication.
- **ProofNet# remains the limit case** (37.5% capture, 30 of 156 solvable), as on the valid bank
  (29%); the two miniF2F banks carry most of the gain and both transfer well.

## What this does not say

- **Mode B is deployment-valid only for a labelled sibling distribution**; a brand-new family with no
  labelled source bank is untested. **Mode A is not a deployment estimate** — it fits out of fold on
  the sealed bank's own labels and answers "is the phenomenon there".
- **One check is one saved attempt at a uniform count price.** No generation cost, no Lean CPU
  heterogeneity, no re-ranking after a failure — the verifier currency alone, as in 236.
- **The two miniF2F-test banks are not independent** (the same 244 statements under two provers); the
  pooled bootstrap couples them through the shared names, so the effective independent sample is 400
  statements, not 644 rows.
- **These test banks are not pristine**: generated and verified for 051, 107, 145 (within-theorem
  ceilings). This record is the first to use them for the ranking policy, the frozen reading was
  committed first, and no test-bank outcome selected a bank, feature dir, policy or budget.

## Compute

| item | detail |
| --- | --- |
| `check-inputs` | CPU, login-1, Python 3.9.25 + numpy: 251 s wall / 78.5 s CPU, peak 104 MB |
| one analysis | 900 s wall / 165.0 s CPU, peak 126 MB; 2 modes × (3 replays, 2,000-replicate pooled bootstrap, 3 per-bank bootstraps, 40 placebo shuffles) |
| feature cache | 12 MB outside Git (`work/sealed-ranking/cache`), hash-keyed; a stale cache is rejected |
| GPU / Lean / API | 0 GPU-s, 0 Lean processes, 0 API calls |
| storage | `analysis.json` 88 KB; no bank, generation or weight is copied |

## Reproduce

```
python3 -m leansignal.analysis.sealed_ranking check-inputs \
    --out experiments/268-sealed-ranking/inputs.json
python3 experiments/268-sealed-ranking/make_freeze.py
python3 experiments/268-sealed-ranking/check_freeze.py
python3 -m leansignal.analysis.sealed_ranking run \
    --out experiments/268-sealed-ranking/analysis.json
```

## Next

1. **The paper.** The sealed replication and the transfer are a new fact for the talk and the claims
   map; a one-clause abstract change is possible but the fold is word-limited (see) — state it
   as an absolute-gain replication, not a second 76%.
2. **A different benchmark family** — the honest remaining gap: no labelled sibling bank, so the
   transfer estimate has no source.
3. **Partial-label fitting** — fit the score on 1, 2 or 4 attempts per theorem and re-run the same
   sealed replay; the 16-attempt estimate is an upper bound on what labels buy.
