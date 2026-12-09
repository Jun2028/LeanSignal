# 386e: the refused line's mark sits on the tactic word, for some tactics

**Exploratory, descriptive, no verdict.** A paired re-read of the
[386](../386-failure-map/README.md) token table on the corrected first-printed alignment
(old values in [AMENDMENT](AMENDMENT.md))
that splits the line Lean names into its first word (the tactic the prover chooses) and the
tokens spelling out that word's arguments. No threshold, usability bar, decision rule or
verdict; no sample is added, dropped or selected on a signal value.

## What the read shows

At the line Lean rejects, the failure-minus-plant gap is **not spread evenly over the line's
tokens**. On the refused-tactic class (`tactic-failed`), the line's first word — the tactic the
prover chooses — is far below its matched sibling's while the rest of the line is only mildly
below, on all four banks:

| `tactic-failed`, logprob (nats) | Goedel valid | Goedel sealed | DeepSeek valid | DeepSeek sealed |
| --- | --- | --- | --- | --- |
| line (the 386 window) | -0.134 | -0.101 | -0.096 | -0.095 |
| **first word** | **-0.248** | **-0.203** | **-0.226** | **-0.183** |
| rest of the line | -0.045 | -0.050 | -0.023 | -0.047 |
| word minus rest | -0.203 | -0.153 | -0.203 | -0.137 |
| n failures | 231 | 393 | 257 | 353 |

All bold and `word minus rest` intervals exclude zero, and **all four rest intervals now
exclude zero too** (3 of 4 withdrawn). The word is about 4-10 times
further from the sibling per token, but it is only a few tokens against a line of 17.5-25.2
tokens, so the line-level mean is a different, attempt-weighted statistic: the short refused
lines dominate it. The two windows are therefore not additive with the line mean. `entropy`
and `mass_above` agree: the word's entropy gap is +0.107 to +0.217 and its `word minus rest`
+0.046 to +0.183, while the rest is +0.028 to +0.061; the mass above the realised token is
+0.054 to +0.074 at the word and +0.006 to +0.015 at the rest. The token-rarity control leaves
the word gap at the same
magnitude: `logprob_norm` word -0.218 to -0.264 and `word minus rest` -0.162 to -0.223, within
0.04 nats of the raw gaps in every bank. So the word gap is not the rarity of the tokens the
prover happened to write.

**The pooled word gap is a mixture of tactic families, and the split is not universal.**
Splitting the `tactic-failed` failures by their first word (`choice-words.csv`; a family enters
a bank at 15 failures) shows three shapes:

| first word | word gap (nats) | rest gap | reading |
| --- | --- | --- | --- |
| `rw` | **-0.458 / -0.674 / -0.350 / -0.716** (n=43/47/51/44) | -0.032 / -0.062 / -0.011 / -0.019 | the choice word carries it |
| `omega` | -0.691 / -0.497 / -0.561 / -0.801 (n=33/41/34/32) | +0.025 / +0.001 / +0.035 / -0.003 | the choice word carries it |
| `nlinarith` | -0.025 / -0.023 / -0.043 / -0.015 (n=50/131/66/151) | +0.006 / -0.020 / +0.007 / -0.008 | neither window carries a mark |
| `<;>` | +0.060 / +0.045 / +0.212 / +0.056 (n=50/74/38/57) | -0.074 / -0.092 / -0.129 / -0.183 | the rest carries it |
| `have` (refused step) | -0.435 (DeepSeek valid, n=15) / +0.007 (Goedel sealed, n=20) | -0.074 / -0.031 | inconsistent |
| `linarith` / `apply` (Goedel sealed only) | -0.245 (n=20) / -0.535 (n=18) | +0.021 / -0.180 | the choice word carries it |

Values are Goedel valid / Goedel sealed / DeepSeek valid / DeepSeek sealed unless a bank is
named; a family below 15 failures in a bank has no row there. `nlinarith` is the most frequent
refused tactic (398 failures) and the family where the word is *not* marked; its small line-level
gap (-0.032 to -0.059) is a separate paired statistic, partly line-length composition, not
localized to either window. The `<;>` row reverses it: word at or above plant level, rest below.
So the tactic-word reading holds pooled and for `rw`/`omega`/`linarith`/`apply`, not for
`nlinarith`, and reverses for `<;>`.

**The unfinished-block class has no mark in either window.** On `unsolved-goals` failures,
whose line is usually a block opener (`have … := by`; 64-82% in 386d), the word gap is
+0.006/+0.007/-0.020/+0.025 and the rest +0.006/-0.001/+0.018/+0.010; every word interval
includes zero, and the rest does on three banks (DeepSeek valid is +0.018, 0.002 to 0.036, the
confident side). The line-level gap is the +0.005 to +0.021 already reported. That is consistent
with [386c](../386c-class-gap/README.md): an opener is not a refused tactic.
[386d](../386d-line-shape/README.md) locates the point-estimate mark for this class one line
later, on the first token inside the block.

