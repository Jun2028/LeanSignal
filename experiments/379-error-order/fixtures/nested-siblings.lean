theorem t : True := by
  have h1 : True := by
    skip
  have h2 : (1 : Nat) = 2 := by
    norm_num
  trivial

-- The strongest counterexample to "first printed = first raised": two nested siblings where
-- a later line's parse-phase error prints before the earlier block's deferred summary. Lean
-- 4.36.0 and 4.9.0 print 5:5 unknown tactic, then 2:20 unsolved goals, then 4:29 unsolved
-- goals, then 1:20 unsolved goals (the `norm_num` tactic is unknown without Mathlib). No
-- frozen row in this record has that pattern, so the counts are unaffected; the fixture
-- exists so the README's "not a general law" sentence is testable.
