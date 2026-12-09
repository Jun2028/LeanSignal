Truncation means failure on this bank: of 295 miniF2F-valid traces cut at the 40,960-token cap (snapshot of 754 samples, 48 theorems, Goedel-Prover-V2-8B), 271 never close a Lean block and the 13 that yield a candidate under the protocol's extraction rule all contain `sorry`; 0 of the 11 unique candidates verify, so no theorem is newly solved and the labels, the length-cap baseline and the 006 replay stand.

# Experiment 026: proofs inside truncated traces

**Question.** Does a trace that hits the token cap already contain a
verifying Lean proof? The protocol labels every such trace `truncated`
without extracting anything; in the valid samples truncated traces are ~37%
of samples and ~80% of generated tokens (strategy, bet
4). If many held proofs, labels and the length-cap baseline would change and
"extract the last block at the cap" would be a cheap policy. Record 026.

**What was done.** [`truncated.py`](truncated.py) `count` snapshots the
valid samples present at 22:41 +08 (each file hashed over exactly the bytes
parsed), applies the protocol's own extractor (`rollouts.full_code`) to
truncated traces exactly as to completed ones, and records per sample the
closed blocks and the output-token position where the chosen block closes.
The rule was frozen and committed (the rule text is unchanged) before `verify` checked the
candidates in Lean under 016's amended policy (heartbeats 400000, CPU 300 s,
wall 3600 s) through `lean_slots.py`. Valid only; test was not opened.

**Result** (dev log, [result.json](result.json)).

| | count |
| --- | --- |
| truncated traces | 295 |
| no closed Lean block | 271 |
| closed block, no `theorem` in it | 11 |
| Lean candidates (unique) | 13 (11), in 4 theorems |
| candidates with `sorry` in the proof body | 13 |
| verified under the amended policy | 0 |
| newly solved theorems | 0 |

25 never-solved theorems hold 269 of the 295 truncations. The candidates
are proof sketches written early (11 of 13 close within the first 3K output
tokens) after which the model kept reasoning. In completed traces the
protocol's chosen block is never a non-last block of its pattern; in 2 of
459 a lower-priority fenced block follows it (counted only).

**Not shown.** This is a snapshot while valid generation was still running
(754 of 3,904 planned samples, and long traces finish last), so the final
count can differ; rerunning `count` into a new directory on the finished
bank costs seconds. Only the protocol's extractor was tested: a looser rule
(e.g. wrapping a tactic-only block) was not, and the 11 `no_theorem` blocks
were not examined. Hard-bank and test
traces were not examined.

**Exploratory side observation (not frozen).** 175 of 295 truncated traces
(59%) end in a verbatim repetition loop (last 300 characters occurring at
least 3 times in the last 20,000); text after the loop onset is roughly 24%
of all generated tokens in the snapshot. A repetition detector is therefore
a candidate abort rule that a length cap does not express. Whether it beats
the best cap is a question for the 006 replay, not answered here.

**Config.** Run `data/002-rollouts-20261113`;
output `data/002-truncated-20261113`
(`snapshot.json`, `blocks.jsonl`, `checks.jsonl`, `passes.jsonl`; 310 KB,
counts and verdicts only, no proof text; kept while study 002 runs, removable
with the run directory). Lean 4.9.0, Mathlib from the shared lean49 archive
via the disposable cache `/var/tmp/leansignal-lean49-8s4p9fzu`. Commands in
the dev log.

**Machine and cost.** login-1 login node, no GPU, no API. `count` 13.1 s
wall / 3.0 s CPU; Lean `verify` 164.4 s wall / 26.6 s Lean CPU, one worker,
plus a crashed first attempt (64.5 s wall, 8.2 s user CPU). Agent wall time
about 45 minutes.

**Status.** Done.

**Next.**
- Re-run `count` on the finished valid bank (new output directory) and add
  the numbers below this record, dated; Lean only if new candidates appear.
- The hypothesis "truncated traces are not wasted" can be dropped as
  stated; the repetition-loop observation is a candidate early-abort rule for
  the 006 replay (a frozen detector and onset definition, judged against the
  best length cap on valid).
