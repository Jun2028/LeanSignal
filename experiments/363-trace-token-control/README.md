# 363: is 359's per-token trace a token-composition artifact?

**Not single-token composition; a small tactic-word component on DeepSeek.** The trace 359
measured survives a token-normalized baseline on the corrected alignment. On the same sealed
failures with the same statistic, the raw gap is **+0.132** (95% 0.108-0.156) and the residual
gap after subtracting each token's bank-level mean log-probability is **+0.130** (0.105-0.154),
still excluding zero; the paired per-theorem change is **-0.005** (-0.027 to +0.017), so no
shrink is detected. The refused line is not merely written in rarer tokens. The control cannot
move 359's bar: 359's corrected read is now MARKED (+0.132, above 0.10), and this
control says that verdict is not a single-token composition artifact.

| sealed bank | failures / theorems | raw gap (95% CI) | residual gap (95% CI) | paired change |
| --- | ---: | --- | --- | --- |
| Goedel-ProVer-V2-8B | 694 / 120 | +0.134 (0.098-0.168) | +0.138 (0.104-0.171) | +0.003 (-0.024 to +0.030) |
| DeepSeek-ProVer-V2-7B | 553 / 94 | +0.130 (0.097-0.162) | +0.119 (0.084-0.155) | -0.015 (-0.049 to +0.019) |
| **Pooled** | **1,247 / 214** | **+0.132 (0.108-0.156)** | **+0.130 (0.105-0.154)** | **-0.005 (-0.027 to +0.017)** |

## Correction (2026-11-26): corrected alignment, and the secondary changes

The withdrawn numbers were raw **+0.070 (0.041-0.097)**, residual **+0.077 (0.050-0.103)**,
paired **+0.015 (-0.008 to +0.039)**; the development secondary read 0.496 Goedel / 0.534
DeepSeek. Under 379's first-printed rule the raw arm re-reads +0.132 and the residual does not
shrink detectably; the guard reproduces 359's committed per-bank points exactly (`reproduces_359` true on
both banks), and the run refuses to write if they differ. The raw and residual arms both use
this module's corrected theorem-clustered bootstrap; the frozen `gap_bootstrap` in
359/360 reuses one pooled sibling array and understates intervals (363's original finding),
which is why 359's committed `analysis.json` carries 0.111-0.152 while this table reports
0.108-0.156 for the same points.

The secondary changes materially with the alignment. The old read found the first-error line's
first non-whitespace token at chance among the attempt's same-token line starts. On the
corrected line it reads **0.527 on Goedel (95% 0.473-0.583; 11,756 pairs, 137 theorems) and
0.567 on DeepSeek (0.520-0.610; 8,163 pairs, 140 theorems)**, against 0.631/0.648 unmatched.
DeepSeek's interval now excludes 0.5, so a small same-token component is not excluded there;
Goedel remains unresolved. The old "not at the tactic keyword" claim is withdrawn for DeepSeek.

## Why this read

359's quantity is a percentile of a 16-token window mean at Lean's first-error line against
windows in the same relative-position band, with the same theorem's passing sibling planted at
the same position. The plant matches the theorem and the position, not the tokens. If the
refused line's tokens are rare for the model in general — `have`, identifiers, numerals — its
window mean is low with no error-local signal. The control subtracts each token's mean
chosen-token log-probability over the bank's loaded attempts (`mu`: 18.4M tokens / 8,187 types
on Goedel, 16.6M / 8,647 on DeepSeek; labels never enter it) and applies 359's exact statistic
to the residual array.

**The control is provably on the same quantity.** The raw arm is recomputed inside the module
and compared with 359's committed `analysis.json`; both banks reproduce exactly (Goedel
+0.13369, DeepSeek +0.13024), and the run refuses to write an analysis if they do not. This is
a descriptive control on banks 359 already read — no new outcome, no verdict of its own.

## Secondary (development banks only): a weak tactic-word mark on DeepSeek

The discrete decision in a Lean proof is the tactic at the start of a line. Under the corrected
rule the first non-whitespace token of the first-error line is a weak outlier among the
attempt's other line starts using the same token id: win rate 0.527 on Goedel (0.473-0.583) and
0.567 on DeepSeek (0.520-0.610), against 0.631/0.648 unmatched. The raw association is partly
lexical, and on DeepSeek a same-token component survives the match; no tactic-keyword signal is
established on Goedel. Sealed data were not read for this secondary, and the command now refuses
a sealed bank name in code (the self-test pins the refusal). Reproduce with
`python3 -m leansignal.analysis.trace_token_control secondary --banks goedel-minif2f,deepseek-minif2f
--out experiments/363-trace-token-control/secondary.json`.

**Plan:** [PLAN.md](PLAN.md) **Result:** [analysis.json](analysis.json) (corrected control)
**Secondary:** [secondary.json](secondary.json) (corrected development read)
**Module:** `leansignal/analysis/trace_token_control.py`

## What it does not say

The trace is not thereby causal, and clearing 359's bar does not make the mark a pointer to the
edit: 359's globally most uncertain window is still about half the proof from the error. The
control removes one alternative explanation (single-token composition), not sequence-level
composition. The population is 359's corrected one: failures with a first-error line, token
alignment and a passing sibling (1,247 of 3,004).

## Compute

CPU only; no GPU reservation, no new generation, no new Lean verification, no API use. The
corrected two-bank `analyse` took **139 s wall / 90 s user** on the login node, including two
`mu` passes over 35.0M saved tokens and the raw-reproduction guard; the corrected development
`secondary` took 31 s. Storage is this folder's `analysis.json` and `secondary.json`.

Related: 359, 360, 379.
