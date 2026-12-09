**PARTIAL (partially confirmed) on held-out banks.** Resampling only the final Lean block from a theorem's own attempts (the outcome-blind U recipe frozen by 166) beats fresh sampling for Goedel-Prover-V2-8B at 16 fresh-sample equivalents. Pooled over the sealed ProofNet# test bank and miniF2F-test, the gain is +2.21 pp (95% +0.36 to +4.02) when the prefix is free. At the primary prefix charge of 0.3 it is +1.36 pp (−0.25 to +3.00): the point estimate clears +1.0 pp, but the lower bound does not clear 0. The sealed ProofNet# test bank, never read before, carries the result: +2.93 pp at charge 0.3 (+0.73 to +5.65). miniF2F-test, read before, gives +0.35 (−1.78 to +2.35). DeepSeek-Prover-V2-7B: +1.02 (−0.78 to +3.09). At full re-prefill (charge 1.0) the gain is gone (−0.31). Again, re-formalising the attempt that just failed is no better than re-formalising a random own attempt (R − U −0.05 pp). Cutting the reasoning at half does not beat the full prefix on the same attempts.

# Experiment 176 (F1): held-out replication of re-formalisation

- **Question.** Does 166's compression gain hold on held-out banks under the
  frozen recipe? It decides whether the retry is reported as confirmed or
  partial.
- **Status.** Done. Plan frozen before any block was generated
  ([PLAN.md](PLAN.md)); the rule applied once
  ([analysis.json](analysis.json)) after all rows were generated and verified,
  hashes checked against [freeze.json](freeze.json). dev_log.md. Frozen rule:
  CONFIRMED: charge 0.3 ≥ +1.0 pp; with 95% lower bound > 0; and positive in each bank at 0.3;
  PARTIAL: pooled charge-0 lower bound > 0.
- **Disclosure (verbatim for the paper).** Goedel-Prover-V2-8B and
  DeepSeek-Prover-V2-7B on miniF2F-test were labelled and read before, by
  051, 107, 122 and 131, for the within-theorem signal question. Nothing
  about the U recipe was chosen with those labels: 166 froze U on development
  banks, and F1 copies it. ProofNet# test (145) had never had an outcome
  read; its result is reported on its own.

## What ran

- **Sample** ([sample-counts.json](sample-counts.json)). First 8 attempts per
  theorem, in scope if stopped with at least two Lean blocks: sealed ProofNet#
  156 theorems / 1,092 attempts; miniF2F-test (solved 16/16 skipped) Goedel
  168 / 1,297, DeepSeek 159 / 1,270. U boundaries token-exact
  ([boundary-summary.json](boundary-summary.json)).
- **Generation.** 4 blocks per in-scope attempt plus a cut arm (620 × 4, cut at
  0.44-0.60); 17,116 blocks; T = 1, top-p 0.95, prefix caching off,
  `max_num_seqs` 18 / 7. `scripts/reformalise_f1.py` wraps 166's frozen
  `reformalise.py`.
- **Verification.** The 016 policy through `lean_slots` on login-2, 3
  workers; 144's 300 s watchdog (72 silences, none undecided); sealed verdicts
  never cached.
- **Analysis.** 166's replay (Fresh, R, U) plus U4 and C, 200 orderings,
  2,000-replicate theorem-clustered paired bootstrap by bank; 4 min 25 s CPU.

## Result (16 fresh equivalents; pp of theorems, 95% interval)

Fresh pass@16: 229 / 30 / 199 / 179.

| | Goedel pooled (400) | **ProofNet# test, sealed (156)** | miniF2F-test, read (244) | DeepSeek miniF2F-test, read (244) |
| --- | --- | --- | --- | --- |
| U − Fresh, charge 0 | +2.21 (+0.36, +4.02) | +3.93 (+1.23, +7.14) | +1.11 (−1.11, +3.52) | +1.57 (−0.31, +3.61) |
| **U − Fresh, charge 0.3 (primary)** | **+1.36 (−0.25, +3.00)** | **+2.93 (+0.73, +5.65)** | +0.35 (−1.78, +2.35) | +1.02 (−0.78, +3.09) |
| **R − U**, charge 0 | −0.05 (−0.19, +0.06) | −0.10 (−0.44, +0.18) | −0.02 (−0.07, +0.03) | −0.02 (−0.09, +0.04) |

Frozen rule: **CONFIRMED** needs charge 0.3 ≥ +1.0 pp (+1.36, yes), lower
bound > 0 (−0.25, **no**) and both banks positive (+2.93, +0.35, yes);
**PARTIAL** needs the pooled charge-0 lower bound > 0 (+0.36, **yes**). The
verdict is **PARTIAL**: the gain rests on the sealed bank; the read bank is near zero.

