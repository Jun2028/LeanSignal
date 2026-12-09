# 363: is 359's per-token trace a token-composition artifact?

**A descriptive control on the sealed banks 359 already read. It cannot change the TRACE
verdict or the 0.10 bar; it can only say whether the trace is the model's uncertainty or
the rarity of the tokens the refused line happens to use.**

## The doubt

359 aligned Lean's first-error line to the generated tokens and found its 16-token window
mean log-probability lower than the same theorem's passing sibling planted at the same
relative position: pooled +0.070 (95% 0.045-0.093), a TRACE below the frozen 0.10 bar. The
refused line and the sibling line are different text. If the refused line is written in
tokens the model finds rare in general — a long `have`, identifiers, numerals — its window
mean is lower with no error-local signal at all. 359's sibling plant matches the theorem
and the relative position, not the token composition.

## The control

Replace each chosen-token log-probability `lp[i]` with `lp[i] - mu[token_id[i]]`, where
`mu` is that token's mean chosen-token log-probability over the bank's loaded attempts.
Labels never enter `mu`: every loaded attempt of the bank contributes every generated
token, so the baseline is the model's own unconditional behaviour for that vocabulary
item. Apply 359's exact quantity to the residual array: the near-band percentile of the
16-token window mean (stride 4, +-10% relative-position band), failed minus the same
theorem's passing-sibling plant at the same relative position, theorem-clustered bootstrap
(4,000 replicates, seed 359), both banks, pooled over `bank/theorem`.

Guards:

- **Same quantity as 359.** The raw arm is recomputed from the raw arrays and must equal
  359's frozen `analysis.json` per-bank point within 5e-4, or the run stops writing a
  verdict; the record prints the comparison.
- **No new outcome.** The outcome is 359's already-read failure/plant label; the control
  adds one baseline transform and no new hypothesis about which failures are special.
- **Paired delta.** A theorem-clustered bootstrap of (residual gap - raw gap) on the same
  rows says whether normalization changes the gap; the reading is "not composition" when
  the residual gap is not smaller than the raw and the paired delta's interval does not
  lie wholly below zero.

## What it cannot say

It cannot say the trace is *causal* or *usable* — both stay with 359's frozen bar. It
cannot rule out composition by token sequences rather than single tokens (a phrase-level
baseline is a different control). It cannot repair the yield: only failures with a
first-error line, token alignment and a passing sibling enter, the same population 359
used.

## Secondary (development banks only): is the trace at the tactic keyword?

The discrete decision in a Lean proof is the tactic at the start of a line. If the trace
were there, a loop could branch on the tactic token. On the development banks only, the
first non-whitespace token of the first-error line is compared with the attempt's other
line starts that use the *same* token id (a lexical control; win rate 0.5 is chance).
Sealed data are not read for this secondary: it is a new statistic and 359's sealed read
is already spent.
