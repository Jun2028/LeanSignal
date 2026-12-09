# E secondary (descriptive): does the cited error recur?

**Status: run once on 2026-11-24** after E's verification ledger completed; output
`recurrence.json`, then **re-run once after a post-analysis data-handling fix** (section below) on
the same ledger and with the same definitions. The primary E reading (`E4 - G4` pass rate) is
untouched by this addendum in either run.

## Result

- Gates: 4,998/4,998 generated rows verified; `recurs` computable for **99.4%** of failed revisions
  in every arm (E4 1,507/1,516, F4 1,484/1,493, G4 1,546/1,555); all gates passed.
- Own-class recurrence among failed revisions: E4 **52.3%**, F4 **51.2%**, G4 **43.3%** (pooled
  Goedel). **Primary E4 − G4 = +10.16 pp (95% +6.74 to +13.56)** over **224 theorem clusters**;
  miniF2F +12.94 (+6.83 to +18.51), ProofNet# +8.62 (+4.59 to +12.74). E4 − F4 = +2.88
  (−0.66 to +6.53). Mean `error:` messages per failed revision: E4 7.61, F4 7.34, G4 8.04.
- **Reading:** both arms are shown a **class** (G4's is the source theorem's, matched in 824/826
  pairs), so E4 − G4 is own-vs-foreign **content**, not showing-vs-not-showing the class. The
  ordering G4 43.3% < F4 51.2% < E4 52.3% says a matched **foreign** diagnostic changes behaviour
  and makes the original class recur less (and lowers the pass rate); the own diagnostic is close
  to the bare cue (E4 − F4 +2.88, −0.66 to +6.53), not a demonstrated primer. Negative E4 − G4
  would have meant the cited (own) class is specifically suppressed; the observed positive does not
  license "the correct diagnostic primes" because the comparison is content, not presence.
  Descriptive only; no GO/KILL.
- F4 − U4 is not computed: U4 is 166's rows and carries no compile messages, so the blind-redraw
  recurrence baseline does not exist in this ledger.

## Post-analysis fix (2026-11-24, after the first run)

The first run silently classed **15 computable failed revisions** as error class `other`: their
verify rows are **cached duplicates** (8 `cached='e'`, 7 `cached='bank'`) that omit the `messages`
field, and `e.error_class(None)` returns `other`. The own captures were non-empty, so the
computability gate counted them. The fix recovers the exact message by the row's `code_sha256` from
the E ledger and the banks' valid verifications (same code, same compiler, same message; **nothing
is imputed**), and leaves a code with no stored message uncomputable. Recovered rows: E4 4, F4 5,
G4 6. This changed the point estimates by ~0.35–0.36 pp and nothing else:

| | first run | after fix |
| --- | --- | --- |
| E4 / F4 / G4 recurrence | 52.2 / 50.9 / 43.0 % | **52.3 / 51.2 / 43.3 %** |
| primary E4 − G4 | +10.52 (+7.10 to +14.00) | **+10.16 (+6.74 to +13.56)** |
| ProofNet# E4 − G4 | +9.17 (+5.13 to +13.28) | **+8.62 (+4.59 to +12.74)** |
| E4 − F4 | +3.24 (−0.15 to +6.92) | **+2.88 (−0.66 to +6.53)** |

The conclusion is unchanged: the foreign diagnostic lowers same-class recurrence; the own
diagnostic is close to the cue and its interval still crosses zero. Unit, gates, definitions and
reading are unchanged; [`freeze_recurrence.json`](freeze_recurrence.json) carries both script hashes
and the fix note. The first run's output is in git history (the run that wrote the record).

## Why it exists

If E lands **NO DETECTABLE EFFECT** on the revision pass rate, two different worlds produce it:
(a) the model ignores the diagnostic, or (b) it acts on the cited error, fixes it, and fails
somewhere else. The arms already carry the data to separate them. The proposal and its exact
definitions were posted on 213 by turn `be2bca` **before any revision block was generated**;
the critic of the whole research asked for it (or an explicit reason not to run it).

## Definitions (copied from the pre-registration)

- Unit: one verified revision row (arm, theorem, sample, k) with `kind == lean_error`.
- `own_class(row)`: the pre-declared first error class of the row's **own** original attempt,
  from `diag-<bank>.jsonl` (`e_revision.ERROR_CLASSES`). Empty captures (the 7 pooled originals
  that never produced a message) are uncomputable and reported, never imputed.
- `recurs(row)`: the revision's **first error class** equals `own_class(row)`.
- Primary: `E4 - G4` in `P(recurs | failed revision)`, pooled Goedel banks, theorem-clustered
  paired bootstrap (2,000 replicates, 95% percentile).
- Secondaries: `E4 - F4`, the same pair on the **normalised first-error message** (path, line and
  column stripped), and mean `error:` messages per failed revision, E4 vs G4.
- Reading: **descriptive only**. Negative = the cited class is specifically suppressed; positive =
  priming/perseveration. No GO/KILL label, and the abstract may cite it only as a process result.

## Gates

1. **Completeness:** every generated revision block has a verify row. If the ledger is short the
   run refuses and writes nothing.
2. **Computability:** `recurs` is computable for at least 95% of failed revisions in every arm.
   If not, the run reports the shortfall and does not compute the primary (pre-registration).

## Run

```
python3 experiments/213-e-revision/recurrence.py check --work work/e/work
python3 experiments/213-e-revision/recurrence.py run --work work/e/work \
  --out experiments/213-e-revision/recurrence.json
python3 experiments/213-e-revision/recurrence.py self-test
```

`run` refuses to overwrite its output; [`freeze_recurrence.json`](freeze_recurrence.json) pins the
script hash (both the pre-registration hash and the post-analysis-fix hash) and the definitions
above. The output keeps input file hashes, the per-arm rates, the paired contrasts, the recovered-
message counters and the gate counters. Text stays outside Git.

**The fix run was made on the full-text ledger at 2026-11-24 07:40, before the work folder was
reduced to text-free rows at 07:41; `recurrence.json` keeps those input hashes.** The reduced folder
cannot be used to rerun the script (`messages` are gone; `check` reports 0 computable), so the
record's rerun command applies to the pre-reduction data. `freeze_recurrence.json` now carries the
current text-free hashes beside the pinned pre-reduction ones. The text-free rows and the committed
JSON keep the distilled result; the independent verifier reproduced the identical JSON from the full
ledger before the reduction.

**What it does not compute.** `F4 - U4` is not run: U4 is 166's rows and carries no compile
messages in this ledger, so the blind-redraw recurrence baseline does not exist here. The
pre-registration asked for it beside the primary; the record must say it is absent rather than
invent it.

## Compute

CPU only; login node; Python 3.9 + numpy 1.23.5; no GPU, no Lean, no API, no new generation. The
run reads two diag files and two verify files (about 40 MB), takes a few seconds, and writes one
JSON file. The smoke checks (`self-test`, `check` on a partial ledger) are CPU-only.
