# 386f plan: what the map covers, and what it cannot

**Status: exploratory and descriptive, written before the module writes its table.** No
threshold, usability bar, decision rule or verdict; no sample is added, dropped or selected on
a signal value, and no token signal is read. The read re-derives the population of the frozen
[386](../386-failure-map/README.md) map from the same four saved banks and reports which
failures it does and does not contain.

## Question

The map pairs every failing attempt with up to two *plants*: passing attempts of the same
theorem at the same relative proof position (±2%). A failure enters only if that pair can be
built, and only if Lean's first error line can be aligned to the saved tokens. 386 reports the
per-bank exclusion counts but not what they are made of. Two questions follow:

1. **Which failure is missing from the map's headline class split?** The map's answer at the
   refused line (386c) is a mean over the failures that enter. If the excluded failures are a
   different kind of Lean failure, the map's class mix is not the failure stream's.
2. **How much of the failure stream does the map describe at all?** The map needs a passing
   sibling; a theorem the prover never solved cannot supply one. That condition is about
   solvability, not about the error, and it is invisible in a per-bank count of "no plant".

## Population and inputs

The four 386 banks, read through the map's own frozen inputs: 144's loaded attempts
(`finish_reason == "stop"`, a restorable code block, and the verifier row's `code_sha256` equal
to the restored code). Every loaded attempt the verifier did not pass is a failed attempt; there
are 5,289 of them. The 1,819 the map includes must match the frozen pair map's failure set and
every per-bank exclusion counter exactly, or the read aborts — otherwise this is not the
population 386 read.

Attempts outside the loaded population are counted separately (`not_stop`,
`no_code_or_hash`) and are not failures of the proving stream. Nothing is generated, verified,
sampled or re-run: the read is CPU over bank/verification JSON and the saved token-array lengths.

## Statuses

Every failed attempt gets exactly one status:

- **`included`** — in the frozen 386 pair map.
- **`no_error_line`**, with a detail saying which refusal in `first_error_line` fired:
  - `messages_capped` — the saved message is refused at the frozen 3,990-character bound (621 exactly at the verifier's 4,000-character tail, 3 just under it), so the
    first error may be cut off;
  - `statement_error` — the earliest error is at or before the proposition's `:= by`;
  - `no_error_header` — no `Candidate.lean:L:C: error:` header in the saved text.
- **`no_raw_line`** — the error line was found but cannot be matched to a non-empty line of the
  raw fenced block.
- **`edge`** — the target sits at a token edge or its line span is empty.
- **`no_arrays`** — no saved token array, or its length disagrees with the token ids.
- **`no_plant`**, with a detail:
  - `theorem_never_passed` — the same prover never passed that theorem in the loaded attempts;
  - `no_plant_in_band` — the theorem passed, but no passing attempt lies within ±2% of the
    failure's relative position.

The detail names the first condition that failed, in the map's own order, so a status never
double-counts.

## Class

The class of the earliest-source-position `Candidate.lean:L:C: error:` header, in 360's six
classes (`tactic-failed`, `unsolved-goals`, `type-mismatch`, `unknown-name`, `parse`, `other`),
reused from `failure_class_gap.class_of`. The class is reported with its source:

- `earliest` — the saved message is complete, so the header is the first error;
- `tail` — the message is at or over the 3,990-character bound; the earliest header in the tail is not
  the first error and the class is **not interpreted**;
- `none` — no header in the saved text.

Only `earliest` cells enter the class-mix table. Theorem counts are unique theorem names per
cell, never attempts.

## What this can and cannot say

- It describes the **scope** of the map's claims: which failures the map's class split and
  at-line gaps are computed over, and which kinds of failure are not represented.
- It says nothing about *why* a theorem was never solved, about a signal at any token, or about
  whether the map's excluded failures would carry the same at-line gap. No paired read can be
  built for them, which is the open design question this read names.
- The class of a failure is the first error Lean printed at the earliest position, not the only
  error; a failed attempt can contain several classes.
- "Never passed" means never passed within the loaded attempts of that bank, not that the
  theorem is unsolvable.
