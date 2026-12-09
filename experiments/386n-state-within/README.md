# 386n: the rejected line is a local spike in the attempt's own state movement

**Status: post-hoc descriptive contrast on the [386](../386-failure-map/README.md) map's joined
table, written after the primary read. No threshold, usability bar or verdict is declared.** The
map compares the failed attempt's shift across the rejected line with a *plant* attempt's shift
across its aligned line. This record asks the same question inside one attempt: is the movement
across the rejected line larger than the movement across the attempt's own three preceding lines,
and does the passing attempt show a spike at the line it is aligned to?

## The question

The map reads the movement between the boundary states on either side of a line:
`hs_shift(k) = ||h(b_{T+k}) - h(b_{T+k-1})||_2`, where `b_j` is the last generated token before
line `j`. At `k = +1` the interval spans the failing line's own tokens. The map finds that shift
larger for failures than for plants in all 16 bank-by-layer cells, but the two roles are
different attempts, so the comparison also compares the failing line with whatever line the
plant's alignment lands on. On DeepSeek a ±2-token line-length match leaves that between-attempt
excess unresolved ([386l](../386l-state-class/README.md)), so the localisation claim rests on a
comparison whose two sides can be different kinds of line.

An attempt is its own reference: if the rejected line is marked *in place*, its movement should
exceed the same attempt's preceding lines, and a passing attempt should show no such spike at its
aligned line. That contrast is a within-attempt
difference-in-differences: the attempt's overall state scale, theorem, prover, position and
temperature cancel, and only the target line's own movement is compared.

## Design

- **Contrast.** `S = log hs_shift(+1) - mean(log hs_shift(0), log hs_shift(-1), log hs_shift(-2))`
  per attempt and layer, requiring at least two of the three preceding boundaries. A positive
  `S` means the target line's movement is above the attempt's own three preceding lines.
  `D = S_failure - S_plant`, one value per failure-plant pair, is the reported statistic.
