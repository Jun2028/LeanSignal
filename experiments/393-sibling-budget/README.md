# 393: does sibling-agreement order beat generation order at equal check budget?

**NOT CONFIRMED on either sealed bank.** Checking the most-agreeing attempt first certifies 80
of 121 Goedel mixed theorems against 79 for sample 0 (+0.8 points, 95% −8.3 to +9.9), and 67 of
94 DeepSeek mixed theorems against 56 for sample 0 (+11.7 points, 0.0 to 23.4). The frozen rule
requires the 95% lower bound above zero; both banks fail it (Goedel below by construction,
DeepSeek's lower bound is exactly 0.0). The 340 gain over the *uniform* pick reproduces
exactly (+5.3 and +10.7 points), which is the point: the first attempt is itself near the uniform
expectation (Goedel 79 vs 73.5 expected; DeepSeek 56 vs 57.0), so the decision baseline leaves
nothing on the table on Goedel and only a borderline gain on DeepSeek.

| sealed bank | mixed | agreement m=1 | first m=1 | gain over first (95%) | gain over uniform (95%) | verdict |
| --- | --- | ---: | ---: | --- | --- | --- |
| Goedel miniF2F-test | 121 | 80 | 79 | **+0.8 (−8.3, +9.9)** | +5.3 (−1.5, +12.0) | NOT CONFIRMED |
| DeepSeek miniF2F-test | 94 | 67 | 56 | **+11.7 (0.0, +23.4)** | +10.7 (+3.6, +17.4) | NOT CONFIRMED |

## The budget curve

Gains are means over mixed theorems; `first` is generation order, `uniform` the exact
1 − C(`n−k`, `m`)/C(`n`, `m`) expectation. The curve is descriptive (no verdict):

| m | Goedel gain over first | Goedel gain over uniform | DeepSeek gain over first | DeepSeek gain over uniform |
| --- | --- | --- | --- | --- |
| 1 | +0.8 (−8.3, +9.9) | +5.3 (−1.5, +12.0) | +11.7 (0.0, +23.4) | +10.7 (+3.6, +17.4) |
| 2 | +1.7 (−5.0, +9.1) | −0.4 (−6.0, +5.0) | +1.1 (−8.5, +10.6) | +1.7 (−3.5, +7.0) |
| 4 | −2.5 (−8.3, +3.3) | −1.0 (−5.3, +3.2) | −2.1 (−9.6, +5.3) | −0.6 (−4.8, +3.5) |
| 8 | −3.3 (−9.1, +2.5) | −1.5 (−5.1, +2.2) | −2.1 (−7.4, +3.2) | −1.5 (−5.4, +1.9) |

Agreement ordering does not concentrate passes beyond the first check: by `m = 2` every gain is
within noise of zero, and the slight negatives at wider budgets are the mechanical consequence
of both orders certifying most multi-pass theorems (at `m` near `n` both certify all of them).

## Why this read

340's keep-max-`text5` win is real against a uniform pick, and `strategy.md` left "its gain over
the first attempt" as not established. Those are different bars because a loop checks attempts
in generation order by default. The realised first-attempt counts settle which bar mattered:
sample 0 is empirically exchangeable with the uniform pick on these banks (it lands on the
expectation), so the two baselines agree on DeepSeek and diverge only where sample 0 happened
to be a lucky draw (Goedel). Either way the frozen decision rule — help, or just the draw order
you already had — is not met.

## Read rule

Per bank at `m = 1`: **CONFIRMED** iff the theorem-clustered bootstrap (2,000 replicates, seed
392) 95% lower bound of `gain_first` > 0 and the `text5` within-theorem AUROC point ≥ 0.60 with
95% lower bound > 0.55 (the 340 AUROC bar, imported unchanged). DeepSeek is a replication under
the same rule; banks are not pooled. The `m = 2, 4, 8` gains and the uniform reference are
descriptive; the uniform gain reproducing 340 is the loader check (solved totals and AUROCs
match 340's table: Goedel AUROC 0.623 (0.576–0.671), DeepSeek 0.669 (0.619–0.718)).

## What it bounds and what it does not

One pool size (16 requested samples), two 7–8B provers, miniF2F-test. It bounds check-*ordering*
for a fixed pool, not early abort, not pool size, not a cheaper agreement statistic, and not
*why* agreement concentrates passes (the clean-72 subgroup, 340b, is the place to ask that).
A NOT CONFIRMED here does not retract 340's ranking result; it says the ranking does not pay
against the order a loop already has at the budgets tested.

**Plan:** [PLAN.md](PLAN.md) **Result:** [analysis.json](analysis.json) **Freeze:**
[freeze.json](freeze.json) **Module:** `leansignal/analysis/sibling_budget.py` (imports
`load_sealed`, `BANKS`, `interval` and the AUROC from `leansignal/analysis/attempt_shape.py`;
derives no feature, re-sorts rows to numeric sample order)

## Compute

CPU only: no GPU reservation, no Lean verification, no generation, no model or API call. One
`freeze` plus one `analyse` over the two sealed bank trees (976 gen/verify files re-hashed and
re-read); minutes of wall time on the GPU cluster's login node, seconds of hash time, numpy only. The
two sealed bank trees under `data/` are
read-only inputs; no storage outside Git beyond the freeze and the one read (about 6 KB total).
The generations were
priced in the records that made them (054, 145).