**Cut-at-half arm (sealed ProofNet# test, secondary).** C − U4 is −0.64
(−3.16, +1.93) at charge 0 and −0.56 (−3.47, +2.13) at 0.3; cut blocks are not
cheaper and give new solves on 4 never-solved theorems against U's 7.

## Mechanism

- **Never-solved theorems with any passing block:** sealed ProofNet# 7 of 126,
  Goedel miniF2F-test 7 of 45, DeepSeek 6 of 65 (cut arm 4 of 126) — the effect
  rests on a handful (ProofNet#: 6.1 more solved than Fresh's 30). Variance is
  mostly within a plan (between-plan share 0.31 / 0.36 / 0.25 on mixed
  theorems, 0.20 / 0.28 / 0.03 on never-solved), as in 166 (0.29-0.33).

## Cost per policy (16 equivalents, charge 0.3)

U submits 1.5-1.7 times as many Lean candidates as Fresh (2,098 → 3,557 on
ProofNet#, 1,066 → 1,572 on miniF2F, 1,335 → 2,065 on DeepSeek) for fewer
generator GPU-s per solved theorem (1,582 → 1,071, 114 → 88, 80 → 58).

## Compute

| | |
| --- | --- |
| GPU (scheduler walltime, one H200 per job) | Goedel `XXXXXX` 11:41:21 + `XXXXXX` 4:36:04; DeepSeek `XXXXXX` 3:37:04. **19.91 GPU-h** (frozen cap 16, raised to 26 during the run; dev log). Queue waits: 3.4 h and 1.7 h |
| model tokens | generated 36,196,688 output tokens (ProofNet# U 11.36M, miniF2F U 10.61M, cut 7.52M, DeepSeek 6.71M); prefilled 75,690,360 input tokens (prompt + prefix, no prefix caching) |
| Lean (login-2) | 17,116 rows, 16,586 compiles: 210,032 CPU-s (58.3 CPU-h), 218,644 s compile wall. Follower unit `f1-verify`, 3 workers, about 29 h of activity (2026-11-18 18:00 to 2026-11-19 23:00), within 48 h. Mock check: 278 compiles, about 23 min |
| CPU | sample 16 s; boundary and cut about 4 min; analysis 4 min 25 s; status checks negligible |
| storage | verifier cache 3,413,281,177 bytes, staged and removed (2026-11-19 23:12); work folder 148 MB outside Git (`work/f1/work`), later reduced to per-block rows without text |
| API | 0 paid calls |

## Interpretation

- The evidence supports R1's direction but not the primary bar: free
  prefix the pooled interval excludes 0, at 0.3 it does not, full re-prefill
  loses the gain — a compression gain shrinking as the prefix is charged. The
  sealed bank carries it; on miniF2F-test, where Goedel already solves 82%, it
  is within noise.
- R ≈ U on all three banks (−0.10 to −0.02 pp at budget 16, worse at 4): the
  failed attempt is no better a plan than a random own attempt, so the
  variance is in formalisation; cutting the trace does not help (F2, 178).
- What this does not claim: a gain at full re-prefill, on easy banks, or
  beyond a handful of never-solved theorems (prior 0.4-0.5, just
  short).

## Hand-off

- [analysis.json](analysis.json) holds every difference, totals, cost and
  variance split. Work folder `work/f1/work`: [reduce.py](reduce.py)
  reduces it to per-block rows without text after merge.
- The sealed ProofNet# test bank (145) has now been read once; it is no
  longer sealed.

## Replay check (2026-11-24, CPU only)

The published `rule` reproduces **exactly** from the retained rows, without the deleted text: [replay_check.py](replay_check.py) rebuilds the banks' per-attempt token and verdict cache, reads [reduce.py](reduce.py)'s per-block rows, swaps three loaders and re-runs `analyse` with the published 200 orderings. All five fields of `rule.pooled_c0`, `rule.primary_c03` and both `rule.by_bank_c03` rows are equal, not merely close, and no headline field depends on the deleted text. The frozen scripts and the current package agree, so did not drift here; 2,000 orderings move the sealed point estimate by 0.12 pp (a different Monte-Carlo mean).

## Post hoc addendum (2026-11-25, CPU only): redraws per failed attempt

The frozen replay spends four redraws per failed attempt. At the same 16-fresh-attempt budget, [intensity.py](intensity.py) keeps the frozen draw stream and replays the same 200 orderings for 1-4 redraws (paired; four reproduces `rule` exactly; CPU only); [intensity.json](intensity.json). R − Fresh, pp, sealed charge 0: +1.30 / +2.51 / +3.26 / +3.83; pooled charge 0: +0.97 / +1.63 / +1.87 / +2.16.

- **At a free prefix the gain is monotone and four tops the tested range**: three are indistinguishable from four (−0.57, −1.25 to +0.01), two are detectably worse (−1.32, −2.71 to −0.16); four is the generation boundary, not an interior optimum.
- **At the charged price the two-vs-four contrast is unresolved**: sealed charge 0.3, 3 vs 4 −0.13 (−0.64, +0.32), MDE ≈0.7 pp; 2 vs 4 −0.48; pooled 2 vs 4 +0.02.
- **What it does not say.** A post hoc deletion, not a run with more than four or another source; block order is exchangeable; a deployed-policy, not prefix-content, result (matched-compression control open in 166's Next).

**Compute.** CPU only: `python3`, **30.6 s** wall in [intensity.json](intensity.json) (200 orderings × 5 redraw counts × 3 banks, including the four-redraw anchor); ~12 KB JSON; no GPU, no Lean, no model call, no storage.

## Next

- Operational: `ProcessPoolExecutor.map` writes rows in input order, so one slow compile holds back the rows behind it (status counts lagged up to 40 minutes, no data lost); `imap_unordered` writing would show progress.
