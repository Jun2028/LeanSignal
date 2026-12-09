# 349: does the composed loop hold on a third bank? The 2x2 on sealed Lean Workbook

**PARTIAL.** At half a check per theorem (224 checks over 448 theorems), the free length
allocation replicates resolutely on the sealed Lean Workbook bank: LEN+SEQ solves **70** against
round-robin's **50.6** (+19.4, 11.8 to 29.0). The pool adds on top of it **+4.0 files (−5 to
+12)**, the miniF2F scale but unresolved at 85 mixed theorems (MDE 12.1). The full loop policy
(length + vote) solves **74** against **50.6** (+23.4, 13.0 to 34.6). The frozen rule required
both legs' lower bounds above zero; only the allocation leg clears its bound, so the verdict is
PARTIAL, and the composition claim stays bounded to the two miniF2F banks where 346 resolved it
pooled (+14.0, 3.0 to 24.0).

| sealed Lean Workbook (448 theorems, 8 samples) | RR | LEN | gain (95%) |
| --- | ---: | ---: | ---: |
| SEQ (first attempt) | 50.6 | **70.0** | **A: +19.4 (11.8, 29.0)** |
| VOTE (most agreeing) | 55.2 | **74.0** | **A': +18.8 (10.8, 28.6)** |
| pool on top (C / S) | S: +4.6 (−1.1, 10.0) | C: +4.0 (−5, 12) | — |
| interaction I | +4.0 vs +4.6 point; **−0.6 (−6.5, +4.9)** | | additive, not amplification |

## The question

346 priced the composed loop on the two sealed miniF2F-test banks at 16 samples with the fitted
prompt-state score as the allocation lever: the pool added +14.0 (3.0 to 24.0) on top of the
ordering, pooled. The scorer is a model forward pass plus a fit, deployable only inside a bank
family with its own valid counterpart. Strategy's Bet 2 named the next read: the composed loop at
eight samples, on a non-miniF2F bank. This read swaps in the free allocation lever 291
pre-registered — ascending prompt length, no fitted parameter, 79% of the sealed allocation gain
— and 346's 2x2, on the bank 344 already read for the vote alone. If the pool adds on top of
the free order here, the deployable loop ("order by prompt length, keep the agreeing proof") is
fully label-free and the paper's loop sentence stops being miniF2F-bound at 16 samples. If it
does not, the composition claim is bounded to miniF2F.

## Design (frozen before the sealed read)

