# 390 plan: the refused line against its own proof's accepted same-command lines

**Status: pre-registration, written before the frozen read.** No threshold, usability bar,
decision rule or verdict is declared. CPU only over the saved 359/365 per-token arrays;
nothing is generated, verified or trained.

## Question

The [386](../386-failure-map/README.md) map's mark is a **between-attempt** contrast: at the
same relative position, a failed attempt's line at Lean's first printed error is 0.095-0.134
nats less likely than the same theorem's passing attempt's line. The two lines are usually
different tactics in different proofs. [386i](../386i-same-word/README.md) held the first word
fixed — the 208 failures whose plant wrote the same word keep a −0.147-nat gap — but that still
compares two attempts, and the plant's line can be a different kind of step, of a different
length, at a different point in its proof. This read asks whether the mark survives when the
comparison is **inside one proof**: the refused line against the same attempt's own earlier
lines that wrote the same tactic at the same length.

If the refused line sits below its own proof's accepted same-command lines, the mark is a
property of the line in its context, not of comparing two proofs or of the line kind. If it does
not, the between-attempt gap is carried by the kinds and lengths of the lines being compared.

## Population

The four 359/365 banks (`goedel-minif2f`, `goedel-minif2f-test`, `deepseek-minif2f`,
`deepseek-minif2f-test`) through [386g](../386g-within/README.md)'s frozen derivation, mirrored
in this module so the line grid and its words come from one pass; that module's
`verify_derivation` proves the mirror against the frozen 386 pair map (digest `6f0b673e…`) and
the map's per-bank yields before the read. Every aligned failed attempt is a case; the frozen
pair map's passing-plant targets are the second role. Realised counts (the `population` phase
reads no signal value — only each saved array's length):

| | aligned | with a reference set | with a pseudo-target |
| --- | ---: | ---: | ---: |
| failed attempts | 4,509 | 1,714 | 663 |
| of which `tactic-failed` | — | 909 | 330 (149 theorems) |
| of which never-solved | 2,420 | 911 | 382 |
| plant targets | 3,579 | 1,935 | 771 |

`in-map`/`band`/never-solved split and every class cell are in the population file and the
counts block of `analysis.json`. The paired both-eligible population is 816 pairs over 165
theorems (479 pairs / 134 theorems on `tactic-failed`).

## Reference rule

For a target line, its reference set is the **earlier lines of the same attempt** that

- are non-empty grid lines;
- write a **byte-identical first whitespace-delimited run** (the tactic word, as in 386i: a
  token that straddles the word's start or end is part of the word);
- have a whole-line token count within **2 tokens** of the target's.

Every reference precedes the first printed error, so Lean's elaboration accepted it; in a
passing attempt the whole proof checked. No reference is chosen, dropped or weighted on a
signal value. A target with no reference is ineligible, counted and never imputed.

## Windows and statistic

- **word** (primary): the mean per-token `logprob` over the first-word tokens, the 386i window;
- **line** (secondary): the mean over all the line's own tokens, the map's line statistic.

`delta` = the target window's mean minus the mean of the same mean over its references;
negative means the target is less likely than its own proof's accepted same-command lines.

## Pre-registered tests (directional; negative under the mark)

Both test *refused tactic steps* (`tactic-failed`, the class the map's step mark and 386e/386i
read); the other line classes are descriptive. Both are 95% theorem-clustered bootstraps, 2,000
replicates, seed 390, and both report the realised minimum detectable effect (2.8 × clustered
standard error) beside the interval.

1. **Within-attempt pseudo-target contrast (primary).** On every aligned `tactic-failed` failed
   attempt whose reference set contains a line within **±2% of the proof length** of the case's
   position (the 386 plant band) and that line has its own reference set: the case's `delta`
   minus that pseudo-target's own `delta` against the pseudo's references. The pseudo is a line
   Lean accepted, same word, within 2 tokens, at a position bounded by the band in the same
   proof. Null 0; expectation negative (about −0.1 to −0.2 nats from 386i). Realised: 330
   attempts, 149 theorem clusters.
2. **Plant-controlled difference-in-differences (secondary).** On the frozen pairs whose failed
   line and whose plant's aligned line both have a reference set:
   `D = delta(failure) − delta(plant)`. The plant's own delta calibrates any position or length
   trend, so only the failure's excess over a passing line remains. Null 0; expectation
   negative. Realised: 479 pairs, 134 theorem clusters.

The line window repeats both. Pooled cells over all classes, the `in-map`/never-solved cells,
per-bank cells and the first-word families are descriptive and are not given a directional
claim. Multiplicity is not corrected for: the two primary-class tests are named in advance and a
disagreement between them is reported as such rather than resolved by picking one.

## Nulls, expectations and what counts against the mark

Under no local mark the refused line is exchangeable with the attempt's own accepted
same-command lines, so `delta`, `D` and `D2` are 0. The alternatives are that the between-attempt
gap is the *position* (later lines less likely) or the *kind* of line; the pseudo's band removes
the position over its range, the word rule removes the kind and the length rule the line's size.

A thin matched population is a statement of power, not absence: the realised counts, theorem
clusters and minimum detectable effects are reported beside every interval. Nothing here closes
the line on a null (repository rule: no defeatist verdict).

## What this does not cover

The hidden-state and attention channels (this is the token distribution only); provers, scales
and benchmarks outside the four banks; whether a reference line was a *useful* step (it was
accepted, not proved necessary); the model's knowledge of Lean's answer (nothing is intervened
on and no feedback is shown); and positions further than 2% of the proof from the case.

## Freeze

`freeze.json` pins this plan, the module, the four banks' input files, the 386 pair map, the
frozen population file (written by `population`, which reads no signal value, only each saved
array's length) and the seed.
`read` refuses a mismatch; `check` re-runs the frozen read into a temporary folder and compares
byte for byte. No design change is made after the read; an amendment, if ever needed, is a new
dated file and the read is repeated from the frozen revision.
