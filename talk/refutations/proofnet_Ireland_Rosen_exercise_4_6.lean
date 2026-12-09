import Mathlib

set_option maxHeartbeats 0

open Real
open scoped BigOperators


theorem proofnet_Ireland_Rosen_exercise_4_6_neg : ¬ (∀ {p n : ℕ} (hp : p.Prime) (hpn : p = 2^n + 1), IsPrimitiveRoot (3 : ZMod p) p) := by 
  have h_main : ¬ (∀ {p n : ℕ} (hp : p.Prime) (hpn : p = 2^n + 1), IsPrimitiveRoot (3 : ZMod p) p) := by
    intro h
    have h₁ : IsPrimitiveRoot (3 : ZMod 3) 3 := by
      have h₂ : ∀ {p n : ℕ} (hp : p.Prime) (hpn : p = 2^n + 1), IsPrimitiveRoot (3 : ZMod p) p := h
      have h₃ : IsPrimitiveRoot (3 : ZMod 3) 3 := h₂ (p := 3) (n := 1) (by decide) (by norm_num)
      exact h₃
    
    have h₂ : ¬IsPrimitiveRoot (3 : ZMod 3) 3 := by
      intro h₃
      have h₄ := h₃.1
      norm_num [ZMod.nat_cast_self] at h₄
      <;> simp_all [ZMod.nat_cast_self]
      <;> contradiction
    exact h₂ h₁
  exact h_main