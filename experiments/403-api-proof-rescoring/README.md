# 403: an open prover reading API models' proofs

**Status: read (same assortment, Attempt row; earlier results recorded here).** Goedel-Prover-V2-8B's
word probabilities on proofs written by two API models separate passing from failing attempts
pooled over all attempts for some scores (AUC 0.66-0.71) but not within a theorem (mean AUC 0.46-0.53,
chance), the same split as on Goedel's own attempts. Every number is in
[analysis.json](analysis.json) and was recomputed from the per-attempt scores it cites.

## What was tested

Models used only through an API expose only their output. Can an open prover, reading that output,
tell which proofs pass Lean? Goedel-Prover-V2-8B teacher-forced 35,749 Lean proof attempts on
122 miniF2F theorems, written during earlier evolutionary proof searches by GPT-5.4 Mini (34,566
attempts, 211 passing) and DeepSeek V4 Flash (1,183 attempts, 11 passing), and read the
log-probability of every proof-body token. Five scores per attempt: the mean token, the minimum
token, the mean of the lowest 10% of tokens, the minimum 24-token window mean (stride 6), and the
mean of the last 256 tokens. Attempts containing `sorry` and evaluator-environment failures were
removed before scoring.

## Result

| score | pooled over all attempts, AUC | within a theorem, mean AUC (63 theorems with both labels) | theorems below 0.5 |
| --- | ---: | ---: | ---: |
| mean token | 0.341 | 0.508 | 29 |
| minimum token | 0.705 | 0.517 | 26 |
| lowest 10% of tokens | 0.342 | 0.460 | 31 |
| minimum window | 0.662 | 0.528 | 32 |
| last 256 tokens | 0.334 | 0.500 | 31 |

- **Pooled over all attempts**, the minimum-token and minimum-window scores separate (0.705, 0.662); the
  other three fall below 0.5, so their direction reverses. Which score was "best" was not fixed in
  advance: all five are reported.
- **Within a theorem**, every score is at chance (0.46-0.53), with about half the theorems
  below 0.5.
- **Acting on it hurts:** keeping only the top 10% of attempts by score within each theorem cuts
  theorems solved from 89% to 54-59%.

## Limits

- Attempts are successive edits from evolutionary searches: the 35,749 rows collapse to about
  15.7k distinct proof texts. On distinct texts the within-theorem AUCs are 0.46-0.54.
- Labels are the Lean results saved in the search traces; fresh Lean re-verification was not
  available on the host that scored them.
- Only 0.62% of attempts pass, while 89% of theorems are solved at least once.

## Compute

Original scoring: one Goedel-Prover-V2-8B endpoint, teacher forcing only (no generation); GPU
time not recorded. This record: CPU only, no GPU, generation, Lean or API call; per-attempt AUCs
recomputed locally in seconds.
