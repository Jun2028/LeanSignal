# 360: where does 359's trace live?

**One dev-selected stratum, confirmed once on the sealed banks.** 359 found that
the model's per-token log-probability at Lean's first-error line sits at the 57th
percentile of its local uncertainty band against the 50th for the same theorem's
passing attempts at the same position (+0.070, 95% 0.045-0.093): a TRACE, below
the frozen 0.10 bar for a usable locator. This read asks whether that trace
concentrates in one declared stratum - a Lean error class, the error's relative
position in the proof, or the proof's length - or whether it is the same faint
excess everywhere. A concentration is a usable lead; a flat trace is the answer.

## Strata (frozen before the dev read)

Every marginal stratum of 359's population, tagged per failed attempt:

- **Error class** (first Lean `error:` line's message): `tactic-failed`
  (failed / could not prove / not a tactic), `unsolved-goals`,
  `type-mismatch` (type mismatch / function expected / invalid),
  `unknown-name` (unknown identifier / constant), `parse`
  (unexpected token), `other`.
- **Relative position** of the aligned error window: `early` (< 1/3),
  `mid`, `late` (> 2/3) of the proof's tokens.
- **Proof length** in tokens, by dev-pilot tertiles frozen as
  `LEN_T1`/`LEN_T2` in the module before any sealed read.

Cross-strata (class x position) are descriptive only; no verdict is declared
on them.

## Selection (development, valid splits only)

The module's `pilot` phase runs the two valid banks and reports the
log-probability gap of every marginal stratum. Error class is the actionable
locus (it names the refused step a repair would edit); length and position are
the position controls. The sealed primary is therefore the error-class
stratum with the largest point gap among those requiring **n >= 200 failures
and point gap >= 0.10**. If no class qualifies, no sealed read runs and the
line closes on the development evidence. The selection is recorded in the dev
log with the pilot numbers; the freeze then binds module, plan, thresholds
and the chosen primary.

## Sealed read

`analyse` runs once on the two sealed miniF2F-test banks, pooled over both
provers, with 359's exact quantity: near-band percentile of the 16-token window
mean log-probability at the first-error line, failed minus sibling plant at
the same relative position, theorem-clustered bootstrap (4,000 replicates),
same bar. Verdict: **CONFIRMED-LOCALISES** iff pooled gap >= 0.10 with the 95%
lower bound > 0; **TRACE** iff the lower bound > 0 but the gap < 0.10;
otherwise **NO-LOCALISATION**. Other strata are reported descriptively with
intervals and move no claim. Per-bank primary gaps are replications.

## What it cannot say

Two 7-8B provers, one benchmark family. A dev-selected stratum confirmed on the
sealed banks is a localisation signal at the error line, not a repair tool: a
repair loop that edits around the most uncertain window still has to show it
beats Lean-message guidance. A flat trace closes the per-token-probability
line for good.

**Module:** `leansignal/analysis/error_localisation_strata.py` (self-test in
`tests/test_self_tests.py`). **Freeze:** `freeze.json` (module, plan, primary,
thresholds, sealed input digests).
