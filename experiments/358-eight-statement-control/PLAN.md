# 358: does a free statement-text order already get what the hidden-state score gets?

Frozen before any `STMT` policy number is computed. Module
`leansignal/analysis/eight_statement.py`. One read, no subgroup, no re-read, no tuning.

## Question

The submission's central positive policy sentence is the deployed eight-sample read (355/356):
at 122 Lean checks per bank the plain loop solves 148.60 of 488 theorems, the allocation by the
pre-attempt hidden-state score 220.00, and a free prompt-**length** order already gets 195.00
(+46.41 of the +71.41 gain, 65.0%), leaving the learned score **+25.00** (+14.00 to +38.00).

Length is the crudest free pre-generation observable. The project's stronger free statement
baselines are fitted on the valid split from the statement's text: a length+source logistic
(AUROC 0.828/0.810 on sealed test) and the pinned TF-IDF+encoder STE reader (0.859/0.850). The
hidden state's margin over the statement-only reader is +0.061/+0.083 in AUROC (A1), but its
**policy** value over a statement-text order has never been measured. If a free statement reader
captures most of the +25, the deployed allocation gain is a statement-text effect, not a
model-internal one.

**Question.** On 355's exact population and unit, how much of the allocation gain does a free
statement-text order get, and what does the learned prompt-state score add over it?

## Design (frozen)

- **Population and unit.** 355/356's exactly, through 356's loader: Goedel-ProVer-V2-8B and
  DeepSeek-ProVer-V2-7B sealed miniF2F-test banks, 244 theorems each, the first eight generations,
  the first attempt (sample id 0), one check per theorem, `B = round(b*n)`, `b in {0.1, 0.25, 0.5,
  0.75, 1.0}`, primary **b = 0.5** (122 checks per bank). The bootstrap is 355/356's exact
  statement-clustered construction and seed, so the draws are shared.
- **Policies.** `RR` (`356`'s 200 seeded orders), `LEN` (`356`'s ascending prompt length),
  `RANK` (`356`'s descending 268 transfer score), and **`STMT`** (the one addition):
  - Reader, fitted on the prover's **valid** split only, no test label: L2-penalised logistic
    regression (Newton/IRLS, `l2 = 1.0`, intercept unpenalised) on the theorem's pass rate `s/16`.
  - Features: (i) unigram+bigram TF-IDF of the Lean statement tokens — `dissociation.lean_tokens`
    over `dissociation.statement_text` of the prompt's Lean block, sublinear tf, smooth idf, L2
    rows, `min_df = 2`, vocabulary fitted on the valid statements; (ii) `log(prompt_chars)`;
    (iii) source-family dummies (`early_abort.FAMILIES`). Blocks are centred on the valid means,
    dense columns standardised, and each block scaled to unit total variance — 053's `prep` rule,
    **without** the encoder embedding.
  - Order: descending predicted pass rate. No C grid, no inner CV: `l2 = 1.0` is declared here.
- **Estimands.** `STMT - RR` (what the free statement reader buys), `STMT - LEN` (what text adds
  over length), `RANK - STMT` (what the hidden-state score adds over the free text reader),
  `RANK - RR` (the deployed gain, a reproduction).
- **Gate (refuses the read).** For each bank, the replayed `RR`, `LEN` and `RANK` solved counts at
  every budget must equal 356's `analysis.json` `banks/*/solved` within `1e-9`; and the pooled
  `RANK - RR` point and 95% interval at b = 0.5 must equal 356's `contrasts.RANK_minus_RR["0.5"]`.
  A mismatch means the population, flags, orders or bootstrap differ from 356 and no `STMT` number
  is written.
- **Reader strength, reported not gated.** The reader's never-vs-solvable AUROC on the sealed bank
  is reported beside the policy read and compared with the published statement baselines
  (0.828/0.810 length+source; 0.859/0.850 STE). It is a strength check, not a decision rule: a
  weaker reader gives the hidden state a larger, not a smaller, unique part, so it is stated.
- **Reading rule.** `RANK - STMT` is the number of interest: it is what the model-internal read
  adds over a free statement-text order at the unit the submission quotes. If its interval excludes
  zero, the hidden-state policy claim survives a stronger free baseline; if it includes zero, the
  +25 over length is not evidence of a model-internal policy signal beyond statement text at this
  size, and that is stated as the tested cell's result at its MDE, not as the direction being dead.

## Status of the data

Descriptive control on already-read sealed banks (355/356/268/291). No number here is a new
sealed confirmation, and the paper says "descriptive" wherever it uses one. The reader is fitted on
valid labels only; no test label enters the fit.

## Prediction (tested, not assumed)

`STMT` is expected between `LEN` and `RANK`: the published statement readers rank harder theorems
better than length (0.828/0.810 vs 0.859/0.850) but worse than the hidden state, and the policy
gain is concentrated in the bank's head. So `STMT - LEN > 0` and `RANK - STMT` smaller than the
+25 over length; whether it stays resolved is the open quantity.
