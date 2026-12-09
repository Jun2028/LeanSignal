import Mathlib

set_option maxHeartbeats 0

open Filter Set TopologicalSpace
open scoped Topology


theorem proofnet_Munkres_exercise_29_4_neg : ¬ (∀ [TopologicalSpace (ℕ → Icc 0 1)], ¬ LocallyCompactSpace (ℕ → Icc 0 1)) := by 
  have h_main : (∀ [TopologicalSpace (ℕ → Icc 0 1)], ¬ LocallyCompactSpace (ℕ → Icc 0 1)) → False := by
    intro h
    
    have h₁ : ¬ LocallyCompactSpace (ℕ → Icc 0 1) := by
      
      have h₂ := h (inferInstance)
      simpa using h₂
    
    have h₃ : LocallyCompactSpace (ℕ → Icc 0 1) := by
      
      infer_instance
    exact h₁ h₃
  
  intro h
  exact h_main h