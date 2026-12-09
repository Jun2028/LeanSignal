import Mathlib

set_option maxHeartbeats 0

open Topology Filter Real Complex TopologicalSpace Finset
open scoped BigOperators


theorem proofnet_Rudin_exercise_5_2_neg : ¬ (∀ {a b : ℝ}
  {f g : ℝ → ℝ} (hf : ∀ x ∈ Set.Ioo a b, deriv f x > 0)
  (hg : g = f⁻¹), StrictMonoOn f (Set.Ioo a b) ∧
  DifferentiableOn ℝ g (Set.Ioo a b) ∧
  ∀ x ∈ Set.Ioo a b, deriv g (f x) = 1 / deriv f x) := by 
  intro h
  have h₁ : False := by
    
    have h₂ := h (a := 0) (b := 2) (f := fun x => x) (g := fun y => 1 / y)
    
    have h₃ : ∀ (x : ℝ), x ∈ Set.Ioo (0 : ℝ) 2 → deriv (fun x : ℝ => x) x > 0 := by
      intro x hx
      simp [deriv_id]
      <;> norm_num at hx ⊢ <;> linarith
    
    have h₄ : (fun y : ℝ => (1 : ℝ) / y) = (fun x : ℝ => x)⁻¹ := by
      funext y
      simp [Pi.inv_apply, inv_eq_zero]
      <;>
      field_simp <;>
      ring_nf <;>
      simp_all
      <;>
      aesop
    
    have h₅ := h₂ h₃ h₄
    
    have h₆ : StrictMonoOn (fun x : ℝ => x) (Set.Ioo (0 : ℝ) 2) := h₅.1
    have h₇ : DifferentiableOn ℝ (fun y : ℝ => (1 : ℝ) / y) (Set.Ioo (0 : ℝ) 2) := h₅.2.1
    have h₈ : ∀ (x : ℝ), x ∈ Set.Ioo (0 : ℝ) 2 → deriv (fun y : ℝ => (1 : ℝ) / y) ( (fun x : ℝ => x) x) = 1 / deriv (fun x : ℝ => x) x := by
      intro x hx
      exact h₅.2.2 x hx
    
    have h₉ : deriv (fun y : ℝ => (1 : ℝ) / y) ( (fun x : ℝ => x) (1 : ℝ)) = 1 / deriv (fun x : ℝ => x) (1 : ℝ) := h₈ 1 (by norm_num)
    have h₁₀ : deriv (fun y : ℝ => (1 : ℝ) / y) ( (fun x : ℝ => x) (1 : ℝ)) = -1 := by
      have h₁₁ : deriv (fun y : ℝ => (1 : ℝ) / y) (1 : ℝ) = -1 := by
        
        have h₁₂ : deriv (fun y : ℝ => (1 : ℝ) / y) (1 : ℝ) = -1 := by
          
          norm_num [deriv_div, differentiableAt_const, differentiableAt_id, mul_comm]
          <;>
          field_simp <;>
          ring_nf <;>
          norm_num <;>
          linarith
        exact h₁₂
      simpa using h₁₁
    have h₁₁ : 1 / deriv (fun x : ℝ => x) (1 : ℝ) = (1 : ℝ) := by
      norm_num [deriv_id]
    have h₁₂ : deriv (fun y : ℝ => (1 : ℝ) / y) ( (fun x : ℝ => x) (1 : ℝ)) ≠ 1 / deriv (fun x : ℝ => x) (1 : ℝ) := by
      rw [h₁₀, h₁₁]
      <;> norm_num
    exact h₁₂ (by simpa using h₉)
  exact h₁