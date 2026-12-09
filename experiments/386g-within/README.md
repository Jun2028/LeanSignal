# 386g: the within-attempt profile reaches the never-solved failures

**Status: descriptive, exploratory, no verdict.** A re-derivation and re-read of the four
saved 359/365 token banks on the corrected first-printed map
(old values in
[AMENDMENT](AMENDMENT.md)): the line Lean rejects and the token at +3, each against the same
attempt's own 20 tokens before the line, on every aligned failed attempt — not only the 1,969
the corrected 386 map can pair. No threshold, usability bar, decision rule or verdict; no
sample is added, dropped or selected on a signal value. **Plan**: [PLAN.md](PLAN.md)
**Module**: `leansignal/analysis/failure_within_attempt.py` (`run`, `check`, `--self-test`).
**Tables**: `within.csv`, `within.json` (statuses inside it).

## Why this read

`386f-scope` showed the withdrawn map read only 1,819 of 5,289 failed attempts, and that
3,069 failures (58.0%) sit on theorems the prover never solved, so no matched passing sibling
exists for them; the withdrawn rule aligned 2,213 of those, the corrected rule 2,420 (45.8% of
the loaded failures), and those 2,420 are the plant-free population read here. On the corrected
map the same read reaches 1,969 (37.2%) with a plant, and the plant-free population is 2,540
failures — 2,420 never-solved and 120 `band`. Its design question names the alternative: read the refused line against the same attempt's own
windows, without a plant. [386d](../386d-line-shape/README.md) computed the two window means
it needs for the included failures but reported them only as a failure-minus-plant gap. This
read computes the within-attempt gaps themselves — line and the +3 token, each minus the
before mean — on the same failures as the control and on the plant-free populations. The
pre-run expectation from the paired read was stated in the plan: negative `logprob`
line-vs-before on `tactic-failed`, negative +3-vs-before on `unsolved-goals`, before-window
differences near zero.

## What the read shows

**The corrected control carries the class-selective profile, and the plant-free populations
carry it too.** The in-map `logprob` line gaps are -0.114 / -0.085 / -0.086 / -0.065 nats on
`tactic-failed` (Goedel valid, Goedel sealed, DeepSeek valid, DeepSeek sealed) against roughly
level -0.014 / +0.007 / +0.011 / +0.026 on `unsolved-goals`; every `tactic-failed` interval
excludes zero and no `unsolved-goals` interval does. The never-solved population, with no
plant to match, repeats the split: at the line -0.110 / -0.129 / -0.094 / -0.086 on
`tactic-failed` (all four intervals below zero), and -0.013 / -0.007 / +0.011 / +0.014 on
`unsolved-goals` (none below zero). At +3 the populations look alike on `unsolved-goals` —
in-map -0.336 / -0.144 / -0.278 / -0.217, never-solved -0.186 / -0.246 / -0.288 / -0.235, all
eight intervals below zero — while on `tactic-failed` the never-solved +3 is shallower
(Goedel valid -0.010, -0.056 to +0.037) than the control's (-0.052 to -0.138). The `band`
subset is small and is reported without interpretation.

| gap (logprob, nats) | Goedel valid | Goedel sealed | DeepSeek valid | DeepSeek sealed |
| --- | --- | --- | --- | --- |
| line · `tactic-failed` · in-map | −0.114 (−0.156, −0.076) | −0.085 (−0.110, −0.063) | −0.086 (−0.128, −0.051) | −0.065 (−0.099, −0.038) |
| line · `tactic-failed` · never-solved | −0.110 (−0.150, −0.073) | −0.129 (−0.205, −0.070) | −0.094 (−0.140, −0.054) | −0.086 (−0.120, −0.056) |
| line · `unsolved-goals` · in-map | −0.014 (−0.037, +0.007) | +0.007 (−0.014, +0.029) | +0.011 (−0.006, +0.029) | +0.026 (−0.001, +0.052) |
| line · `unsolved-goals` · never-solved | −0.013 (−0.038, +0.011) | −0.007 (−0.028, +0.011) | +0.011 (−0.003, +0.024) | +0.014 (−0.012, +0.037) |
| +3 · `unsolved-goals` · in-map | −0.336 (−0.561, −0.159) | −0.144 (−0.225, −0.078) | −0.278 (−0.460, −0.120) | −0.217 (−0.359, −0.096) |
| +3 · `unsolved-goals` · never-solved | −0.186 (−0.312, −0.089) | −0.246 (−0.418, −0.108) | −0.288 (−0.449, −0.148) | −0.235 (−0.336, −0.147) |
| +3 · `tactic-failed` · in-map | −0.115 (−0.192, −0.049) | −0.052 (−0.097, −0.012) | −0.138 (−0.217, −0.063) | −0.108 (−0.171, −0.050) |
| +3 · `tactic-failed` · never-solved | −0.010 (−0.056, +0.037) | −0.073 (−0.142, −0.012) | −0.078 (−0.151, −0.020) | −0.116 (−0.157, −0.078) |

