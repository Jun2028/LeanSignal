# 386p: the dip at Lean's later error lines

**Status: pre-registered read, frozen and read. The mark repeats.** In failed attempts whose
messages report more than one error, the prover's probability at the **later** refused tactic steps
is **−0.079 nats** below its own accepted same-command lines (word window, 95% theorem-clustered
−0.123 to −0.041; line −0.031, −0.052 to −0.013) and **−0.151** below a position-matched or
nearest accepted line. The first step's mark is −0.110 (word) / −0.068 (line). The rule labels this
**all-error-lines on both windows**: the later cell is marked, the paired first-vs-later gap not
resolvable. Nothing supports "only at the first". [PLAN.md](PLAN.md), [AMENDMENT.md](AMENDMENT.md),
[freeze.json](freeze.json), [analysis.json](analysis.json).

## The question

The [386](../386-failure-map/README.md) map and [390](../390-own-lines/README.md) read the prover's
per-token probability at the **first** error Lean prints; the map's between-attempt contrast needs a
passing sibling (37%). This read asks whether the dip is at the later error lines too —
a per-line response would mark every refused line, a one-off derailment only the first — and,
needing no sibling, it reaches the never-solved majority: 2,786 of the 5,289 failed attempts (53%)
enter with every site aligned.

## Population and statistic

Four 144 banks. An attempt enters if its messages are untruncated, its first printed error is in
the proof body, its headers form at least two distinct **sites** (built in print order: each header joins the first
site holding a header within 2 code lines, so a site's lines need not be adjacent in the source;
named by its first-printed header), and **every** site maps to a
non-empty token span of a complete saved `logprob` array; the first site is equal to the
map's first error line. Excluded, never imputed: 624 at the character cap, 105 with no header, 5 outside the body, 1,665
with one site, 104 with an unaligned site. Failed/eligible per bank: Goedel valid 1,051/526, Goedel sealed 1,398/698, DeepSeek valid 1,234/687,
DeepSeek sealed 1,606/875; 9,269 sites, 6,483 later.

**delta** = the site's mean per-token `logprob` over its first-word tokens minus the same over its
reference lines: earlier lines of the attempt with the same first word, length within 2 tokens and
no error Lean reported (390's rule minus its "before the first error" guarantee; it drops 2,787
lines). Negative = less likely than its own accepted same-command lines. The **positional control**
is 390's pseudo-target (an in-band reference with its own reference set, else the nearest), `D` =
delta minus the control's own delta; their deltas are the **accepted-line control**. Primary population: the 1,018 attempts whose first site is a
refused tactic step and that have a later one. Cells are theorem-clustered (95%, 2,000 replicates,
seed 3861, bank + theorem) with the 80% minimum detectable effect (MDE80).

| word window | estimate (95%) | n | MDE80 |
| --- | --- | ---: | ---: |
| F: first refused step, delta | **−0.110 (−0.182, −0.045)** | 339 / 196 | 0.098 |
| L: later refused step, delta | **−0.079 (−0.123, −0.041)** | 868 / 249 | 0.058 |
| L, per attempt | **−0.085 (−0.129, −0.044)** | 578 / 249 | 0.061 |
| L, position-corrected `D` | **−0.151 (−0.204, −0.100)** | 608 / 205 | 0.074 |
| F, position-corrected `D` | **−0.195 (−0.305, −0.091)** | 198 / 127 | 0.153 |
| P: first − mean(later), paired | −0.034 (−0.126, +0.053) | 273 / 161 | 0.128 |
| P, position-corrected `D` | −0.100 (−0.239, +0.051) | 140 / 96 | 0.207 |
| A: accepted control readings, delta | **+0.064 (+0.036, +0.092)** | 806 / 226 | 0.040 |

| line window | estimate (95%) | MDE80 |
| --- | --- | ---: |
| F, L | −0.068 (−0.105, −0.035), −0.031 (−0.052, −0.013) | 0.050, 0.027 |
| F `D` | −0.103 (−0.155, −0.053) | 0.073 |
| L `D`, P `D` | −0.071 (−0.095, −0.048), −0.051 (−0.116, +0.011) | 0.034, 0.091 |
| P | −0.037 (−0.078, +0.009) | 0.062 |
| A: accepted control readings | +0.034 (+0.020, +0.048) | 0.020 |

The accepted control calibrates: a line Lean did not refuse, same word, in-band or nearest position,
sits **above** its own earlier references (+0.064 word, +0.034 line), so the later refused steps are
not below their references because the proof drifts down. Excluding every cascade site, the later
mark is unchanged (word −0.089, −0.136 to −0.047, 738 sites; paired −0.034, −0.139 to +0.062).

## The k cells

