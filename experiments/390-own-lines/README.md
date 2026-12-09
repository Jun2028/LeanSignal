# 390: the refused line against its own proof's accepted same-command lines

**Status: pre-registered read, two tests, both intervals exclude zero.** The
[386](../386-failure-map/README.md) map's mark is a between-attempt contrast with a passing
attempt's line at the same relative position; [386i](../386i-same-word/README.md) held the first
word fixed but still compared two attempts. This read holds the attempt too: the refused line
against the same proof's earlier accepted lines with the same first word and length. CPU only
over the saved per-token arrays; nothing generated, verified or trained. Plan:
[PLAN.md](PLAN.md); population and freeze: [freeze.json](freeze.json).

## The question

Does the mark at the line Lean refuses survive when the comparison is **inside one attempt**?
The two lines the map compared are usually different tactics in different proofs; the gap could
be the line kind, the line's length, its position, or the fact that two proofs are being
compared. The reference rule here is the tightest the saved data allow: earlier lines of the
same attempt, byte-identical first word, whole-line length within 2 tokens. Every reference
precedes the first printed error, so Lean accepted it (in a passing attempt the whole proof
checked). Mean per-token `logprob` over the first-word tokens (386i's window) at the target
minus the mean of the same over its references is `delta`; negative means the target is less
likely than its own proof's accepted same-command lines.

## What the frozen read shows

`delta` on the word window, negative under the mark. 95% theorem-clustered intervals (2,000
replicates, seed 390), with the realised 80% minimum detectable effect:

| cell | estimate | 95% | attempts / pairs | theorems | MDE80 |
| --- | ---: | --- | ---: | ---: | ---: |
| **within-attempt**, `tactic-failed` (primary) | **−0.262** | −0.340, −0.185 | 330 | 149 | 0.111 |
| **plant difference-in-differences**, `tactic-failed` (secondary) | **−0.117** | −0.192, −0.047 | 479 pairs | 134 | 0.104 |
| within-attempt, all classes | −0.164 | −0.219, −0.110 | 663 | 195 | 0.078 |
| plant difference-in-differences, all classes | −0.100 | −0.153, −0.050 | 816 pairs | 165 | 0.073 |

The within-attempt test compares the case with a **pseudo-target**: the case's reference set
contains a line within ±2% of the proof length of the case's position (the 386 plant band, the
only position constraint), and that line's own `delta` is taken against its own references. The
pseudo is a line Lean accepted, same word, within 2 tokens, at a nearby position in the same
proof (median position gap 0.6% of the proof length, 90th percentile 1.5%). The two components
say what the estimate is. Recomputed from the frozen population for the `tactic-failed` cell
([families.json](families.json), post-hoc), the refused line is **−0.190** (−0.258, −0.127) below
its own references, while the accepted pseudo-target of the same tactic is **+0.072**
(+0.025, +0.120) above its own: the refused line sits below its proof's accepted same-tactic
baseline, the matched accepted line above its own, and their difference is the pre-registered
−0.262. The raw matched difference (case minus pseudo, no double baseline) is −0.232
(−0.304, −0.164). The pooled all-class components are −0.142 and +0.021 in `analysis.json`; the
table's third row is their difference, not the primary's.

The plant test reproduces the same direction on the frozen pair map. In its `tactic-failed` cell
the failed line is **−0.106** (−0.174, −0.045) below its own references and the plant's aligned
line **+0.011** (−0.022, +0.041) above its own, a difference of −0.117 (post-hoc components in
`families.json`; the pooled all-class components are −0.085 and +0.015, whose difference is the
all-class row). Its smaller size than the within-attempt cell is a population difference: the
paired cell requires *both* a failing and a passing attempt to repeat the tactic, 479 of the
3,579 pairs (13.4%) in the `tactic-failed` cell (816, 22.8%, over all classes); the
within-attempt cell needs only the failing attempt.

## The never-solved majority

The within-attempt contrast reads the failures on theorems the prover never solved: 382 of the
2,420 aligned never-solved failures have a usable pseudo-target — the 3,069 never-solved
failures are 58.0% of the 5,289 failed attempts — and none of them is in the paired map at all. The cell is **−0.161** (−0.237, −0.081; 382 attempts, 100
theorems), indistinguishable in size from the in-map cell (−0.169, −0.250 to −0.087; 256
attempts, 115 theorems). The `band` failures are 120 aligned attempts, 25 with a usable
pseudo-target (too few to read). So the mark is not a property of the theorems the prover
sometimes solves; it is present where no passing attempt exists to compare against.

