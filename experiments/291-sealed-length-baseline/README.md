**A difficulty-blind prompt-length order already buys +56.31 of the sealed banks' +71.31 check-budget
rows (79.0%; 95% +41.65 to +69.22); the learned prompt-state score adds +15.00 over it — +3.00 to
+29.00 with 268's within-bank score (mode A) and +4.00 to +31.00 with the valid-fitted transfer
score (mode B). The sealed 71-row gain is real, but four fifths of it is a free observable order, not
a model-internal signal; the score's unique part is positive, small, and not localised to one bank.**

# Experiment 291: how much of the sealed check-budget ranking is a free prompt-length order?

- **Question.** 268 replicated 236's check-budget theorem ranking on the three
  sealed test banks: pooled `RANK − RR` **+71.31** (95% +58.93 to +83.01, mode A; +60.08 to +84.73,
  mode B). The abstract credits those rows to a *prompt-state ordering*, but 268 reports no length
  baseline, so the attribution is untested on the banks the abstract quotes (drift audit
  finding 3); 265's development-bank control had a difficulty-blind prompt-length order take 48.4 of
  71.4 rows. How many sealed rows does the free length order get, and how many does the score add?
- **Status.** Done: one analysis, CPU only, **post hoc descriptive control** on 268's already-opened
  sealed population. Design frozen and committed (`PLAN.md`, `freeze.json`) before any
  `S_len` curve was computed. No gate, no new confirmatory claim; 268's pins are re-verified and its
  recorded solved counts must reproduce before any `S_len` number is written.

## What ran

- **Population.** Identical to 268 through its sealed loader: the three sealed test banks, 16 saved
  attempts each with saved Lean verdicts and `prompt_last` features — Goedel miniF2F-test (244),
  Goedel ProofNet# test (156), DeepSeek miniF2F-test (244): **644 theorem rows, 400 unique
  statements**, 322 pooled checks at `b = 0.5`. No theorem dropped; no new unsealing code.
- **Policies.** `RR` — verifier-only round-robin over 200 seeded theorem orders. `RANK` — round-robin
  over 268's score order (A out of fold on the sealed bank, B fitted on the valid counterpart),
  replayed by 268's module. `S_len` — **new here**: round-robin over `prompt_chars` ascending
  (stable), the statement-only prompt length observable before generation, with no fitted parameter;
  the same control ran in 265's amendment on the development banks before 268's outcome. Budgets
  `b ∈ {0.1, 0.25, 0.5, 0.75, 1, 2, 4}`, primary `b = 0.5`; the attempt permutation is 268's.
- **Integrity.** `check_freeze.py` pins the module and every primitive it imports, pins 268's
  `analysis.json` / `inputs.json` / `freeze.json`, and re-runs 268's `check_freeze.py`
  (`freeze OK: 5 code hashes, 3 test banks, 3 valid banks`). **Reproduction gate: PASS** — replayed
  `RR`/`RANK`/`ORACLE`/`PERFECT` solved counts equal 268's recorded `solved_at` at every budget in
  both modes within `1e-6`. The gate compares label-derived counts; `prompt_chars` is covered by
  268's `bank.json` pin, and `run` alone does not invoke `check_freeze` — the documented sequence
  runs it first.

## Result

Pooled at `b = 0.5` (644 rows, 322 checks), statement-clustered paired bootstrap (2,000 replicates,
one shared draw of the 400 unique statements per replicate):

| mode | `S_len − RR` | 95% | `RANK − S_len` | 95% | `RANK − RR` | 95% | length share of the gain |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **A, within bank** | **+56.31** | +41.65, +69.22 | **+15.00** | +3.00, +29.00 | +71.31 | +58.67, +83.27 | 79.0% |
| **B, transfer** | **+56.31** | +41.65, +69.22 | **+15.00** | +4.00, +31.00 | +71.31 | +59.31, +85.81 | 79.0% |

`S_len` is the same order in both modes. The two `RANK − S_len` points coincide at 2 dp **by
coincidence of the per-bank sums** (A 5 + 3 + 7 = B 8 + 3 + 4 = 15), not because the scores coincide:
they order the banks differently (within-bank RANK solved 106 / 17 / 102, transfer 109 / 17 / 99).

Per bank at `b = 0.5` (solved rows; A / B where RANK differs):

