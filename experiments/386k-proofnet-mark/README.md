# 386k: the token mark on the hard ProofNet# bank

**Status: descriptive read. No threshold, usability bar or verdict is declared.** The project's
map of what a prover's own token signals look like at the line Lean rejects is built on miniF2F.
This record asks the missing question from the critic's read
finding 2): does the same measurement appear on the hard ProofNet# test bank, which the map
excludes? It is a post-hoc description of the measurement's transfer, not a test of usability.

## The question

LeanSignal aligns a failed attempt to the line Lean names and compares its per-token signals with
the same theorem's passing attempt (a **plant**) at the same relative position. On the sealed
miniF2F test banks that comparison puts the failing line at the 64th percentile of its local band
against the plant's 50th: a mean gap of **+0.132** (95% CI 0.108-0.156) over 1,247 failures
([359](../359-error-localisation/README.md); the map is [386](../386-failure-map/README.md)).
ProofNet# is the hard third bank: pass@16 is 0.18-0.19 against miniF2F's 0.82-0.83, with 26 mixed
theorems ([364](../364-difficulty-audit/README.md)). It has never been read with this matched-line
measurement; 364 recorded that the mark's transfer to the 26 mixed theorems was untested before
this read. This
record reads it, descriptively.

## What the mark is

- A **bank** is a theorem set at a fixed attempt count. A **failure** is an attempt Lean rejects;
  a **plant** is a passing attempt of the same theorem, matched to the failure's relative position
  in the proof.
- For a failed attempt, the **target** is the token whose next-token prediction is the first
  printed error line's first token (the alignment the map uses; [361](../361-step-states/README.md)
  rebuilt it). With `n` generated tokens and target index `t`, `rel = t / n`.
- Each **family** is a saved per-token array of length `n`: `logprob`, `entropy`,
  `top20_mean_logprob`, `mass_above`. Following 359, take 16-token window means with stride 4; the
  failure's `p` is the share of windows in the ±10%-of-`n` band around `rel` that are **more
  confident** than the window nearest `rel`, so a higher `p` means the error window is more
  uncertain. That direction holds for `logprob` (lower = more uncertain), `entropy` and
  `mass_above` (higher = more uncertain); `top20_mean_logprob` reads the opposite under the
  flatter-head convention and is not a named result.
- The plant's `p` is the same quantity at the failure's `rel`. **Gap** = mean(`p` over failures)
  − mean(`p` over plant instances), with a 95% theorem-clustered bootstrap (4,000 replicates, seed
  359). This is 359's frozen construction; only the bank changes.
- The four families are four views of the same next-token distribution, not four independent
  signals. `logprob` is the primary descriptive; the other three are secondaries and are reported
  for consistency.

## Population

`error_states.bank_pairs('proofnet-test')` — the map's alignment, not a re-implementation — gives
**153 failures / 254 plant instances over 25 theorems**. The bank has 26 mixed theorems ([364]).
`bank_pairs` tries only the first two eligible passing attempts of a theorem, so the 26th
(`proofnet_Rudin_exercise_1_17`) contributes no frozen row even though a third eligible pass exists
whose boundary is inside the 2% band for its 10 alignable failures (2 others have no in-body first
error line). The 254 plant instances come from 45 unique passing attempts, because one pass can
plant several failures of its theorem.

The yield from 1,943 loaded failures:

| reason | failures |
| --- | ---: |
| no first error line in the proof body | 267 |
| first error line outside the generated line grid | 17 |
| no passing sibling within ±2% among the first two eligible passes | 1,506 |
| **matched** | **153** |

All 153 failures and 254 plants have a saved array whose length equals the attempt's token count:
0 skipped for a length mismatch, 0 missing arrays, 0 rows lost to an unusable band. The matched
targets sit late in their attempts (median 92% of generated tokens, range 67-99.9%) because a
stopped failed proof is usually near its end; generated lengths are 873-15,133 tokens (median
2,131).

The cap is the only reason those rows are absent, so the `third_pass` block reads them: adding
every eligible pass after the first two for the failures the frozen rows do not contain adds
**23 rows / 29 plant instances over 6 theorems**, and the pooled `logprob` gap moves to
**+0.141 (+0.082, +0.201)** over 176 failures / 283 plants / 26 theorems. The frozen population is
unchanged; this is a sensitivity, not a re-read.

The bank is `data/145-proofnet-test`; its arrays
`.../145-features/bank/test`, one `<name>.<sample>.npz` per attempt. The matched rows are exactly the ProofNet# subset of 361's corrected printed pairs
(`pairs.json`, full digest
`e928073c8ae3a8f2002ea1cff8dad54a0ca4e34bc915e0d67fdccc3f7929fbe6`); this record's
canonical row digest is `cceb3ab3c2655279b611c7cb6bae2e41483ff01500001f692a38da134a19bb71`.

