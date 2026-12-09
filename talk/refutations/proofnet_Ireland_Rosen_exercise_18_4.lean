import Mathlib

set_option maxHeartbeats 0

open Real
open scoped BigOperators


theorem proofnet_Ireland_Rosen_exercise_18_4_neg : ¬ (1729 = sInf (fun (n : ℕ) => ∃ x y z w : ℤ,
  x^3 + y^3 = n ∧ z^3 + w^3 = n ∧ x ≠ z ∧ x ≠ w ∧ y ≠ z ∧ y ≠ w)) := by 
  have h₀ : (0 : ℕ) ∈ {n : ℕ | ∃ x y z w : ℤ, x^3 + y^3 = n ∧ z^3 + w^3 = n ∧ x ≠ z ∧ x ≠ w ∧ y ≠ z ∧ y ≠ w} := by
    refine' ⟨1, -1, 2, -2, _⟩
    norm_num [add_assoc]
    <;>
    (try decide) <;>
    (try ring_nf) <;>
    (try norm_num) <;>
    (try decide)
    <;>
    (try ring_nf) <;>
    (try norm_num) <;>
    (try decide)
  
  have h₁ : sInf (fun (n : ℕ) => ∃ x y z w : ℤ, x^3 + y^3 = n ∧ z^3 + w^3 = n ∧ x ≠ z ∧ x ≠ w ∧ y ≠ z ∧ y ≠ w) = 0 := by
    have h₂ : IsLeast {n : ℕ | ∃ x y z w : ℤ, x^3 + y^3 = n ∧ z^3 + w^3 = n ∧ x ≠ z ∧ x ≠ w ∧ y ≠ z ∧ y ≠ w} 0 := by
      refine' ⟨h₀, _⟩
      intro n hn
      rcases hn with ⟨x, y, z, w, h₁, h₂, h₃, h₄, h₅, h₆⟩
      
      
      norm_num at h₁ h₂ ⊢
      <;>
      (try omega) <;>
      (try nlinarith [sq_nonneg (x + y), sq_nonneg (x - y), sq_nonneg (z + w), sq_nonneg (z - w),
        sq_nonneg (x + y - z - w), sq_nonneg (x + y + z + w)]) <;>
      (try ring_nf at h₁ h₂ ⊢) <;>
      (try omega) <;>
      (try nlinarith)
    
    have h₃ : sInf (fun (n : ℕ) => ∃ x y z w : ℤ, x^3 + y^3 = n ∧ z^3 + w^3 = n ∧ x ≠ z ∧ x ≠ w ∧ y ≠ z ∧ y ≠ w) = 0 := by
      apply h₂.csInf_eq
      <;>
      (try simp_all [Set.nonempty]) <;>
      (try norm_num) <;>
      (try
        {
          use 0
          <;>
          aesop
        }) <;>
      (try
        {
          use 1
          <;>
          aesop
        })
    exact h₃
  
  have h₂ : ¬ (1729 = sInf (fun (n : ℕ) => ∃ x y z w : ℤ, x^3 + y^3 = n ∧ z^3 + w^3 = n ∧ x ≠ z ∧ x ≠ w ∧ y ≠ z ∧ y ≠ w)) := by
    rw [h₁]
    <;> norm_num
    <;> simp_all [Set.nonempty]
    <;> aesop
  
  exact h₂