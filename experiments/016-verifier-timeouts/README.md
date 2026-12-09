The first-pass 120 s wall-clock limit mislabels real proofs. Re-checked under the frozen policy (Lean `maxHeartbeats 400000`, 300 CPU-s backstop), 9 of 49 first-pass miniF2F-valid timeouts verify. That includes one sample that turns amc12a_2019_p9 from 0/16 into solved. 37 are ordinary Lean errors (13 at the heartbeat limit) and 3 hit the CPU backstop. All 92 re-checked `verified` hashes and all 34 `lean_error` hashes keep their verdicts. Done, with reduced scope: this validates the policy; the current valid bank is not relabelled.

## Question

How many first-pass `timeout` verdicts are real failures, and does a verdict
depend on how loaded the machine was? Record 016
and the risk "label validity". Plan and merge rule: [PLAN.md](PLAN.md),
frozen before any re-check; log: dev_log.md.

## Motivation

The first verify pass (005) labelled 89 of 647 valid rows `timeout` at
120 s wall, after only 12-23 CPU s. On login-1 this account's whole
systemd slice is capped at **one CPU** (`cpu.max` `100000 100000`), so every
agent's Lean checks, CPU model tests and LaTeX builds share one core. A Lean
check's wall time is therefore set by everything else the account runs.

## What changed

- `scripts/rollouts.py verify` gained `--heartbeats N`, which replaces the bank
  header's `set_option maxHeartbeats 0` (exactly one per statement in all 488
  miniF2F and 661 hard-bank statements), and `--cpu-limit S` (`RLIMIT_CPU`;
  a kill is kind `cpu_limit`, a failure). Rows checked with either flag carry
  a `policy` field, and verdicts are reused only under the same policy. The
  defaults keep the old behaviour.
- `scripts/early_abort.py --verify-dir` reads a label directory other than
  `verify/`, for example a merged re-check.
- [recheck.py](recheck.py) (`select`, `run`, `report`, `merge`) re-checks
  first-pass rows by code hash into `<run>/verify-recheck/valid/`. It never
  edits `verify/valid/` and never opens test. `merge` writes
  `verify-merged/valid/`, and refuses while any row is un-rechecked.

**Amended policy, for every future pass (hard bank, regenerated valid, test):**
`rollouts.py verify --heartbeats 400000 --cpu-limit 300 --timeout 3600`.
A wall-backstop hit is retried once alone. A second hit is `wall_limit`, a
failure.

## Result

Policy: 400000 heartbeats, 300 CPU s, 3600 s wall; two workers through
`lean_slots.py`; pass 1 and pass 2 (`--per-set`) ran as pushed then; later rebases kept these files identical
(squash-merged). There were 175 checks, one per distinct code hash. The
first 30 per set under the frozen hash ranking are the primary subset.
[flips.json](flips.json) has all 175.

| first pass → re-check | all re-checked (hashes) | seeded 30 per set | CPU s (median, max) |
| --- | --- | --- | --- |
| timeout → verified | 9 | 7 | 14.4, 43.6 |
| timeout → lean_error | 24 | 15 | 22.0, 76.6 |
| timeout → lean_error at heartbeat limit | 13 | 7 | 35.7, 39.0 |
| timeout → cpu_limit (300 s) | 3 | 1 | 300 |
| verified → verified | 92 | 30 | 3.9, 13.7 |
| lean_error → lean_error (stability) | 34 | 30 | 4.3, 15.7 |

No check hit the wall backstop: the maximum was 1,005 s, for a CPU-limit
kill. Every verdict change goes from `timeout` to a definite verdict. The
nine new proofs fall on seven theorems. One of them, amc12a_2019_p9, had
0/16 verified in the first pass. The 49 re-checked timeouts span 13
theorems; aime_1984_p5 alone gave 14 (all real errors).

## Interpretation

- The wall limit is not a label: 18% of re-checked timeouts are valid
  proofs, needing 11-44 CPU s, which exceeds 120 s wall on one shared core.
  The solved set can change too, not only per-sample labels. First-pass
  valid labels (and the pilot that used them) undercount successes.
- The heartbeat limit gives a verdict in at most 39 CPU s whenever it
  binds. Three checks ran 300 CPU s without reaching 400000 heartbeats
  (work that heartbeats do not count, such as kernel checking or native
  evaluation), so the CPU backstop is needed. Those three verdicts depend on
  CPU time, not on load. This is the policy's one non-deterministic edge.
- Raising the limit did not flip any verified proof (92 of 92), and no
  lean_error changed (34 of 34), so labels look stable apart from the wall
  limit. With 0 of 92, the 95% upper bound on the flip rate is about 3%,
  not zero.
- Not shown: how often the policy turns a proof that would eventually check
  into a failure (heartbeat or CPU limit), since no unlimited run was done.
  Also not shown: the effect on test, which stays sealed.

## Status and scope

Done, reduced. The valid bank was suspected corrupt by the generation stack,
so only the minimum needed to validate the policy was run.
Pass 1 was stopped after 111 of 397 checks; pass 2 covered the seeded 30 per
set. 40 of 89 timeout hashes and 166 of 258 verified hashes (as of 23:25) were not
re-checked, so this bank has **no merged labels**. The merge rule in
PLAN.md applies if it is kept.

## Cost

CPU only on login-1, no GPU, no API. Pass 1: 111 checks, 2,084 Lean
CPU s (sum of per-check rusage), 21:43 to about 22:50 +08 wall (killed; the
pass's own accounting row was not written). Pass 2: 64 checks, 754 CPU s
children, 1,071 s wall (`passes.jsonl`); `/usr/bin/time`: 707 s user + 48 s
system, 4.0 GB max RSS. Smoke tests: 5 Lean checks, about 13 CPU s. Storage:
200 KB in `verify-recheck/` and 24 KB of launch script and logs in
`data/016-verifier-timeouts/`,
both kept for audit (no proof text in Git).

## Next

- Verify the hard bank, any regenerated valid bank, and test only under the
  amended flags, so no merge is needed.
- `rollouts.py verify` writes a wall-backstop hit as `timeout` and does not
  retry it; only `recheck.py run --retry-timeouts` does. None occurred in 175
  checks. If any appear in a future pass, retry them before analysis.
- Before the 006 gate is read on any bank, check that its labels came from
  the amended policy (rows carry `policy`), or run `recheck.py run` and
  `merge`, then `early_abort.py --verify-dir verify-merged`.
- The one-CPU slice cap makes the login node a poor verifier: about 30-60
  Lean checks per hour while other work runs. A CPU compute-node job would
  give fixed resources.
