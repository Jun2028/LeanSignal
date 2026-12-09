# 386c plan: does the failure-line mark depend on what Lean rejects?

**Status: exploratory, descriptive, written after the 386 aggregate read.** 386 read one
number for all failed attempts pooled; this read asks whether that number is one phenomenon
or several. It declares no threshold, usability bar or verdict, and it reads every class and
window it computes rather than selecting one on an outcome.

## Question

386 aligned both provers' saved token signals on the line Lean rejects and reported, for
the frozen pair map, that a failing attempt is less confident at that line than a matched
passing sibling. The claim is a mean over every failed attempt, whatever Lean's message
said. 360 had already split the same family of banks by the error class and found the mark
only where Lean refuses a step, not where the proof simply ends with goals open. So the
pooled 386 number may be a mixture of two different signatures. This read asks:

1. Does the failure-minus-plant gap **at the line** depend on the class of Lean's first
   error?
2. Does the gap **at the first token of the next line** (the map's +3 excursion) depend on
   that class?

Both are descriptive: the record states means and intervals, not a usable signal.

## Population

The frozen 386 pair map, unchanged: `pairs.json` under
`work/leansignal-386/data/`, sha256
`1e47ffaa7298b8c66be57fd745258214e306f61ab6dd63034e507390b480573e`. Four miniF2F banks
(Goedel-ProVer-V2-8B and DeepSeek-ProVer-V2-7B, valid and sealed kept separate), 1,819
failing attempts and 3,320 matched passing plants over 2,743 unique attempts. A failing
attempt enters only with a first Lean error in the proof body and at least one passing
sibling at a line boundary within 2% of the failure's relative position. This read adds and
drops no sample; the population counts are pinned in the module and checked before it reads.

## Classification

Each failing attempt is classified by the text of the `Candidate.lean:L:C: error:` header at
the **earliest source position**, the same header 386's line alignment takes
(`first_error_line`), in 360's six-class vocabulary: `tactic-failed`, `unsolved-goals`,
`type-mismatch`, `unknown-name`, `parse`, `other`.

This is deliberately not 360's rule. 360 read the **first printed** header; Lean's message
is not in source order (374), and the map aligns on the earliest one, so a class read
from the first printed header can name a different line than the line the signals are read
at. `observations.json` carries both counts per bank so the two conventions can be compared. No
failing attempt lacks a header (the map's population requires one); `other` is a header whose
text matches none of 360's rules (34-44 per bank).

## Windows

One value per attempt per window, from the frozen 386 token table (the same table
`figure-data.csv` aggregates):

- **`before`** — mean over the 20 generated tokens before the line's first token.
- **`line`** — mean over the line's own tokens (386's exact span; `figure-data.csv`
  position 0).
- **`after3`** — the single token at 386's raw position +3, the token after the line's
  last token and its newline/indent pieces (the figure's post-line peak).
- **`next`** — the first non-whitespace token of the next generated line, found from the
  after-window token text. It removes the tokenisation dependence of +3: for the Goedel
  tokenizer the first substantive token sits at +2 in about a third of attempts and at +3 in
  the rest; for DeepSeek it sits at +3 in 96-100%.

## Signals and statistic

`logprob` (the map's primary signal) and `entropy`; `logprob_norm` repeats `logprob` after
subtracting each token's bank-level mean log-probability, 363's control for token rarity
(mu computed by `trace_token_control.token_means`, never from the outcome).

For each failure and window, the **pair difference** is the failure's value minus the mean of
its up-to-two plants' values. The reported gap is the mean of those differences over
failures; the 95% interval resamples theorems with replacement and takes the failure-weighted
mean within each replicate (2,000 replicates, seed 386), so plants shared by several failures
are counted inside their theorem.

## Expectations, stated before the final run

- From 360: `tactic-failed` should carry the gap at the line; `unsolved-goals` should not.
- New here (post hoc, from the 386 figure's post-line peak): if the +3 excursion is a second
  phenomenon, it should be concentrated in a class, not spread evenly. The obvious candidate
  is `unsolved-goals` (the proof continues after a step that leaves a goal open); the
  `next` window tests whether that survives the tokenisation-free alignment.
- Small classes (`parse` is empty at planning time, `unknown-name` is 12-22 failures per
  bank) are reported with their n and are not used to support a pattern.

## What this does not cover

- Attention (386b), other provers, scales or benchmarks.
- Causality: all positions are read after generation; nothing is intervened on.
- Repair or a decision rule: no class, window or signal is turned into an action here.

## Compute

CPU only on the login node: the frozen pairs and token table (hash-checked), the bank
verification messages, the bank generation rows (token ids), and 363's bank-level token
means (about 40 s per bank, dominated by reading the saved arrays). No GPU, Lean call, model
call or API. Runtime is recorded in the record README after the read.
