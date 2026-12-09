theorem t : True := by
  have h : (1 : Nat) = 2 := by
    norm_num
  trivial
