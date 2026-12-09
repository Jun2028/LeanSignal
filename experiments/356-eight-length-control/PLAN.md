# 356: how much of the deployed eight-sample allocation gain is a free length order?

Frozen before the `LEN` curve is computed. Module
`leansignal/analysis/eight_length.py`. One read, no subgroup, no re-read, no tuning.

## Question

The submission's central positive policy sentence is the deployed eight-sample read
(355): at 122 Lean checks per bank the plain loop solves 148.6 of 488 theorems, the
allocation by the pre-attempt hidden-state score 220 (**+71.4**, 60.8 to 79.8), and
keeping the pool's most-agreeing attempt instead of the first adds **+3.0** (-7.0 to
+13.0), not detected.

The only published decomposition of an allocation gain (291) is on a different
population: 268's three sealed banks, 16 attempts per theorem, 644 rows, where a free
ascending prompt-length order gets **+56.31** of **+71.31** rows (79%) and the learned
score adds **+15** (+3 to +29). The two gains are numerically close but they are not the
same quantity, so the decomposition cannot be cited on the deployed sentence.

**Question.** On 355's exact population — the two sealed miniF2F-test banks, the first
eight generations, the first attempt (sample id 0), 122 checks per bank — how much of the
allocation gain does a free prompt-length order capture, and how much does the learned
score add over it?

## Design (frozen)

- **Population.** 355's exactly: Goedel-ProVer-V2-8B and DeepSeek-ProVer-V2-7B sealed
  miniF2F-test banks, 244 theorems each, the first eight generations (sample ids 0-7),
  the saved Lean verdicts. No theorem dropped (`355`'s exclusion report must show 0
  incomplete).
- **Policies.** One check per theorem; `B = round(b * n)`; `b in {0.1, 0.25, 0.5, 0.75,
  1.0}`; primary **b = 0.5** (122 checks per bank).
  - `RR` — verifier-only round-robin over the 200 seeded theorem orders (`355`'s).
  - `RANK` — descending 268 transfer prompt score (`355`'s `FIRST`/`RANK` cell).
  - `LEN` — **the only addition**: round-robin over `prompt_chars` ascending, the
    statement-only prompt length. Parameter-free, observable before generation; the
    same policy as 265's amendment and 291's `S_len`, both defined before 268's
    outcome. No fitted quantity.
- **Estimands.** `LEN - RR` (what the free order buys), `RANK - LEN` (what the learned
  score adds over it), `RANK - RR` (the deployed allocation gain, a reproduction), and
  `share = (LEN - RR) / (RANK - RR)`.
- **Intervals.** Theorem/statement-clustered paired bootstrap, 2,000 replicates, one
  shared draw of the unique miniF2F-test statements per replicate — 355's exact
  construction and seed (`sha256('eightboot-pooled', n_unique)`), so the draws are the
  same and `RANK - RR` must reproduce 355's A8 point and interval.
- **Gate (refuses the read).** For each bank, the replayed `RR` and `RANK` solved counts
  at every budget must equal 355's `analysis.json` `banks/*/solved/FIRST/*` within
  `1e-9`, and the pooled `RANK - RR` point and 95% interval at b = 0.5 must equal
  355's `contrasts.A8_allocation["0.5"]`. A mismatch means the population, attempt
  flags, orders or bootstrap differ from 355, and no `LEN` number is written.
- **Reading rule.** `share` is the free order's part of the deployed allocation gain.
  It is descriptive: both banks were opened by 355/268/291, no new frozen claim is
  declared, and no policy, bank, budget or replay rule changes. The report states the
  score's unique part with its interval; it does not call the score's contribution null
  whatever the interval.

## Status of the data

Descriptive control on already-read sealed banks. The `LEN` policy is not new; its
application to the deployed eight-sample population is. No number here is a new sealed
confirmation, and the paper says "descriptive" wherever it uses one.

## Prediction (tested, not assumed)

291 found the length order captures 79% of a pooled three-bank gain, with per-bank
shares of 84% (Goedel miniF2F), 62% (ProofNet#) and 78% (DeepSeek miniF2F). On the two
miniF2F banks at the deployed size the share is expected to be high (0.7-0.9); the
question is whether the learned score's unique part is resolved on this smaller
population, where 291's pooled +15 was carried by three banks.
