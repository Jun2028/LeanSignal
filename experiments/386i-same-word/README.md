# 386i: the same-word control for the mark at the refused line

**Descriptive and exploratory. No threshold, usability bar, decision rule or verdict.**
A content-matched re-read of the corrected 386 map. [386e](../386e-choice-mark/README.md)
found the failure-minus-plant gap concentrated on the line's first word — the tactic the prover
chooses — but named the limit of that read: the failure's word and its plant's word are usually
**different** tactics, so the gap mixes the confidence of the choice with the identity of the
word chosen. This read holds the word fixed. On failures whose matched passing plant wrote the
same first word, with the same token ids, the two windows contain the same tokens, and the gap
measures the context, not which word was chosen.

## Question

At the line Lean refuses, is the prover less confident about the word it chose, or only about
the fact that it chose a word its passing sibling did not? [386e](../386e-choice-mark/README.md)
could not separate the two; the token-rarity control only removes each token's frequency, not the
fact that two tactics are different words. When both attempts write the same word, the two
readings separate.

## What the read shows

Aligned on the first printed error line, the four miniF2F banks, first word window,
`logprob` (nats, failure minus its same-word plants), 95% theorem-clustered intervals:

| tactic-failed failures | n | same-word gap | n | different-word gap | pooled gap |
| --- | ---: | --- | ---: | --- | --- |
| Goedel valid | 31 | −0.147 (−0.306, −0.015) | 200 | −0.279 (−0.377, −0.186) | −0.248 |
| Goedel sealed | 58 | −0.173 (−0.339, −0.014) | 335 | −0.204 (−0.285, −0.127) | −0.203 |
| DeepSeek valid | 48 | −0.181 (−0.374, +0.017) | 209 | −0.240 (−0.332, −0.153) | −0.226 |
| DeepSeek sealed | 71 | −0.102 (−0.203, −0.013) | 282 | −0.204 (−0.335, −0.099) | −0.183 |
| **Pooled** | **208** | **−0.147 (−0.224, −0.070)** | **1,026** | **−0.226 (−0.276, −0.182)** | **−0.211** |

**The mark survives the same-word control.** On the 208 tactic-failed failures (143 (bank, theorem) clusters, 114 distinct theorems)
whose plant wrote the same first word, the word is still 0.147 nats less likely in the failing
attempt; the interval is above zero. `entropy` reads +0.125 (0.077 to 0.175) and `mass_above`
+0.041 (0.008 to 0.073) on the same failures. The line's remaining tokens carry a smaller
−0.051 (−0.076 to −0.028). Those are per-token means over each window; the word window's
per-token gap is about three times the rest window's, and this record does not estimate the
word's share of the whole line's token-weighted gap. The same-word gap
is 0.079 nats smaller than the different-word gap, and that difference is **not** established
(−0.010 to +0.174).

**The family cells show the pooled contrast is a mixture of families.** Per first
word, pooled over the four banks, `logprob` on the word window, failure minus plants:

| first word | all pairs | same-word | different-word |
| --- | --- | --- | --- |
| `rw` | −0.544 (−0.683, −0.417), n=185 | **−0.557 (−0.881, −0.297), n=32** | −0.538 (−0.696, −0.397), n=153 |
| `nlinarith` | −0.024 (−0.058, +0.013), n=398 | −0.033 (−0.089, +0.028), n=70 | −0.027 (−0.067, +0.014), n=328 |
| `have` | −0.158 (−0.337, −0.015), n=50 | −0.269 (−0.497, −0.071), n=37 | +0.063 (−0.008, +0.241), n=13 |
| `<;>` | +0.080 (+0.044, +0.121), n=219 | −0.034 (−0.097, +0.012), n=35 | +0.090 (+0.048, +0.137), n=184 |
| `omega` | −0.628 (−0.806, −0.465), n=140 | +0.074 (−0.396, +0.666), n=14 | −0.681 (−0.870, −0.512), n=126 |

