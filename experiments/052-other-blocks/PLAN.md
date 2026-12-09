# Experiment 052: do other Lean blocks in a trace verify?

Record 052 (challenged assumption: how outputs are chosen).
Frozen 2026-11-14 after the text-only count and **before any Lean check of
the selected candidates**.

## Question and evidence

Each sample's label comes from one block: `rollouts.full_code` takes the
last match of the first fence pattern with any match, and truncated traces
are labelled `truncated` with no extraction. If another block in a failed
trace (an earlier draft, a lower-priority fence, or any block of a
truncated trace) verifies, the labels undercount solves, and the 006 gate,
the 025 dissociation and the 045 allocation result rest on them. 026 checked
only the truncated traces of a corrupted-bank snapshot.

## Inputs

Clean miniF2F-valid bank `002-rollouts-v2-20261114` (244 x 16), labels from
its `verify/valid` under the frozen 016 policy (outcomes were read before
this study). Each generation and label file is hashed in `snapshot.json`
in the output directory
`data/052-other-blocks-20261114/`
(counts and hashes only, no proof text; kept until study 002 ends,
removable with the run directory). Valid only; no ProofNet# or test data.

## Method

`blocks.py count` (text only): every closed block under each of the three
fence patterns, restored into the bank statement exactly as `full_code`
restores its chosen block. Distinct candidates are distinct restored code
hashes. A candidate whose restored proof contains `sorry` or `admit`
(word-bounded, comments already removed) is counted but not checked: it
depends on `sorryAx` and the axiom check rejects it whatever the limits.

Selection (`select`): distinct non-extracted candidates without a
placeholder, from failed samples (any non-`verified` label, truncated
included) of never-solved and mixed theorems, not already labelled under
the frozen policy (a candidate identical to a labelled one inherits that
verdict). Cap 400, uniform by `sha256("leansignal-052" + hash)` if the pool
is larger. Always-solved theorems have no failed samples.

Verification (`verify`): the frozen 016 policy (`maxHeartbeats 400000`,
`RLIMIT_CPU` 300 s, wall 3600 s, `lean -j 1`, axioms within {propext,
Classical.choice, Quot.sound}), only through `scripts/lean_slots.py`, at
most 2 workers, on login-2 with its disposable lean49 cache.

## Count (already seen when this plan was frozen)

3,904 samples hold 7,890 restorable candidates; 3,665 samples hold exactly
two, nearly always a `sorry` sketch followed by the final proof. In the
1,139 failed samples, 1,251 non-extracted candidates exist, 1,231 with a
placeholder. **20 placeholder-free non-extracted candidates in 17 failed
samples (19 distinct)** form the pool, so the cap does not bind: all 19 are
checked.

## Materiality rule

- **Material** if any never-solved theorem becomes solved, or more than 1%
  of failed samples (more than 11 of 1,139) flip to verified. Then the
  extraction rule is amended for ProofNet# and test before their labels
  are read, and 050 and 051 are told.
- **Otherwise** the frozen rule stands; this is a reported robustness check.
  Flips in mixed theorems are reported with their effect on pass@16 (none,
  since mixed theorems are already solved) and on per-sample labels.

## Budget

CPU and Lean only, no GPU, no API; at most 19 Lean checks, expected well
under one hour of wall time.

## Addendum: ProofNet# valid, frozen before its labels are read

Frozen 2026-11-14, before any ProofNet# verdict exists (`038-proofnet-valid-20261114/verify/valid/` is
empty at freeze time) and before 050's frozen analyses read them. Same question, method, selection,
policy and materiality rule as above; only the bank changes.

- **Input**: ProofNet# valid bank
  `data/038-proofnet-valid-20261114` (154 x 16 =
  2,464 samples, [038 protocol](../038-proofnet-valid/PLAN.md)), labels from its `verify/valid` under the
  frozen 016 policy, read only through `blocks.py`. Every generated theorem must be a `proofnet` valid row
  of the bank (`--family proofnet`); the ProofNet# test half is never read.
- **When**: `count` refuses to run until every generated sample has a label and at least
  `--expect-samples 2464` exist. If 038 closes with fewer theorems, the check runs on the same complete
  set 050 uses, with `--expect-samples` set to that count and the shortfall stated.
- **Script**: `blocks.py` generalised by `--family` and `--expect-samples` (and an estimator below). The
  dry run on miniF2F-valid reproduces 052 exactly: `samples.jsonl` byte-identical, `selection.json`,
  the count summary and the `report` JSON (from 052's own checks) identical to `result.json`.
- **Output**: `data/065-other-blocks-proofnet-20261114/`
  (hashes, counts and Lean error messages only, no proof text; kept with the 038 run directory, removable
  with it). Result in `result-proofnet.json` in this folder.
- **Cap**: 400, as above, uniform by the same salted hash. Expected to bind more often here (longer traces).
  If it binds, flipped samples are estimated as observed flips x pool / checked, and the materiality
  test uses the larger of the observed and estimated fractions; both are reported.
- **Lean**: frozen 016 policy, `lean_slots.py`, at most 2 workers, login-2 user unit
  `ls-065-verify`, the existing login-2 cache `/var/tmp/leansignal-lean49-jdf3o39d` (archive
  `d48db361...`, the one the 038 verifier uses; no new cache, not removed by this task since other loops
  use it). Budget at most 400 checks, expected under 2 h of wall time.
- **Materiality** (unchanged): material if any never-solved ProofNet# theorem becomes solved, or more than
  1% of failed samples flip. **If material**, the frozen 050 plan must be amended by a logged amendment
  before its analyses run: this task says so on 038 and 050's thread and stops there (it does not amend
  050). **Otherwise** 038's extraction rule stands for ProofNet# and the result is a robustness check.
