# 376: refute the four statements the current audit calls false

Frozen 2026-11-26, before any sample of these four negations existed.
This plan is frozen by `freeze.json`; after the freeze, a moved input or a changed
module or plan invalidates the study and no sample is read.

## The question

Record 375 relabelled the ProofNet# audit's current taxonomy against the
project's pinned label table (197). Four statements the pinned table calls true the
current taxonomy calls false: `Axler_exercise_5_24` (test),
`Munkres_exercise_13_6` (valid), `Munkres_exercise_21_6b` (test) and
`Munkres_exercise_24_3a` (test). All four are pinned-true and unsolved in 16
original attempts; record 323 never asked their negations. This study asks whether
323's frozen cued negation protocol refutes any of them, which would be a new Lean
label for the formal statement as written.

## Population

Exactly the four rows above, hence 1 valid and 3 test statements. The rows come
from the same join 323 used: the pinned 197 labels and the exact bank rows the
prover saw (197 bank for the audited-false rows, 009 bank for the audited-true
rows), negated by the same construction (`theorem <name>_neg : ¬ (∀ binders,
conclusion) := by`, header and informal comment kept). The four rows were selected
by the later labels, so this is a targeted descriptive arm: the read is "of these
four, how many are refuted", never a recall estimate for arbitrary statements.

## Protocol (identical to 323's cued arm)

- Prompt: the 323 cue plus the official Goedel-Prover-V2 prompt on the negated
  statement with `sorry`.
- Model: Goedel-LM/Goedel-Prover-V2-8B (BF16, local copy), temperature 1.0,
  top_p 0.95, max_model_len 40,960, seed `sha256(name/sample)[:8]`.
- Samples: 16 per statement (64 draws), via `leansignal.harness.rollouts generate`
  per split, `--max-num-seqs 4` (the GPU cluster's KV cache holds 184,448 tokens; 4 x 40,960
  fits, wider does not).
- Verification: `rollouts verify` under the frozen 016 policy (`--heartbeats
  400000 --cpu-limit 300 --timeout 3600 --silence 300`); a draw counts only with
  returncode 0 and axioms a subset of {propext, Classical.choice, Quot.sound};
  truncated outputs count as failures.
- No other arm, no second prover, no substitution: if a negation fails the `sorry`
  compile gate and cannot be repaired without changing what the audit labels, the
  record says which row and stops.

## The read (one frozen `analyse`)

Completeness first: the read refuses unless all 64 samples have a verify row.
Then the count of statements with at least one verified disproof at 16 attempts
(k of 4) with an exact Clopper-Pearson 95% interval, each statement's verified
samples, and the measured cost from the run folder. A verified disproof proves the
formal statement false as written; that is a new Lean label whatever either audit
says, and a hit on any of the four is reported as such. A zero is reported as
"none of the four refuted at 16 attempts", with the interval, not as a bound on
other statements.

## Queue and deadline

Free `gpu` queue only, submitted after 386b's `XXXXXX`; it must not take a
paid slot from 319's reduced cell or 371. If it has not started by
2026-11-30 12:00 SGT it does not run before the deadline and the record says so;
no partial folder is read. The work folder is `work/leansignal-376`,
outside Git; the Lean cache is disposable and removed after the gate and the
verify.

## Commands

```
python3 -m leansignal.studies.current_false bank --check --project <cache> (CPU/Lean)
python3 -m leansignal.studies.current_false freeze (CPU)
python3 -m leansignal.harness.submit --job-dir <work>/jobs/<split> \
  --module leansignal.harness.rollouts --hours 3 --after XXXXXX generate \
  --run <work>/cued-current-false --split <split> \
  --model models/Goedel-LM__Goedel-Prover-V2-8B \
  --samples-start 0 --samples-end 16 --max-num-seqs 4
python3 -m leansignal.harness.rollouts verify --run <work>/cued-current-false \
  --split <split> --project <cache> --workers 2 \
  --heartbeats 400000 --cpu-limit 300 --timeout 3600 --silence 300
python3 -m leansignal.studies.current_false analyse
```