For `rw` — the family where the mark is largest — holding the word fixed leaves it undiminished:
−0.557 same-word against −0.544 over all pairs. The identical token sequence is 0.56 nats less
likely in the failing proof than in the passing one at the same relative position. `nlinarith`,
the most common refused family (398 failures), has no word-window mark in any subset: −0.033
same-word, −0.027 different-word, both intervals through zero. So the pooled same-word gap is
smaller than the pooled different-word one mostly because the subsets have different family
mixes (the same-word subset is 17.8% `have` lines against 1.3% in the different-word subset, and
6.7% `omega` against 12.3%). Inside `rw` and `nlinarith` — the families with both subsets large
enough to read — the subsets agree. They do not agree for `<;>`: −0.034 same-word (interval
through zero, n=35) against +0.090 different-word (n=184), a contrast of about −0.12. For
`have` and `omega` one subset is too thin (13 and 14 failures) to compare. The
`omega` cell (n=140) counts one line whose raw first word is `omega),`: the word
reader strips `():,`; raw `omega` is n=139 and the variant moves its means by
about 0.001.

**The unfinished-block class is level in both subsets**, as 386c/386d/386e found: `logprob` on
the word is +0.012 (−0.073 to +0.088) for the 130 same-word `unsolved-goals` failures and −0.006
(−0.103 to +0.078) for the 138 different-word ones. A line whose first word is a block opener is
not a refused tactic.

**The token-rarity control is exact on this subset.** The failure's and the plant's word are the
same token ids, so the bank-level mean log-probability that `logprob_norm` subtracts is the same
number on both sides and cancels: `logprob_norm` gap = `logprob` gap by construction on every
same-word pair. The same-word gap cannot be the rarity of the word.

## What it says and does not say

- It says the mark at the refused word is not an artifact of comparing two different words. For
  `rw` it is the prover's distribution over the **same** word in a failing versus a passing proof
  at the same relative position.
- It does not say the prover "knows" the tactic is wrong. The plant is the same tactic in a
  different proof, matched only to the map's ±2% relative-position band; the same-word subset is
  16.9% of the tactic-failed failures (208/1,234; 451 of all 1,969 failures are same-word, 22.9%), selected on a
  covariate, not on a signal. Per-bank cells are thin (31-71 failures); the pooled cell is the
  read. `omega`'s same-word cell (14 failures) is too thin to read; `have`'s different-word cell
  (13) likewise. The identical-whole-line subset is 33 tactic-failed failures, too few for a
  cell.
- It does not rank attempts, choose where to edit, or claim the word is a usable signal; it
  declares no threshold and no verdict.

## Population and inputs

The corrected 386 pair map, unchanged: 1,969 failing attempts and 3,579 matched plants (5,548
role instances) on the four miniF2F banks, development and sealed kept separate. The read
consumes the committed tidy table `work/leansignal-386-printed/token-table.csv`
(62,941,774 bytes, sha256 `825ce2ed43c8d74476734484dbd9382a96c486e1262bcdc302c5ca24f282ec3e`) and
the pairs `work/leansignal-380/data/pairs.json` (canonical digest
`6f0b673e…`), both checked against the table's own `token-table-meta.json` before any value is
read; every instance's line text must rebuild the raw block's rank-th non-empty line
(content; the guard ignores the trailing newline token, comparing stripped lines), and
every line row's `token_index` must be `target_token + 1 + offset`. A same-word plant is one whose
first-word **token ids** equal the failure's; decoded text alone is not enough, because a
whitespace token can differ while the word reads the same. Nothing is re-generated, re-verified
or imputed; no model, Lean call, GPU or API call is touched.

## Files and commands

`matched.csv` is the yield per bank and class; `same-word.csv` the 480 cells (subset × window ×
signal × class × bank/pooled, with the same-minus-different contrast rows); `words.csv` the 210
per-word cells; `observations.json` the definition, population, seeds and input hashes. The plan
is [PLAN.md](PLAN.md); the module is
`leansignal/analysis/failure_same_word.py` (`run`, `check`, `self-test`).

```
python3 -m leansignal.analysis.failure_same_word self-test
python3 -m leansignal.analysis.failure_same_word run --record experiments/386i-same-word
python3 -m leansignal.analysis.failure_same_word check --record experiments/386i-same-word
```

`check` re-runs the read into a temporary folder and requires all four files byte for byte.

## Compute

CPU only on a login node: one full read 116 s wall, 93 s user, 24 s system, 418 MB peak; a
`check` re-run repeats it. Outputs 78 KB (61.7 KB table, 15.2 KB word table, 1.5 KB JSON); the
input table stays outside Git. No GPU, Lean verification, generation, model or API call and are recorded as unavailable, not zero.
