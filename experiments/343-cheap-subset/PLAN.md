# 343: a fixed token-window subset of the consensus vote

Descriptive read on the saved sealed miniF2F-test banks (same 340 population as
342; PRE-REGISTERED as this plan and frozen before the read). 342's final
blank-line block coincides with the whole proof body (single-block proofs), so
the cheap-subset question is tested on fixed token windows instead:

- `text5` (whole-body 5-word shingles; the 340 instrument, replication line)
- `text5_last128`: mean sibling Jaccard of 5-word shingles of the final 128
  body tokens
- `text5_first128`: mean sibling Jaccard of 5-word shingles of the first 128
  body tokens (pre-declared contrast: head = prose and imports-adjacent text,
  tail = closing tactics)

Read per feature per bank: keep-the-best policy (solved vs the theorem's own
pass rate, theorem-clustered 95% bootstrap, 2000 reps, seed 343) and
within-theorem pair AUROC. No head is selected from this read; `text5` stays
the frozen candidate and a windowed statistic would need its own fresh frozen
confirmation before it enters paper/ or strategy.md.

Commands (module `leansignal/analysis/attempt_cheap.py`):
  python3 -m leansignal.analysis.attempt_cheap freeze --out experiments/343-cheap-subset/freeze.json
  python3 -m leansignal.analysis.attempt_cheap analyse --freeze experiments/343-cheap-subset/freeze.json --out experiments/343-cheap-subset/analysis.json
  python3 -m leansignal.analysis.attempt_cheap self-test
