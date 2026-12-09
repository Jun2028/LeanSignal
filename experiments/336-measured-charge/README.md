**The prefix charge is a currency, and measured service time sits near its free end: the fitted
per-request price implies a prefix charge of λ ≈ 0.007 (median; 80% of U candidates between 0.005 and
0.018; bootstrap 95% 0.002–0.019), about 40x below the frozen 0.3 primary, and the measured replay lands on the same place from
the other side — interpolating its point estimate between the token charge-0 and charge-0.1 cells
gives λ ≈ 0.010 at sixteen attempts and 0.008 at four. At that measured price the retry's gain is
positive with both intervals excluding zero (descriptive, post hoc) on the Goedel pool at both
budgets: +2.19 pp (95% +0.38 to +3.97) at sixteen and +2.39 pp
(+1.56 to +3.28) at four. The charge axis is therefore a currency axis — λ = 0 charges generated
tokens only, λ = 1 charges the reused prefix like generated tokens — and the paper's free-prefix
headline is what the measured service-time price implies (λ ≈ 0.007, a point estimate inside the
charge-0 cell's interval), not an unmeasured idealisation. No frozen verdict changes.**

# Experiment 336: the prefix charge is a currency — where measured service time sits on the charge curve

- **Question.** 166/176's frozen primary charges a reused prefix at λ = 0.3 of a generated token per
  prefix token, and 335 maps the charge curve (λ = 0, 0.1, 0.3, 1.0 at four and sixteen attempts).
  What price does 250's *measured* service-time re-pricing imply on that axis, and is the free-prefix
  headline measured or idealised?
- **Status.** Done. Post hoc and descriptive; no new sample, no new generation, no Lean. It re-prices
  rows 166/176/250/335 already opened. No frozen verdict, interval or paper number changes.
- **Data.** 250's fitted service price and published sixteen-attempt cells
  ([analysis.json](../250-measured-currency/analysis.json)); 335's token charge curve
  ([analysis.json](../335-charge-curve/analysis.json)); F1's retained candidate rows under
  `work/f1/{blocks,work}` and the three bank runs, read as 250 did. Hashes
  are in `analysis.json` `provenance`; the scratch rows are the only input outside Git, cited there by
  hash, not copied in.
- **Two gates, both exact.** The measured replay at sixteen attempts reproduces 250's four published
  `U − Fresh` cells to **0.0 pp** (points and intervals), and 335's stored token cells reproduce
  176's published points to **8.9e-16 pp**. The only new replay is the same measured price at four
  attempts, with its bootstrap seed declared before it was read
  (`mc.seed('boot', label, 'U', 'fresh', 'b4')`).

## Method

1. **Measured replay.** 250's `replay_bank` at budgets 4 and 16 with its fitted service form
   `service_s = a·generated + b·prefilled + d·generated·(prefilled + generated/2)/1e6` (Goedel
   a = 0.0221, b = 1.051e-4, d = 0.0448, R² = 0.9995; DeepSeek uses 250's declared arm-mean
   fallback). The budget is 4/16 × each theorem's mean fresh-candidate measured seconds; orderings,
   sequences and seeds are F1's.
2. **Per-candidate implied charge.** For each U block F1 kept (9,556 on the two Goedel banks),
   `paid = b·prefix + d·generated·(prefilled+generated/2)/1e6` — its own prefill plus the generation's
   attention over the whole input; dividing by `a` and the prefix length gives `λ_eff`.
3. **Outcome-side reading.** `λ_out = 0.1 · (charge-0 − measured) / (charge-0 − charge-0.1)`;
   descriptive, interval half-width ~1.8 pp at sixteen attempts and ~0.9 pp at four.

## Result

**U − Fresh, pp of theorems, Goedel pool (400 theorems: 156 sealed ProofNet#-test + 244 miniF2F-test).**
Token cells are 335's joint-draw curve; measured cells are 250's price with the 95%
theorem-clustered interval.

| budget | measured service time | charge 0 | charge 0.1 | charge 0.3 | charge 1.0 |
| --- | --- | --- | --- | --- | --- |
| 16 attempts | **+2.19 (+0.38, +3.97)** | +2.21 (+0.42, +4.04) | +2.00 (+0.27, +3.77) | +1.36 (−0.28, +2.96) | −0.31 (−1.76, +1.06) |
| 4 attempts | **+2.39 (+1.56, +3.28)** | +2.43 (+1.62, +3.31) | +1.90 (+1.13, +2.72) | +0.87 (+0.18, +1.59) | −1.11 (−1.88, −0.36) |

The measured price reproduces the free-prefix cell, not the stress corner; at four attempts both it
and charge 0.1 sit above zero.

**Implied prefix charge.** `λ_eff` over F1's 9,556 retained U blocks (DeepSeek has no per-candidate
form):

| population | n | median | 10th pct | 90th pct | max |
| --- | ---: | ---: | ---: | ---: | ---: |
| Goedel pool | 9,556 | **0.0072** | 0.0053 | 0.0177 | 1.86 |
| miniF2F-test | 5,188 | 0.0074 | 0.0054 | 0.0172 | 0.76 |
| ProofNet#-test | 4,368 | 0.0071 | 0.0053 | 0.0180 | 1.86 |

The max is attention on the few 40k-token blocks; the median and 80% range are the reading.

**How uncertain is λ?** The candidate spread is not an uncertainty on the fit. Bootstrap resamples of
the same 54 timed requests give a median-statistic interval, a theorem-clustered resample (12 clusters)
the conservative version, and a leave-one-request-out jackknife needs no sampling model
([interval.py](interval.py), [interval.json](interval.json), seeds declared first):

| resample | median λ_eff | 95% interval | invalid fits (a,b,d not all > 0) |
| --- | ---: | ---: | ---: |
| request bootstrap (4,000) | 0.0079 | **0.0018 – 0.0191** | 657 / 4,000 |
| theorem-clustered (4,000) | 0.0085 | **0.0020 – 0.0204** | 463 / 4,000 |
| leave-one-request-out (54) | 0.0072 | range 0.0055 – 0.0081 | 0 / 54 |

So λ ≈ 0.007 is a point estimate of order 0.01, ~40x below 0.3 and far below the frozen 0.1 cell — a
qualitative claim that holds for every resample keeping the positive-coefficient form. That form matters:
12–16% of resamples break it (the declared `arm_mean` fallback; the unconditional `b/a` bootstrap in
[stress.json](stress.json) includes zero), and one host/batch is not transferable. The paper therefore says "descriptive" and quotes the interval, not "resolved".

**Does the paper's cell move?** `stress.py` re-runs the measured replay with b and d zeroed or tripled:
the point-fit replay reproduces the stored cells exactly, the sixteen-attempt cell moves by at most
0.03 pp and the four-attempt cell by at most 0.06 pp, and every variant keeps the sixteen-attempt cell
and the four-attempt interval above zero ([stress.json](stress.json)). Coefficient changes scale budget
and candidate cost together, so the interval is about λ, not +2.19/+2.39.

**Outcome-side reading.** `λ_out` = 0.010 (sixteen) and 0.008 (four) on the Goedel pool, agreeing with
the price-side median 0.0072 (per bank: miniF2F 0.005 / 0.010, ProofNet# 0.023 / 0.005 — noisy;
DeepSeek's fallback lands at −0.40 / +0.04, so its arm-mean price is *more* favourable than
generated-token pricing and the correspondence fails).

## What this says

- **The charge axis is a currency axis.** λ = 0 charges generated tokens only; λ = 1 charges the reused
  prefix like generated tokens. The measured price sits at λ ≈ 0.007, near the generated-token end; the
  frozen 0.3 primary is a stress point ~40x above it.
- **The free-prefix headline is the measured regime.** The 16/0.3 primary is partial at a prefix price
  ~40x the measured service price; at that price the sixteen-attempt gain is +2.19 (+0.38, +3.97) and
  the four-attempt gain +2.39 (+1.56, +3.28), inside the charge-0 cell.
- **The two readings agree.** The fitted price and the replay's position on the token curve land within
  ~1.4x (0.0072 vs 0.008–0.010): a coherence check, not an estimate.

## What this does not say

- **Not a measured latency or wall-clock saving:** 250's per-request service-second model on one host
  (H200), prefix caching off — not queueing, contention or money.
- **Not a general b/a ratio or a new confirmatory test:** 0.007 does not transfer without a new timing
  run, the 4-attempt measured cell has no frozen gate, and the 0.3 primary was fixed before this
  calibration existed.
- **Not a DeepSeek result:** measured +2.05 vs charge-0 +1.57 at sixteen.

## Compute

CPU only. The build (`build.py`) ran on login-1's host Python 3.9.25 + numpy: wall 1:07, user
0:32, sys 0:02, peak RSS 1.08 GB; 0 GPU-h, 0 Lean processes, 0 API calls, 0 model tokens. The
interval run (`interval.py`) took wall 35 s, user 7 s, sys 1 s there; 0 GPU, 0 Lean, 0
model tokens; `interval.json` ≈ 2.7 kB in Git. The replay stress (`stress.py`) took wall 5:28, user
136 s, sys 8 s; 0 GPU, 0 Lean, 0 model tokens; it reads the same 54 timing rows (sha256 in
`stress.json`) and generates nothing; `stress.json` ≈ 8 kB in Git. Storage: `analysis.json` ≈ 12 kB in
Git; inputs are 250/335/176's merged JSON plus F1's retained block rows and the three bank
runs on scratch (paths and hashes in `analysis.json` `provenance`; retained because 250/335 cite the
same rows).

## Reproduce

Gates must be exact; repeats are byte-identical.

```
python3 experiments/336-measured-charge/build.py
```

```
python3 experiments/336-measured-charge/interval.py
```

```
python3 experiments/336-measured-charge/stress.py
```