- **Population.** The [386](../386-failure-map/README.md) first-printed pair map (digest
  `6f0b673e`): 1,969 failures / 3,579 plants over the four miniF2F banks, each failure with one or
  two same-theorem passing plants at ±2% relative position. The joined table is the map's own
  (365,327 rows, `map.json` provenance `4ca042a9`); the script refuses a pair file or table that
  does not match those pins. Of the map's 3,579 pair rows, 3,527 have a +1 shift row on
  both sides and **3,092** are kept: 324 plant-side and 111 failure-side rows lack two stored
  preceding boundaries, and 52 lack a +1 row (the target is the proof's last line).
- **Cells.** Per bank × class × layer, the failed and plant mean `S`, their paired difference `D`,
  a 95% theorem-clustered interval (2,000 replicates over bank × theorem clusters, seed 386) and
  the share of pairs with `D > 0`. Classes are the first printed Lean header, 386c's
  convention; `tactic-failed` is the class the token mark and the map's shift both mark.
- **Length.** Two secondary reads, specified after the class split and the length control were
  known: the same cells restricted to pairs whose target lines agree within **±2 tokens** (the
  386l/`length_control` match), and a regression of `D` on the target lines' relative-length gap
  `r = log(len_target+1) - mean(log(len_base)+1)`, whose intercept is the difference at equal
  relative length.
- **Post-hoc.** The map's PLAN pre-registered the pooled read only; this contrast was specified
  after the map and the class split were read. It changes no frozen verdict.

## What it shows

Depth L4 (`l4`), refused tactic steps, `D` with its 95% interval and the failed/plant means:

| bank | n pairs | failed `S` | plant `S` | `D` | separated | `D`, ±2-token matched |
| --- | ---: | ---: | ---: | --- | ---: | --- |
| DeepSeek valid | 398 | +0.142 | +0.005 | **+0.138** (+0.045, +0.226) | yes | n=68, +0.003 (−0.123, +0.131) |
| DeepSeek sealed | 566 | +0.187 | −0.019 | **+0.206** (+0.148, +0.262) | yes | n=85, +0.069 (−0.047, +0.207) |
| Goedel valid | 392 | +0.241 | +0.017 | **+0.224** (+0.141, +0.308) | yes | n=61, **+0.236** (+0.053, +0.415) |
| Goedel sealed | 640 | +0.239 | −0.028 | **+0.268** (+0.195, +0.335) | yes | n=112, **+0.327** (+0.178, +0.467) |

**1. The rejected line is a local spike, in every cell.** For refused tactic steps the failed
attempt's movement across the rejected line is **7–27% above the same attempt's three preceding
lines** (`S` +0.066 to +0.241), while the plant's aligned line is **level with its own preceding
lines** (`S` −0.041 to +0.017, all four intervals include zero). The paired difference `D` is positive in **16 of 16** bank-by-layer
cells (+0.075 to +0.268, i.e. +8% to +31%) and every one of the 16 intervals excludes zero. Both
provers, both splits and all four layers show the same sign; the pooled row (all classes) is
positive and separated in 16 of 16 cells as well.

**2. The length control splits by prover, the way the between-attempt read did.** The failed
target line is shorter than its preceding lines on three banks (relative length −0.19 to −0.40;
+0.16 on DeepSeek-sealed), the plant's aligned line is 5–11% longer than its
own, and the log-shift/log-length slope is negative in both roles (failure −0.02 to −0.05,
plant −0.05 to −0.14): a shorter line predicts a larger movement, so the raw `D` is inflated, not
made conservative. Restricting to pairs whose target lines agree
within ±2 tokens (n=68, 85, 61, 112) separates **8 of 16** cells — **DeepSeek 1 of 8** (sealed L2,
+0.116 [+0.030, +0.194]) and **Goedel 7 of 8** — with L4 values of +0.003/+0.069 on DeepSeek and
+0.236/+0.327 on Goedel. That is the between-attempt length pattern again, not its reverse:
Goedel's localisation is not length, DeepSeek's raw spike is partly length. The target lines'
relative-length regression keeps positive intercepts (+0.10 to +0.26, 16/16 intervals exclude
zero), but on three banks that intercept is an extrapolation: the mean pair gap is −0.24 to −0.51
there.

**3. The class split reproduces the map's.** On `unsolved-goals` summary lines the spike is weaker
and mixed: 13 of 16 cells positive, 7 separated (DeepSeek-valid at L1–L2, Goedel-valid at L4,
Goedel-sealed all four), against 16/16 for refused tactic steps. This agrees with
[386l](../386l-state-class/README.md)'s reading that the at-line mark is the refused tactic step,
though the summary class does spike in the Goedel-sealed bank, so it is a difference in strength,
not a clean null.

## What it means

The primary contrast: the movement across the rejected line is a spike in
the attempt's own context in all 16 refused-step cells, while a passing attempt's aligned line is
level. The length read says where that spike is trustworthy, and it differs by prover: on Goedel
it survives target-length matching (7 of 8 cells), on DeepSeek it does not (1 of 8) — the same
split the between-attempt length control found. So the map's "the mark is on the rejected line,
not a level shift of the attempt" is sound as a pooled description, with a *how much of this is
line length* qualifier that is small on Goedel and load-bearing on DeepSeek. Nothing here intervenes on generation.

## Design and scope

- **Baseline.** The boundaries `0, −1, −2` are the last token before the target line and the two
  lines above it; `+1` spans the target line. The mean of logs gives each preceding line equal
  weight. A movement that grows with proof depth would inflate `S`, but the plant's aligned line is
  at the same relative position and shows no spike.
- **Not controlled.** Line kind is not controlled, only size through the relative-length
  regression; the plant's aligned line is chosen by relative position and need not be the line that
  would have failed; the class labels are the first printed header, so the 379 nested-declaration
  caveat applies to which line counts as "the" error.
- **Scope.** Two 7–8B provers, miniF2F only; the never-solved failures that 386h/386g read are not
  in this paired map and the ProofNet# bank of 365 is not read here. The map's own scope (1,969
  of 5,289 failures) applies.

## Reproduce

`python3 experiments/386n-state-within/read.py self-test` then
`python3 experiments/386n-state-within/read.py analyse` ([read.py](read.py), from the repository
root) over the frozen pairs and the joined table outside Git, both named in the script. It writes
[analysis.json](analysis.json) with provenance, coverage, the class counts, the length cells and
regressions, and reproduces the map's own 32 at-line cells (largest mean difference 2.8e-08) and that the class counts match 386c's table.

## Compute

- CPU only on the login node: one pass over the 68 MB joined table and the frozen pair file,
  15–23 s wall and about 110 MB peak. No GPU, Lean verification, generation, model or API call.
- The underlying hidden-state extraction is the map's: PBS `XXXXXX`, one free-queue A40,
  44 GPU-minutes of 2 h requested, priced in [386](../386-failure-map/README.md).

