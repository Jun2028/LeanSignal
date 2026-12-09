# 358: does a free statement-text order already get what the hidden-state score gets?

**On the deployed eight-sample unit a reader fitted from the statement's own text — no model-internal
signal, no test label — solves 211 of 488 against 148.6 for the plain loop (+62.41, 95% +47.65 to
+70.91), 87.4% of the +71.41 allocation gain. The learned hidden-state score adds +9.00 solved over
it (+1.00 to +22.00, pooled; +6, +1 to +14, Goedel; +3, -3 to +10, DeepSeek).** So most of the
deployed allocation gain is free statement text, and the model-internal read's unique part is
small — resolved at the pooled level just above zero, unresolved on one of the two banks, and below
the study's own 80% smallest detectable effect (15.09).

Pre-registered in [PLAN.md](PLAN.md) and frozen before any `STMT` policy number was computed
([freeze.json](freeze.json)); the module is `leansignal/analysis/eight_statement.py`. This is a
**descriptive control** on banks 355/356 already opened: no new sealed confirmation, and no
number here moves a frozen claim. The gate passed: the replayed `RR`, `LEN` and `RANK` cells
reproduce 356's solved counts at every budget within `1e-9`, and the pooled `RANK - RR` point and
95% interval equal 356's exactly (60.75875, 79.802125).

## Question

356 measured the deployed allocation gain (+71.41 solved of 488 at 122 checks per bank) against a
free prompt-**length** order: length gets +46.41 (65.0%) and the learned prompt-state score adds
+25.00 (+14.00 to +38.00). Length is the crudest free pre-generation observable. The project's
stronger free statement baselines are fitted from the statement's text on the valid split (AUROC
0.828/0.810 for length+source; 0.859/0.850 for the pinned TF-IDF+encoder STE reader). The
hidden-state's margin over the statement-only reader is +0.061/+0.083 in AUROC, but its **policy**
value over a statement-text order had never been measured. If a free statement reader captures most
of the +25, the deployed allocation gain is a statement-text effect, not a model-internal one.

## What ran

- **Population and unit.** 355/356's exactly, through 356's loader: Goedel-ProVer-V2-8B and
  DeepSeek-ProVer-V2-7B sealed miniF2F-test banks, 244 theorems each, the first eight generations,
  the first attempt (sample id 0), one check per theorem, 122 checks per bank at `b = 0.5`.
- **Policies.** `RR`, `LEN`, `RANK` are 356's exact policies and orders; **`STMT`** is the one
  addition: an L2 logistic (Newton, `l2 = 1.0`, intercept unpenalised) on the valid split's pass
  rate `s/16`, features = unigram+bigram TF-IDF of the Lean statement tokens (`min_df = 2`,
  sublinear tf, smooth idf, L2 rows; vocabulary 2,348 tokens, identical to 051's pinned statement
  model), `log(prompt_chars)`, and source-family dummies; blocks centred on the valid means, dense
  columns standardised, each block scaled to unit total variance (053's `prep` rule, no encoder
  embedding). The test theorems are ordered by **descending predicted pass rate**. No test label
  enters the fit; the vocabulary and the logistic are fitted on the 244 valid theorems only.
- **Reader strength (reported, not gated).** Never-vs-solvable AUROC on the sealed bank: **0.8682**
  (Goedel) and **0.8465** (DeepSeek), against the published statement baselines 0.828/0.810
  (length+source) and 0.859/0.850 (STE). The reader is as strong as the project's best pinned
  statement baseline, so the contrast is against a credible free reader, not a straw one.
- **Intervals.** 355/356's exact theorem/statement-clustered paired bootstrap (2,000 replicates,
  one shared draw of the 244 unique statements, same seed), so the draws are shared with 356.

## Result

Solved theorems (checks in parentheses), `b = 0.5` primary:

| bank | `RR` (122) | `LEN` (122) | `STMT` (122) | `RANK` (122) |
| --- | ---: | ---: | ---: | ---: |
| Goedel miniF2F-test | 77.89 | 99 | 106 | 112 |
| DeepSeek miniF2F-test | 70.71 | 96 | 105 | 108 |
| **pooled (488 rows)** | **148.60** | **195** | **211** | **220** |

Contrasts (solved theorems, 95% interval):

