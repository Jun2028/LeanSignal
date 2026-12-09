# Amendment 2 — 2026-11-25 06:20 SGT, after the valid-half pilot, before any test-split draw

**Trigger.** The pre-sample population table ([POPULATION_LABELS.md](POPULATION_LABELS.md)) shows
that 9 of the 60 guard rows already carry an audit error type (`q4 != none`): 5 valid, 4 test. The
frozen guard rule ("0 verified disproofs on the true guard", PLAN reading 3 and the reading
categories) would count a verified disproof on one of those rows as a soundness failure, although
such a disproof is exactly a **new or corroborating Lean label** — the channel doing its job on a
formalisation the audit already flags — not an unsound search. The fault is in the reading rule, not
in the population, and it is visible from the audit's labels alone, not from any outcome.

**State at this amendment.** `cued-false`/valid 496/496 draws (21 verified disproofs over 7
statements); `cued-true`/valid 215/240 draws (0 verified). No test-split draw exists for either arm,
no `plain-false` draw exists, and there is no guard hit under either reading. The amendment
therefore cannot be steered by a hit.

**What changes** — the reading only. Population, statement construction, prompts, seeds, protocol
and the built banks are unchanged.

1. **Clean guard** = the 51 guard rows whose audit `q4 == none` (25 valid, 26 test). Soundness is
   decided on the clean guard: **USABLE requires 0 verified disproofs on the clean guard and cued
   recall ≥ 6/60**. Report its rate and exact 95% interval.
2. **Full guard** = all 60 rows, reported beside it. **Flagged guard** = the 9 `q4 != none` rows; a
   verified disproof there is a **finding / new Lean label**, hand-read row by row as PLAN reading 3
   already requires, and **not counted as a soundness failure**. Its q4 is reported with the hit.
3. The other reading categories are unchanged. The frozen full-guard reading is still computed and
   reported for transparency; the clean-guard reading is the one the record's verdict uses.
4. `amended_reading.py` reports the hit rows by audit q4, so a flagged-row hit cannot disappear into
   a count.

**Why this is not a goalpost move.** It changes a rule on label provenance, not on outcomes: there is
no hit on either population, the test split is ungenerated, and the frozen plan, frozen module and
frozen analysis remain in the record unchanged. The amended reading is computed *beside* the frozen
one by [amended_reading.py](amended_reading.py), not folded into it.

**Freeze.** Unchanged. [freeze.json](freeze.json) hashes the pre-sample design (plan, module,
inputs, banks, protocols, guard sample and Amendment 1); this amendment is post-valid-half and is
deliberately **not** folded into that freeze — folding a post-data change into the pre-data record
would misstate the design's provenance. `check-freeze` still passes.

Reproduce: `python3 experiments/323-negation/amended_reading.py --work work/leansignal-323`
(writes `amended_reading.json`; `--print` only prints, `--allow-partial` is a diagnostic dry run that
reports rates over the statements with draws and the reading `INCOMPLETE` — never a verdict on a
partial work folder).
