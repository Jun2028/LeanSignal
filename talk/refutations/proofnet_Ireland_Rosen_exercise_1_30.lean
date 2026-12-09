import Mathlib

set_option maxHeartbeats 0

open Real
open scoped BigOperators


theorem proofnet_Ireland_Rosen_exercise_1_30_neg : ¬ (∀ {n : ℕ}, ¬ ∃ a : ℤ, ∑ i : Fin n, (1 : ℚ) / (n+2) = a) := by 
  have h_main : (∀ {n : ℕ}, ¬ ∃ a : ℤ, ∑ i : Fin n, (1 : ℚ) / (n+2) = a) → False := by
    intro h
    have h₁ := h (n := 0)
    have h₂ : ∃ a : ℤ, ∑ i : Fin 0, (1 : ℚ) / (0 + 2) = a := by
      use 0
      simp
      <;> norm_num
    exact h₁ h₂
  
  have h_final : ¬ (∀ {n : ℕ}, ¬ ∃ a : ℤ, ∑ i : Fin n, (1 : ℚ) / (n+2) = a) := by
    intro h
    exact h_main h
  
  exact h_final