## What this means, and what it does not

- **Choice for some tactics, instantiation for others.** For a refused `rw` or `omega` line the
  prover's probability of writing the tactic word itself is far below its matched sibling's,
  while the rest of the line is at the sibling's level; for a refused `nlinarith` line neither
  window is marked; for a `<;>` line the rest is. A repair that re-chooses the tactic and one
  that re-instantiates it are different interventions, and the map's pooled line gap does not
  distinguish them.
- **Not a predictor or usability claim.** The outcome selects the line, its class and its first
  word; nothing here is read before the failure, and no bar is added.
- **The word comparison is not a same-word control.** A failure's word is compared with its
  plant's at the same relative position; for `rw`/`nlinarith` those are usually different
  tactics, for `unsolved-goals` usually both `have`.
  [386d](../386d-line-shape/README.md)'s same-word control keeps only plants whose line has the
  failure's first word; on the corrected map it has 6/9/10/7 `rw` failures (2 of 4 intervals
  exclude zero), 7/16/10/37 `nlinarith` failures (none do) and 29/44/17/35 `unsolved-goals|have`
  failures. The rarity control is this read's control.
- **The argument window is mechanically easier.** Once the word is fixed its arguments are
  more predictable, so the small rest gap is not a second finding.

## Population, definition and statistic

The corrected 386 pair map, unchanged: 1,969 failing attempts and 3,579 matched plants over
2,897 unique attempts on the four miniF2F banks, development and sealed kept separate. Of the
5,289 failed attempts, these are the 1,969 (37.2%) with a plant; the 3,069 (58.0%) on
never-solved theorems have none, and 386g reads the 2,420 the corrected rule aligns. The read
consumes the committed tidy table `work/leansignal-386-printed/token-table.csv`
(sha256 `825ce2ed43c8d74476734484dbd9382a96c486e1262bcdc302c5ca24f282ec3e`), verified against
its own `token-table-meta.json`. No model, Lean call, GPU or API call is touched; only the saved
per-token arrays behind the `logprob_norm` control are read.

- **Windows.** The line's token span is 386's: from `target_token + 1` for `line_tokens` tokens.
  **`word`** is the tokens intersecting the line's first whitespace-delimited run, leading
  indentation excluded; a token straddling the word's end belongs to the word, so a tokenizer
  that splits `nlinarith` into ` n`/`lin`/`arith` yields all three. **`rest`** is the line's
  other tokens; **`line`** is all of them.
- **Guards.** Every line's text is rebuilt from the saved token ids and must equal the raw
  fenced block's rank-th non-empty line, and every table row must place its token at
  `target_token + 1 + offset`; either check aborts the run. The `line` window reproduces
  386c's printed-convention class cells to rounding (2e-6) or the run aborts, so this read
  provably reads the same table, population, pairing and class as the corrected class read.
- **Statistic.** For each failure, its window mean minus the mean of its up-to-two plants'
  window means, averaged over failures with a 95% theorem-clustered bootstrap (2,000
  replicates, seed 386), per bank and class. `word_minus_rest` is the same paired statistic for
  `word − rest` inside the same role instance, so a general tendency for first words to be
  less likely in both the failure and the plant cancels.

## Files, commands and Compute

`choice-gap.csv` is the complete read: 432 cells (4 banks × 7 class rows — six
classes plus `all` × 4 × 4, less deepseek-minif2f `parse`), each with n,
theorems, gap and interval; the line/word/rest rows also carry
the plant count and the failure and plant means, and the `word_minus_rest` rows leave those
three fields blank because they report the paired within-instance difference.
`choice-words.csv` is the per-first-word decomposition (32 cells) and `observations.json`
carries the definition, population, hashes, settings and first-word counts.

```
python3 -m leansignal.analysis.failure_choice_mark self-test
python3 -m leansignal.analysis.failure_choice_mark run
python3 -m leansignal.analysis.failure_choice_mark check
```

CPU only on the login node (no GPU, Lean, model or API call): one full read took **2 m 38 s
wall, 1 m 41 s user, 9 s system**. It reads the 63 MB token table and the saved per-token arrays
behind the `logprob_norm` control, and bootstraps 432 cells and 32 first-word cells. The committed tables are
53 KB and 3 KB.

**Plan:** [PLAN.md](PLAN.md) **Module:** `leansignal/analysis/failure_choice_mark.py`