[PLAN.md](PLAN.md); one sealed read; [freeze.json](freeze.json) pins the module, the plan, the
helper modules, the bank (448 theorems x 8 samples; `net_manifest` over bank.json, protocol and
every `gen/test` + `verify/test` file) and both label-free orders (vote-orders.json, built from
generations and verifier code hashes only; length-order.json, from the bank's shipped prompts).
2 x 2, budgets 0.1/0.25/0.5/0.75/1 with b = 0.5 primary, exactly as 346.

- **Allocation** `RR` = verifier-only round-robin over 200 seeded theorem orders; `LEN` =
  ascending prompt length, ties by bank row order. In this bank the prompt is a constant
  341-char wrapper plus statement, so the LEN order is the statement-length order up to a
  constant (verified across all 448 rows).
- **Attempt order** `SEQ` = 236's frozen permutation family (`seed_int('check-attempt', bank,
  theorem, 0)` at pool size 8); `VOTE` = descending `text5` (340's label-free mean Jaccard of
  proof-body 5-word shingles with the loaded siblings), ties by sample id, unloaded last.
- **Population** is 144's (3584 verify rows, 131 length stops, 0 code-hash mismatches);
  unloaded attempts never passed (0 of 131), so Y is the verifier flag restricted to loaded
  attempts exactly. Never/always/mixed = 305/58/85 (143 solvable of 448; the bank is harder than
  miniF2F's ~101-117 per 244).

## Frozen result (b = 0.5, 224 checks)

| contrast | point | 95% | MDE (80%) |
| --- | ---: | --- | ---: |
| **A, allocation alone** (LEN+SEQ − RR+SEQ) | **+19.4** | **+11.8 to +29.0** | 12.2 |
| **A', allocation on top of vote** | **+18.8** | **+10.8 to +28.6** | 12.7 |
| **C, pool on top of allocation** | **+4.0** | **−5.0 to +12.0** | 12.1 |
| S, pool alone | +4.6 | −1.1 to +10.0 | 8.0 |
| T, composed loop vs RR+SEQ | +23.4 | +13.0 to +34.6 | 15.2 |
| I, interaction (C − S) | −0.6 | −6.5 to +4.9 | — |

**Verdict: PARTIAL.** The frozen rule required C's and A''s lower bounds above zero; C's is
−5.0. The pooled-budget sweep (analysis.json `contrasts`) shows the same shape at 0.25 and 0.75;
at b = 1 the allocation is structurally inert and VOTE solves 110 of 448 against SEQ's 101.

**Gates (both passed before the verdict was written):** population census
448/3584/0/305/58/85; the reproduction of 344's frozen policy through this module's matrices —
top-of-VOTE solves exactly **52** of the 85 mixed theorems against expected **44.339** (344's
44.3). The reproduction gate caught one bookkeeping divergence during development: this module's
first gate instance priced expected with all-8 denominators (44.000 vs the frozen 44.3); 344's
`policy()` prices over loaded attempts, and the gate now mirrors that definition. The fix
changes only the gate's comparison; the 2x2 estimands use Y directly; the run was re-frozen with the fixed gate before
the single sealed analyse.

## What it changes

- **The free allocation generalizes; the pool term now has a size bound.** The length order
  (+19.4) is a resolved, fully label-free allocation rule on a third bank. The pool term reads
  +4.0 here against +4.0 (Goedel) / +10.0 (DeepSeek) per-bank in 346 — same direction, same
  scale — but 85 mixed theorems cannot resolve a term smaller than ~12 theorems (MDE 12.1), so
  the paper's pooled composition sentence stays miniF2F-bound and this bank is consistent with
  it rather than confirming it. A null is not a negative.
- **Additive, not amplification, again.** I = −0.6 (−6.5, +4.9) mirrors 346's +3.1 (−6.0,
  +11.1): the two levers spend different checks; neither repairs the other.
- **The deployable loop still wins big here.** Length + vote beats round-robin + first attempt by
  +23.4 (13.0 to 34.6) — a policy a practitioner can run with no scorer and no fit — and 344's
  standalone vote read (+9.0 pp, 1.5-16.5) was priced on mixed theorems with a pass-rate
  reference, a different denominator from this budget-solved contrast (+4.6, −1.1 to 10.0); the
  two are consistent, not contradictory.

## Caveats

- One prover (Goedel-ProVer-V2-8B), one bank family, one pool size (8). A difference from 346
  can be a pool-size effect.
- The allocation is the free length order, not the fitted prompt score; this read cannot price
  the score's unique +15 (+3 to +29) on this bank.
- Same mechanism caveat as 344: shared idioms against correct reasoning stay entangled; no
  clean-subgroup control on this bank.
- MDE for C is 12.1 theorems: this bank was never powered to resolve 346's per-bank +4/+10; the
  point +4.0 is reported as an estimate with its interval, not as a confirmation.

## Reproduce

```bash
python3 -m leansignal.analysis.two_level_lw pilot
python3 -m leansignal.analysis.two_level_lw build-orders --out experiments/349-twolevel-lw/vote-orders.json
python3 -m leansignal.analysis.two_level_lw build-length --out experiments/349-twolevel-lw/length-order.json
python3 -m leansignal.analysis.two_level_lw freeze --out experiments/349-twolevel-lw/freeze.json
python3 -m leansignal.analysis.two_level_lw analyse \
  --freeze experiments/349-twolevel-lw/freeze.json \
  --orders experiments/349-twolevel-lw/vote-orders.json \
  --length experiments/349-twolevel-lw/length-order.json \
  --out experiments/349-twolevel-lw/analysis.json
```

## Compute

CPU only (host gpu-login): pilot 6 s wall, build-orders 7 s wall, analyse 21 s wall /
20 CPU-s / 90 MB peak RSS. No GPU, Lean, API, generation or model call. The bank tree is
read-only under `data/129-lean-workbook/bank/`.