| bank | n | RR | `S_len` | RANK (A / B) | ORACLE | `S_len − RR` (95%) | `RANK − S_len` (95%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Goedel miniF2F-test | 244 | 74.88 | 101.0 | 106.0 / 109.0 | 117 | +26.12 (+18.34, +32.39) | A +5.0 (−2.0, +13.0), B +8.0 (+2.0, +18.0) |
| Goedel ProofNet# test | 156 | 9.20 | 14.0 | 17.0 / 17.0 | 30 | +4.80 (+1.28, +9.25) | +3.0 (−1.0, +7.0) |
| DeepSeek miniF2F-test | 244 | 69.61 | 95.0 | 102.0 / 99.0 | 119 | +25.39 (+17.37, +31.79) | A +7.0 (0.0, +15.0), B +4.0 (−3.0, +12.0) |

`S_len` is positive on every bank; the score's remainder is not — **two of the three banks' per-bank
intervals cross 0** in both modes, so the pooled +15 is the estimate; its location is not
identified.

The `b` sweep (point, A mode): `S_len − RR` +14.56 / +36.39 / **+56.31** / +37.20 / 0.00 / −1.30 /
−0.34 at `b = 0.1 / 0.25 / 0.5 / 0.75 / 1 / 2 / 4`; `RANK − S_len` +12 / +21 / **+15** / +22 / 0 / +4
/ +2. Both gains are first-round effects; at `b = 2` the length order is slightly *below* round-robin
while the score retains +4 rows.

## Reading

- **The sealed gain is mostly free.** The 268 headline +71.31 decomposes into +56.31 from an order
  that needs nothing but the statement's length and +15.00 from the model's hidden state. On the
  oracle headroom (+112.31) the length order captures 50.1% and the score 13.4%; on the development
  banks the same decomposition is 51.3% and 24.4% (`265`: +48.42 and +23.0 of +94.42; +94.42 is
  236's **greedy** oracle while 265's static check-currency ORACLE headroom is +80.4 — not
  interchangeable, 265:194).
- **The score is not null, but it is small.** `RANK − S_len` excludes 0 in both modes (+15.0; lower
  bound +3.0 / +4.0), so the prompt state adds information beyond length: 21.0% of the sealed gain,
  not localised to a single bank.
- **Tie sensitivity.** `prompt_chars` has ties (52/244, 22/156, 52/244; max tie 4). The stable sort
  gives pooled `S_len` 210; 200 random tie orders give **208–210**, so `S_len − RR` is **54.3–56.3**
  (`RANK − S_len` 15–17). The record's +56.31 / +15.00 are the fully specified stable-order values;
  the range is a sensitivity.
- **Interval provenance.** The bootstrap seed is `sealed-length-pooled` so `S_len` and `RANK` share
  draws; the points reproduce 268 exactly, but the `RANK − RR` endpoints differ slightly from
  268's published intervals (+58.67/+83.27 A, +59.31/+85.81 B against +58.93/+83.01 and
  +60.08/+84.73) because of the shared draw. This is not a numerical defect.
- **The abstract's attribution must change.** "A prompt-state ordering buys 71 of 644 sealed rows"
  is true of the *ordering*, not the prompt state: a free length order already buys 56. Add **+15
  (+3 to +29)** beside the 71, or "79% of the sealed gain is a prompt-length order"; the development
  76% corrects the same way (48 of 71 rows are length, 265 `RANK − S_len` +23.0, +11 to +34).

## What this does not say

Not that the hidden state is uninformative (its pooled remainder is positive in both modes), not a
confirmatory claim (post hoc on a split 268 opened; cite as a decomposition), not "length is
difficulty" (`prompt_chars` is surface length; no difficulty label used), not a deployment number
(same-bank cross-fitting A, labelled-sibling transfer B, universal check price, saved attempts, no
generation cost), and not a policy proposal (a length-then-score hybrid is untested).

## Compute

CPU only, `login-1`, host Python 3.9.25 + numpy 1.23.5, BLAS threads capped at 2. One analysis:
**277.7 s wall / 143.2 s CPU, peak RSS 132 MB, 0 GPU-s, 0 Lean processes, 0 API calls**. The
`check-inputs` / `check_freeze` passes: under 1 s each (the six bank hashes are re-read by 268's
checker). Storage: `analysis.json` 94 KB, `freeze.json` 2 KB, `PLAN.md` 5 KB. No generation, no
compilation, no tokens; the warm sealed feature caches under
`work/sealed-ranking/cache` (12 MB, outside Git) were read, not rebuilt.

## Reproduce

```
python3 experiments/291-sealed-length-baseline/check_freeze.py # code + 268 reference + 268 pins
python3 -m leansignal.analysis.sealed_length run \
  --out experiments/291-sealed-length-baseline/analysis.json
```

Seeds are fixed by name; a rerun reproduces every result field except the `compute` timings.

## Next

- **Length-adjusted score.** Rank by the score *residualised* on `prompt_chars` (or fit with
  log-length as a covariate) and replay; if the +15 survives, the hidden state carries information
  length cannot. Cheap, CPU only.
- **Hybrid order.** Replay `S_len` first then `RANK` inside a length stratum, the deployment-shaped
  version of "most of the value is free".
