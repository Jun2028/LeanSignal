Inconclusive, bank unusable as generated: the study 002 miniF2F-valid bank (768 of 3,904 planned samples, 47 complete theorems, Goedel-Prover-V2-8B on vLLM 0.8.5 V0 with prefix caching) shows signs of generation corruption. 40% of samples end in degenerate loops, garbage text starts at a median of ~1.1k tokens, and the damage clusters 0-or-16 per theorem, including on trivial theorems. So its health numbers (18 of 47 theorems strictly between 0 and 16 successes, pass@16 0.49) do not measure the prover, and no 16-versus-64 decision can be taken from them.

# 005: Study 002 valid bank health

Record 005. Status: **done** (bank generation stopped; cause
under GPU diagnosis in job XXXXXX). Record: dev log,
[bank report](bank-report.json).

## Question

Can the 16-sample miniF2F-valid bank support study 002's early-outcome
prediction? Specifically: per-theorem success counts, theorems strictly between
0 and 16 successes, truncation rate, and output lengths of passing versus
failing samples. Motivation: the risk that miniF2F-valid is saturated, and the early-outcome
prediction question.

## What was done

- **Verifier checked first.** `verifier_check.py` runs eight hand-written
  outputs for real valid statements through the same `full_code` and
  `check_one`. Four correct proofs verify. `sorry` and `native_decide` compile
  but fail the axiom check. A wrong tactic fails, and a weakened statement is
  replaced by the original and fails. 8/8 matched, before and after the slot
  change.
- **Verified incrementally.** `scripts/rollouts.py verify --split valid` ran on login-1 every 15 min while generation
  job XXXXXX wrote samples, from 18:37 to 23:06 on 2026-11-13. Test was never
  verified, summarized or opened.
- **Bank report.** `bank_report.py` reads `gen/valid` and `verify/valid` and
  writes counts, length quantiles, degeneracy measures and input hashes. It
  writes no prompt, proof or model text. It also applies 016's frozen merge
  rule to re-checks available at the time.
- **Infrastructure fix.** My first pass at 16 workers filled the
  login node's system-wide file table; each Mathlib-importing `lean` maps
  ~5,500 `.olean` files. (merged) adds host-wide Lean slots
  (`scripts/lean_slots.py`, six per host for all agents), writes verdicts
  incrementally, and lowers the `--workers` default to 4.

Commands:

```sh
python3 experiments/005-valid-bank/verifier_check.py --run $RUN \
  --project /var/tmp/leansignal-lean49-8s4p9fzu --lean $ELAN/leanprover--lean4---v4.9.0/bin/lean
python3 scripts/rollouts.py verify --run $RUN --split valid --project ... --lean ... --workers 4
python3 experiments/005-valid-bank/bank_report.py --run $RUN \
  --recheck $RUN/verify-recheck/valid/checks.jsonl --out experiments/005-valid-bank/bank-report.json
```

`$RUN` = `data/002-rollouts-20261113`.

## Results (all valid, first-pass labels unless stated)

| | value |
| --- | --- |
| samples generated / planned | 768 / 3,904 (49 theorems; 47 with all 16) |
| verdicts | 265 verified, 83 Lean error, 89 timeout, 308 truncated, 20 no code block, 3 no theorem |
| truncation rate (40,960-token context) | 40.1% |
| complete theorems: never / strictly between / always solved | 24 / 18 / 5 (12 with at least 2 successes and 2 failures) |
| pass@1, pass@4, pass@16 (complete theorems) | 0.35, 0.44, 0.49 |
| output tokens, verified: p25 / median / p90 | 1,474 / 1,994 / 5,218 |
| output tokens, failed, not truncated: p25 / median / p90 | 4,276 / 7,888 / 14,328 |
| degenerate samples (truncated, loop, or garbage window) | 346 of 768; 1 of them verified |
| truncated samples ending in a loop (<100 distinct ids in last 2,000) | 303 of 308 |
| samples with a garbage window; onset p10 / median / p90 | 215; 274 / 1,106 / 7,172 tokens |
| degenerate samples per theorem (47 complete theorems) | 0 for 16 theorems, 15-16 for 17, spread for 14 |

Timeouts count as not verified in the histogram; 14 complete theorems contain
at least one timeout. Under 016's merge rule with 114 re-check rows (23:09):

