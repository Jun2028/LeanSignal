# Pre-read amendment, 2026-11-26 06:02 SGT (second fix 06:14 SGT)

**When.** After the four generation jobs started (first fresh row 05:46 SGT) and **before any
outcome was read**: the live work folder's `analysis.json` does not exist, and every probe below
ran on synthetic copies of the frozen bank. The population, arm, protocol, bank, seeds, primary,
combined rule, priors and decision readings are unchanged; the bank and protocol hashes in
`freeze.json` are identical to the first freeze. Only the read's reporting code changed, after the
independent verifier's report found five defects in what the read would publish.

**Why.** The verifier's report (2026-11-26 06:00 SGT) found:

1. `comment.md` was a fixed 12-line slice of `RESULT.md`, so the issue comment would post a
   fragment ending at `## Compute` (or mid-table). Now a complete, self-contained summary.
2. The outcome-map header carried a literal `95%%` (a `%`-formatting escape left in a plain
   string). Now `95%`.
3. `cost.shards` counted the eight per-split `generate-*.json` records instead of the four jobs.
   Now the distinct `shard` values (four).
4. The plan pre-declares the conservative rule at 60, 188 and 248 statements; the output carried
   only 188 and 248. When 362's frozen analysis is present, `combined.conservative_362_60` now
   reports the 60-statement row too.
5. The outcome map's posterior used 4,000 draws while the plan and the primary use 20,000; the
   map is now computed at the plan's 20,000 (same seed 368), so the map and the primary agree
   exactly on the 0/248 cell.

**What this does not do.** It reads no outcome, changes no estimand, no arm, no seed, no bank row
and no decision reading: the primary, the combined 248 rule, the priors and the outcome map's
outcomes are as pre-registered. The fresh draws are inputs and were already fixed on disk before
the change.

**Second fix, same amendment, 06:14 SGT.** A second independent verifier found that
`RESULT.md` and `comment.md` were written through the JSON writer, so the files were one-line
JSON string literals rather than markdown; the read's comment and result could not be published.
Both are now written as text, and the verifier's probe (`head -c 90` starts with `# `, not `"#`)
is the check. Same no-outcome-read status; content, numbers and readings unchanged.

**New freeze.** Module `dc888567…` (was `c193529d…`); plan `082472e1…` unchanged; bank
`02e2a49b…` and protocol unchanged; `check-freeze` 9/9 matches. Generation remains from the
pre-amendment snapshot, which is fine: the generation path and the bank are unchanged.

**Compute correction, measured not estimated.** The four jobs were submitted at **20 h requested
each = 80 of the 200 GPU-hours booked** (the plan's ≈64 GPU-h was an A40 estimate at 12.5k tokens
per attempt; the ledger records requested walltime). Consumed walltime and tokens are measured
from the `generate-*.json` records in the read's `analysis.json`.
