# Experiment 016: verifier timeouts under a load-independent policy

Status: policy and merge rule frozen 2026-11-13, before any re-check ran.
Supplies the labels for the 006 replay and tests the risk "label
validity". Record 016.

## Question

How many first-pass valid `timeout` verdicts are real failures, and does a
verdict depend on the load of the machine that checked it?

## Evidence behind it

- First pass (record 005, `rollouts.py verify`, 120 s wall limit, header
  `set_option maxHeartbeats 0`): at 21:35 +08 on 2026-11-13, 647 valid rows
  over 42 theorem files; 89 `timeout` (89 distinct code hashes) took 11.8-23.3
  CPU s at 120-122 s wall. The 265 `verified` rows took 2.4-17.3 CPU s at
  7.4-115 s wall.
- Cause of the wall/CPU gap, found here: this user's systemd slice on
  login-1 is capped at **one CPU** (`cpu.max` = `100000 100000` on
  `user-24814.slice`; 80,537 s throttled in 7.8 days of uptime). Every Lean
  check of every agent of this account shares that one core, so a check's wall
  time is set by whatever else the account runs. A 120 s wall limit is
  therefore load-dependent by construction, and would differ between valid
  and test passes.

## Amended policy (frozen; identical for valid, the hard bank and test)

1. **Deterministic limit: Lean heartbeats.** The bank header line
   `set_option maxHeartbeats 0` (present exactly once in all 488 miniF2F and
   661 hard-bank statements) is replaced by `set_option maxHeartbeats 400000`
   in the checked file, i.e. twice Lean's default of 200000. Options the proof
   itself sets are left as written (counted in the report). A heartbeat
   overrun is an ordinary `lean_error` (flag `heartbeat_limit`).
2. **Backstops only.** `RLIMIT_CPU` 300 s per Lean process: a kill is kind
   `cpu_limit`, a failure. Wall limit 3600 s after a slot is held (one shared
   core and up to six concurrent checks make wall time up to ~10x CPU time):
   a hit is `timeout`, retried once alone (`--workers 1`); a second hit is
   kind `wall_limit`, a failure, and counted.
3. Everything else is unchanged: statement restoration, `apply?`/`exact?`
   rejection, `lean -j 1`, axiom check, host-wide slots.
4. In `scripts/rollouts.py verify` this is `--heartbeats 400000 --cpu-limit 300
   --timeout 3600`; rows then carry a `policy` field and verdicts are reused
   only under the same policy. The flags default to the old behaviour so the
   running first pass (005) is not changed under it.

Choosing 400000 is a prior, not a fit: no re-check result had been seen.

## What is re-checked

Adding a heartbeat limit can only turn an accepted proof into a failure, and
a first-pass `lean_error` finished with an error, so under the amended policy:

- every first-pass `timeout` row (by code hash) must be re-checked: it has no
  verdict;
- every first-pass `verified` row is re-checked (cheap; a superset of the
  issue's 50-row sample), because a heartbeat overrun would flip it;
- `lean_error` rows are policy-invariant except through nondeterminism; a
  stability sample of 50 hashes is re-checked: lean_error code hashes ranked
  by `sha256('verifier-recheck-stability/' + code_sha256)`, first 50, frozen
  in [selection.json](selection.json) from the rows present at freeze time;
- rows with no Lean candidate (`truncated`, `no_code_block`, `no_theorem`,
  `search_tactic`) are not compiled and are unchanged.

Output goes to `<run>/verify-recheck/valid/checks.jsonl` (one row per code
hash and attempt, with its samples and first-pass kind) and `passes.jsonl`
(compute). `verify/valid/` is never edited. CPU on login-1 through
`lean_slots.py`, two workers. Test is never opened.

## Merge rule (for 005's final report and 006)

The amended-policy label of a valid sample is, in order:

1. the last re-check verdict for its `code_sha256` in `verify-recheck/valid/`
   (a second wall-backstop hit is `wall_limit`, a failure);
2. else its first-pass row, if that row carries a `policy` field (written
   under the amended policy) or its kind is not `timeout` or `verified`;
3. else it is not yet labelled: `recheck.py run` must be run again before
   analysis (it picks up every un-rechecked `timeout`/`verified` row that 005
   appended since, so it is the sweep to run once valid verification ends).

`passed` is True only for `verified`; every other kind is a failure, as in the
006 plan. 006 must report the label counts under both the frozen first-pass
rule and this merged rule.

## Decision rules

- If any stability-sample `lean_error` changes verdict, labels are
  nondeterministic beyond the limit policy: say so, and all of valid must be
  re-verified under the amended policy rather than merged.
- If any first-pass `verified` becomes a failure, the heartbeat limit changes
  labels; the merge above still holds, because every verified row is
  re-checked.
- The hard bank and test are verified under the amended policy from the start,
  so no merge is needed there.

## Budget

About 3 h wall, CPU only, no GPU, no API. Expected ~400 Lean checks.

---
Amended 2026-11-13 (bank suspected corrupt): only
the first 30 hashes per set were re-checked; see the dev log entry "Scope reduced".
