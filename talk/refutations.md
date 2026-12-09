# The certified counterexamples

**What this is.** A failed Lean check does not say whether the statement or the proof is at fault.
Asking the prover for the **negation** of the statement gives a sound answer: if Lean accepts the
proof, the formal statement is false, whatever any label says. On the external audit's
mis-formalised population this works for **10 of 60 statements** (16.7%, exact 95% 8.3–28.5;
development 7 of 31, test 3 of 29), with **none of 60** audited-true controls (0-count, 8 draws
each, exact upper 6.0%). This page holds all ten certificates: seven development, three test.

The files are the prover's own output, kept verbatim. They are not elegant — the model writes
shotgun tactic chains — but each compiles against the pinned toolchain and ends with a proof of
`¬ (formal statement)`, checked for `propext, Classical.choice, Quot.sound` and no `sorryAx`.

| theorem | split | the audit's error type | the counterexample | first verified draw |
| --- | --- | --- | --- | ---: |
| `proofnet_Ireland_Rosen_exercise_5_13` | dev | missing implicit premise | `p = -13`, `x = 2` | 5 of 16 |
| `proofnet_Ireland_Rosen_exercise_4_8` | dev | misunderstanding of Mathlib | `p = 5`, `a = 0` | 2 of 16 |
| `proofnet_Ireland_Rosen_exercise_18_4` | dev | missing implicit premise | `0 = 1^3 + (-1)^3 = 2^3 + (-2)^3` | 2 of 16 |
| `proofnet_Artin_exercise_13_4_10` | dev | missing implicit premise | `p = 2`, `r = 0` | 7 of 16 |
| `proofnet_Axler_exercise_4_4` | dev | misunderstanding of Mathlib | the zero polynomial | 2 of 16 |
| `proofnet_Pugh_exercise_3_63b` | dev | misunderstanding of the informal statement | the terms `1/(k log^0 k)` tend to `0` | 6 of 16 |
| `proofnet_Rudin_exercise_5_2` | dev | misunderstanding of Lean | `f = id`, `g = y => 1/y`, at `x = 1` | 11 of 16 |
| `proofnet_Ireland_Rosen_exercise_1_30` | test | misunderstanding of the informal statement | `n = 0`: the empty sum is `0` | 1 of 16 |
| `proofnet_Ireland_Rosen_exercise_4_6` | test | misunderstanding of Mathlib | `p = 3`, `n = 1`: `3 ≡ 0 (mod 3)` | 2 of 16 |
| `proofnet_Munkres_exercise_29_4` | test | misunderstanding of Mathlib | the product topology on `ℕ → Icc 0 1` is locally compact | 15 of 16 |

The 43 verified draws are listed per statement in [`refutations/index.json`](refutations/index.json);
eight of the ten were caught within eight draws, the two latest (Rudin 5.2, Munkres 29.4) at draws
11 and 15.

## Three, in the prover's words

**Ireland–Rosen 5.13.** *Any prime divisor of `x^4 - x^2 + 1` is 1 modulo 12.* The formal statement
quantifies over `p : ℤ`, so "prime" is `Prime p` in the integers, and `-13` is a prime divisor of
`2^4 - 2^2 + 1 = 13`:

```lean
theorem proofnet_Ireland_Rosen_exercise_5_13_neg : ¬ (∀ {p x: ℤ} (hp : Prime p)
  (hpx : p ∣ (x^4 - x^2 + 1)), p ≡ 1 [ZMOD 12]) := by
  have h_main : ∃ (p x : ℤ), Prime p ∧ p ∣ (x^4 - x^2 + 1) ∧ ¬(p ≡ 1 [ZMOD 12]) := by
    use -13, 2
```

The defect is a missing sign hypothesis: the informal "prime divisor" means a positive one; the
audit's label is `missing_implicit_premise`.

**Artin 13.4.10.** *If a prime `p` has the form `2^r + 1`, it has the form `2^(2^k) + 1`.* The
formal statement takes `r : ℕ`, so `r = 0`: `2 = 2^0 + 1`, and `2` is not `2^(2^k) + 1` for any `k`.
The certificate instantiates both sides (`use 2`, `use 0`), so the printed docstring is refuted
literally; the audit's reading is a defect only with the implicit premise `r ≥ 1` (or `p` odd).

**Pugh 3.63b.** *The series `Σ 1/(k (log k)^p)` diverges for `p ≤ 1`.* The formal statement does
not mention the series; it says the **terms** do not converge. At `p = 0` the terms are `1/k`, which
tend to `0`, so the formal statement is false while the informal one is true. This is the one case
of a *different claim* rather than a boundary case; the audit's label is
`misunderstanding_of_informal_statement`.

## The other three

