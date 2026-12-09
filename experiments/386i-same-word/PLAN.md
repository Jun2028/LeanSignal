# 386i: the same-word control for the mark at the refused line

**Descriptive and exploratory. No threshold, usability bar, decision rule or verdict.**
A content-matched control for the word-level mark [386e](../386e-choice-mark/README.md)
reported on the corrected (first-printed) 386 map: on the failures whose matched passing plant
chose the **same** first word, is the failure still less confident about that word?

## Why

386e split the line Lean names into its first whitespace-delimited word (the tactic chosen) and
the tokens after it, and found the failure-minus-plant gap concentrated on the word: its merged
(withdrawn-alignment) read has the word gap at −0.372/−0.252/−0.298/−0.187 nats on the four
banks against −0.026/−0.044/−0.004/−0.027 on the rest of the line; a corrected follow-up
re-derives the split on the first-printed alignment. Its plan names the limit of that
comparison: the failure's word and its plant's word are usually *different* tactics, so the gap
mixes the
confidence of the choice with the identity of the word chosen — a plant that wrote `simp` may be
more probable than a failure that wrote `nlinarith` simply because of which word each wrote.

This read holds the word fixed. When a plant wrote the same first word with the same token ids,
the two windows contain the same tokens, and the gap is the model's confidence about the same
choice in a failing versus a passing context. Where no plant wrote the same word the pair is
reported as the complement, so the reader sees both the controlled and the uncontrolled read.

## Population and inputs

The corrected 386 pair map, unchanged: 1,969 failing attempts and 3,579 matched plants (5,548
role instances) on the four miniF2F banks, development and sealed kept separate. The read
consumes the committed tidy table `work/leansignal-386-printed/token-table.csv`
(62,941,774 bytes) and the pairs `work/leansignal-380/data/pairs.json`; the table's
sha256 and the pairs' canonical digest are checked against the table's own
`token-table-meta.json` before any value is read, and every one of the 5,548 instances must
rebuild its line text equal to the raw block's rank-th line. Nothing is re-generated, re-verified
or imputed; no model, Lean call, GPU or API call is touched.

## Matching

For each failed attempt, its **first word** is the first whitespace-delimited run of the line
Lean names, leading indentation excluded, taken from the line's own saved token bytes (a token
that straddles the word's end belongs to the word). A plant is a **same-word plant** when its
first-word token ids — the exact saved token ids, not just the decoded text — are identical to the
failure's. `same_word` failures are those with at least one same-word plant; their plant value is
the mean over their same-word plants only. `diff_word` failures have no same-word plant, and their
plant value is the mean over all their plants. `all` pools every failure against all its plants.
Matching is on the word and the map's ±2% relative-position band; nothing is matched on a signal.

## Statistic and windows

`logprob` (realised token, nats), `logprob_norm` (the 363 token-rarity control: `logprob` minus
each token's bank-level mean log-probability), `entropy` (nats), `mass_above` (probability mass
above the realised token). Each window's value is the mean over its tokens: `word` (the first
word's tokens) and `rest` (the line's other tokens). Cells are per bank and pooled (pooling
clusters by bank and theorem, because the two provers share the miniF2F theorems), per
first-printed error class (`tactic-failed`, `unsolved-goals`, `all`), per subset (`same_word`,
`diff_word`, `all`), with a 95% theorem-clustered bootstrap (2,000 replicates, seed 386),
averaged over failures. A same-minus-different contrast row is written beside each pair of
subsets. The yield of each subset is written to `matched.csv`; per-word cells for each subset,
with at least 10 failures in a bank or pooled, are in `words.csv`.

## What this can and cannot say

- It says whether the word-level mark is carried by the identity of the tactic word or by the
  context in which the same word was written — for the 19%-or-so of tactic-failed failures whose
  plant happens to write the same word. The subset is selected on a covariate, not on a signal;
  its size and its per-word composition are reported, and the complement is reported beside it.
- The same-word plants are the same tactic in a **different proof at the same relative
  position**, not the same proof state; a difference is still a matched-position difference, not
  a localisation of the failure.
- It does not rank attempts, choose where to edit, or claim the word is a usable signal. It
  declares no threshold and no verdict; the outcome selects the line and the class.

## Commands

```
python3 -m leansignal.analysis.failure_same_word run --table T --pairs P --record experiments/386i-same-word
python3 -m leansignal.analysis.failure_same_word check --table T --pairs P --record experiments/386i-same-word
python3 -m leansignal.analysis.failure_same_word self-test
```

## Compute

CPU only on a login node: the read loads the saved token table and the saved per-attempt token
arrays; no GPU, Lean verification, generation or API call. Wall time and the record's output
sizes are in its README.
