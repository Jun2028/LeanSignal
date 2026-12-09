import Mathlib

set_option maxHeartbeats 0

open Real
open scoped BigOperators


theorem proofnet_Ireland_Rosen_exercise_4_8_neg : ¬ (∀ {p : ℕ} {a : ZMod p} (hp : Odd p) (hp' : p.Prime), IsPrimitiveRoot a p ↔ (∀ q : ℕ, q ∣ (p-1) → q.Prime → ¬ a^((p-1)/q) = 1)) := by 
  have h_main : ¬ (∀ {p : ℕ} {a : ZMod p} (hp : Odd p) (hp' : p.Prime), IsPrimitiveRoot a p ↔ (∀ q : ℕ, q ∣ (p-1) → q.Prime → ¬ a^((p-1)/q) = 1)) := by
    intro h
    have h₁ := h (p := 5) (a := 0) (hp := by decide) (hp' := by decide)
    have h₂ : ¬IsPrimitiveRoot (0 : ZMod 5) 5 := by
      intro h₃
      have h₄ := h₃.isUnit
      norm_num [ZMod.nat_cast_self, ZMod.nat_cast_self] at h₄
      <;> contradiction
    have h₃ : (∀ q : ℕ, q ∣ (5 - 1) → q.Prime → ¬ (0 : ZMod 5) ^ ((5 - 1) / q) = 1) := by
      intro q hq₁ hq₂
      have h₄ : q = 2 := by
        have h₅ : q ∣ 4 := by simpa using hq₁
        have h₆ : q.Prime := hq₂
        have h₇ : q ≤ 4 := Nat.le_of_dvd (by norm_num) h₅
        interval_cases q <;> norm_num [Nat.Prime] at h₆ ⊢ <;> omega
      rw [h₄]
      norm_num [ZMod.nat_cast_self, ZMod.nat_cast_self]
      <;> decide
    have h₄ : IsPrimitiveRoot (0 : ZMod 5) 5 ↔ (∀ q : ℕ, q ∣ (5 - 1) → q.Prime → ¬ (0 : ZMod 5) ^ ((5 - 1) / q) = 1) := by simpa using h₁
    have h₅ : IsPrimitiveRoot (0 : ZMod 5) 5 := by tauto
    tauto
  exact h_main