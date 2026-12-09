The prover's own `sorry`'d sketch is not a signal within a theorem. On Goedel-Prover-V2-8B's three development banks (161 mixed theorems, 7,511 attempts), whether the sketch type-checks (s1) has a within-theorem AUROC of 0.507 (95% 0.495-0.520) for attempt success, and the share of sketch lemmas kept in the final block (s2) is constant (0.500): the final block keeps every sketch lemma in 10,403 of 10,416 attempts. Both lose to length (0.562); under the frozen rule this is the ledger's **seventh ceiling** (DeepSeek-Prover-V2-7B: s1 0.503).

# Experiment 165 (R0): the `sorry`'d sketch as a verifier-grounded signal

- **Status:** done. Plan frozen before any sketch was
  compiled; analysis run once at the frozen script (sha256 `3e6ed8fd…`).
- **Issue:** 165.
- **Plan:** [PLAN.md](PLAN.md); hashes in [freeze.json](freeze.json);
  log in dev_log.md; numbers in [analysis.json](analysis.json).
- **Machine:** login-2 (Lean, systemd user unit `s165-compile`, three
  workers through `scripts/lean_slots.py`); analysis on login-1.

## Question

Both provers write analysis, then a Lean sketch with `sorry`s, then the final
Lean block, and only the final block is verified. Internal signals (token
confidence, hidden states, lemma agreement) never said which attempt of a
theorem fails ([051](../051-test-confirmation/README.md),
[130](../130-within-reader-sealed/README.md),
[144](../144-lemma-consensus/README.md)). Is a signal grounded in the
verifier different: does an attempt whose sketch type-checks, or whose final
block keeps its sketch's lemmas, pass more often than its siblings?

## What was done

- **Sketch** = the first of two or more Lean blocks, its statement restored
  as the verifier restores the final block. 6,228 distinct sketches were
  compiled once each under the 016 policy (400,000 heartbeats, 300 CPU-s,
  300 s silence watchdog; no silence occurred).
- **Features:** s1 (elaborates: no error), s2 (share of the sketch's typed
  `have`s whose normalised statement appears in the final block), s3 (share
  144 labelled proved / refuted; descriptive, since 144's `proved` label
  leaks the outcome). Baselines: minus output tokens; DeepConf lowest-group
  confidence over the whole trace.
