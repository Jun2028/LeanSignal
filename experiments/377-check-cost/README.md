# 377: what a check costs — retrying a failed statement or refuting it

**A refutation check costs 1.33× the generated tokens of a retry check on the same survivors
(95% 1.22-1.46), because most survivors of eight failures are true statements and asking for the
negation of a true statement is a long failed search. At equal tokens, the eight-failure margin
falls from **+1.94** to **+1.62** verified statements per 100 survivors (95% -0.09 to +3.57;
95.85% of bootstrap replicates positive): still positive under record 369's resolved rule, but
only just. The margin survives a refutation check costing up to **6.4×** a retry (the
pre-declared interpolated tolerance; whole checks: two, i.e. 4×). The
pre-registered point switch at five is **not** cost-robust: at equal tokens its interpolated
margin is +0.007 per 100 (51% of replicates positive), the measured budget buys six whole
refutation checks where the margin is exactly zero, and a positive margin needs seven — a
refutation check 14% cheaper than measured. In Lean CPU the sign reverses — a refutation check
uses **0.86×** a retry's seconds — so this is a generation-cost result, not a verifier one.**

Frozen before the read: [PLAN.md](PLAN.md), [freeze.json](freeze.json); the read is
[analysis.json](analysis.json); module [`check_cost.py`](../../leansignal/analysis/check_cost.py).

## Question

Record 369 asks what a failed check should change next. On the audited ProofNet# bank it compares
**eight further checks spent retrying** a failed statement with eight spent **searching the
statement's negation** (ask the prover for a proof of the negation; Lean certifies a counterexample
or rejects it). At eight failures the refutation arm returns 2.6 and the retry arm 0.6 verified
statements per 100 survivors, a +1.9 margin. The comparison holds the **number** of checks fixed.
The two checks are different tasks, so the same number need not cost the same. This record prices
both on the saved draws and re-reads the margin at equal tokens and at equal Lean CPU.

## What was measured

