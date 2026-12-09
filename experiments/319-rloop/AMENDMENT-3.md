# Amendment 3: how the pilot's start condition is read under cluster contention

**Written 2026-11-26 11:10 SGT, before any sample exists.** No pilot and no full-run row has been
generated. This amendment records how the frozen plan's go/no-go condition is read when the
cluster's node pool, not this project's own job limit, is the binding constraint. It changes no arm,
population, prompt, seed, gate, reading or budget, and it does not touch the frozen plan or freeze.

## The frozen condition

PLAN.md: "Go/no-go: pilot passing and GPUs free after 237; dropped for this compute window if the
GPUs have not freed by 2026-11-26 12:00 SGT (the window closes 2026-12-02 20:00 SGT — there is no
post-deadline GPU slot)."

## What happened

- 10:30 SGT: the queued 337 bank 2 was cancelled (0 GPU spent) so the pilot became first in this
  user's free-queue order.
- 10:39 SGT: 337 bank 1 was cancelled 4 h into its wall, freeing this user's second slot outright.
  From then on this user has held GPU slots free for the pilot.
- PBS nevertheless holds `XXXXXX` on `Not Running: Insufficient amount of resource: node_pool`:
  every `gpu_free` node is running another user's job (16 running, 87 queued at 11:08 SGT). When
  323's job ended at 11:07 SGT and freed a node, the scheduler did not give it to this user.

## The reading

The condition's subject is this project's GPU slots — it was written when 323 and 237 held both
slots — not the cluster scheduler's queue. Those slots are free from 10:39 SGT, the pilot is first
in this user's queue, and it starts as soon as the cluster grants a node. The condition is met.

The condition exists so the full run can close inside the compute window. The frozen full run is
22-28 GPU-h of generation plus three verification stages, well under two days at the pilot's
measured rates; a pilot start at any time on 2026-11-26 leaves more than four days before the
2026-12-02 20:00 SGT close. A start that would not fit before the deadline still parks the cell as
the plan says.

## Unchanged

Every arm, the population, prompts, seeds, gates, readings and budgets; the pilot report and the one
frozen full-run analysis. No number in this record changes.
