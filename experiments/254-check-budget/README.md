**On the banks' own solved sets, a cheap check loses nothing: on the sealed ProofNet#-test bank
all 30 solved theorems still solve when every Lean check is capped at 5 CPU-s, for 58% of the
measured verifier bill (95% 51–65%), and on the two miniF2F-test banks a 20 CPU-s cap keeps 196 of
199 and 171 of 179 theorems for 63% and 61%. The bill is failure-dominated (94% of the sealed bank's
CPU-s go to checks that fail, 87% to theorems no attempt solves) and tail-dominated (the top decile
of checks is 48–53% of it; 27–31 checks at the 300 s backstop cost 8.1–9.3 k CPU-s). C's sealed
reading is robust to the verifier's own budget — +0.59 pp at a 300 CPU-s cap (join gate, exactly C
revision 2), +0.59 at 50, −0.23 at 5, −1.05 at 3 — and the pooled Goedel contrast turns significantly
negative at a 5 s cap (−1.29, −2.35 to −0.28): a cheaper check does not rescue reuse.**

# Experiment 254 (Pi): the verifier's per-check budget

- **Question.** C (224) priced a Lean check at its measured CPU seconds and Q (240) swept the
  token↔CPU exchange rate, both taking the *policy that produces those seconds* as given
  (`maxHeartbeats 400000`, 300 CPU-s backstop, 3600 s wall; 016). The price is a knob: what does
  another per-check budget cost and solve on the three frozen test banks, and does C's reading
  survive it? (Record 254.)
- **Status.** Done. Design frozen before the analysis ([PLAN.md](PLAN.md) and [freeze.json](freeze.json)); one analysis ([analysis.json](analysis.json)); log in
  dev_log.md. Post hoc, descriptive: the sealed bank has been read before (F1, C); no
  verdict of F1 or C changes.
## What ran

- **Data.** C revision 2's three banks (`145-proofnet-test` sealed 156, `002-rollouts-v2-20261114`
  244, `054-second-prover-test-20261114` 244), `verify/test` rows only, hash-pinned in
  `freeze.json`. `cost` is the recorded `cpu_seconds`; rows that never reached Lean cost 0, with
  no imputation (loader asserts `fresh_cpu_imputed == 0`, [loader.py](loader.py)).
- **Frontier and cap rules, frozen.** For each cap `c` in a 3 … 300 CPU-s grid: `solved(c)` counts
  theorems with a passing check ≤ `c`; `cpu(c)` = Σ min(cost, `c`) over all attempts;
  theorem-clustered bootstrap, 2,000 resamples. `no_loss` = smallest cap losing
  no solved theorem; `half_bill` = smallest cap at most half the bill (degenerate: the startup
  floor).
- **Cap replay.** C's CPU-budget replay (policies Fresh / R / U, 200 orderings, F1's
  `seed_of('f1-replay', …)` stream, budget = 16 × the theorem's mean *capped* fresh check), every
  cost replaced by `min(cost, c)` and every pass above `c` failed. At 300 CPU-s it reproduces C's
  published CPU row exactly: sealed **+0.5929**, pooled Goedel **−0.7100**
  (`join_gate.delta == 0.0`); the frontier also reruns at ×0.8 and ×1.2 costs.

## Result 1: the frontier

Solved theorems and share of the measured verifier bill, per cap (95% intervals in
`analysis.json`; bold = `no_loss` cap):

| cap CPU-s | sealed ProofNet#-test (30) | Goedel miniF2F-test (199) | DeepSeek miniF2F-test (179) |
| ---: | --- | --- | --- |
| 3 | 26 / 30, 47% | 106, 24% | 103, 22% |
| **5** | **30, 58%** | 157, 32% | 141, 30% |
| 10 | 30, 72% | 182, 46% | 164, 43% |
| 20 | 30, 88% | 196, 63% | 171, 61% |
| 50 | 30, 97% | **199, 81%** | 177, 79% |
| 150 | 30, 99% | 199, 91% | **179, 90%** |
| 300 (frozen) | 30, 100% | 199, 100% | 179, 100% |

- **The no-loss cap.** 5 CPU-s sealed (saves 42% of the bill, 95% 35–49%), 50 on Goedel miniF2F-test
  (19%, 7–32%), 150 on DeepSeek miniF2F-test (10%, 3–16%); CPU per solved theorem 243 vs 419,
  186 vs 230, 257 vs 285. The hard bank is cheap to cap: a check that fails at 200 s fails at 5 s
  just as well, and its verified proofs are cheap (p50 2.5 s, p90 4.2 s).
- **The easy banks pay for expensive proofs.** `amc12_2000_p1` (13 passes, 44.6–76.1 s) pins
  Goedel; `mathd_numbertheory_495` (one pass, 116.8 s) and `aime_1994_p3` (83.7–116.0 s) pin
  DeepSeek, which loses 8 theorems at 20 CPU-s (95.5% kept, 61% of the bill).
