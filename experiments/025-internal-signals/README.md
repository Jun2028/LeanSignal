Did not help on miniF2F-valid: with Goedel-Prover-V2-8B, 16 samples per theorem and the frozen 4,096-token prefix, neither DeepConf's lowest-window confidence (within-theorem AUROC 0.459, Bonferroni lower bound 0.380) nor the theorem-centred layer-27 hidden-state probe (0.490, lower bound 0.408) says which attempt of a theorem fails (C4 not supported). Neither beats the other or the text + Lean baseline (C5 not supported), and no secondary survives the permutation max-test. These signals rank theorems by difficulty (pooled AUROC up to 0.86), not attempts.

# 025: model-internal signals, within-theorem decision rule

Record 025 (plan and full-bank run). Status: **done on miniF2F-valid**; the hard bank
is open. Record: [plan](PLAN.md) (frozen 2026-11-13 before any feature
existed), dev log, [full-bank output](clean-valid.json),
[floor and power](simulation-clean-valid.json).

## Question

Do token confidence and hidden-state probes on the first `p` output tokens
say which attempt of a theorem fails, not only which theorem is hard, and do
they beat text and Lean-structure features (paper claims C4 and C5)?
Motivation: 006 found that text and Lean-structure prefix features rank
theorems by difficulty, not attempts ([006](../006-early-abort/README.md)).

## What was done

`scripts/internal_signals.py analyze`, unchanged since the plan froze it
(apart from a reporting-only tally in `early_abort.load_bank`), ran once on
the clean valid bank `002-rollouts-v2-20261114` (244 theorems x 16, labels
under the frozen 016 verifier policy) with the `prefill-v1` features of
`002-features-v2-20261114` ([007](../007-prefill-features/README.md), job
XXXXXX). Inputs, hashes and the deviations from the plan's paths were
committed before the join. The consistency gate passed (nucleus
log-probability |difference| median 5e-13, mean 0.0046 nats, 1 of 20,026
tokens outside the nucleus). The `--recheck` label sensitivity was not run:
the clean bank has no `timeout` verdict to replace.

Command, machine and cost: see the dev log. login-2, CPU
only, 9:05 wall, 886 s CPU, 2.4 GB peak; no GPU, Lean or API in the
analysis. Feature extraction used 25:25 of one allocated H200 (plus 1:43 of
a crashed attempt), recorded in 007.

## Result

At `p = 4,096`, `any_failure`: 1,174 samples at risk, 293 successes, 49 mixed
theorems.

| Signal | within AUROC (95%) | Bonferroni lower | pooled AUROC | verdict |
| --- | --- | ---: | ---: | --- |
| DeepConf lowest group | 0.459 (0.388-0.530) | 0.380 | 0.667 | not supported |
| demeaned probe, layer 27 | 0.490 (0.420-0.564) | 0.408 | 0.481 | not supported |
| text + Lean (006) | 0.548 (0.471-0.623) | - | 0.694 | comparator |

- C4 **not supported**. The rule has power 1.00 at within-theorem AUROC 0.70
  for this many mixed theorems, so this is a null, not an underpowered test.
  There was no practical floor on this bank in any case (perfect aborter saves
  8%).
- C5 **not supported**: probe minus DeepConf +0.031 (-0.073 to 0.142), probe
  minus text + Lean -0.058 (-0.148 to 0.040).
- Secondaries: smallest permutation-adjusted p 0.79 (confidence, 36 tests)
  and 0.75 (probes, 48 tests).
- Replay at 4,096 against the best length cap: every scored or relative
  policy saves between -3% and +0.3%; the theorem-level fallback 1-4%,
  in-sample and with no null measured.
- Exploratory: confidence carries a weak within-theorem trace of running into
  the 40K cap (0.59 at 512 tokens, lower bound 0.52, 38 mixed theorems); that
  is the 2% of samples that truncate, not the Lean verdict.

## Interpretation

On miniF2F-valid, the model's own confidence and its linear hidden-state
geometry at 512-8,192 tokens know how hard the theorem is, but not which of
its attempts will pass Lean. This matches 006's text features and leaves bet
2 without a positive result on this bank. It does not show that no signal
exists: one prover, one easy benchmark (pass@16 0.83, only 49 theorems
mixed among long attempts), linear probes at six fixed positions, and 16
samples per theorem. Long successes are rare here (34 at 8,192), so the
later prefixes are thin.

## Next

- Run the same frozen command, unchanged, on the hard bank (ProofNet# valid,
  038) once it is generated, verified and extracted; simulate its floor first.
  That is the remaining test of C4 and C5.
- The difficulty signal is strong (pooled 0.86 at 512 tokens) and could
  serve allocation across theorems; the prompt-only version is
  `prompt_last`, already extracted and not analysed.
- If C4 is null on the hard bank too, the honest paper is a careful negative:
  confidence-based early stopping (DeepConf) does not transfer to
  within-theorem selection in formal proving at this scale.
