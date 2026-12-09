# 343: a fixed token-window subset of the consensus vote

Descriptive read on the saved sealed miniF2F-test banks (340 population).
PRE-REGISTERED as `PLAN.md` and FROZEN before the read; the module is
`leansignal/analysis/attempt_cheap.py`. This record selects no head: the frozen
340 candidate is `text5` and a windowed statistic would need its own fresh
frozen confirmation before it enters `paper/` or `strategy.md`.

What this record holds: a fixed 128-token window on each side of the proof
body (`text5_last128`, `text5_first128`) against the whole-body 5-word-shingle
instrument (`text5`), each with a keep-the-best policy gain and a
within-theorem pair AUROC.

Result: see `analysis.json`. The `text5` line reproduces 340 on both banks
(Goedel 80/121 solved, AUROC 0.623; DeepSeek 67/94, AUROC 0.669). A 128-token
window keeps the solved-count gain on either side: the final window solves
81/121 and 67/94, the first window 82/121 and 67/94, with AUROCs a little below
the whole-body line. The head window carries terms too, so the agreement is
diffuse across the attempt rather than sitting in the closing tactics; the
fixed-window form is cheap to compute (a ~900-token proof reduces to 128
tokens before shingling).

## Compute

CPU only. No GPU, Lean, API, generation or model call; the read re-reads saved
generations and verifier verdicts from the frozen sealed banks. `freeze` took
~1 s and `analyse` took ~37 s wall (2000-rep theorem-clustered bootstrap,
single core). Storage is this folder plus the freeze.
