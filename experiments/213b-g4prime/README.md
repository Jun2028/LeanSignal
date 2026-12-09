**NO DETECTABLE EFFECT on the within-theorem G4′ primary: a wrong diagnostic from a sibling attempt of the same theorem moves the next block's pass rate by +0.38 pp (95% −0.56 to +1.27; prospective MDE 1.38 pp) over 788 attempts / 210 theorems. The foreignness decomposition on the same population is what moves: E4 − G4 +1.97 pp (+0.77 to +3.20) and G4′ − G4 +1.59 pp (+0.64 to +2.58), so E's charge-free harm is carried by off-topic content, not by wrongness; a same-theorem wrong message is not detectably different (G4′ − F4 −0.57, −1.54 to +0.44).**

# Experiment 213b (G4′): the within-theorem control for E

- **Question.** E (213) read E4 − G4: the attempt's own Lean diagnostic against a diagnostic from
  **another theorem**. E4 − G4 is positive (+1.32 pp pooled, no detectable effect) and G4 − F4 is
  negative (−1.61 pp against the bare cue, charge-free), but G4 is foreign as well as wrong: it
  carries another theorem's goals and names. Does a **wrong but on-topic** diagnostic do the same
  harm? This record replaces the foreign capture with a sibling attempt's capture from the **same
  theorem**, same pre-declared error class preferred, and reads E4 − G4′ on E's frozen candidate
  policy.
- **Status.** Done. Frozen (PLAN, freeze, module) before any G4′ block existed; one
  pre-reading amendment re-pins E's text-free work rows after E's post-merge reduction. Generation
  job `XXXXXX` finished 1,576/1,576 blocks; Lean unit `e-g4p-verify` finished
  1,576/1,576 rows; the chained unit `e-g4p-analyse-chain` ran the frozen analysis once at
  2026-11-24 09:20:50 +08. No outcome was read before complete coverage; the recurrence secondary
  is unavailable, not null (below).

## Frozen design