Banks in order Goedel valid, Goedel sealed, DeepSeek valid, DeepSeek sealed; each cell is the
mean gap ($n$ attempts; per-bank attempt counts are in `within.csv`). The remaining classes
(`type-mismatch`, `unknown-name`, `parse`, `other`) are in `within.csv` without interpretation,
following 386d's practice of reading only the two headline classes.

**Plants as reference.** Scored with the identical gaps at their own target lines, the matched
plants of the control pairings are at level at the line on `tactic-failed` (-0.014 / -0.012 /
-0.004 / -0.003) and on `unsolved-goals` (-0.007 / -0.006 / -0.004 / +0.002). At +3, however,
plants also sit below their own before window (-0.119 to -0.192 on `tactic-failed`, -0.060 to
-0.138 on `unsolved-goals`), and the failure +3 drop is larger. So part of the after-line drop
is a generic next-line effect and part is failure-specific. That decomposition is why the plant
cells exist rather than an assumption that one minus-zero is a failure mark.

**What the corrected alignment changes in the reading.** The within-attempt +3 profile for
`unsolved-goals` survives on all four banks even though [386d](../386d-line-shape/README.md)'s
paired, same-shape +3 control now has only one bank resolving at 95%. The two statistics are
not the same: this one subtracts each attempt's own before window, the paired one subtracts
another attempt's +3 token. A generic next-line drop is expected in both, and the plant row
above measures it; the failure's extra drop is what remains. The record reports both, and does
not read the paired weakening as a within-attempt null.

## What this does and does not mean

- **Coverage, with the same caution the earlier layers carry.** The map's at-line and at-+3
  observations do not stop at solvable theorems: the corrected rule aligns 2,420 of the 3,069
  failures (58.0%) on never-solved theorems — 45.8% of the 5,289 loaded — and they carry the
  same class-selective profile under the same estimator, except the shallower +3 on
  `tactic-failed` refused lines. The statement is a within-attempt observation;
  the paired version is no longer the only evidence.
- **The drift confound is measured, not assumed away.** Plants show the generic after-position
  suppression, so a flat "+3 is special" claim is false; the failure shows the stronger drop on
  `unsolved-goals`. The read reports the plant cells beside the failure cells for exactly this
  reason.
- **Token composition stays a confound in both directions.** The before window mixes
  statement-tail and proof tokens, and the classes compared are constructions (the header at
  the map's aligned line), not physical kinds. What rules out a uniform reading is selectivity:
  a "hard-token-everywhere" account would not leave `unsolved-goals` lines at zero and only
  `tactic-failed` below it.
- **Not a predictor or usability claim.** The alignment selects on the failure, and the before
  window is at tokens the prover had already produced when it wrote the refused line. Nothing
  here locates a line to edit or ranks attempts.

## Population, statuses and guards

Loaded failed attempts are 5,289 (statuses by bank: `failed`, `no_error_line`,
`no_error_line_in_grid`, `no_sibling`, `ok`, `unique_samples`). Of the aligned attempts, 1,969
are in-map, 2,420 are never-solved (the aligned subset of the 3,069 on never-solved theorems)
and 120 `band`; every aligned attempt has full reference windows
(incomplete-window count 0). The run aborts unless: the re-derived pair map's content hash
equals the chosen `pairs.json` digest, the re-derived per-bank yields and in-map/plant counts
equal the chosen `map.json`, and the in-map class mix equals 386d's class/all line counts.
`check` re-runs the whole read into a temp folder and requires the committed table to reproduce
byte for byte. Provenance (hash of `pairs.json`, bank yields, bootstrap 2,000 × seed 386,
windows) is in `within.json` (statuses and yields on the same page).

## Compute

CPU only on the login node; no GPU, Lean, generation, model or API call. One `run`: 2 m 21 s
wall, 1 m 42 s user, 13 s system; `check` is the same order (full re-run). Storage: `within.csv` (78 KB), `within.json`
tracked; saved arrays and bank JSON are read in place (`E.BANKS` features) and nothing else is
written.