**Ireland–Rosen 1.30.** *`1/2 + 1/3 + … + 1/n` is not an integer.* The formal sum is
`∑ i : Fin n, 1/(n+2)` — `n` copies of `1/(n+2)`, not the harmonic sum — and `n = 0` is allowed,
where the empty sum is `0`. The certificate refutes it at `n = 0`, `a = 0`
(`misunderstanding_of_informal_statement`).

**Ireland–Rosen 4.6.** *If `p = 2^n + 1` is a Fermat prime, `3` is a primitive root modulo `p`.*
The formal statement allows `n = 1`, so `p = 3` is prime and `3 = 2^1 + 1`, while `3` is `0` in
`ZMod 3` and has no multiplicative order `3`. The unstated premise is the theorem's usual scope, a
Fermat prime above `3` (`misunderstanding_of_mathlib`).

**Munkres 29.4.** *`[0,1]^ω` is not locally compact in the uniform topology.* The formal statement
quantifies over *every* topology on `ℕ → Icc 0 1`, so it asserts that no topology makes the function
space locally compact. The product topology does: compact by Tychonoff, hence locally compact, and
the certificate instantiates the statement there. The formalisation lost the uniform topology
(`misunderstanding_of_mathlib`).

## What the ten share

Six of the ten fail at a boundary value an unstated hypothesis would exclude: a negative integer
prime, the zero polynomial, `a = 0`, `r = 0`, `p = 3`, an infimum attained at `0`. Two state a
different object than the informal claim — the terms of a series instead of its sum, an arbitrary
topology instead of the uniform one — one reads Lean's pointwise inverse `f⁻¹` as the inverse
function, and Ireland–Rosen 1.30 has both a wrong summand and `n = 0`. So the search finds
**formalisation defects**, not counterexamples to the intended mathematics: the defect is in what
the formal statement says, and a proof of its negation is a precise, checkable specification of the
bug.

The ten are not one book's accident: they span six of the audit's textbooks (Ireland–Rosen 5,
Artin 1, Axler 1, Pugh 1, Rudin 1, Munkres 1). For the development seven, dropping any one textbook
leaves the pooled rate between 15.4% and 25.9% (a post hoc descriptive cut of the same frozen rows).

## The price

On the development half the false arm generated 496 draws in **3.51 GPU-hours** and verified them in
**3,681 Lean CPU-seconds**: about 7 GPU-minutes per statement tested, and about 30 GPU-minutes and
526 Lean CPU-seconds per caught statement (the 21 draws sit on 7 statements, so a caught statement
is not a free retry). The test half's 464 draws are priced in the experiment record's Compute
section; adding them changes no certificate.

## What they establish, and what they do not

- **Established.** The formal statement is false as written, because Lean checks the proof term; the
  witness is concrete (`-13`, `0`, the zero polynomial, the product topology) and checkable by hand;
  the cost is measured, not estimated.
- **Not new mathematics, and not the benchmark's failure rate.** The audit selected these 60 and
  refuted 57 itself: 10 of 60 is recall at 16 samples. Among the 308 audited ProofNet# statements in
  the 16-check failure population (these 60 plus the 248 audited-true rows this prover does not
  solve), 60 carry the audit's false label — **19.5%** (one is provable at 10/16, so strictly 59 of
  307) — and run on that population the search would certify **10 of 308, about 3%** (1.6-5.6%
  across the recall interval), assuming none of the 248 is refutable (see the guard bound below).
  The 16.7% is recall among known-false statements; 3% is the benchmark's end-to-end yield. A
  proving queue's false rate is unmeasured, the input a cost decision still needs.
- **Not a soundness guarantee for the guard.** 0 of 60 is a 0-count with a 6.0% upper bound (the
  valid half is 14.9% exposure-adjusted for truncated draws); the clean guard is 0 of 51, upper
  7.0%.
- **Not *the* statement.** A refutation is about the Lean text as written; for the Artin row the
  printed docstring is literally false.

## Files and provenance

- `refutations/<theorem>.lean` — the ten certificates, verbatim, one per statement (first verified
  draw); `refutations/index.json` — per statement the audit's error type, the draws that verified,
  the code sha256, the frozen row paths, and the model and Lean/Mathlib pins.
- `refutations.py` — rebuilds the certificates from the frozen rows (`--write`) and fails
  (`--check`) if a count, hash or certificate moves, using the same extractor the study used.
- Counts and prices: `experiments/323-negation/README.md`; the labels:
  [POPULATION_LABELS.md](../experiments/323-negation/POPULATION_LABELS.md).

The pinned verification is Lean 4.9.0 with Mathlib `f0957a7`; the model is Goedel-Prover-V2-8B
(BF16, 16 samples per statement, temperature 1.0, top-p 0.95, 40,960-token context). Re-check a
certificate in a Lean project with that Mathlib pin; each file is self-contained apart from
`import Mathlib`.