- **Population:** samples that stopped normally with two or more blocks
  (all but two stopped Goedel ProofNet# samples).

Command: `python3 scripts/sketch_signal.py compile --workers 3` then
`python3 scripts/sketch_signal.py analyse` (PLAN.md, Commands).

## Results

Within-theorem AUROC for attempt success (theorem-clustered 95% interval):

| bank | mixed theorems | s1 | s2 | s3 proved | length | confidence |
| --- | --- | --- | --- | --- | --- | --- |
| **Goedel pooled** | 161 | **0.507** (0.495-0.520) | **0.500** (constant) | 0.537 (0.502-0.568) | 0.562 (0.523-0.599) | 0.518 (0.480-0.554) |
| Goedel miniF2F | 97 | 0.500 (0.488-0.514) | 0.500 | 0.525 | 0.549 | 0.510 |
| Goedel ProofNet# | 27 | 0.541 (0.499-0.585) | 0.500 | 0.564 | 0.564 | 0.550 |
| Goedel Lean Workbook | 37 | 0.494 (0.474-0.514) | 0.500 | 0.574 | 0.667 | 0.504 |
| DeepSeek miniF2F | 93 | 0.503 (0.490-0.517) | 0.499 | 0.516 | 0.543 | 0.527 |

- **Rule (Goedel pooled):** s1 is below 0.60 and its lower bound below
  0.55; s1 − length = −0.055 (−0.090 to −0.018), s1 − confidence = −0.010
  (−0.046 to 0.025). s2 − length = −0.054. Neither feature is kept:
  **seventh ceiling.**
- **Why s1 does not supply a resolved signal:** 92.7% of Goedel sketches elaborate (6,963 of
  7,511; 97.5% of distinct miniF2F sketches). Across the pool, attempts whose
  sketch fails pass less often (miniF2F 0.33 against 0.74), but within a
  theorem that difference vanishes: the failing sketches sit on hard
  theorems. Restricted to restored sketches, s1 reads 0.510 (0.501-0.521).
- **Why s2 is constant:** the final block contains every sketch lemma, by
  exact normalised statement, in 10,403 of 10,416 attempts with a defined s2
  (all banks); in 52-64% it lists them first, in the same order. The prover
  fills in its sketch; it does not revise it. The plan did not check s2's
  spread before the freeze; the frozen rule still applies.
- **s3** (outcome-leaking, descriptive) reaches only 0.537 even though every
  passing attempt's own lemmas count as proved.
- **Sketches that are already proofs:** 6 attempts' sketches are complete
  proofs (4 Goedel miniF2F, 1 ProofNet#, 1 DeepSeek).

**Redundancy (descriptive).** Mean pairwise Jaccard of typed-`have` sets
among failed attempts, exact normalised text:

| bank | final, never solved | final, mixed | sketch, never solved | sketch, mixed |
| --- | --- | --- | --- | --- |
| Goedel miniF2F | 0.19 (42) | 0.34 (69) | 0.32 (42) | 0.44 (68) |
| Goedel ProofNet# | 0.18 (126) | 0.34 (24) | 0.41 (126) | 0.51 (24) |
| Goedel Lean Workbook | 0.26 (137) | 0.35 (28) | 0.31 (134) | 0.52 (28) |
| DeepSeek miniF2F | 0.31 (51) | 0.37 (60) | 0.57 (51) | 0.53 (61) |

An earlier quick check (0.19 / 0.17 never solved, 0.33 mixed) is
reproduced. Sketches overlap more than final blocks, since final blocks add
lemmas around the sketch's. Theorem counts in brackets.

**Related work.** RELATED_WORK gained a part, "Re-formalisation, plan
redundancy and the headroom ledger": 48 reader claims checked against full
text (36 kept, 10 corrected, 2 dropped; the log was folded into RELATED_WORK.md and removed).

## Interpretation

- A sketch that type-checks is the norm, not a mark of a good attempt, and the
  final block inherits the sketch's lemmas almost verbatim. So, within a
  theorem, the sketch carries no more about success than the internal
  signals did. Length again beats every model-side feature.
- **For 166 (R1):** the final block is near-deterministic in its lemma
  statements given the sketch. Resampling only the final block keeps the
  plan's lemmas but may also keep their failures; R1's copy and variance
  checks bear on this. The per-attempt table
  [`sketch_features.jsonl.gz`](sketch_features.jsonl.gz) (no proof text) lets
  166's worker read salvageability against s1-s3; under the strategy, an
  AUROC at or below 0.55 there makes R a method section only.
- **Does not show:** anything about sealed banks (none read), about other
  sketch features (e.g. which `sorry` is hardest), or about larger provers.

## Next

- 166's worker reads salvageability against s1-s3 from the feature table.
- The ledger paper can list R0 as the seventh ceiling, with s2's constancy as
  a format fact: these provers fill in their own sketches rather than revise them.

## Compute

- **GPU:** none. **API:** none (subscription; no paid calls).
- **Lean:** 6,228 compiles, 15,334 CPU-s (4.26 CPU-h), 20,223 s of summed
  per-process wall (5.6 h), unit wall 7,410 s (2.06 h, three workers,
  2026-11-17 23:05 to 2026-11-18 01:13 SGT); no retries.
- **CPU (analysis):** `plan` 31 s wall; `analyse` 3 min 29 s wall (148 CPU-s).

- **Storage:** one disposable cache, 3,410,287,001 bytes, staged in 9.8 s and
  removed 2026-11-18 01:13:33. Work files with proof text
  `work/s165/` (21 MB), outside Git. The run-17 reader folder
  (176,546,955 bytes) was deleted. In Git: about 260 KB (record, feature table).