## The line kinds

The class cells repeat the split [386c](../386c-class-gap/README.md)/[386d](../386d-line-shape/README.md)
found on the between-attempt contrast, now within the attempt: refused tactic lines are marked
(−0.262, −0.340 to −0.185) and `unsolved-goals` summary lines are not (−0.039, −0.127 to +0.050),
on the same statistic. The post-hoc breakdown ([families.json](families.json),
[families.py](families.py)) gives the word-window families, all-class, strongest first: `rw`
−0.527 (31 attempts), `omega` −0.456 (104), `nlinarith` −0.147 (79), `other` −0.129 (157), `have`
−0.057 (193), `<;>` −0.019 (99); per bank, all-class, all four are negative: Goedel valid −0.090
(−0.200, +0.024), Goedel sealed −0.202, DeepSeek valid −0.140, DeepSeek sealed −0.199. Restricted
to `tactic-failed` the same families are marked strongest first, with `nlinarith` and `other`
swapping places: `rw` −0.527 (31), `omega` −0.474 (99), `other` −0.248 (30), `nlinarith` −0.200
(52), `have` −0.128 (33), `<;>` −0.014 (85). The order differs from the
between-attempt same-word read of [386i](../386i-same-word/README.md), where `omega` was too thin
to read and `nlinarith` carried no word-window mark; the within-attempt cell selects lines whose
tactic was already used in the same proof, a different population.

## What this means for the map's claim

The map's headline — the prover's own token distribution marks the line Lean refuses — is not an
artifact of comparing different line kinds, different lengths or different positions in
different proofs. On refused tactic steps, holding the proof, the tactic word and the length
fixed, the refused line is **0.19 nats less likely** (−0.258, −0.127) than the same proof's
earlier accepted lines of that tactic, and the matched accepted line of the same tactic sits 0.07
above its own references, so the pre-registered contrast against it is 0.26. The mark extends to
the never-solved failures.

This is a description of the prover's own distribution at the line it wrote. The model never
sees Lean's verdict, nothing is intervened on, and the reading is after generation: it says the
chosen line was improbable in its context, not that the model predicted the failure.

## What it does not cover

The hidden-state and attention channels (token distribution only); provers, scales and benchmarks
outside the four banks; lines whose tactic does not recur in their own proof (909 aligned
`tactic-failed` failures have a reference set, 330 of them a position-near pseudo, and the
estimate is for that selected population); whether a reference line was a *useful* step (it was
accepted); and causality.

## Deviations from the plan

The plan names per-bank and first-word cells as descriptive. The frozen module emits the class
and population cells but not those two, and its case/pseudo components are pooled over all
classes; the per-class components, the matched differences and the per-bank and family cells are
computed after the frozen read by [families.py](families.py) (labelled post-hoc, no test changed)
and are reported above. The frozen read itself is unchanged: `check` re-runs it byte for byte.

## Reproduce

From the repository root, with the frozen population and the arrays on scratch:

```
python3 -m leansignal.analysis.failure_own_lines self-test
python3 -m leansignal.analysis.failure_own_lines population --out work/leansignal-390/population.json
python3 -m leansignal.analysis.failure_own_lines freeze --population work/leansignal-390/population.json
python3 -m leansignal.analysis.failure_own_lines read
python3 -m leansignal.analysis.failure_own_lines check
python3 experiments/390-own-lines/families.py
```

`population` reads no signal value (only each saved array's length); `read` refuses a freeze
mismatch and refuses a population file that is not this module's rule. [freeze.json](freeze.json) pins the plan, the module, the
four banks' inputs, the 386 pair map and the population file (digest `71cfb843…`).

## Compute

CPU only on the login node; no GPU, Lean, generation, model or API call. Population phase: one
pass over the four banks' saved generations and token bytes, 2 min 10 s wall and 858 MB peak RSS
(one measured run). Three runs happened: a discarded first rule whose reference sets were also
bounded by the position band, the frozen rule, and one regeneration after a wording-only module
edit; the last two produced identical targets, counts and yields, and the file's digest is the
frozen `71cfb843…`. Frozen read: one pass over the 8,088 targets' saved `prefill-v1` token arrays
with per-attempt caching, 17 s wall and 168 MB peak RSS; `check` re-runs it in 17 s;
`families.py` 17 s and 164 MB. Self-test under a second. The population file (4.5 MB) and the
arrays stay outside Git on `work/leansignal-390/population.json` and the banks'
feature directories.
