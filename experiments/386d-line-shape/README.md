# 386d: is the map's dip about the line, and is it local to it?

**Status: descriptive, exploratory, no verdict.** A paired re-read of the [386](../386-failure-map/README.md)
token table on the corrected first-printed alignment
(old values in [AMENDMENT](AMENDMENT.md)):
*which* line Lean names, and whether the gap sits at that line rather than everywhere in the
failing attempt. No threshold, bar or verdict; no sample added, dropped or selected on a signal
value.

## What the read shows

The corrected map's dip is still **two local signatures**, but only the first is a four-bank
95% pattern. On all four banks a failing attempt is less confident at a refused flat tactic
line than its matched plants, and *not* at a block opener where goals were left open — where
the point estimate moves, weakly, to the first tactic inside the block. The 20 tokens before
the line are a small negative, not flat, so the second half of the old title ("and is it local
to it?") now gets a qualified answer.

Gaps are paired: per failure, its value minus the mean of its up-to-two matched plants,
averaged over failures with a 95% theorem-clustered interval (2,000 replicates, seed 386).
Banks in order: Goedel valid, Goedel sealed, DeepSeek valid, DeepSeek sealed. `logprob` is
in nats at the token: a negative gap is a less confident failure.

### At the line and at the first token after it, by class and shape

| failure line | at the line | at +3 |
| --- | --- | --- |
| `tactic-failed`, flat | **-0.134 / -0.107 / -0.095 / -0.097** | +0.003 / +0.028 / +0.039 / +0.026 |
| `unsolved-goals`, block | +0.017 / +0.012 / +0.013 / +0.028 | **-0.299 / -0.122 / -0.094 / -0.065** |
| `unsolved-goals`, flat | -0.030 / +0.005 / +0.026 / -0.013 | -0.004 / -0.004 / -0.150 / -0.235 |

The refused flat line carries the at-line gap on all four banks and every interval excludes
zero; no `unsolved-goals` line is below zero (only DeepSeek sealed's positive +0.028, 0.007 to
0.050, excludes zero). At +3 the block-opener point estimate is negative on all four banks, but
only Goedel valid ([-0.617, -0.038]) and Goedel sealed ([-0.252, -0.016]) exclude zero; the two
DeepSeek intervals include it. `entropy` and `mass_above` agree in
direction on the two main rows: at the line, `tactic-failed` flat is +0.084 to +0.117
entropy (all four intervals above zero) and +0.027 to +0.040 mass above the realised token
(all four above zero); `unsolved-goals` block is -0.017 to -0.034 entropy (one interval below
zero) and about zero mass. At +3, `unsolved-goals` block is +0.103 to +0.301 entropy (two
banks above zero) and +0.007 to +0.069 mass (all four include zero).

### The classes name different kinds of line

A **block opener** ends with `by`, `<;>` or `·`, so its next content token starts a new tactic
block; a **flat** line's next token continues the same script. Under the corrected alignment
the refused flat line and the block opener are nearly separate classes: 3/16/6/15 of the
`tactic-failed` lines open a block (1.3 / 4.1 / 2.3 / 4.2%), against 42/74/27/55 of the
`unsolved-goals` lines (75 / 72 / 64 / 82%). The shapes must be read with classes fixed:

**Same-shape control.** Keeping a plant only when its own line has the failure line's shape
leaves the refused flat at-line gap on every bank: **-0.115 / -0.101 / -0.081 / -0.083**
(n = 189 / 310 / 202 / 286, all four intervals exclude 0). The block-opener row does not
resolve at the line (-0.010 / -0.009 / +0.017 / +0.003, n = 26 / 45 / 10 / 29, all include 0);
at +3 it is -0.231 / -0.143 / -0.151 / -0.130, and **only Goedel
sealed** ([-0.309, -0.008]) excludes zero. The block-opener null at the line is not a
plant-composition artifact; its +3 mark has one resolvable bank.

### Tactic family, and where the control runs out

Within `tactic-failed` the line gap depends on the refused tactic. (`have` also appears in
`tactic-failed`, 9/20/15/6 in bank order.)

| first word | class | at the line (all plants) | same-word control |
| --- | --- | --- | --- |
| `rw` | tactic-failed | -0.081 / -0.111 / -0.047 / -0.074 (n=43/47/51/44; all exclude 0) | -0.072 / -0.179 / -0.097 / -0.028 (n=6/9/10/7; 2 of 4 exclude 0) |
| `nlinarith` | tactic-failed | -0.054 / -0.059 / -0.032 / -0.037 (n=50/131/66/151; all exclude 0) | +0.017 / -0.066 / -0.003 / -0.023 (n=7/16/10/37; all include 0) |
| `omega` | tactic-failed | -0.383 / -0.260 / -0.276 / -0.424 (n=33/41/34/32; all exclude 0) | -0.198 / -0.073 / +0.348 / +0.029 (n=3/3/3/5; all include 0) |
| `linarith` | tactic-failed | -0.141 / -0.204 / -0.201 / -0.085 (n=11/20/11/8; 3 of 4 exclude 0) | — |
| `have` | unsolved-goals | +0.012 / +0.014 / +0.010 / +0.025 (n=41/80/28/55; one interval above 0) | -0.003 / -0.001 / -0.002 / +0.012 (n=29/44/17/35; all include 0) |

The `rw` same-word control leans the same way on all four banks but is tiny (failures
6/9/10/7, plants 8/11/10/7); `nlinarith` is null throughout. So the tactic-family rows
describe which refused lines carry the gap; the shape control above is the one the record
stands on. `exact` and `apply` stay in `shape.csv` without interpretation.

## What this does and does not mean

- **Two positions, one robust.** At a refused flat tactic line the prover was already less
  confident of that step. At a block opener where goals were left open it was slightly *more*
  confident of the opener and less confident of the first tactic inside, but that second
  position now has one bank resolving under the same-shape control.
- **The dip is not strictly local.** The 20 tokens before a refused flat line are -0.031 /
  -0.030 / -0.012 / -0.035 (three intervals exclude zero), against -0.095 to -0.134 at the
  line. The at-line gap is about 3-10x the before gap, but the failing attempt is not level before it.
- **Not a predictor or usability claim.** The outcome selects the position, so this is a
  correlate of the failure, not a signal read before it; nothing here locates a line to edit or
  ranks attempts (359/360/365 were those reads).
- **The `rw` story is a hypothesis.** Rewrite failures are often name/pattern mismatches,
  which would make the dip a formalisation-uncertainty mark; the sparse same-word control
  cannot separate that from a line-kind effect.

## Population, labels and statistic

The corrected 386 pair map: 1,969 of the 5,289 failed attempts (37.2%) with a plant, 3,579
plants, 2,897 unique attempts, 5,548 role instances, four miniF2F banks, both provers, valid and
sealed separate; the 3,069 (58.0%) on never-solved theorems have none, and 386g reads the
2,420 the corrected rule aligns. Table
`work/leansignal-386-printed/token-table.csv`, sha256
`825ce2ed43c8d74476734484dbd9382a96c486e1262bcdc302c5ca24f282ec3e`, verified against its own meta
before the read.

- **Class** is the header at the aligned line under the map's own convention — the first
  printed header on this map (earliest source position on the withdrawn one); both are in
  `class-gap.csv` (386c), and this read takes the convention of the table's map.
- **Shape and first word** come from the targeting line's own bytes (tokens after the token
  containing the preceding newline, for the line's own token count); an independent path
  must agree with that text on **all 5,548 instances**, and the run refuses otherwise.
  This guard bites: `line_boundary` rows override `line_tokens`, and reading an instance's
  last row labels every line flat.
- **Statistic**: paired failure-minus-plants gap per window, theorem-clustered bootstrap,
  2,000 replicates, seed 386. (The map's own cells are unpaired attempt-weighted means — a
  different summary; the two need not match, and do not.)

## Table and files

`shape.csv` is the complete read: 3,888 rows over the five level/control pairs, three windows,
three signals and four banks, expanded by the class×shape and class×word labels, each with
class, label,
`n_failures`, `n_theorems`, `n_plants`, gap and 95% interval. `shape.json` carries definition,
population, table and pairs sha256 and the bootstrap settings.
`leansignal/analysis/failure_line_shape.py` builds both; its `--self-test` covers the class
rule, the shape rule, the line-span guard and the paired mean.

## Compute

CPU only on the login node (no GPU, Lean, model or API call): one pass over the
62,941,774-byte table, one line-span decoding per role instance, 45 × 4-bank clustered
bootstraps of 2,000 replicates: **3 m 34 s wall, 3 m 18 s user, 4 s system**. Storage: the committed `shape.csv` (539 KB) / `shape.json`.

## Commands

```
python3 -m leansignal.analysis.failure_line_shape --self-test
python3 -m leansignal.analysis.failure_line_shape run \
  --table work/leansignal-386-printed/token-table.csv \
  --pairs work/leansignal-380/data/pairs.json \
  --record experiments/386d-line-shape
```

The table comes from the corrected frozen 386 map; this record pins its sha256 and
does not regenerate it. The +3 cells are the raw token; 386c's first-non-whitespace-token
variant resolves on one bank only, raw and normalized alike. This record does not control token
rarity.