No new generation and no Lean run. The population, pass bits and survivors are record 369's own
`build_sources()` output (60 audited-false + 305 audited-true ProofNet# statements, 16 saved
Goedel-ProVer-V2-8B samples each, and 323's first eight negation samples on the 60 false rows).
Prices are read from the same draws' saved generation rows (`output_tokens`) and verify rows
(`cpu_seconds`):

| cell at depth 8 | statements | draws | mean tokens/check | median | 40k-truncated |
| --- | ---: | ---: | ---: | ---: | ---: |
| retry, false survivors | 59 | 472 | 14,738 | 9,548 | 17.4% |
| retry, true survivors | 250 | 2,000 | 12,340 | 7,572 | 14.3% |
| refutation, false rows (323 cued) | 60 | 480 | 13,335 | 8,480 | 14.6% |
| refutation, true rows (323 guard) | 60 | 480 | 17,899 | 11,174 | 25.0% |

The true-cell refutation price is measured on 323's `cued-true` guard, 60 audited-true
statements asked the same negation question; it is the only saved measurement of that cost, and a
hash sample of the same hard-true population as the eight-failure survivors. The action prices weight the cells by the survivor false share
`p_8 = 19.1%`: retry **12,798** tokens per check, refutation **17,027**, ratio `rho = 0.752`. The
false cells alone would say the opposite (a refutation check is cheaper than a retry); the mix,
not the task, decides the sign. The Lean prices show the other direction: retry **6.17** CPU-s,
refutation **5.34** (ratio 1.16), because most refutation CPU is spent before a goal and the
truncated quarter never reaches Lean.

## Result

At depth 8, with the same **token** budget as eight retry checks the loop can buy 6.01 refutation
checks; `b_f(6.01) = 11.9%` of surviving false statements are disproved instead of `13.6%` at
eight. The equal-token margin is +1.62 per 100, against +1.94 at equal checks.

| depth 8 | equal checks (369) | equal tokens | equal Lean CPU |
| --- | ---: | ---: | ---: |
| refutation checks bought | 8 | 6.01 | 8 (capped; CPU 0.86×) |
| disproof rate on false survivors | 13.6% | 11.9% | 13.6% |
| margin per 100 survivors | +1.94 | **+1.62** | +1.94 |
| 95% bootstrap | +0.3 to +3.8 | -0.09 to +3.57 | 0.0 to +3.9 |
| replicates positive | 98.15% | **95.85%** | 97.7% |
| price tolerance (refutation/retry) | — | **6.4×** (1.33-20) | **6.4×** |
| minimum whole checks for a positive margin | 2 | 2 | 2 |

The equal-check interval and its 98.15% are record 369's own 2,000-replicate bootstrap; the
equal-token and equal-Lean cells are this record's 377 bootstrap (the resample stream differs), so
the intervals are not directly comparable across columns.

The pre-declared materiality rule (0.5 per 100) is not met — the correction is 0.32 — but the
corrected margin is the honest number beside the equal-check one. The tolerance is read two ways. In the pre-declared linear interpolation the
margin vanishes at 1.25 refutation checks, a 6.4× price; a loop buys whole checks, and the
surviving yield is a step, so the operative statement is that the margin is positive from two
checks on, i.e. up to 4× the measured price. At the frozen point switch of five failures the
correction is decisive: +0.32 per 100 at equal checks becomes **+0.007** at equal tokens by
interpolation (51% of replicates positive), and at the measured price the token budget buys
**six** whole refutation checks, where the margin is **exactly zero** (59/315 × 7/59 =
256/315 × 7/256). Seven checks would give back +0.32, but they need 8/7 = 1.143× the retry price
against the measured 1.328× — a refutation check 14% cheaper, or a 16% larger budget. The
pre-registered point switch survives only at equal checks; the eight-failure margin clears its
threshold by a wide margin.

**The price of a verified result.** At eight failures one certified disproof costs **5.3M**
generated tokens against **15.8M** for one retried proof (ratio 3.0, 95% 0.75-9.1) — a disproof
is about a third of the token bill of a proof, because the retry almost never lands. The interval
is wide because the retry yield is two statements in 250.

## What it changes

- **A number that was circulating.** The paper packet's comment and the 20th critic quote
  "the negation arm's token ratio (0.92× per check)". That ratio is measured on the false rows
  alone. The decision prices the action on the depth-8 survivor mix, where it is **1.33× dearer**,
  and the packet must not use 0.92 as the cost caveat without the mix.
- **The `w` trade is unchanged in structure.** The margin still counts a disproof as one proof.
  The cost correction is a second sensitivity beside `w` (362's decision page gives the
  count-only break-even); it does not settle the value question.
- **A cost-robustness number.** At depth 8 the margin needs two whole refutation checks, so a
  check up to 4× a retry keeps it positive (the interpolated tolerance is 6.4×); the measured
  1.33× is well inside. At depth 5 it needs seven whole checks and the measured price buys six,
  where the margin is exactly zero; that point switch is not cost-robust.

## What it does not say

One prover, one audited bank, one decoding configuration. Tokens are the decode price, not
wall-clock engine time; the A40 minutes are a linear estimate at 81.5 tokens/s. Lean CPU is re-read from the saved
runs under the frozen 016 policy, not re-timed. The guard price is a proxy for the true survivors.
A disproof is not a proof of the intended theorem, so the price comparison counts verified results
equally and cannot choose `w`. This record does not re-estimate the failure-depth curve, does not
certify a switch (369's test half still does not resolve one), and does not price a stronger
prover, a larger bank, a live queue or a second audit label version.

## Reproduce

```bash
python3 -m leansignal.analysis.check_cost self-test
python3 -m leansignal.analysis.check_cost check-freeze
python3 -m leansignal.analysis.check_cost analyse
```

The read reproduces record 369's direct table (`p_k`, `q_t(k)`, `a_f(k)`, `b_f(k)`, `margin`) for
`k = 0..8` within 1e-9 from the same `build_sources()` call, or refuses to report. `freeze.json`
covers 982 source files: 742 original generation/verify files (61 false, 310 true, each with its
generation and verify rows) and 240 negation/guard files (60 generation and 60 verify rows for
each of `cued-false` and `cued-true`). `analysis.json`'s `sources` block is record 369's 431-file
verify manifest. The bootstrap is 2,000 theorem-level replicates, seed 377, resampling the false,
true and guard statements independently.

## Compute

CPU only: JSON/JSONL reads of saved rows, SHA-256 manifests, one 2,000-replicate bootstrap. The
committed read measured **31.1 s wall and 29.2 CPU-s** in the module's own `resource` window on
the login host; peak RSS 3.4 GB (the saved draws are held in memory). No
GPU, Lean, generation, API or model call; no cache staged.
