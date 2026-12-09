Confirmed on miniF2F-test (sealed, every model fitted on valid, rules frozen before any test outcome): with Goedel-Prover-V2-8B and 16 samples per theorem, neither frozen primary says which attempt fails (within-theorem AUROC: DeepConf 0.472, 90% 0.419-0.526; probe 0.465, 0.425-0.503; 77 mixed theorems), yet the prompt-only state separates never-solved theorems from the rest (0.920, 95% 0.881-0.952) beyond length and source (+0.091) and beyond the strong statement reader `STE:cv` (+0.061, 0.011 to 0.113). The base model Qwen3-8B reads the same prompt about as well (prover minus base +0.007, −0.024 to 0.039: not resolved). The declared allocation secondary holds at 10% of the budget.

# 051: confirmatory miniF2F-test analysis of the dissociation

 (run) and 051 (plan). Status:
**done**. Record: [plan](PLAN.md) (frozen, amended), dev log,
[output](test.json), dry runs (insample,
holdout), [power](power.json).

## Question

Does the dissociation found on miniF2F-valid hold on the sealed test split?
Within theorems, the question is whether there is no useful signal (C4 as an
equivalence). Between theorems, it is whether there is a strong
prompt-only signal beyond the statement (B1-B3, with B4 against the base
model). The declared secondary asks whether allocation below one draw per
theorem beats round-robin (A1) and failed-draw lengths (A2). Motivation:
[025](../025-internal-signals/README.md),
[045](../045-allocation-kill-test/README.md),
[053](../053-dissociation-valid/README.md) and
[086](../086-base-control/README.md), all development work on valid.

## What was done

Steps 1-3 ran before this one. Generation came first, then 036's screen,
with its loop-rate failure decided by amendments 4-5:
keep the original bank). Then every sample was verified under the 016
policy, and `prefill-v1` features were extracted. Step 4 then ran
**once**, unchanged:
`dissociation_test.py analyze` with the pinned encoder, freeze, exclusion
list and base states (the exact command is in the
[plan](PLAN.md#order-of-operations); paths are in the dev log).
The self-test passed first. `check_freeze` passed. No test
number was read before the run.

- Machine: login-2, user systemd unit, study container, 4 CPU threads.
- Cost: 1:38 wall, 76 s CPU, 3.8 GB peak RSS. No GPU, Lean or API.
  The upstream cost (generation, the engine
  check, 2.30 H200-h of check and prefill, 12.6 Lean CPU-h) is in the dev
  log entries.

## Results (all frozen rules)

Bank: 244 x 16, pass@16 0.816. 45 never solved, 123 mixed, 76 always.

| Rule | Result | Verdict |
| --- | --- | --- |
| C4 null (both upper 90% bounds < 0.60) | DeepConf 0.472 (0.419-0.526), probe 0.465 (0.425-0.503) | **holds**; stronger two-sided null holds too; C4 not supported |
| B1 prompt AUROC lower bound > 0.75 | 0.920 (0.881-0.952) | **holds** |
| B2 prompt minus S > 0 | +0.091 (0.032 to 0.157) | **holds** |
| B3 prompt minus `STE:cv` > 0 | +0.061 (0.011 to 0.113) | **holds** |
| Dissociation (C4 null and B1) | | **confirmed** |
| B4 prompt minus base (declared secondary) | +0.007 (−0.024 to 0.039); base 0.912 | **not resolved** |
| A1 M1 minus U at 10% (declared secondary) | +37.5 (20.4 to 55.2) | **holds** |
| A2 M1 minus S+L at 10% | +14.3 (3.5 to 21.6) | **holds** |
| Within families, prompt minus `STE:cv` (reported) | +0.085 (−0.008 to 0.191) | not a gate |
| Unlisted 160 (amendment 2) | null holds; B1, B2, B3 hold (+0.078, 0.008 to 0.151); B4 not resolved | as the headline |

Reported, not tested: at 20% of the budget, M1 beats U by +6.1 (1.2 to
12.5) but not S+L (−1.1). At 30%, it beats neither. The oracle's headroom
over U is +26.6 at 20%, about twice valid's.

## Interpretation

The dissociation transfers from valid to test, with models fitted on valid
only. The within-theorem test is better powered on test (77 mixed theorems
at risk against valid's 49), and both primaries sit inside the ±0.10
margin. The between-theorem signal clears every bar in its sequence. That
includes B3, which had power of only 0.63, and B3 also holds on the 160
theorems without public solutions. So the margin over statement readers
is not an artefact of memorised public proofs in miniCTX's count.

B4 narrows what that margin means. The base model's state on the same
prompt is as good as the prover's (0.912 against 0.920). Under the frozen
reading, the paper says the base model reads most of the difficulty, and
it does not claim the prover's "self-knowledge" beyond that. The edge over
TF-IDF and MiniLM is an 8B LM's reading of the prompt (base minus `STE:cv`
+0.054, 0.010 to 0.102), not something prover training added
measurably. The post hoc valid hint that prover training helps on unlisted
theorems (+0.057) did not replicate (+0.009).

The allocation secondary holds at 10%: below one draw per theorem, the
prompt signal solves about 38 more theorems than round-robin and 14 more
than failed-draw lengths. This is a declared secondary whose budget was
chosen after valid's curves were seen. At 20% or more the gain over S+L
disappears. That is consistent with valid's kill test at those budgets,
although U is beaten at 20% on test (+6.1, 1.2 to 12.5), a reported row.

**Does not show.** One prover, one benchmark distribution. Valid-trained
models are held fixed (fit uncertainty is not in the intervals). Other
signals, prefixes and nonlinear probes are not covered by the equivalence
claim. The percentile bootstrap is slightly liberal at the margin
(0.06-0.07 against a nominal 0.05). Goedel's exposure to miniF2F-test
statements is unknown.

## Next

- A second prover (054) would test generality. Its sealed test bank
  could rerun this frozen analysis unchanged.
- Valid's 20% allocation KILL and test's reported +6.1 over U at 20%
  differ. Test has twice the oracle headroom. It is worth one sentence,
  not a new test on this split.
