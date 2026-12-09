# 348: correction — the length-policy numbers are keep-longest, not keep-shortest

**The sealed attempt-shape records report solved counts for the wrong policy direction, and the
submission's spoken caution repeats the error.** `attempt_shape.policy()` keeps the attempt with the
**maximum raw `body` value**, i.e. the **longest** proof, while `auroc()` flips the sign for `body`
(so its AUROC reads *shorter* proofs as better). The records 340, 344, 342 and 338 and issue
 call the resulting numbers "keeping the shortest": **55** of 121 and **31** of 85 are what
keeping the **longest** solves. Recomputed here on all four banks: keeping the shortest solves **69**
of 121 (-3.8 pp, 95% -11.0 to +3.3) and **42** of 85 (-2.8 pp, -12.2 to +6.4) — below the uniform
reference, but not resolved, not the -15/-16 pp the "shortest" label implied.

This is post hoc and descriptive. Every bank has been read; no frozen verdict of 340/344 changes;
the stored `analysis.json` numbers are correct for what the code computes, and only their label was
wrong.

## What ran

[body_policy_check.py](body_policy_check.py) loads the four banks that carry the `body` secondary
through their own frozen loaders (`attempt_shape` for the miniF2F banks, `attempt_shape_lw` for Lean
Workbook, `attempt_shape_pn` for ProofNet#), computes the `body` AUROC with the module's sign
convention, and runs the keep-max and keep-min policies per theorem with the same theorem-clustered
bootstrap (4,000 replicates, seed 348). Output: [body-policy-check.json](body-policy-check.json).

## Result

`body` AUROC is oriented so that a value above 0.5 means shorter proofs pass more often; `gain` is
the mean per-theorem solved-rate difference from the theorem's own pass rate.

| bank | mixed | body AUROC (95%) | keep **longest**: solved / expected (gain; 95%) | keep **shortest**: solved / expected (gain; 95%) |
| --- | ---: | --- | --- | --- |
| Goedel miniF2F-test | 121 | 0.577 (0.528-0.625) | 55 / 73.5 (-15.3 pp; -23.6 to -7.2) | 69 / 73.5 (-3.8 pp; -11.0 to +3.3) |
| DeepSeek miniF2F-test | 94 | 0.562 (0.512-0.612) | 40 / 57.0 (-18.1 pp; -27.0 to -8.8) | 52 / 57.0 (-5.3 pp; -12.2 to +1.5) |
| Lean Workbook-test | 85 | 0.569 (0.500-0.639) | 31 / 44.3 (-15.7 pp; -25.5 to -5.6) | 42 / 44.3 (-2.8 pp; -12.2 to +6.4) |
| ProofNet#-test | 26 | 0.636 (0.530-0.742) | 8 / 11.5 (-13.6 pp; -26.4 to -0.8) | 13 / 11.5 (+5.7 pp; -10.8 to +22.3) |

## What changes

- **The prose, not the data.** In 340 and 344 and in 338's synthesis, "keeping the shortest solves
  55/121" and "31/85" become "keeping the longest solves 55/121 (and the shortest 69/121)"; 342's
  parenthetical, the paper's talk and claims map, and the open-questions list are corrected the same way.
- **The lesson is weaker and more accurate.** The old sentence — "a ranking can beat chance and still
  be harmful to act on" — used the wrong-direction policy as its proof. The corrected reading is:
  keeping the **longest** proof is decisively harmful on every bank; keeping the **shortest**, the
  direction the AUROC points to, is mildly below uniform and unresolved (three banks), slightly
  positive and unresolved on ProofNet#. So the length ranking does not turn into a resolved decision
  gain at either extreme, but "acting on length is harmful" is not supported for the direction the
  signal points to. 165's 0.562 and 130's 0.585 remain the measured rankings; nothing about `text5`
  or the pool signal moves.
- **Why the code stays.** Changing `policy()` to honour the negative-length sign would change the
  module hash pinned by 340's, 344's and 347's freezes. The honest fix is the prose plus this
  record; a future read that needs a signed policy should pass the sign explicitly, not silently.

## What it cannot say

- Not a new measurement of length: it re-reads the same saved attempts and verdicts.
- Not a powered test of "keep the shortest": the four intervals all include zero except the
  keep-longest ones, which are clearly negative.
- The number of mixed theorems is the same as each record's; the ProofNet# row is the unsealed bank
  of 347 and carries that caveat.

## Compute

CPU only; no GPU, Lean, API, generation or model call. One script run: 55 s wall, 81 CPU-s on a login
node. Storage: `body-policy-check.json` (2 KB) and this record.