| contrast | pooled | Goedel | DeepSeek | reading |
| --- | ---: | ---: | ---: | --- |
| `STMT - RR` | **+62.41 (+47.65, +70.91)** | +28.11 (+19.78, +33.17) | +34.30 (+25.97, +39.50) | the free statement reader's gain |
| `STMT - LEN` | **+16.00 (+4.98, +25.00)** | +7 (+1, +12) | +9 (+2, +15) | text adds over length, both banks |
| `RANK - STMT` | **+9.00 (+1.00, +22.00)** | +6 (+1, +14) | +3 (-3, +10) | what the hidden state adds over text |
| `RANK - RR` | **+71.41 (+60.76, +79.80)** | +34.11 (+27.66, +39.85) | +37.30 (+30.58, +42.36) | the deployed allocation gain (gate) |

`STMT` captures **87.4%** of the deployed allocation gain (62.41/71.41; ratio of the two point
estimates, no separate interval); `LEN` captures 65.0% (356). The learned hidden-state score's
unique part falls from +25.00 over length to +9.00 over statement text. That +9 is resolved at the
pooled level (lower bound +1) but its 80% smallest detectable effect is 15.09, so the observed
margin is below the study's own power bar, and the DeepSeek per-bank interval crosses zero.

The `b` sweep (pooled) keeps the ordering: `RANK - STMT` is -1 (-4, +3) at b = 0.1, +4 (+1, +10) at
0.25, **+9 (+1, +22)** at 0.5, +12 (+2, +22) at 0.75. The hidden state's unique part grows with the
budget, as it did against length.

## Reading

- **At the deployed size the allocation gain is mostly free statement text.** A reader that sees
  only the statement's words — fitted on the development bank, the same labels the hidden-state
  score uses — captures 87.4% of it. The model-internal read is worth the remaining +9, and that
  margin is small, one-bank, and below the study's power bar.
- **Text beats length, and the hidden state beats text at the ranking level.** `STMT` adds +16 over
  `LEN` (both banks resolved), and 051/107's AUROC margins (+0.061/+0.083 over the statement
  reader) are the same ordering of strength. What the policy read adds is that most of the *policy*
  value of even that better ranking is already in the free text reader: the policy gain lives in
  the head of the bank, where several orderings agree.
- **What it does not say.** The hidden state is not null: +9 with a lower bound above zero, +6
  resolved on Goedel, and the AUROC margins are resolved. It says the deployed allocation's
  model-internal part is small relative to the free statement text, not that the signal is absent.
  A better free reader (the pinned STE with the encoder, or a stronger text model) would shrink the
  estimate further, not grow it; the reader here is already as strong as the pinned one on AUROC.

## Honest scope

- **Descriptive, not confirmed.** Both banks were read before this control; no number is a new
  sealed confirmation. The reader is fitted on valid labels only; no test label enters the fit.
- **One new policy, one declared reader.** `STMT` is the only addition; `l2 = 1.0`, `min_df = 2` and
  the block rule are declared in the PLAN, not tuned. The `b` sweep is reported, not selected on.
- **A stronger free reader would weaken the hidden-state claim further.** The encoder STE reader
  (053) is the project's pinned statement baseline; this record's TF-IDF reader matches its AUROC
  without the encoder, so the +9 should be read as an upper bound on the hidden state's policy value
  over free statement text, not a lower bound.
- **Checks only.** Generation and Lean-CPU prices are 341/346's; this record prices nothing beyond
  the check count.

## Files

- Module: `leansignal/analysis/eight_statement.py` (self-test registered in `tests/test_self_tests.py`).
- [PLAN.md](PLAN.md): the pre-registration; [freeze.json](freeze.json): module, plan, helpers, the
  356 read and the bank manifests; [analysis.json](analysis.json): the read (solved tables,
  contrasts with MDEs, per-bank intervals, the reader's AUROC and the gate records).
- dev_log.md: the runs, including the pass-rate scaling bug and the bootstrap order
  bug found in the first two passes.

## Compute

CPU only; no GPU, Lean, API, generation or model call; model input/output tokens: none used. Two
pilot runs to check the pipeline (the pass-rate-bug pass printed no policy number; the corrected
one printed the reader's AUROC only) and one failed first analysis (a bootstrap sort-direction bug;
no number is read from it). The pilots and the failed pass were not individually timed; they ran
with the banks warm and returned within minutes. The committed read: **44.1 s wall, 42.3 s CPU,
228 MB peak RSS**, one core, on the gpu-login login node. Storage: `analysis.json` 12 kB, `freeze.json` 2 kB in Git; the sealed
banks are read in place and not copied.
