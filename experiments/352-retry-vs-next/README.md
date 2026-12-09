# 352: at a fixed check budget, is the next check better spent on the runner-up or on the next theorem?

**Descriptive re-analysis; the pre-declared primary (pooled miniF2F) is UNRESOLVED and the
Lean Workbook replication is resolved negative.** 350 read the fail path inside a theorem and
found the runner-up beats a uniformly chosen sibling on the sealed eight-sample Lean Workbook
bank. This record asks the question at the unit the loop actually decides on: at a fixed
Lean-check budget, does spending the next check on the same theorem's next-agreeing attempt
solve more theorems than spending it on the next theorem in the allocation order?

Pre-registered in [PLAN.md](PLAN.md) and frozen before the policy read
([freeze.json](freeze.json)); the module is `leansignal/analysis/retry_loop.py`. The three
banks' outcomes and the allocation and attempt orders were already frozen by 346/349, so
this is a **descriptive re-analysis**: no number here is a new sealed confirmation. The gate
passed: `ONE` at `b = 0.5` reproduces 113 and 109 of 244 (miniF2F banks) and 74 of 448
(Lean Workbook) exactly, so the simulation replays the published loops before it prices
retries.

## Policies

- `ONE`: walk the allocation order, check the rank-1 (most-agreeing) attempt once per theorem.
- `RETRY`: a failed rank-1 check spends the next check on the same theorem's rank-2 attempt
  before the loop moves on (at most 2 checks per theorem).
- `RETRY2`: up to 3 checks per theorem before moving on.

At budget `B = round(b * n)` with `b` in `{0.25, 0.5, 0.75}`; a retry is a check not spent
on the next theorem, so every contrast is at equal checks. Allocation: the transfer prompt
score on miniF2F (346's `RANK+VOTE`), ascending prompt length on Lean Workbook (349's
`LEN+VOTE`). Intervals: statement-clustered paired bootstrap for miniF2F (2,000 replicates,
one shared draw of the 244 unique statements, 346's construction), theorem-level for Lean
Workbook (2,000 replicates).

## Result: re-checking is unresolved on miniF2F and resolved negative only under the free length order

Solved theorems (checks in parentheses), `b = 0.5` primary:

| bank | `ONE` (122/224) | `RETRY` | `RETRY2` | `RETRY - ONE` (95%) | verdict |
| --- | ---: | ---: | ---: | --- | --- |
| Goedel miniF2F-test | 113 | 114 | 113 | +1 (-4, +4) | UNRESOLVED |
| DeepSeek miniF2F-test | 109 | 106 | 105 | -3 (-8, +2) | UNRESOLVED |
| **pooled miniF2F (primary)** | **222** | **220** | **218** | **-2 (-10, +4), MDE 10.0** | **UNRESOLVED** |

At the other budgets the pooled difference is +1 (0, +1) at `b = 0.25` and -13 (-20, +2) at
`b = 0.75`. The Lean Workbook replication is resolved negative at every budget:

| bank | `ONE` | `RETRY` | `RETRY - ONE` (95%) | verdict |
| --- | ---: | ---: | --- | --- |
| Lean Workbook, `b = 0.25` (112) | 47 | 37 | -10 (-18, -4) | resolved (retry worse) |
| Lean Workbook, `b = 0.5` (224) | 74 | 58 | -16 (-25, -6) | resolved (retry worse) |
| Lean Workbook, `b = 0.75` (336) | 100 | 81 | -19 (-32, -10) | resolved (retry worse) |

Every full table, including 2000-replicate draws and MDEs, is in
[analysis.json](analysis.json).

## Why the two records differ (exploratory decomposition)

350's runner-up statistic (`q2 = 54.5%` on Lean Workbook) compares the runner-up against a
uniform sibling **among theorems with a failed leader and a live pool**. The loop's failed
leaders are not that population:

- On miniF2F the score order front-loads theorems the pool's leader passes at 92.6% (Goedel)
  and 89.3% (DeepSeek): only 9 and 13 of the first 122 theorems have a failed leader, so few
  retries fire, and their +6/-3 nets sit inside the MDE.
- On Lean Workbook the free length order front-loads hopeless theorems: **59.4% of its
  224-theorem head never passes any attempt**. A retry reaches only 139 theorems and spends
  **77 of its 85 retry checks on theorems that can never pass**. The runner-up's conditional
  edge holds on mixed theorems, but failed leaders under this order are 89% never-solvable
  (133 of 150), so the retry burns budget the allocation would have spent on passable
  theorems.

The runner-up beats a random sibling; it loses to the allocation order's marginal theorem.
Measured at the unit the loop decides on, the allocation order's marginal theorem beats the runner-up on the one bank where the comparison has power (the synthetic Lean Workbook bank, under its free length order); a signal-conditioned retry is untested.

## Honest scope

- **Descriptive, not confirmed.** The banks' outcomes were read before this analysis. The
  primary is UNRESOLVED at MDE 10 solved theorems (pooled); the Lean Workbook replication
  is a separate bank read in the same frozen run and would need its own fresh confirmation
  to be a confirmed claim. Any paper line using these numbers says "descriptive".
- **These three policies only.** A loop that decides *whether* to retry from a signal (for
  instance, skipping retry when the theorem looks hopeless) is untested here; the data the
  loop would condition on is itself the open problem 350 names by the pool being one-shot
  on miniF2F.
- **Budgeted only by checks.** Generation and Lean-CPU prices are 341/346's; this record
  prices nothing beyond the check count.
- `RETRY2` is worse than `RETRY` everywhere it differs, so a third check buys nothing the
  second did not already price.

## Files

- Module: `leansignal/analysis/retry_loop.py` (self-test registered in `tests/test_self_tests.py`).
- [PLAN.md](PLAN.md): the pre-registration; [freeze.json](freeze.json): module, plan, helper,
  orders and bank digests; [analysis.json](analysis.json): the read (solved tables,
  bootstrap contrasts with MDEs, per-bank splits).
- dev_log.md: the run (including the thread-pinning fix that made the pilot
  finish) and the exploratory decomposition.

## Compute

CPU only; no GPU, Lean, API, generation or model call. One `analyse` run on the GPU cluster's login
node: **26.6 s wall, 24.9 s CPU**, loading the three saved banks and running the 2,000-
replicate paired bootstraps (both miniF2F and Lean Workbook), after freeze (2 s) and pilot
(about 20 s). A first pilot was killed by timeout (>590 s) before the thread-pinning fix and
produced no output; it is recorded in the dev log, not counted twice in this total. The
exploratory probe ran about 1 min of CPU. Storage: `analysis.json` 10 KB in Git; no scratch
tree added. Model input/output tokens not recorded (none used).