- **Population.** 788 pooled E attempts over 210 theorems (miniF2F-valid 246 attempts / 69
  theorems; ProofNet#-valid 542 / 141): every pooled attempt with a non-empty own diagnostic
  capture and at least one sibling attempt of the same theorem with a non-empty capture. Excluded
  and listed: 7 empty-capture attempts and 38 single-capture theorems (45 attempts / 38 theorems).
  Two blocks per attempt = **1,576 blocks**. Population digest `7436f99b…`.
- **Matching.** Same theorem, different sample; same pre-declared class preferred
  (**522** same-class, **266** fallback); closest truncated diagnostic length; deterministic
  sibling draw (`d6eeaa50…` module; one draw, text outside Git). 579 distinct sources, max reuse 3.
- **Prompt.** E's exact G4 template with the sibling's diagnostic (`g4prime.py`, importing E's
  frozen `e_revision`), E's boundary prefix, E's bank protocol and seeds
  (`e-g4p/…/G4P/<k>`).
- **Reading (frozen).** E4 − G4′ per-candidate pass rate on the fixed 788 attempts, paired by
  `(theorem, sample, k)`, theorem-clustered bootstrap stratified by bank (2,000 reps, 95%
  percentile), plus absolute per-arm rates per bank and pooled and a **prospective** MDE (2.802 ×
  the SD of a theorem-level sign-flip null; never the observed interval's half-width). HELPS if the
  interval is entirely above 0, HURTS if entirely below, otherwise **NO DETECTABLE EFFECT** —
  never "no effect".
- **Secondaries (pre-registered).** E4 − G4 on the same 788; G4′ − F4; E4 − F4; per bank; the
  same-class (1,044 blocks / 185 theorems) and fallback (532 / 154) subgroups; the own/sibling
  class agreement; a descriptive recurrence test. The recurrence is **not computable** — E's
  verify rows were reduced to text-free form, so the paired own-arm messages are gone
  ([AMENDMENT.md](AMENDMENT.md)); `analysis.json` reports it as unavailable, not as a null.

## Result (1,576 blocks / 788 attempts / 210 theorems, both development banks)

| contrast | pooled | 95% | miniF2F | 95% | ProofNet# | 95% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **E4 − G4′ (primary)** | **+0.38 pp** | −0.56, +1.27 | +1.42 | −1.32, +4.29 | −0.09 | −0.74, +0.46 |
| **E4 − G4 (foreign)** | **+1.97 pp** | +0.77, +3.20 | +5.28 | +1.95, +8.88 | +0.46 | −0.27, +1.30 |
| **G4′ − G4 (topic)** | **+1.59 pp** | +0.64, +2.58 | +3.86 | +1.45, +6.76 | +0.55 | −0.19, +1.43 |
| G4′ − F4 | −0.57 pp | −1.54, +0.44 | −1.42 | −3.63, +0.62 | −0.18 | −1.23, +0.84 |
| E4 − F4 | −0.19 pp | −1.08, +0.69 | 0.00 | −2.11, +2.12 | −0.28 | −1.11, +0.55 |

- **Absolute rates (pooled):** E4 4.25% (67/1,576), F4 4.44% (70), G4′ 3.87% (61), G4 2.28% (36).
- **Same-class vs fallback E4 − G4′:** +0.29 pp (−0.66 to +1.31) on 1,044 blocks / 185 theorems;
  +0.56 pp (−1.22 to +2.23) on 532 / 154. Neither separates.
- **Primary MDE:** 1.38 pp prospective (null SD 0.49 pp, 2,000 sign-flip replicates).
  Coverage 1,576/1,576 blocks, 100% attempts, no missing rows.

## Reading

- **Wrongness alone does not hurt.** A same-theorem wrong diagnostic is statistically
  indistinguishable from the attempt's own diagnostic (E4 − G4′ +0.38, interval crossing 0) and
  from the bare failure cue (G4′ − F4 −0.57, crossing 0). The E harm does **not** reproduce when
  the wrong message is on-topic.
- **Off-topic content does.** On the identical population, a capture from another theorem is worse
  than the own capture (E4 − G4 +1.97, interval excluding 0) and worse than the same-theorem wrong
  capture (G4′ − G4 +1.59, excluding 0). The pooled G4 pass rate is 2.28% against G4′ 3.87% and
  E4 4.25%.
- **Bank split, not a new claim.** On miniF2F **two of the three** foreignness contrasts separate:
  E4 − G4 +5.28 (+1.95 to +8.88) and G4′ − G4 +3.86 (+1.45 to +6.76); E4 − G4′ +1.42 (−1.32 to
  +4.29) and G4′ − F4 −1.42 (−3.63 to +0.62) cross 0. On ProofNet# the effects are smaller and
  cross 0 — the same bank asymmetry E reports. The pooled foreignness contrast survives; the
  per-bank foreignness claim is miniF2F-driven.
- **Population note.** E's headline E4 − G4 is +1.32 pp (−0.26 to +3.15) on its 248-theorem
  population; on this 788-attempt / 210-theorem subpopulation the same contrast is +1.97
  (+0.77 to +3.20). The difference is composition (this population requires a sibling capture),
  not a new analysis of E's primary; cite the per-population number beside its population.

## What this does not say

- **Not "the diagnostic does not matter".** The on-topic wrong message is not detectably different;
  the off-topic one is harmful. The message's **relevance** is what the data separate.
- **Not a corrected G4.** G4 is E's foreign control, re-used read-only; this record does not
  re-run E's primary or revise its 248-theorem interval.
- **Not a confirmatory test of E.** Post-amendment, pre-outcome for G4′, but it reads E's
  already-open development rows; descriptive for the foreignness decomposition.
- **Not the full population.** Conditional on a theorem having two pooled attempts with non-empty
  captures: 210 of E's 248 pooled theorems; 45 attempts / 38 theorems excluded and listed.
- **No recurrence contrast.** E's revision messages are gone; G4′ alone is not a contrast. Do not
  write "the wrong message changes recurrence" from this record.
- **No test bank, no new prover.** Goedel-Prover-V2-8B, both development banks, 2 blocks per
  attempt.

## Compute

- **GPU:** PBS `XXXXXX`, one GPU, requested 4 h walltime; **8,689.0 s = 2.41 GPU-h**
  generation, 1,576 blocks, 4,814,014 output + 10,333,556 input tokens, 48 truncated (the
  record's `analysis.json` is authoritative). Within the frozen ≤5 GPU-h.
- **Lean:** login-2, `e-g4p-verify`, **2 workers** against this track's own staged cache
  `/var/tmp/leansignal-lean49-l7ct4swa` (3.41 GB, archive `d48db361…`); 1,576 rows, 1,518 compiled,
  **14,752.4 CPU-s = 4.10 CPU-h, 15,307.7 s wall**. Kinds: `lean_error` 1,463, `verified` 61,
  `truncated` 48, `cpu_limit` 4. Within the frozen ≤20 CPU-h / ≤6 h wall.
- **Outage/restart, disclosed:** the first verify unit borrowed E's cache, which E's cleanup
  removed at 07:41; 1 h 52 m of CPU (499 rows kept) was lost before the track staged its own cache
  and restarted at 08:02. The 4.10 CPU-h counts the compiled rows printed by the harness; the lost
  work is reported here, not silently absorbed.
- **Storage:** 26,917,544 bytes (≈26.9 MB) of generated text, sibling draws and verify rows in
  `work/e-g4p/work`, outside Git; no copy of E's data or the Lean cache.
- **Unavailable, marked not zero:** GPU utilisation, PBS queue wait, Lean slot wait, per-worker
  CPU. No API, no paid service.
- **Cleanup:** remove `/var/tmp/leansignal-lean49-l7ct4swa` after this record's Lean work; no other
  track's cache is reused.

## Reproduce

```
git checkout <this record's merge commit> # module hash pinned in freeze.json
python3 -m leansignal.studies.g4prime analyse --work work/e-g4p/work \
  --out experiments/213b-g4prime/analysis.json
```

`analyse` re-checks the freeze and both amendment hashes, then **overwrites** `--out` if it exists
(only `amend` refuses once `analysis.json` exists). The chained run's log is
`work/e-g4p/analyse-chain.log` (`EXIT=0` at 09:20:50 +08); the label-fix re-run is in
[AMENDMENT.md](AMENDMENT.md). Do not re-run it without a reason.

## Next

- **No new experiment needed** for the paper: the foreignness confound is resolved in the
  direction the audit predicted. A recurrence contrast would need E's messages, which are gone;
  do not re-generate them for this.
