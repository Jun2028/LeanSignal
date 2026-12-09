# 386e: at the line Lean refuses, which token carries the mark?

**Exploratory, descriptive. No threshold, usability bar, decision rule or verdict, and no
sample is added, dropped or selected on a signal value.** A paired re-read of the frozen
[386](../386-failure-map/README.md) token table: it splits the line Lean names into the line's
first word and the tokens after it, and asks which part carries the failure-minus-plant gap that
[386c](../386c-class-gap/README.md) and [386d](../386d-line-shape/README.md) described.

## Question

386 aligned the saved token signals on the line Lean rejects and reported one gap for the line.
386c split that gap by the error's class: a refused tactic step is marked at its line, a proof
that ends with goals open is not. 386d split it by the line's shape and showed the gap is local
(the 20 tokens before the line are flat).

Neither read looks **inside** the line. But the line's tokens are not one kind of event: its first
whitespace-delimited word is the tactic the prover chooses (`rw`, `nlinarith`, `have`, `·`, …),
and the tokens after it spell out that tactic's arguments. If the prover's hesitation is about the
choice, the gap should sit on the first word; if it is about the instantiation, it should sit on
the rest. This read measures the two windows on the same population and reports the difference.

The cut follows an exploratory pass over the same frozen table after 386c and 386d; the
definition below is fixed before the module writes its table, and every cell it computes is
reported, including classes it does not interpret.

## Population and inputs

The frozen 386 pair map, unchanged: 1,819 failing attempts and 3,320 matched plants over 2,743
unique attempts on the four miniF2F banks, development and sealed kept separate. The read consumes
the committed tidy table `work/leansignal-386/token-table.csv` (59,668,834 bytes,
sha256 `a0d5813b25e8f4875abe38610e2f96d792cb93218fa1143b89e8fe58983a7c33`), whose sha256 and pairs
digest are verified against its own `token-table-meta.json` before any value is read. The
`logprob_norm` control also reads the bank token-frequency tables, which are built from the saved
per-token logprob arrays; no model, Lean call, GPU or API call is touched.

## Windows

The line's own token span is the map's: the tokens from `target_token + 1` for `line_tokens`
tokens, where `target_token` is the boundary token before the line. Within that span:

- **`word`** — the tokens that intersect the line's first whitespace-delimited run, with the
  leading indentation excluded. A token that straddles the word's end belongs to the word, so a
  tokenizer that splits `nlinarith` into three tokens yields all three.
- **`rest`** — the line's other tokens.
- **`line`** — all the line's tokens (the window 386c read; reproduced here as an anchor).

The first word comes from the line's own token bytes. Every line's rebuilt text must equal the raw
fenced block's rank-th non-empty line, and every table row's `token_index` must be
`target_token + 1 + offset`; both guards abort the run, so a row from a neighbouring line (the
trap 386d found) or a misaligned span cannot be read as this line.

## Signals and statistic

`logprob` (realised token, nats), `entropy` (nats), `mass_above` (probability mass above the
realised token), and `logprob_norm` (the 363 control: `logprob` minus each token's bank-level mean
log-probability). Each window's value is the mean over its tokens.

For each failure, its value minus the mean of its up-to-two matched plants' values is averaged over
failures with a 95% theorem-clustered bootstrap (2,000 replicates, seed 386), per bank and class
(the earliest-source-position error header, 360's vocabulary; `all` and the five classes are
reported, only `tactic-failed` and `unsolved-goals` are interpreted). `word_minus_rest` is the
same paired statistic for the within-instance difference `word − rest`, so a general "first words
are less likely" tendency in both the failure and the plant cancels.

The `line` window must reproduce 386c's 60 class cells to rounding (2e-6); a mismatch aborts the run,
because it means this read is not reading the table 386c read.

## What this can and cannot say

- It describes which part of the refused line carries the per-token gap, in the same attempts
  386c read; the line mean is an attempt-weighted statistic and does not decompose into the two
  windows.
- It does not rank attempts, locate a line to edit, or claim the word is a usable signal. The
  outcome selects the line and the class.
- The word comparison is between the failure's chosen word and its plant's chosen word; they are
  usually different tactic words, so a per-word reading is reported separately in
  `choice-words.csv` for words with at least 15 failures in a bank.
- Tokens are not content-matched, and the argument tokens may be mechanically easier to predict
  once the tactic is fixed. Both are limits of the observation, not corrections to it.
