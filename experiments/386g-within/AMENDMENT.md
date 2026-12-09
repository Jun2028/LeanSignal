# 386g AMENDMENT: the within-attempt profile on the first-printed line

**2026-11-26 21:40 SGT.** The record re-derived the four saved 359/365 banks with 386's
alignment and re-read the refused line against the same attempt's own 20 tokens before it. Its
partition, in-map count and class labels were the withdrawn earliest-position map: 1,819
in-map failures, 2,213 aligned never-solved failures, 111 `band`, and a class read from the
smallest `(line, column)` header. 379 corrected the picker to the first **printed** header and
rebuilt the map: 1,969 failures, 423 lines moved, 150 enter, none lost. The correct class of
the corrected line is the first printed header, so both the partition and the labels move. This
amendment re-derives the read on the corrected map (pairs `work/leansignal-380/
data/pairs.json`, map `experiments/386-failure-map/map.json`, both corrected); the loaded
5,289 failed attempts are unchanged, and no sample is added or dropped. The guards are kept:
the re-derived pair digest must equal the chosen pairs, every per-bank yield must equal the
chosen map's, the in-map and plant counts must equal its population, and the in-map class mix
must equal 386d's corrected table.

Of the 5,289 loaded failed attempts, 3,069 (58.0%) sit on theorems the prover never solved and
have no passing sibling; that class count is alignment-independent. A rule aligns a subset of
those: 2,213 under the withdrawn rule and 2,420 under the corrected one (45.8% of the loaded
failures), and the corrected aligned subset is the plant-free population read here.

## Old -> corrected, headline cells

Within-attempt gap in nats: the window mean minus the attempt's own 20-token before-window
mean, `logprob`; negative = the attempt is less confident at that window. Banks are Goedel
valid / Goedel sealed / DeepSeek valid / DeepSeek sealed.

| cell | withdrawn | corrected |
| --- | ---: | ---: |
| in-map failures | 1,819 | 1,969 |
| aligned never-solved failures | 2,213 (41.8%) | 2,420 (45.8%) |
| `band` failures | 111 | 120 |
| in-map `tactic-failed`, line | -0.141 / -0.099 / -0.097 / -0.034 | -0.114 / -0.085 / -0.086 / -0.065 |
| in-map `unsolved-goals`, line | +0.002 / +0.011 / +0.020 / +0.021 | -0.014 / +0.007 / +0.011 / +0.026 |
| never-solved `tactic-failed`, line | -0.143 / -0.137 / -0.070 / -0.063 | -0.110 / -0.129 / -0.094 / -0.086 |
| never-solved `unsolved-goals`, line | -0.004 / -0.005 / +0.014 / +0.009 | -0.013 / -0.007 / +0.011 / +0.014 |
| in-map `unsolved-goals`, +3 | -0.351 / -0.209 / -0.390 / -0.287 | -0.336 / -0.144 / -0.278 / -0.217 |
| never-solved `unsolved-goals`, +3 | -0.214 / -0.264 / -0.317 / -0.290 | -0.186 / -0.246 / -0.288 / -0.235 |
| never-solved `tactic-failed`, +3 | -0.040 (Goedel valid; -0.086 to +0.009) | -0.010 (-0.056 to +0.037) |
| plant reference, `tactic-failed`, line | -0.016 / -0.010 / +0.002 / -0.009 | -0.014 / -0.012 / -0.004 / -0.003 |

The plants' +3 drop (own before-window) is -0.119 to -0.192 on `tactic-failed` and -0.060 to
-0.138 on `unsolved-goals`; the failure cells are reported beside it for exactly this reason.

## Why the correction was needed

- **The population the read exists for changed.** The map now covers 1,969 of the 5,289 loaded
  failed attempts (37.2%) instead of 1,819 (34.4%), and the plant-free population is 2,540
  failures (2,420 never-solved + 120 band = 48.0% of loaded) instead of 2,324 (43.9%). The class
  count is 3,069 failures (58.0%) on never-solved theorems, alignment-independent; the
  withdrawn rule aligned 2,213 of them (41.8% of loaded) and the corrected rule 2,420 (45.8%),
  so the never-solved share the read reaches is 45.8%, not the 41.8% the record quoted, and the
  read reaches almost half of the failure stream.
- **The class labels moved with the line.** The 364 rows that leave `unsolved-goals` for
  `tactic-failed` are now labelled by the body tactic Lean printed first, so the control
  profile is the corrected map's, not the summary's.
- **The profile survives, with the control slightly smaller.** In-map `tactic-failed` is still
  marked at the line on all four banks and `unsolved-goals` is level there; the never-solved
  population carries the same split with all four line intervals below zero on
  `tactic-failed` and none below zero on `unsolved-goals`. The in-map line gaps are 0.065-0.114
  nats (old: 0.034-0.141), so the correction evens the banks rather than removing the effect.
- **The +3 arm survives within-attempt even though 386d's paired same-shape arm weakens.**
  `unsolved-goals` +3 is -0.144 to -0.336 in-map and -0.186 to -0.288 never-solved, every
  interval below zero. Plants also drop at +3, but less: their `unsolved-goals` +3 gap is
  -0.060 to -0.138. The within-attempt read therefore still finds the post-line drop; the
  paired read's same-shape control is what is no longer significant on all banks. The record
  says both, and does not turn the paired weakening into a within-attempt null.
- **The drift reference is unchanged in direction.** Plants are at level at their own line
  (-0.014 to -0.003) and below their before-window at +3 on every bank, so a flat "+3 is
  special" reading remains unsupported; the failure's drop is larger.

## Re-run

```bash
python3 -m leansignal.analysis.failure_within_attempt --self-test
python3 -m leansignal.analysis.failure_within_attempt run --record experiments/386g-within
python3 -m leansignal.analysis.failure_within_attempt check --record experiments/386g-within
```

The defaults now read the corrected pairs and map. The withdrawn record is reproduced from the
commit that cites it: its alignment came from the old picker (now corrected at the root in
), not from its input paths, so it cannot be re-run by the current module; the old numbers
above come from the committed withdrawn read and are kept in Git.

## Compute

CPU only on the login node: one full re-derivation of the four banks (5,289 loaded failed
attempts, 2,540 plant-free aligned attempts, 534 cells) and one re-read: 2 m 21 s wall,
1 m 42 s user, 13 s system. No GPU, Lean, generation, model or API call.
