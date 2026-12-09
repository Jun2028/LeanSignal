import Mathlib

set_option maxHeartbeats 0

open Real
open scoped BigOperators


theorem proofnet_Ireland_Rosen_exercise_5_13_neg : ¬ (∀ {p x: ℤ} (hp : Prime p)
  (hpx : p ∣ (x^4 - x^2 + 1)), p ≡ 1 [ZMOD 12]) := by 
  have h_main : ∃ (p x : ℤ), Prime p ∧ p ∣ (x^4 - x^2 + 1) ∧ ¬(p ≡ 1 [ZMOD 12]) := by
    use -13, 2
    constructor
    · 
      norm_num [Int.prime_iff_natAbs_prime, Nat.prime_iff]
      <;> decide
    · constructor
      · 
        norm_num [Int.emod_eq_emod_iff_emod_sub_eq_zero]
      · 
        norm_num [Int.ModEq, Int.emod_eq_emod_iff_emod_sub_eq_zero]
        <;> decide
  
  have h_final : ¬ (∀ {p x: ℤ} (hp : Prime p) (hpx : p ∣ (x^4 - x^2 + 1)), p ≡ 1 [ZMOD 12]) := by
    intro h
    obtain ⟨p, x, hp, hpx, hnp⟩ := h_main
    have h₁ := h hp hpx
    contradiction
  
  exact h_final