- 5 of 33 re-checked timeouts now verify, 25 are Lean errors, and 3 hit the CPU limit.
- All 71 re-checked verified rows still verify.
- 250 samples await 016's sweep.
- Of the 24 theorems fully labelled under the merged rule, 19 are never solved
  and 2 are strictly between.

## Interpretation

- **The bank measures a broken generator, not the prover.**
  - Trivial statements fail in all 16 samples: `2004 % 12 = 0`,
    `gcd 180 168 = 12` and `3 ∣ n³ + 2n` all go 0/16.
  - The text turns into digit soup inside the plan, and one sample's last
    2,000 tokens hold 2 distinct ids (`mod4` repeated).
  - The damage is all-or-nothing per theorem. With prefix caching, all 16
    samples of a theorem share the prompt's cached KV blocks, and the job
    logged 1,200+ recompute preemptions. That fits a corrupted shared prefix,
    though it is not proven.
  - Goedel-Prover-V2-8B reports ~85% pass@32 on miniF2F with this decoding;
    the 0.49 pass@16 here is far below that.
- **The 16-versus-64 question cannot be answered on this bank.** The
  in-between count (18 of 47) mixes real difficulty with corruption.
  Recommendation: do not extend this bank. Regenerate valid at 16 samples
  once job XXXXXX identifies a clean configuration. Re-measure the
  in-between count on clean samples and only then decide on 64. A clean
  bank will likely be more saturated (closer to the published pass rate), so
  keep the hard bank (009) ready.
- **Downstream analyses on this bank inherit the artifact.** The gap
  between verified traces (median 2.0k tokens) and the 40% that run to the
  cap is largely corruption. So the early-abort pilot's oracle headroom and
  length-cap numbers (006 dev log) and the
  repetition-loop observation in [026](../026-truncated-proofs/README.md)
  should be treated as properties of the broken generator until re-measured.
- **Verification labels depend on load.** This account is capped at one CPU
  on login-1. Lean checks spent 24,981 s of wall time for 3,064 s of
  CPU, so the frozen 120 s wall timeout mislabels some proofs. Re-checks so
  far flip 5 of 33 timeouts to verified. 016 owns the amended policy.

Not shown: the cause of the corruption (needs the GPU diagnostic), whether the
test bank is affected (sealed and not opened, but it uses the same stack), and
merged labels for the 250 samples still in 016's queue.

## Cost

| item | amount |
| --- | --- |
| GPU | 0 (this task); generation job XXXXXX is accounted by its own record |
| verification | 12 passes, 430 unique Lean candidates; 6,214 s wall, 3,046 s Lean CPU (4 workers, login-1, one-CPU account cap) |
| verifier checks | 2 runs of 8 cases (56 s and ~4 min wall); probes for import timing and strace, a few minutes |
| unrecorded | the killed 16-worker pass at 18:13 (~2 min, no record written) |
| agent wall time | 18:05-23:20, 2026-11-13 |
| tokens / API | no model inference; no paid API |
| storage | `verify/valid/` 900 KB outside Git; `/var/tmp/leansignal-lean-slots` 4 KB (kept: shared lock files); verifier cache 3.2 GB (kept for 016 and later verification, as STATUS records) |

## Next

- Regenerate valid after job XXXXXX names a clean configuration. Re-run
  `bank_report.py` on it, plus `verifier_check.py` as a gate.
- Add a generation health gate before any bank is used: the degeneracy
  measures in `bank_report.py`, applied to the first ~100 samples, would
  have caught this within the first hour.
- When 016's sweep finishes, re-run `bank_report.py --recheck` for the full
  merged labels. That only matters if the bank is kept for anything.
- Re-measure the 006 pilot and the 026 loop observation on a clean bank before
  they inform the paper.
- Verification throughput: with one CPU per account on the login node,
  verification of a full 3,904-sample bank needs a CPU compute-node job.

## Addition, 2026-11-14: superseded by the clean bank

The regenerated bank (`002-rollouts-v2-20261114`, no prefix caching or
preemption) passes the corruption screen and has pass@16 0.83. The trivial
theorems above are solved in 13-16 of 16 samples. Its health, the
primary-bank verdict and the 16-samples verdict are in
[036](../036-clean-valid-health/README.md).
