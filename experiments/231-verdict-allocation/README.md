**NULL at the pre-declared primary, and the primary is null by ceiling.** At budget 16 / charge 0.3, ordering a theorem's failed attempts by visible `error:` sites (NERR) instead of the frozen attempt order (RR) changes retry-solved by **0.00 pp** (95 % −0.39 to +0.39; 388 bank rows): only **2 rows of 388** can vary and they cancel, so the largest possible contrast is **0.52 pp**, below the +1.0 pp effect that matters. At 4 equivalents the oracle's allocation headroom is **+6.16 pp** (3.91 to 8.83), but NERR captures only +0.88 pp (−1.31 to +3.14) and CLASS +0.58 pp, and no secondary survives Holm. The checker's signature is a between-theorem difficulty signal (raw-`nerr` AUROC 0.298; within-theorem 0.546, 0.484–0.612), not a within-theorem allocator at this resolution.

# Experiment 231 (A): the failed check's signature as a retry allocator

- **Question.** Can the failed Lean check's own signature — number of visible `error:` sites, or class of the first error — allocate re-formalisation retries **within a theorem** better than verifier-only round-robin, at equal generated tokens? Record 231.
- **Status.** Done. Frozen before the contrast: adds [PLAN.md](PLAN.md), [freeze.json](freeze.json), the module and `make_freeze.py`; plan sha `fa9b513c…`, module sha `a464d6ed…`. One analysis after it ([analysis.json](analysis.json)); no post-freeze code or design change. Log: dev_log.md. Self-test registered in `tests/test_self_tests.py`.
- **Currency.** Charge 0 is pure generated tokens; charge 0.3 adds 0.3·prefix (the re-prefill, from 166). No GPU, no Lean, no API, no new generation.

## What ran

- **Population.** 642 bank-theorem rows → 254 excluded (206 solved 16/16, 48 mixed but already pass@16-solved; no never-solved theorem excluded) → **388 analysis rows / 292 unique names** (169 fresh-solved, 219 never-solved). The 2,107 failed in-scope attempts have four saved 166 re-formalisation blocks each; 291 (13.81 %) have a compiling block. The 77 both-outcome rows (65 names, 455 attempt pairs, 15 never-solved) are the signal/power population, not the estimator population.
- **Budget.** The theorem's 16 saved attempts are paid and identical under every policy; the retry budget is additional, B ∈ {4, 16} fresh-sample equivalents, one unit the theorem's mean output tokens over its 16 attempts.
- **Policies.** `RR` frozen order; `NERR` ascending visible error sites (missing last, ties by attempt order); `CLASS` pre-declared priority `tactic, instance, heartbeat, type, unsolved, unknown, cpu_limit, other, missing` (header-only classifier); `ORACLE` budget-optimal order, an upper bound within this family only. Nothing added after the freeze.
- **Replay.** Each policy walks an attempt's four blocks consecutively in each of the **24 exhaustive** block orders, stopping at the first compile or first over-budget block. Score `retry_solved`; `total_solved` reported beside it.
- **Inference.** Paired theorem-clustered bootstrap, 2,000 replicates, 95 % percentile, resampling the **292 unique names**; 388-row clustering is the sensitivity. Seed 231.

## Primary result (pre-declared: NERR − RR, budget 16, charge 0.3)