## The numbers

| family | failure mean `p` | plant mean `p` | gap (95% CI) |
| --- | ---: | ---: | --- |
| `logprob` (primary) | 0.644 | 0.494 | **+0.150 (+0.090, +0.206)** |
| `entropy` | 0.631 | 0.507 | +0.124 (+0.067, +0.178) |
| `mass_above` | 0.504 | 0.237 | +0.267 (+0.189, +0.342) |
| `top20_mean_logprob` | 0.384 | 0.495 | −0.110 (−0.174, −0.047) |

On the hard bank the primary mark is **+0.150 band-percentile points**, against +0.132
(0.108-0.156, 363-corrected; 359's frozen is 0.111-0.152) on the
1,247 sealed miniF2F failures. The point estimates are close and the intervals overlap; this
interval is 2.4 times wider than 363's corrected one (0.116 against 0.048). That is a
different bank, not a demonstration of equivalence or transfer.

The other three families are the same distribution: `entropy` and `mass_above` point the same way
(the failure less confident at the line). The negative `top20_mean_logprob` gap means the failure
is **more confident** on that family (a flatter head is lower confidence, so the sign flips); 359
reads the same sign on both miniF2F banks (−0.135 Goedel / −0.016 DeepSeek) and does not name it a
result. They are not independent observations.

## The class split

Classifying each failure by the first printed error header (the line the map aligns on) gives
`tactic-failed` 46 failures over 17 theorems and `unsolved-goals` 19 over 8; the remaining 88 are
type-mismatch 34, unknown-name 36, other 17, parse 1. The `logprob` gap:

| class | failures | theorems | gap (95% CI) |
| --- | ---: | ---: | --- |
| `tactic-failed` | 46 | 17 | +0.178 (+0.029, +0.323) |
| `unsolved-goals` | 19 | 8 | −0.104 (−0.227, −0.011) |

This is the same direction [386c](../386c-class-gap/README.md) found on miniF2F: a refused tactic
is marked at the line, while a proof that ends with goals open is not marked there (if anything it
is slightly more confident). The two records use opposite sign conventions — 386c measures nats,
where negative means less confident; this record measures a percentile, where positive means less
confident — so the signs in the two tables are opposite by construction. **The class intervals are
understated**: the frozen bootstrap resamples failures only, and a two-sided resample moves both
main class intervals across zero, so the class sign is suggestive, not resolved. 19 failures over
8 theorems is small in any case, and the two class estimates are not independent, sharing
theorems, plants and the same 153 rows. The other classes are reported for completeness;
parse is one failure.

## Limits

- **25 of the 26 mixed theorems, 153 failures.** The intervals are wide; the point estimates
  cannot resolve a difference between this bank and miniF2F, and no pre-registered bar or verdict
  is declared. The read is post-hoc and descriptive.
- **Goedel only.** There is no second prover on this bank.
- **Different regime.** ProofNet# attempts run to the 40,960-token cap and use a different
  verification policy from miniF2F ([364](../364-difficulty-audit/README.md)); the matched
  population here is the stop-and-error subset (median 2,131 generated tokens), not the bank's
  length-capped attempts.
- **Measurement, not use.** This tests whether the frozen measurement produces a mark on a new
  bank; it does not test whether the mark is usable for search. It is computed after Lean rejects
  the attempt, at the line Lean names; it is not an attempt-level ranking and not a pointer to an
  edit.
- **Bootstrap.** The interval is the frozen 359/386j theorem-clustered bootstrap. In the frozen
  implementation the plant mean is the full plant pool in every replicate, so the interval
  reflects failure-side resampling only; a fully two-sided cluster bootstrap widens the primary
  interval modestly but moves both main class intervals across zero (the 363 note in
  [359](../359-error-localisation/README.md)). The point estimates are unaffected.

## Compute

CPU only; no GPU, Lean verifier, generation or API call. `read.py` took **23-33 s** wall on the
login node, load-dependent (32 s at load 16.5), the population build most of it, with about
1.2 GB peak memory; a second run reproduces
`analysis.json` byte-identically (sha256
`c2fcbb60ce41a2c89124d7c86de8d566094c2197253659be2d803c8b9f547417`). Storage in Git is this folder's three files; the generation, verify and
feature arrays are read in place and not copied. The compute block in `analysis.json` records the
device and the zero counts.

Reproduce from the repository root: `python3 experiments/386k-proofnet-mark/read.py`.
