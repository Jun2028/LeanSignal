# 361: does the prover's hidden state mark the step Lean rejects?

**Result (the frozen verdict CONFIRMS a step signal, but so thin it is level with length; the honest reading is a thin, length-confounded correlate, not a locator): hidden-state pre-step read on the first-printed population, pooled AUROC 0.612 (0.584-0.642), level with attempt length alone (0.611)**; Goedel 0.592 (0.55-0.633, below its length-only 0.634), DeepSeek 0.633 (0.593-0.671, above its length-only 0.587); the combined per-token baseline is 0.560.

**Direction check.** The projected failed-minus-sibling separation is positive in both
provers — Goedel 95.5 (51.4-139.2, 610 failures), DeepSeek 30.5 (23.0-38.4, 524) in the
fitted direction's units — the same projections the AUROC above ranks.

**Descriptive hard bank (ProofNet#-test).** AUROC 0.655 (0.574-0.735) over 153 failures / 254
plants, 25 theorems, with Goedel's miniF2F-valid direction applied without refitting.

**Length control (target lines matched within 10% of the failure's line length).** Goedel:
length-only 0.634, length-adjusted 0.570, matched 0.624 (0.549-0.697; 153 failures / 190
plants / 70 theorems). DeepSeek: length-only 0.587, length-adjusted 0.633, matched 0.627
(0.565-0.692; 160 / 183 / 65). The matched cells keep most of the pooled AUROC; the verdict
is unchanged.

**Margin, honestly.** The point clears its bar by 0.0028 (0.6124 against the 0.560 combined-token baseline plus 0.05); the pooled rank is level with attempt length alone (0.6124 against the equal-weight pooled length-only 0.6105), so the honest reading is a thin, length-confounded step correlate, not a usable locator. The verdict baseline is the pooled **combined-token** mean's point plus 0.05, as the plan and code use; under the logprob-baseline wording in the frozen module's docstring, the point would NOT clear 0.6178 and the verdict would read TRACE.

Population: 1134 test failures / 2009 plants, 773 dev failures / 1349 plants; freeze `e928073c`; corrected extraction PBS `XXXXXX`. The first read was invalid (plant positions overwritten, [AMENDMENT.md](AMENDMENT.md)); the printed-aligned population replaces the withdrawn earliest-position one (Amendment 2).
This is the hidden-state counterpart of [359](../359-error-localisation/README.md), which found that the model's per-token *probabilities* carry a +0.132 band-percentile mark of where Lean refuses a proof (above its 0.10 bar on the first-printed alignment).

- **Question.** At the last token before the line Lean rejects, does the prover's hidden
  state separate that step from the same relative position of the same theorem's passing
  attempt, beyond the per-token probabilities? This is the "signal from the model's
  parameters" cell: 025/051/107/130 trained probes on
  prefix or end states to rank *attempts*, and 359 read the failing token's *probability*;
  none reads the state in which the model chooses the failing tactic.
- **Design.** `delta = h[target] - h[first generated token]` at four layers; a direction
  fitted on each prover's **valid** bank (difference of means, failed minus matched
  sibling); one read on each prover's **sealed test** bank. Primary: pooled AUROC of the
  projected delta separating failed targets from matched passing siblings at the same
  relative position (±2%, line-boundary to line-boundary), theorem-clustered bootstrap. The
  pre-declared baseline is the same construction on the saved `logprob`, `entropy`,
  `top20_mean_logprob` and `mass_above` arrays: the state is only a new signal if it beats
  that baseline. Full pre-registration, population, verdict rule and power:
  [PLAN.md](PLAN.md).
- **Population.** 773 matched failures / 1,349 sibling plants on the valid banks
  (development); 1,134 / 2,009 over 211 theorems on the miniF2F sealed test banks; and a
  **descriptive third bank** (ProofNet#-test, Goedel, 153 / 254 over 25 theorems) for the
  question of whether the problems were too easy. The third bank carries no
  verdict: the Goedel direction fitted on miniF2F valid is applied without refitting.
  The target is the token that predicts the line's first token (the boundary 386 and the
  386b attention query call `dec`), taken from the map's own alignment. The population is
  rebuilt on the first-printed error line (2,060 failures / 3,612 plants / 2,849 unique
  attempts; see [AMENDMENT.md](AMENDMENT.md), Amendments 2-3), the population the 386b
  attention read uses (its frozen pairs predate the two extra rows).
- **Position and length.** Relative position is matched by design (AUROC of relative
  position for failed vs sibling on the printed population: 0.483 Goedel, 0.481 DeepSeek);
  token length is not, so the
  corrected read reports a length-matched subsample beside the primary ([length_control.py](length_control.py)).
  A localisation claim would also have to beat a position/length rule, not only chance
  ([RELATED_WORK.md](../../docs/related-work.md), hidden-state section).
- **Scope.** The contrast is between a failed attempt's step and a passing attempt's step.
  It does not show that the state locates the first error *within its own attempt*, which is
  what a repair loop would act on; that read is separate. A null bounds the tested readout
  at two 7-8B provers on miniF2F and does not rule out step signals that see Lean's goal
  state (the model never sees it here), larger models, or a higher-capacity readout.
- **Errata (verifier, 2026-11-26).** The frozen verdict uses the pooled
  combined-token baseline (0.560); the module docstring names the logprob
  baseline, and against that baseline the read would be TRACE. The plan's
  layer/width line is superseded by the arrays (DeepSeek runs 8/15/23/30 at
  width 4,096, Goedel 9/18/27/36 at 4,096), and its population table
  (1,022/1,812) by Amendment 2's landed population. The length control was
  added before the corrected read and changes no verdict. "Same sibling set"
  means the same sibling samples, with 114 sibling targets line-shifted, all
  satisfying the frozen rule.
- **Module.** `leansignal/features/error_states.py` (`pairs`, `extract`, `freeze`, `analyse`,
  `self-test`). Run folders outside Git: printed pairs at
  `work/leansignal-361/data-printed`, printed features at
  `work/leansignal-361/features-printed` (freeze `freeze-printed.json`);
  the invalid first features stay at `work/leansignal-361/features` and are
  not read again. Stored arrays are (1+n_targets, 4, 4096)-wide and every DeepSeek file
  carries layers [8,15,23,30]; the plan's 8/15/22/30 and widths 4,096/3,584 are errata
  from the extractor's rounding and no number depends on them.

## Compute

- Population build: CPU only, minutes; no GPU, Lean verifier, generation or API call.
- First extraction (invalid, not read again): PBS `XXXXXX`, A40, 1 h 04 m, free queue,
  0.6 GB outside Git.
- Corrected extraction: one prefill pass per sample with the union of its targets, 2,849
  samples (2,060 failed attempts, 789 passing siblings), 1 GPU-cluster A40, free queue, 1.5 h
  requested, storage about 0.7 GB outside Git, on the printed pairs
  (`data-printed`, `freeze-printed.json`); PBS `XXXXXX`; the finish
  unit (`ls361-printed-finish`) ran the frozen analyse and length control as it landed.
  No new generation and no Lean verification: every attempt is read from its saved tokens.
- Analysis: CPU only, minutes (the frozen read plus the length control); no model call.
- The generation that produced
  the attempts is priced in the records that made them (054, 051, 107).