- **The sealed margin is one theorem**: at 4 CPU-s only `proofnet_Rudin_exercise_1_14` (cheapest
  pass 4.3 s) is lost. At ×1.2 costs the no-loss cap moves to 6 and 5 s keeps 29 of 30 for 54.6% of
  that bill; at ×0.8 it moves to 4 and keeps all 30 for 62.4%. "5 CPU-s" is a multiple of the 2.2 s
  startup floor, not a universal second count.

## Result 2: where the bill goes

`verified` checks cost p50 2.5–3.0 s and p90 4.2–11.9 s; `lean_error` p50 2.9–11.9 s, p90
15.2–35.3 s; `cpu_limit` ~302 s on 27–31 rows. The Lean startup floor with a **warm import cache**
is 2.11–2.16 s (p1 2.19–2.20), so a 3 CPU-s cap is essentially "start Lean and stop" — why
`half_bill` lands there.

**Reading.** The verifier is not a filter that sometimes misses; on the hard bank it is a machine
for generating failed elaborations, paid by the second. "The verifier may be the scarce resource" means exactly
this: the scarcity is *priced by the policy*, not fixed by the checker.

## Result 3: C's reading under the cap

`U − Fresh` (pp of theorems) in C's CPU currency, 16 fresh-attempt equivalents:

| cap CPU-s | sealed ProofNet#-test | pooled Goedel |
| ---: | --- | --- |
| 300 (C's own, join) | +0.59 (−1.06, +2.31) | −0.71 (−2.09, +0.58) |
| 5 | −0.23 (−1.81, +1.32) | **−1.29 (−2.35, −0.28)** |
| 3 | −1.05 (−3.26, +0.72) | −0.26 (−1.44, +0.85) |

- **The join is exact** (+0.5929, −0.7100); intervals differ from C's by ≤ 0.08 pp because the
  bootstrap seed differs (C's `currency-boot`, here `cap-boot-c`).
- **The sealed point never rises above its frozen-policy value under a cheaper check** (+0.59 at
  300, 150 and 50 CPU-s; −0.23 at 5; −1.05 at 3), and at a 5 s cap the pooled Goedel interval is
  entirely below zero. A tighter budget compresses U's advantage in CPU-s rather than restoring it:
  spend per theorem moves together (sealed Fresh 72.0 → 39.7 CPU-s, U 67.0 → 38.5).
- **Mechanism (post hoc, [mechanism.py](mechanism.py) → [mechanism.json](mechanism.json)).** Among
  *passing* checks only, U's blocks are more expensive to verify: p50 2.6 / 4.3 / 5.1 s against
  2.5 / 3.0 / 2.9 s, and the share of passes under a 5 s cap is 88.5 / 57.3 / 49.6% against
  93.9 / 75.0 / 76.2%, so a cheap check converts more of reuse's would-be proofs into timeouts.

## What this does not show

- **The `no_loss` cap is in-sample**, a frontier on the recorded rows, not a recommended budget; the
  dev-bank run in Next is the transfer test. **No Lean was re-run**: costs are one host's recorded
  `cpu_seconds`, replayed with a deterministic per-candidate cap, and the ×0.8/×1.2 run is the
  sensitivity, not an interval.
- **A cap changes a check's message, not only its bit**: the replay is faithful only for policies
  whose next step ignores the text (Fresh, R, U); if E (213) finds it matters, Part 3 needs
  that arm re-run.
- **`cpu(300)` clips at 300** (backstop rows run 301–305 s): the reference bill is 69 CPU-s below the
  raw Goedel sum (0.15%) and 49 below DeepSeek's (0.10%); sealed matches exactly and no ordering decision
  changed. Host scope: the 2.2 s floor belongs to this stack **and a warm import cache**,
  so read every cap as a multiple of it (the sealed no-loss cap is 2.3x).

## Compute

CPU only; no GPU, no Lean, no API. One analysis on the login host (`/usr/bin/time -v`):
wall 5:43, user 45.09 s, sys 0.12 s, peak RSS 78 MB; `analysis.json` 475 KiB. A first frozen run was
stopped after 32:35 wall / 26.93 s user having written nothing; the loader and vectorised
estimator replaced it before any output existed and `freeze.json` was re-pinned.
Self-tests: 0.4 s user. Storage: 486 KiB in Git.

## Next

- **Price the cap in tokens.** The joint budget (Q) needs both, and a capped check changes the
  effective exchange rate.
- **Re-derive S's rate under a cap.** The abstract's "fresh solves 1.5–2.0x as many theorems per Lean
  CPU-second" (A19) re-prices the frozen policy; a cap raises both arms' solved per CPU-second, and
  whether the 1.58x sealed ratio moves is unmeasured.
- **Run the cap on the development banks** (miniF2F-valid, ProofNet#-valid) to test whether the
  no-loss cap is a property of difficulty or of these splits; **feed E** — an inert diagnostic
  favors the cheapest cap that keeps the bit, otherwise the cap must preserve enough of it.
