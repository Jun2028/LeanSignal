The one-block extraction rule barely undercounts solves on clean miniF2F-valid (not material): in 4 of 1,139 failed samples (0.35%, all in 3 mixed theorems) an earlier draft block verifies under the frozen 016 policy where the extracted final block fails, no never-solved theorem becomes solved, and the frozen rule stands for ProofNet# and test. On ProofNet# valid none of 37 candidate drafts verifies (0 of 2,231 failed samples flip): not material either.

# Experiment 052: do other Lean blocks in a trace verify?

**Question.** Each sample's label comes from one extracted block (the last
match of the first fence pattern that matches; truncated traces get no
extraction). If other blocks in failed traces verify, labels undercount
solves and the 006 gate, the 025 dissociation and the 045 allocation result
shift. Record 052 challenges the assumption on how outputs
are chosen; [026](../026-truncated-proofs/README.md) had checked only
truncated traces of the corrupted bank.

**What was done** ([plan](PLAN.md), frozen before Lean;
dev log). [`blocks.py`](blocks.py) restores every closed
fenced block of every sample into the bank statement exactly as
`rollouts.full_code` restores its chosen block, and dedupes by code hash.
Candidates with `sorry`/`admit` are counted but not checked (the axiom check
rejects them by construction). All placeholder-free non-extracted
candidates from failed samples of never-solved and mixed theorems were
checked under the frozen 016 policy through `lean_slots.py`; the cap of 400
did not bind.

**Result** ([result.json](result.json), hashes and counts only).

| | count |
| --- | ---: |
| samples / restorable candidates | 3,904 / 7,890 |
| samples with exactly two candidates (a `sorry` sketch, then the final block) | 3,665 |
| failed samples (never 672, mixed 467) | 1,139 |
| non-extracted candidates in failed samples | 1,251 |
| of which with `sorry`/`admit` | 1,231 |
| placeholder-free, distinct, checked | 19 (in 17 samples) |
| verified | 4 |
| samples whose label would flip | 4 (0.35% of failed) |
| never-solved theorems becoming solved | 0 |

The four proofs are earlier drafts in the same trace, after which the model
wrote a final block that fails: `mathd_numbertheory_37` samples 5 and 8
(short `norm_num` proofs; the final blocks end on an `rfl` against a
`False` goal), `mathd_numbertheory_136` sample 14 (`omega`; the final
block leaves goals unsolved) and `numbertheory_nckeqnm1ckpnm1ckm1` sample 8
(the final block fails a rewrite and uses `sorry`). Every placeholder-free
non-extracted candidate in a completed failed trace precedes the extracted
block (25 of 25 over the whole bank); the 3 from truncated traces all fail.

**Materiality** (rule frozen in the plan): material if any never-solved
theorem became solved or more than 1% of failed samples flipped. Neither
holds, so the frozen extraction rule stands; this is a reported robustness
check. Under an "any block verifies" rule pass@16 is unchanged (0.83),
pass@1 rises by 4/3,904 (0.1 point), `mathd_numbertheory_136` moves from
mixed (15/16) to always solved, so mixed theorems would be 96 not 97, and
three mixed theorems gain one or two solved samples. Whether
`mathd_numbertheory_136` is among 025's 49 at-risk theorems was not checked.

**Not shown.** 448 blocks with no `theorem` (lemma-only or tactic-only) were
counted, not wrapped or checked, so a looser rule could still find more.
Only miniF2F-valid with Goedel-Prover-V2-8B; ProofNet#'s longer traces (14%
truncated) may hold more drafts, and were not looked at.

**Config.** Run `data/002-rollouts-v2-20261114`
(valid only; test not opened); output
`data/052-other-blocks-20261114/`
(`snapshot.json`, `samples.jsonl`, `selection.json`, `checks.jsonl`,
`passes.jsonl`, `verify.log`; under 2 MB, no proof text except Lean error
messages in `checks.jsonl`; kept while study 002 runs, removable with the
run directory). Lean 4.9.0 with Mathlib from the disposable cache
`/var/tmp/leansignal-lean49-jdf3o39d` on login-2. Commands in the dev log.

**Machine and cost.** `count` and `select`: login-1, 6.5 s wall, 3.9 s
CPU. `verify`: login-2 user unit `ls-052-verify`, 2 workers, 19 checks,
43 s wall, 63 s Lean CPU (64.8 s total CPU of the process tree), 3.8 GB maximum
RSS. No GPU, no API, no model tokens.

## ProofNet# valid

Run under the [plan addendum](PLAN.md#addendum-issue-65-proofnet-valid-frozen-before-its-labels-are-read) on the complete 038 bank (154 x 16, every
sample labelled under the 016 policy), right after 038 closed. which
runs 050's frozen analyses, had already been claimed; it was told the
verdict on its issue as soon as the checks ended. [result-proofnet.json](result-proofnet.json).

| | count |
| --- | ---: |
| samples (truncated) / restorable candidates | 2,464 (313) / 4,651 |
| samples with exactly two candidates | 1,951 |
| failed samples (never 2,016, mixed 215) | 2,231 |
| non-extracted candidates in failed samples | 2,259 |
| of which with `sorry`/`admit` | 2,221 |
| placeholder-free, distinct, checked | 37 (in 33 samples) |
| verified | 0 |
| samples whose label would flip | 0 |
| never-solved theorems becoming solved | 0 |

All 37 fail with Lean errors (no timeout, no CPU-limit kill); the cap of
400 did not bind. Of the 38 placeholder-free candidates, 33 precede the
extracted block in completed traces, none follows it, and 5 come from
truncated traces. **Not material**: 038's one-block extraction rule
stands for ProofNet# and 050 needs no amendment. The count necessarily
read the theorem classes (126 never, 27 mixed, 1 always solved); no other
outcome was summarised. Truncation is higher here (12.7% of samples) and
holds more empty traces (209 samples with no restorable candidate), but
the drafts in failed traces are almost all `sorry` sketches. 901 blocks
with no `theorem` were counted, not checked, as before.

**Machine and cost.** `count`/`select`: login-1, 13.3 s wall, 8.5 s
CPU, 1.1 GB RSS. `verify`: login-2 user unit `ls-065-verify`, 2
workers, 37 checks, 64 s wall (67 s for the unit), 108 s Lean CPU (111 s
for the unit's process tree), 3.7 GB maximum RSS, existing cache
`/var/tmp/leansignal-lean49-jdf3o39d` (not removed: the miniF2F loop uses
it). Output `data/065-other-blocks-proofnet-20261114/`,
1.1 MB, no proof text, kept with the 038 run directory. No GPU, no API, no
model tokens.

**Status.** Done (miniF2F-valid 052; ProofNet# valid).

**Next.**
- If the extraction rule is ever relaxed for a new prover (for example
  DeepSeek-Prover-V2, 054), rerun `blocks.py --family` on its bank first.
- Optional: wrap the 448 `no_theorem` blocks (tactic-only) as a looser rule;
  low priority given 4 flips here.
