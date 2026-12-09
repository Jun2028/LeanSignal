# 386j: the sealed paired mark on the no-exposure subset

**Status: post-hoc descriptive sensitivity on 359's sealed paired read; no bar,
no verdict.** The critic's 25th pass (finding 2) asks whether 359's mark survives where
the test statements are not near-duplicates of public corpora: 131 found 172
of the 244 miniF2F-test statements (70%) flagged, 72 clean. This record
reuses 359's exact construction (`collect` + `gap_bootstrap`, theorem-clustered,
4,000 replicates, seed 359) restricted by 131's outcome-blind flags, and
reports both subsets beside the full read.

## Read

The full row reproduces 359's pooled logprob gap exactly (+0.132, 0.111 to
0.152; 1,247 failures, 2,294 plants): the union construction is identical to
`analyse()`'s pooled table, so this record doubles as an independent
recomputation of the headline. The clean subset is 284 of those failures.

| population | clusters | failures | plants | gap (95%) |
|---|---|---|---|---|
| full (359) | 214 | 1,247 | 2,294 | +0.132 (0.111, 0.152) |
| clean (no near-duplicate, 131) | 51 | 284 | 532 | **+0.102 (0.051, 0.148)** |
| flagged | 163 | 963 | 1,762 | +0.141 (0.118, 0.162) |

Clusters are (bank, theorem) units, 359's bootstrap convention: 30 Goedel and
21 DeepSeek on the clean subset (per-bank clean gaps +0.114 and +0.082).

## What the split shows

The mark is present without exposure: on the 51 clean clusters it reads
+0.102 (0.051 to 0.148), against +0.141 (0.118 to 0.162) on the flagged
ones. Descriptively the clean point sits inside the flagged interval's
neighbourhood — it is smaller, and the interval is wider, as a third-sized
subset's must be — so test-bank exposure is not what carries the mark. The
subset contrast is post-hoc and untested: this record estimates both levels,
it does not compare them, and the clean subset still contains only theorems
the prover solved at least once.

## Compute

CPU only. One `collect` pass per sealed bank over saved arrays (same loads as
359's `analyse`), two restricted `gap_bootstrap` reads per subset. No GPU,
Lean verification, generation or API use. Exact wall time not recorded separately. Script:
`read.py`; output: `analysis.json`.
