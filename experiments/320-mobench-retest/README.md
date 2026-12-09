# P320: the retry on MathOlympiadBench test — frozen; the valid pilot STOPPED the gate on truncation

**Status: the 171-theorem valid pilot ran and the pre-registered gate stopped it on truncation —
28 of 171 draws (16.4%) hit the 40,960-token context against a 10% line; the other four conditions
pass (pass@1 5/171 = 2.9%, in-scope 83.0%, median 13,039 tokens, all 171 verified). The test is not
parked: the compute window closes 2026-12-02 20:00 SGT, one minute after the abstract deadline, so
"after the deadline" would mean never. It runs inside the window, after the R-loop cells
(237/319), expected start 2026-11-27.** This is a verdict on the pilot's format assumption, not
on the retry: the population is long enough that one draw in six never closes. [AMENDMENT.md](AMENDMENT.md)
records both the format-cost decision and the scheduling re-issue (population, primary, charges,
rule and bar unchanged). The gate's first execution crashed in its
own report (a row carried no `reason`) and was fixed and re-frozen before the gate was read; see
dev_log.md.
The test asks whether F1's charge-0.1 final-block-retry gain survives on new theorem clusters, which
is the only route left for the retry line after 320
showed the frozen 16-equivalent / charge-0.3 primary cannot be made conclusive on the read 400
theorems (71% between-theorem variance; zero-noise lower bound −0.004 pp).

## What is frozen

- **Population:** MathOlympiadBench test, 180 theorems, sealed since
  [009](../009-hard-bank/README.md) and never generated. Population digest
  `d951fad5…ce9ca9`; every statement hash is in [population.json](population.json).
- **Fresh arm:** four whole proofs per theorem with Goedel-ProVer-V2-8B through
  `leansignal.harness.rollouts`, the bank's own protocol and the 016 Lean policy.
- **U arm:** four outcome-blind final-block redraws after each in-scope fresh attempt (166's
  recipe), 2,880 blocks at most.
- **Replay:** 4 fresh-sample equivalents; prefix charges λ ∈ {0, 0.1, 0.3}; the primary is
  **4 equivalents, λ = 0.1**, U − Fresh, theorem-clustered paired bootstrap.
- **Rule:** **REPLICATED-DEPLOYED** at point ≥ +1.0 pp and lower bound > 0; PARTIAL for the two
  mixed cases; **UNRESOLVED** for 0 < point < +1.0 pp with a lower bound ≤ 0 (added to 320's prose
  before any sample); NO at point ≤ 0. A null is INCONCLUSIVE at the realised MDE. The positive
  branch is a **deployed-contrast** replication: the arms write different units, so it licenses "the
  retry as deployed pays", not "prefix reuse is the cause" ([PLAN.md](PLAN.md) "Scope of the positive
  branch").
- **Pilot gate:** one fresh sample on each of the 171 MOBench-valid theorems; the test runs only if
  pooled pass@1 ∈ [0.01, 0.15], truncation < 10%, median output < 20k tokens and the in-scope
  share (stopped, ≥ 2 Lean blocks) is ≥ 60%.

The full design, the power analysis, the contamination disclosure (MathOlympiadBench is in the
prover's training data, so a positive is not a clean held-out replication), the do-nots and the
run commands are in [PLAN.md](PLAN.md). The pre-registration hashes are in [freeze.json](freeze.json);
`mobench_retest check-freeze` re-hashes all six inputs.

## Status

- Prepared run dirs: `work/p320/run` (test, 180) and `work/p320/pilot`
  (valid, 171); both built from the pinned 009 bank (`9354f352…6885`) with the source hash checked.
- `check-freeze` passes on the re-issued freeze (module `852251aa…`, plan `e56bcb0f…`,
  2026-11-25 02:59 SGT). The module, population, run bank/protocol and source bank hashes are
  unchanged from the 00:02 freeze; the plan moved with the truncation and scheduling amendments. No
  MOBench-**test** theorem has been generated; the pilot's valid samples are outside the primary
  and cannot move the bar.
- **The pilot ran and the gate STOPPED on truncation** (`XXXXXX`, 171/171 samples, all verified;
  pilot.json): `pass1` 0.0292, `stopped` 0.8363, `in_scope` 0.8304,
  `median_tokens` 13,039, `truncation` 16.4% (> 10%) — the only failing condition. Raw outputs:
  5 verified proofs, 134 Lean errors, 28 truncated, 4 silence-killed.
- **Decision.** The stop is pre-declared behavior, not a finding about the retry: it says the
  40,960-token context truncates 16% of this population's attempts at one sample each, so the
  test's fresh arm would spend a sixth of its mass on no-code draws. The earlier "no GPU work
  before 2026-12-01" line was withdrawn on 2026-11-25 (before any test sample): the compute window
  ends at the deadline, so the test is queued inside the window instead of after it
  ([AMENDMENT.md](AMENDMENT.md), "Scheduling").
- **Amendment (2026-11-25, before any test-split sample).** [AMENDMENT.md](AMENDMENT.md) pre-declares
  the handling: the test proceeds on the frozen population, primary, charges, rule and bar;
  truncation counts as failure in both arms; the realised MDE, discordance q and the per-arm format
  rates are reported beside the verdict; no theorem is dropped for truncation and no subset becomes
  the headline. The expected format cost is stated (≈ 88 of 180 theorems with an all-normal fresh
  set, ≈ 118 of 720 fresh draws spent on a truncated output). The PLAN and freeze are re-issued;
  the module hash is unchanged because the frozen analysis already reports the format metrics.
- The budget shows **~169 GPU-h remaining** of the 200 h cap (25.06 used, 6.0 reserved;
  `compute_guard.py status`, 2026-11-25 02:55 SGT), and the window closes 2026-12-02 20:00 SGT.
  The plan estimates ≈ 2–5 GPU-h for the pilot (1.54 used) and conservatively ≈ 22 GPU-h for the
  test (0 used; the measured pilot and F1 redraw rates put it near 9–10). Its ~10–14 h GPU wall is
  mostly one stream (the redraw arm is shared-file serial), so it can run on one GPU beside 319.
  `analysis.json` is written
  only after a test run exists; for now the record holds the pilot JSON.

## Compute

**Pilot: 1 GPU × 1.54 h; verification 0.96 Lean CPU-h; the test has used nothing.**
PBS `XXXXXX` (compute ledger `320-pilot-valid`) ran 23:31:14–01:03:36, wall 1:32:11 on one GPU
(1.54 GPU-h), 171 draws and 2,864,882 output tokens. Lean: 171 candidates under the 016 policy,
3,463.9 CPU-s (0.96 CPU-h), 3,677.4 s summed wall over six workers, on the existing
`/var/tmp/leansignal-lean49-noh7bpvu` project (no new cache staged). Test split: 0 GPU-h, 0 Lean,
0 tokens. Earlier phases: text, hashing, a tokenizer-free module and its synthetic self-test only.
Storage: the disposable run dirs (the 180-row test bank copy ≈ 0.4 MB, the 171-row pilot copy
≈ 0.4 MB) outside Git. Planned costs and the GPU cap accounting are in
[PLAN.md](PLAN.md#compute-and-storage-planned-none-used-yet).