k is the site's print-order index (the plan's definition, so a "2nd" row is the refused step at site
index 2, not the attempt's second refused step):

| k | refused step, word | refused step, line | all classes, word |
| --- | --- | --- | --- |
| 1st | **−0.110 (−0.182, −0.045)** | **−0.068 (−0.105, −0.035)** | −0.094 (−0.130, −0.058) |
| 2nd | **−0.107 (−0.174, −0.050)** | **−0.046 (−0.077, −0.019)** | −0.067 (−0.094, −0.041) |
| 3rd+ | **−0.061 (−0.117, −0.014)** | −0.022 (−0.047, +0.001) | −0.045 (−0.070, −0.023) |

At site index 2 the refused step is as marked as at index 1, at 3+ about half. By refused-step
index the word cells are −0.110 / −0.075 / −0.084 (n = 339 / 483 / 385), so the second refused step
is weaker than the first. Later `unsolved-goals` headers carry a smaller raw delta (−0.064 at site 2, −0.050 at 3+);
`other` none (+0.017, +0.012); `type-mismatch` −0.059 (site 2) and −0.112 (site 3+).

## Cascades

By layout indentation, "an earlier error line" being any header of an earlier site, a later site
**encloses** one when its block contains it — usually the `unsolved goals` summary (1,363 of 6,483) —
lies **inside** a refused block (370), shares an **innermost** block with earlier error lines (573),
or is **independent** (4,369); 190 sites satisfy two or more (188 two, 2 three; each is counted under
every relation), and sharing only the top level is not a cascade; 286 of the primary population's
1,726 later refused steps are cascades, so the repetition is not the first error re-reported.

## Worked examples

One per prover from the display rule (first attempt in order with a refused first step, three sites
carrying a delta and a control, and a word delta above 0.02; illustrative only).

**Goedel-ProVer-V2-8B, `amc12a_2010_p22` sample 6** (11,100 tokens), three sites; k2 sits before k1
in the source because Lean prints the inner error before the summary:

| site | code line | word mean (refs) | delta (word) | delta (line) | control (code line, delta) |
| --- | ---: | ---: | ---: | ---: | --- |
| k1 | 48 | −0.041 (−0.225, 4) | **+0.184** | +0.123 | 37, −0.034 (nearest) |
| k2 | 44 | −0.005 (−0.246, 2) | **+0.241** | +0.015 | 11, −0.493 (nearest) |
| k3 | 103 | −0.495 (−0.475, 5) | −0.020 | −0.003 | 101, −1.048 (band) |

**DeepSeek-ProVer-V2-7B, `amc12a_2008_p15` sample 10**: a refused `rw`, a refused `<;> omega` and an
`unsolved goals` summary, deltas +1.107, +0.000, −0.052 (word). The first is positive because both
reference `rw` lines were unlikely (mean −1.197): a two-line set is noisy.

## What this does not cover

Hidden state, entropy and attention (tokens only); other provers, scales and benchmarks outside the
four banks; sites without a reference or a control (the later cell covers 868 of 1,726 candidates);
causality — the model never sees Lean's answer, so this is the written proof, not predicted failure;
and whether an independent later error is downstream of the first beyond syntax.

## Deviations and reproduce

[AMENDMENT.md](AMENDMENT.md) records the dated corrections before this read: the byte-cut first word
(145 sites), every site required to align (104 attempts leave), the population and control fixes,
the `encloses` class, the per-attempt cell, the site convention, the storage figures, a decision
reason and the regression tests. The rule is unchanged; both windows label
all-error-lines. From the repository root:

```
python3 -m leansignal.analysis.failure_later_errors self-test
python3 -m leansignal.analysis.failure_later_errors population
python3 -m leansignal.analysis.failure_later_errors freeze
python3 -m leansignal.analysis.failure_later_errors read
python3 -m leansignal.analysis.failure_later_errors check
```

`population` reads no signal value (only array lengths); `read` refuses a freeze mismatch; `check`
re-runs the read. Read results come from `analysis.json`;
`population.json`'s `counts`/`yields` supply the population counts (the 35/51/18 split is re-derived
from the banks); the 37% from 386; storage and timings are measured.
[freeze.json](freeze.json) pins the plan and its amendment, the module, the banks' inputs, the 2,786 attempts'
arrays (digest `668ebbd7…`) and the population file (`7836e623…`). Population 2 m 42 s
cold, 50 s-1 m 29 s warm, 845-871 MB peak RSS; read and `check` 10-20 s; suite 28 tests.

## Compute

CPU only; no GPU, Lean, generation, model or API call. The 2,786 saved `logprob` arrays are 1.60 GB
in the four banks' feature directories under `data/` (the two parents
are 3.9 GiB each); the population file is 8.6 MB at
`work/leansignal-386p/population.json`.