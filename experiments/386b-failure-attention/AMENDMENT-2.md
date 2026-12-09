# 386b AMENDMENT 2: whose population this is

**2026-11-27.** Two population statements in the frozen plan are wrong. The record's
current state, its population bullet, now states the relation; no plan choice, freeze, extraction
or number changes, and no attention weight has been read.

## Not a subset of the token map's rows

PLAN.md's population section calls the read "a subset of the token-signal map's attempts" and
the population "a subset of the token map's (2,847 vs 2,897 unique attempts)". Recomputed from the two frozen pair files on 2026-11-27 — this
record's `ce1d0292…`, the map's `6f0b673e…` — it is not: on the four miniF2F banks all 1,905
failed attempts read here are map failures (the map reads 1,969, so 64 are missing here), the
read adds the ProofNet#-test bank (153 failures / 198 attempts) that the map excludes by design,
and the two sibling rules plant 721 of the 1,905 shared failures at a different set of passing
attempts (162 miniF2F plant attempts appear only here, 346 only in the map; 2,487 attempts are in
both). The channels are compared cell by cell, never pooled.

## Not 361's corrected freeze either

PLAN.md says the rows "are 361's own, rebuilt through `error_states.bank_pairs` so they are
row-identical to 361's". They are the `error_states.bank_pairs` builder at this record's freeze
commit: 2,058 failures / 3,610 plants /
2,847 attempts, with the pre-correction target convention (the token before the preceding newline
token). 361's corrected freeze (`e928073c…`) reads 2,060 failures / 3,612 plants / 2,849
attempts and adds `mathd_algebra_323/9` (Goedel valid) and `amc12a_2002_p13/11` (Goedel sealed).
On every shared failure row (2,058 of 2,058) this record's stored target is exactly one token
earlier than 361's corrected line boundary; on the 3,610 shared sibling rows it is 3,494 of
3,610 — the 116 exceptions (all within the ±2% band) are 42 plants 361's Amendment 3 already
flags as having the old boundary 2–3 tokens before the line, and 74 plants for which the corrected
map grid picked a different passing line. `bank_population` locates the query line as the first
content line after the target, and for all 2,058 failures that line is the corrected boundary's
line, so the attention read's failing-line frames and 361's hidden-state position name the same
line; the sibling `dec.line` matches the corrected boundary's line on 3,527 of 3,610 sibling rows. The two
pair files are still not identical; the reads are not pooled.

## Compute

CPU only on the login node: two `pairs.json` reads, the count/overlap arithmetic and the
row-by-row target comparison, seconds; no GPU, Lean, generation, model or API call.
