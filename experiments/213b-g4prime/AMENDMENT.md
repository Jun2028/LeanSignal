# Amendment 2026-11-24: E's work rows were text-freed after this experiment froze

**Status: this file records two amendments.** Amendment 1 (the text-free row reduction) was applied before
any G4′ outcome was read: generation was still running and no `analysis.json` existed when it was
written. (the label fix at the end) was applied after the reading and changes no number.

## Amendment 1 — data provenance, before the reading

It changes data provenance, not the design.

## What changed on disk

E's work folder `work/e/work` was reduced to **text-free rows at 2026-11-24 07:41 SGT**
after E merged, its independent verification passed and its recurrence fix ran:
`TEXT-FREE.json` records the removal of model text and
compiler messages. Six of the ten E work-row files this experiment pinned at its 06:24 freeze changed
sha256:

| file | pinned at freeze (pre-reduction) | current (text-free) |
| --- | --- | --- |
| `diag-goedel-minif2f.jsonl` | `11e8ee6292dd8018…` | `278079b62f32cd8c…` |
| `gen-goedel-minif2f.jsonl` | `7312850eafc7787d…` | `78592070c7896297…` |
| `verify-goedel-minif2f.jsonl` | `59677999bbbaf5cf…` | `25ebb512882cb620…` |
| `diag-goedel-proofnet.jsonl` | `a52c890111c93fa1…` | `e32a05fba3fcce18…` |
| `gen-goedel-proofnet.jsonl` | `0cf3d06337569c1d…` | `09a92528a6abb4c5…` |
| `verify-goedel-proofnet.jsonl` | `d05c213c6ff3e8d8…` | `14b6262e1dc6c00d…` |

`sample.jsonl`, E's `freeze.json`, E's frozen bank inputs and E's module (`ec8d8aab…`) are unchanged.
The full pre-reduction hashes stay in `freeze.json` under `pre_reduction_e_work_inputs`; the current
ones are pinned under `e_work_inputs`.

## Why the design and the reading are unaffected

The G4′ analysis reads E only for fields the reduction kept, and `g4prime.py amend` checks that on
the current rows before re-pinning:

- `verify-*.jsonl` (1,692 + 3,306 rows): `kind`, `passed` — used for F4/E4/G4 arm verdicts and the
  verification cache;
- `diag-*.jsonl` (282 + 551): `diagnostic_class` — used for the own class, the same-class/fallback
  subgroups and the class tables;
- `gen-*.jsonl` (1,692 + 3,306): `output_tokens`, `finish_reason` — used only in the compute report;
- `boundary-*.jsonl` (282 + 551): `prefix_tokens` — used to reconstruct the prompt prefix.

No text, message or diagnostic string from E is read. The G4′ prompts were built at generation time
from the sibling diagnostics stored in this experiment's own `sibling-*.jsonl` (hashes unchanged),
and the population digest, sibling hashes and E's frozen bank inputs all still match the freeze.

## Consequence

The **recurrence secondary is not computable**: it needs each failed revision's compiler message to
classify the next error, and E's verify rows no longer carry `messages`. `analyse` reports
`recurrence.unavailable` with the reason instead of a share or a contrast; it is not a null result.

## Reproduction

```
python3 -m leansignal.studies.g4prime amend --work work/e-g4p/work
python3 -c "from pathlib import Path; from leansignal.studies import g4prime as g; \
  g.check_freeze(Path('work/e-g4p/work'), 'analyse'); print('freeze OK')"
```

`amend` refuses if any other frozen item moved, if the row counts or the fields above are missing,
or if an `analysis.json` already exists.


---

## Amendment 2 (2026-11-24T12:27): `theorems` label fix, after the reading

The independent verify found the top-level `theorems` field reported the **788 attempts**,
not the **210 theorems** (`primary.theorems` and `population.counts.population_theorems` were
right). `g4prime.py` now writes the unique-theorem count; its sha256 was re-pinned in
`freeze.json` and `analyse` was re-run deterministically at 12:27:26 +08. The regenerated
`analysis.json` differs from the deposited one **only** in `date` and `theorems` (788 → 210): every
contrast, interval, MDE, rate, class table, population and compute field is byte-identical.

This is a label fix, not a reading change, and it is post hoc. The reproduce command must use the
record commit (the module hash in `freeze.json` is the fixed one); the earlier checkout
predates both amendments and fails the module pin.