**retry_solved 0.00 pp (−0.39 to +0.39) on 388 rows — NULL (ceiling).** The 219 never-solved-row `total_solved` diagnostic is also 0.00 pp (−0.68 to +0.68). Exact enumeration of the frozen family over all 24 block orders finds only **2 rows whose NERR and RR scores differ**: `imo_1966_p4` (Goedel miniF2F, +0.5) and `proofnet_Dummit_Foote_exercise_1_1_18` (ProofNet#, −0.5), both never-solved, and they cancel. Across RR/NERR/CLASS the family has 3 variable rows, so a perfect but still-binary allocator could show at most 0.77 pp. The paired sign-flip p is 1.0.

No secondary survives Holm (all `p_holm = 1.0`; smallest unadjusted bootstrap p is 0.088, NERR at 16 / 1.0). At 16 / 0.3 CLASS − RR is +0.26 (−0.26, +0.90); at 4 / 0.3 NERR − RR is +0.88 (−1.31, +3.14) and CLASS − RR +0.58 (−0.80, +2.04). The per-bank diagnostics are in `analysis.json`; none has an interval above 0.

### Oracle headroom

At 16 / 0.3 ORACLE − RR is +0.39 (0.00, +1.03) — 1.5 theorems, no room. At 4 / 0.3 ORACLE − RR is **+6.16 (+3.91, +8.83)**, 23.9 theorems and positive in every bank, but NERR captures 14 % and CLASS 9 % of it. ORACLE is reported, never claimed as a policy.

## The signal: within versus between

Within-theorem `nerr` AUROC (fewer visible error sites wins) is **0.546 (0.484–0.612)** pair-weighted, 0.562 equal-weight per theorem, over 77 rows / 65 names / 455 pairs; per bank 0.598 / 0.619 / 0.455. Raw between-theorem `nerr` (the pilot's orientation) is **0.298** over 2,107 attempts. The pilot table reproduces exactly (2,107 attempts / 292 names / 388 rows; 13.81 % retry-compiles). The independent check's per-bank values are exact; its pooled 0.513 is not reproduced from that definition (the missing-zero convention gives 0.546), and the record does not claim it wrong. The point that matters: **the 0.70 is mostly between-theorem** — 0.298 raw / 0.702 fewer-wins across attempts, only 0.546 within a theorem. The pilot's class permutation (21.2 % vs 9.0 %, p = 0.003) is not reproduced and is not used.

**Cost diagnostic (descriptive).** Charged tokens per run are in `analysis.json`: NERR − RR is −569 (−2,118, +1,077; p = 0.44) at 16 / 0.3 and −229 (−952, +447; p = 0.52) at 4 / 0.3, i.e. NERR 1.2 % cheaper at 16 and 2.0 % at 4; every interval crosses 0. Not a positive result.

## Power: why the primary cannot answer the +1.0 pp question

At 16 / 0.3, 331/388 rows are fully covered, only 2 are primary-variable and 3 family-variable; the largest possible point is 0.52 pp against an MDE of 1.02 pp — no outcome at the bound primary could have produced a POWERED verdict at the stated effect. At 4 / 0.3, 87 rows are covered, 25 primary-variable, 32 family-variable, max 6.44 pp, MDE 3.61 pp — it can resolve a several-pp effect, not +1.0 pp. The pre-freeze critic's cost-or-4-equivalents recommendation is recorded as an unresolved disagreement (PLAN §"Pre-freeze review", dev log, 231), not adopted: the issue binds the binary primary at 16 / 0.3.

## Raw trace excerpts

**`imo_1966_p4` (Goedel miniF2F, never solved; NERR 1.0 vs RR 0.5).** Only sample 6 compiles (1 visible error site, tactic class, 2/4 blocks); NERR reaches it after samples 0 and 4, while RR spends the budget on samples 0-5 and in half the block orders misses the cutoff. **`proofnet_Dummit_Foote_exercise_1_1_18` (ProofNet#, never solved; NERR 0.5 vs RR 1.0).** NERR ranks the one compiling attempt last: sample 1 has 45 visible error sites (`simp_all made no progress`, other class, 1/4 blocks) while samples 0/2/3/6/7 have 3-21 sites and no compile — a direct counterexample to “fewer visible errors is the better retry” inside one theorem. **`proofnet_Dummit_Foote_exercise_3_1_3a` (fresh-solved; CLASS 1.0 vs RR 0.0).** Sample 0 has 1 error site but a 39,016-token block the budget stops inside; CLASS puts the compiling `type mismatch` attempts first. One trace, not evidence: block cost can decide the budget outcome.

## What this says, and what it does not

- **Says.** The signature does not allocate retries within a theorem at this resolution; between theorems it is strong (raw AUROC 0.298 / 0.702), and the 4-equivalent headroom (+6.16 pp oracle) is not captured by NERR (~14 %) or CLASS (~9 %).
- **Does not say.** That the signature is useless, no allocator can help, anything about sealed banks (development banks only, no new generation), or that the class priority is validated.
- **For the abstract.** A is a null-by-ceiling, not a positive allocation result: the signature is a between-theorem difficulty signal, and the within-theorem question has two variable theorems that cancel.

## Compute

CPU only, study container's Python 3.9.25 + numpy 1.23.5; no GPU, no Lean, no API, no new generation, no new tokens.
- The one recorded analysis: **wall 1 min 43.6 s** (of which 8.7 s is the replay after loading; the rest is the freeze's hash of the frozen inputs and the bank JSON load), **user 7.84 s + sys 1.42 s**, **peak RSS 1,139,460 KiB (1.09 GiB)**. `/usr/bin/time -v` and `analysis.json`'s `compute` agree.
- Output: `analysis.json`, 62,578 bytes (61 KiB). Nothing else retained; no `.jsonl`, logs, generations or weights in Git.

## Reproduce

```sh
python3 -m leansignal.analysis.verdict_allocation --self-test
python3 -m leansignal.analysis.verdict_allocation analyse \
  --out experiments/231-verdict-allocation/analysis.json
```

The analysis checks `freeze.json` against the plan, module and every input row set, refuses to run if anything changed, and refuses to overwrite an existing `analysis.json`. Inputs are the read-only `work/r1/blocks/blocks-*.jsonl` and the three banks' `gen/valid` + `verify/valid` rows listed in `freeze.json`.

## Next

The binary at 16 cannot answer the question; the informative next test is the 4-equivalent oracle gap (+6.16 pp headroom, 25 variable rows) with a pre-declared cost or allocation-efficiency estimand and a realistic MDE (~3.6 pp binary, or a token-cost effect), not the +1.0 pp binary bar. A does not enter the abstract as a positive; the honest line is the between-theorem difficulty signal plus the 4-equivalent headroom, labelled descriptive and follow-up.
