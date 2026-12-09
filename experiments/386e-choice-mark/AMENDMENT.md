# 386e AMENDMENT: the word/argument split on the first-printed line

**2026-11-26 21:40 SGT.** The record split the aligned line Lean names into its first word (the
tactic chosen) and the tokens spelling out that word's arguments, on the withdrawn
earliest-position alignment: population 1,819 failures, class from the smallest
`(line, column)` header, word and rest from the line that header pinned. 379 corrected the
picker to the first **printed** header and rebuilt the map: 1,969 failures, 3,579 plants,
423 lines moved, 150 enter, none lost. The 364 rows that leave `unsolved-goals` for
`tactic-failed` now align at the refused body tactic
rather than the declaration-pinned summary, so the line being split, its class and its
population all change. This amendment re-derives the split on the corrected pairs and token
table; the class convention follows the table's own map (earliest position for the withdrawn
table, first printed for the corrected one). Every guard is kept: table sha256, pairs canonical
digest, pinned population, every line row's `token_index == target_token + 1 + offset`, every
line text equal to the raw block's rank-th line on all 5,548 role instances, and the line
window reproducing 386c's class cells (the corrected read anchors on the `printed`
convention; the three-signal anchor skips only the fourth signal, `mass_above`, and cells
386c cannot carry).

## Old -> corrected, headline cells

`logprob` gaps in nats, paired failure-minus-plants; banks Goedel valid / Goedel sealed /
DeepSeek valid / DeepSeek sealed. `word − rest` is the within-instance difference.

| cell | withdrawn | corrected |
| --- | ---: | ---: |
| `tactic-failed` failures | 162 / 268 / 169 / 214 | 231 / 393 / 257 / 353 |
| line gap | -0.146 / -0.109 / -0.102 / -0.055 | -0.134 / -0.101 / -0.096 / -0.095 |
| **first word** | **-0.372 / -0.252 / -0.298 / -0.187** | **-0.248 / -0.203 / -0.226 / -0.183** |
| rest of the line | -0.026 / -0.044 / -0.004 / -0.027 | -0.045 / -0.050 / -0.023 / -0.047 |
| word minus rest | -0.346 / -0.208 / -0.294 / -0.160 | -0.203 / -0.153 / -0.203 / -0.137 |
| entropy, word | +0.31 / +0.19 / +0.28 / +0.11 | +0.217 / +0.154 / +0.208 / +0.107 |
| `logprob_norm`, word | -0.360 / -0.260 / -0.274 / -0.236 | -0.264 / -0.228 / -0.223 / -0.218 |
| `unsolved-goals`, word | -0.003 / +0.059 / -0.010 / +0.034 | +0.006 / +0.007 / -0.020 / +0.025 |
| `unsolved-goals`, rest | +0.003 / +0.010 / +0.014 / +0.021 | +0.006 / -0.001 / +0.018 / +0.010 |

## Why the correction was needed

- **The split was taken on the wrong line for 364 rows.** Their old word was the `have ... :=
  by` opener's, their old rest the opener's arguments; the corrected line is the refused body
  tactic, whose first word is the refused tactic itself. The corrected word gap is 2-33%
  smaller in magnitude, as expected when the line stops being the declaration.
- **The word/rest contrast survives.** The word is 0.183-0.248 nats below the plant's word on
  all four banks and every interval excludes zero; the rest is -0.023 to -0.050 and, unlike the
  withdrawn read (3 of 4 intervals excluded zero), **all four** rest intervals now exclude
  zero. The word is still 4-10 times further per token from the sibling than the rest. The
  rarity control leaves the word gap at -0.218 to -0.264, slightly larger than the raw gap, so
  the word arm is not token rarity.
- **The family split sharpens.** `rw` (-0.35 to -0.72) and `omega` (-0.50 to -0.80) carry the
  mark almost entirely on the choice word, with their rest at plant level; `nlinarith` — now
  the largest refused family, 398 failures — is at plant level in *both* windows (word -0.015
  to -0.043, all intervals through zero) even though its line gap is small and negative; and
  `<;>` lines reverse the split (word +0.045 to +0.212, rest -0.074 to -0.183). The pooled
  word gap is still a mixture, and the "rebuilds the mark for `nlinarith`" reading is not
  supported: the line gap there is a composition effect, as before.
- **The unfinished-block class is still level in both windows** (word +0.006 / +0.007 / -0.020
  / +0.025; rest +0.006 / -0.001 / +0.018 / +0.010, every word interval through zero and the
  rest on three banks — DeepSeek valid is +0.018, 0.002 to 0.036), consistent with 386c and
  386d.

## Re-run

```bash
python3 -m leansignal.analysis.failure_choice_mark self-test
python3 -m leansignal.analysis.failure_choice_mark run \
  --table work/leansignal-386-printed/token-table.csv \
  --pairs work/leansignal-380/data/pairs.json \
  --record experiments/386e-choice-mark
python3 -m leansignal.analysis.failure_choice_mark check \
  --table work/leansignal-386-printed/token-table.csv \
  --pairs work/leansignal-380/data/pairs.json \
  --record experiments/386e-choice-mark
```

The old table and pairs, with the withdrawn 386c anchor, still reproduce the old
`choice-gap.csv` and `choice-words.csv` byte for byte; `observations.json` differs only in its
rewritten definition sentence.

## Compute

CPU only on the login node: one full read, 432 cells and 32 first-word cells, two
2,000-replicate bootstraps per cell family: 2 m 38 s wall, 1 m 41 s user, 9 s system. No GPU,
Lean, generation, model or API call.
