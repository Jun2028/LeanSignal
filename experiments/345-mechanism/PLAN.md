# 345: where does proof-text agreement live — tactic choice or statement echo?

Descriptive mechanism ablation on the saved sealed miniF2F-test banks
(same 340 population: finish_reason `stop`, restorable code, mixed theorems
only, 16 samples). No new hypothesis test and no GO: 340's frozen candidate
stays `text5` regardless of this read. No head is selected from this read.

Question (why agreement works). Shared proof idioms,
memorised templates and correct reasoning are still entangled. Two
label-free restrictions discriminate:

- `tac5`: mean Jaccard of 5-word shingles computed on the **tactic-keyword-only**
  token stream of the proof body (fixed list below). If the signal is
  tactic-plan agreement, `tac5` keeps the ranking; if it is surface-lexeme
  copying (identifiers, literals), `tac5` falls to chance.
- `nostmt5`: mean Jaccard of 5-word shingles of the proof body with every
  token that appears in the theorem statement (header before `:= by`)
  deleted. If the signal is statement echo, `nostmt5` falls to chance;
  if it is proof-body agreement, `nostmt5` keeps the ranking.

Features (all label-free, computed from the completed 16-sample pool,
statement excluded):
- `text5`: 340 instrument, internal reference (must reproduce 340).
- `tac5`, `nostmt5`: the two restrictions above.
- `support`, `body`: 340 controls as internal references.

Read per feature per bank: keep-the-best policy (solved theorems vs the
theorem's own pass rate, theorem-clustered 95% bootstrap, 2000 reps,
seed 345) and within-theorem pair AUROC (ties 1/2). Population and hash
checks are 340's. Coverage of the tactic-only stream (fraction of
loaded attempts with a non-empty shingle set) is reported alongside.

Frozen tactic list (exact whitespace-token match, case-sensitive):
aesop, apply, by_cases, case, cases, change, choose, classical,
constructor, contrapose, conv, decide, done, exact, ext, field_simp,
funext, have, induction, intro, linarith, nlinarith, norm_num, obtain,
omega, positivity, refine, rcases, rfl, ring, rintro, show, simp,
simp_all, simpa, skip, split, split_ifs, solve, subst, symm, tauto,
trivial, try, unfold, use

Commands:
  python3 -m leansignal.analysis.attempt_mechanism freeze --out experiments/345-mechanism/freeze.json
  python3 -m leansignal.analysis.attempt_mechanism analyse --freeze experiments/345-mechanism/freeze.json --out experiments/345-mechanism/analysis.json
  python3 -m leansignal.analysis.attempt_mechanism self-test
