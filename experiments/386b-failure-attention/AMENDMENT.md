# 386b AMENDMENT: the population is rebuilt on the first-printed error

**2026-11-26 21:05 SGT.** The frozen population was built through
`error_states.bank_pairs`, whose `first_error_line` took the error header with the smallest
`(line, column)`. That rule reads the consequence: when a nested `have h : P := by` body
fails, Lean prints the specific error inside the body first and the `unsolved goals` summary
pinned at the declaration's `:= by` after it, earlier in source. The root fix is 379 (the
first Lean error is the first **printed** header; Lean 4.36 fixtures in
`experiments/379-error-order/`). The hidden-state read (361) and this attention read both
read the same population, so both are rebuilt before any weight is read.

## What changes

| | frozen population | rebuilt population |
| --- | ---: | ---: |
| matched failures | 1,893 | 2,058 |
| plants | 3,323 | 3,610 |
| unique saved attempts | 2,666 | 2,847 |
| role instances | 5,216 | 5,668 |
| pairs digest | `d19b580c…` | `ce1d0292…` |
| freeze | `freeze.json` | `freeze-printed.json` (`ff5f10e3…`) |

Per bank (Goedel sealed / DeepSeek sealed / Goedel valid / DeepSeek valid / ProofNet# test):
failures 567/455/371/354/146 → 609/524/394/378/153. Of the 1,893 frozen rows, 1,472 keep the
same target token and 421 keep their row but move to a different target (the printed error's
line); no row is lost. 165 failures enter: **136** because the earliest rule refused their
header (the first-printed body error is accepted where the statement-line header was not),
**21** because the corrected target now has a passing sibling within the +/-2% band, and
**8** because its token span now aligns; the last two were admitted by the old rule but
dropped by the old target, so only the 136 are a consequence of the picker itself. Across
the five banks `no_error_line` falls from 1,466 to 1,001 failures while `no_sibling` rises
from 3,768 to 4,110: most newly alignable failures are on theorems the prover never solved,
so they still have no passing sibling to plant. This
population is the paired read's and is selected on solvability, not on the error class; the
scope of that selection is 386f's subject.

## What this does not change

No attention weight has been read under either population; there is no prior to update. The
estimand, query sets, key groups, layers, aggregation, self-test and the "observation, no
verdict" status are unchanged. The old `pairs.json`, `freeze.json` and the record numbers that
cite them stay in place; nothing below the population bullet is re-read here.

## Re-run

- Population: the study container on the login node, `pairs --banks <five>` on the corrected
  module, 2 m 11 s wall / 1 m 47 s user (CPU only, no GPU, Lean or generation).
- Freeze: `freeze --data …/data-printed --freeze experiments/386b-failure-attention/freeze-printed.json`
  pins the module, plan, classifier, threshold, tokenizers and pairs.
- Extraction: one teacher-forced pass per attempt over 2,847 attempts, free `auto_free` queue,
  one A40-class GPU, at most 5.5 h wall (PBS `XXXXXX`, submitted 02:13 SGT; the
  first submission `XXXXXX` aborted before starting at 0 GPU-h, also). Analysis: CPU only, minutes.

## Compute

- Population rebuild and freeze: CPU only on the login node; 2 m 11 s wall for the pairs,
  about 1 min for the freeze. No GPU, Lean, generation, model or API call.
- Storage: the new pairs file is 4.1 MB (4,111,950 bytes) outside Git under
  `work/leansignal-386b-attention/data-printed`; the frozen features follow the
  extraction under `features-printed` (about 1 GB planned, outside Git).
