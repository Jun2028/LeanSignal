# Experiment records

Each folder is one experiment: `README.md` states the result in its first
lines, `PLAN.md` (when present) is the design fixed before the outcome was
read, and the small JSON/CSV files are the outputs the README quotes. Raw
generations, features and model weights are not in the repository.

The SHA-256 hashes stored in `freeze.json` (the frozen plan and scripts) and
in the records refer to the pre-release originals; paths, host names and
scheduler job ids were redacted for this release, so a redacted file no longer
matches its stored hash. Commit ids cited in the records refer to the private
development history and are not in this repository.

Records are grouped by the four decisions of a proof search that the talk
follows. The synthesis across all of them is
[338-signals-synthesis](338-signals-synthesis/README.md).

Terms used in the records: a **bank** is a fixed set of theorems with a fixed
number of attempts each; **valid** (development) banks were used to design a
rule, **sealed** (test) banks were read once after the rule was fixed; a
**sibling** is a passing attempt at the same theorem.

## Overview and audits

- [338-signals-synthesis](338-signals-synthesis/README.md): every signal tested, grouped by decision, with its result.
- [215-evidence](215-evidence/README.md): the reproducible number base behind the talk abstract.
- [122-reproduction-audit](122-reproduction-audit/README.md): independent reproduction of the sealed-test numbers and a code audit.
- [364-difficulty-audit](364-difficulty-audit/README.md): were the benchmarks too easy? Attempt lengths and hard-bank solve rates.
- [131-test-bank-audit](131-test-bank-audit/README.md): near-duplicates of miniF2F-test in public Lean corpora (172 of 244).

## Benchmarks, attempt banks and verification

- [005-valid-bank](005-valid-bank/README.md): first miniF2F-valid bank, discarded for generation corruption.
- [007-prefill-features](007-prefill-features/README.md): token probabilities and hidden states extracted for the clean miniF2F-valid bank.
- [009-hard-bank](009-hard-bank/README.md): the harder bank (MathOlympiadBench and ProofNet#, 661 statements).
- [016-verifier-timeouts](016-verifier-timeouts/README.md): the Lean verification policy; a 120 s wall limit mislabelled real proofs.
- [026-truncated-proofs](026-truncated-proofs/README.md): attempts cut at the token cap almost never contain a proof.
- [036-clean-valid-health](036-clean-valid-health/README.md): health checks of the clean miniF2F-valid bank.
- [038-proofnet-valid](038-proofnet-valid/README.md): ProofNet# valid bank, 154 theorems x 16 attempts.
- [052-other-blocks](052-other-blocks/README.md): checking only the last Lean block barely undercounts solves.
- [054-second-prover](054-second-prover/README.md): DeepSeek-Prover-V2-7B banks on miniF2F.
- [129-lean-workbook-bank](129-lean-workbook-bank/README.md): Lean Workbook bank, 650 statements x 8 attempts.
- [145-proofnet-test-bank](145-proofnet-test-bank/README.md): sealed ProofNet# test bank, 156 theorems x 16 attempts.
- [379-error-order](379-error-order/README.md): correction: Lean's first error is the first printed message.

## 1. Before writing: will this theorem be solved?

- [006-early-abort](006-early-abort/README.md): little to save by aborting attempts early on miniF2F-valid.
- [045-allocation-kill-test](045-allocation-kill-test/README.md): no theorem-level allocation from model signals beat the baseline on miniF2F-valid.
- [050-proofnet-analysis](050-proofnet-analysis/README.md): ProofNet# valid repeats the miniF2F-valid results but has little power.
- [053-dissociation-valid](053-dissociation-valid/README.md): development result: the prompt hidden state predicts solvability, but attempt signals do not pick the correct attempt.
- [051-test-confirmation](051-test-confirmation/README.md): the same, confirmed on sealed miniF2F-test with Goedel (prompt state AUC 0.92; base model 0.91).
- [107-deepseek-test](107-deepseek-test/README.md): the same, replicated with DeepSeek-Prover-V2-7B (prompt state AUC 0.93).
- [064-source-strata](064-source-strata/README.md): does the prompt state's edge hold within each miniF2F source?
- [085-target-dependence](085-target-dependence/README.md): the result does not depend on how "solvable" is defined.
- [086-base-control](086-base-control/README.md): the untrained base model Qwen3-8B reads difficulty almost as well.
- [088-proofnet-prompt-state](088-proofnet-prompt-state/README.md): why the prompt state is weaker on ProofNet#.
- [167-ledger-32b](167-ledger-32b/README.md): the same signal ceilings at 32B (development banks).
- [197-prompt-state](197-prompt-state/README.md): does the prompt state see a mis-formalised statement?
- [236-check-allocation](236-check-allocation/README.md): ordering theorems by the prompt-state score under a scarce Lean-check budget.
- [268-sealed-ranking](268-sealed-ranking/README.md): that ordering gain replicates on sealed banks (+71 solved of 644 at half a check per theorem).
- [265-allocation-currency](265-allocation-currency/README.md): is the gain about the check budget or the token budget?
- [271-generation-cap](271-generation-cap/README.md): a 4,096-token generation cap removes less than a fifth of the gain.
- [291-sealed-length-baseline](291-sealed-length-baseline/README.md): how much of the gain a free prompt-length order already gets.
- [293-check-price](293-check-price/README.md): the ordering priced in measured Lean CPU seconds.
- [325-wall-price](325-wall-price/README.md): the same in wall-clock seconds.
- [346-two-level-loop](346-two-level-loop/README.md): theorem ordering and pool selection combine.
- [349-twolevel-lw](349-twolevel-lw/README.md): the combined loop on Lean Workbook.
- [352-retry-vs-next](352-retry-vs-next/README.md): spend the next check on the runner-up attempt or the next theorem?
- [354-k-intervals](354-k-intervals/README.md): the eight-attempt interval, re-priced as a single run.
- [355-eight-composition](355-eight-composition/README.md): the combined loop at eight attempts per theorem.
- [356-eight-length-control](356-eight-length-control/README.md): how much of that gain is a free length order.
- [357-base-allocation](357-base-allocation/README.md): the base model's prompt state recovers most of the ordering gain.
- [358-eight-statement-control](358-eight-statement-control/README.md): a reader of the statement text alone, for comparison.

## 2. After writing: which attempt is correct?

- [025-internal-signals](025-internal-signals/README.md): whole-attempt confidence does not rank attempts within a theorem (miniF2F-valid).
- [130-within-reader-sealed](130-within-reader-sealed/README.md): a trained hidden-state reader finds no within-theorem signal on sealed Lean Workbook.
- [144-lemma-consensus](144-lemma-consensus/README.md): agreement between attempts barely predicts whether a lemma is true.
- [165-sketch-signal](165-sketch-signal/README.md): whether the prover's sketch type-checks is not a signal within a theorem.
- [365-body-confidence](365-body-confidence/README.md): confidence read on the Lean proof itself: above chance, but level with length.
- [395-worst-step](395-worst-step/README.md): the least-confident line does not add to pool agreement.
- [403-api-proof-rescoring](403-api-proof-rescoring/README.md): Goedel's token probabilities on 35,749 API-model proofs (AUC 0.46-0.53).
- [401-32b-marks](401-32b-marks/README.md): 32B step marks, attempt ranking and prompt state (development banks).
- [339-attempt-consensus](339-attempt-consensus/README.md): is agreement between attempts an attempt-level signal?
- [340-sealed-attempt-shape](340-sealed-attempt-shape/README.md): keeping the attempt most like its siblings (AUC 0.62-0.67, +7.7 pp at one check).
- [340b-clean-attempt-shape](340b-clean-attempt-shape/README.md): the same on test theorems with no public near-duplicate.
- [341-pool-vote-price](341-pool-vote-price/README.md): how many attempts the agreement vote needs; eight attempts and one Lean check.
- [342-attempt-ablation](342-attempt-ablation/README.md): which parts of the agreement statistic matter.
- [343-cheap-subset](343-cheap-subset/README.md): agreement read on a fixed token window.
- [344-sealed-leanworkbook-shape](344-sealed-leanworkbook-shape/README.md): pool agreement replicates on sealed Lean Workbook.
- [345-mechanism](345-mechanism/README.md): does agreement come from tactic choice or from echoing the statement?
- [346-pool-stopping](346-pool-stopping/README.md): can pool agreement say when to stop sampling?
- [347-proofnet-shape](347-proofnet-shape/README.md): pool agreement on ProofNet#.
- [348-length-policy-correction](348-length-policy-correction/README.md): correction: earlier length-policy numbers were for keep-longest.
- [350-fail-path](350-fail-path/README.md): after a failed check, does the pool say which attempt to check next?
- [351-cross-pool](351-cross-pool/README.md): is agreement about the proof or about the sampler?
- [353-pool-controls](353-pool-controls/README.md): length, generic style or theorem-specific consensus?
- [393-sibling-budget](393-sibling-budget/README.md): agreement order versus generation order at equal check budget.

## 3. At rejection: which line broke?

- [359-error-localisation](359-error-localisation/README.md): token probabilities dip at the line Lean rejects.
- [360-error-localisation-strata](360-error-localisation-strata/README.md): the dip is concentrated in some error classes.
- [363-trace-token-control](363-trace-token-control/README.md): the dip is not an artefact of which tokens the line contains.
- [361-step-states](361-step-states/README.md): the hidden state before the step: a thin signal, level with length.
- [386-failure-map](386-failure-map/README.md): the map of token and hidden-state signals around the rejected line, against passing siblings.
- [386b-failure-attention](386b-failure-attention/README.md): attention shifts toward the prompt instructions on the rejected line.
- [386c-class-gap](386c-class-gap/README.md): the token mark splits by what Lean rejects.
- [386d-line-shape](386d-line-shape/README.md): is the dip about the line, and is it local?
- [386e-choice-mark](386e-choice-mark/README.md): the mark sits on the tactic word, for some tactics.
- [386f-scope](386f-scope/README.md): which failures the map covers.
- [386g-within](386g-within/README.md): the profile within an attempt reaches never-solved theorems.
- [386h-band-unpaired](386h-band-unpaired/README.md): the mark on failures with no passing sibling.
- [386i-same-word](386i-same-word/README.md): same-word control for the mark.
- [386j-clean-subset](386j-clean-subset/README.md): the mark on test theorems with no public near-duplicate.
- [386k-proofnet-mark](386k-proofnet-mark/README.md): the token mark on ProofNet#.
- [386l-state-class](386l-state-class/README.md): the hidden-state shift splits by what Lean rejects.
- [386m-state-independence](386m-state-independence/README.md): the hidden-state shift survives equal token surprise.
- [386n-state-within](386n-state-within/README.md): the rejected line is a spike in the attempt's own state movement.
- [386o-joint-control](386o-joint-control/README.md): the shift under joint length and token-surprise matching.
- [386p-later-errors](386p-later-errors/README.md): the token dip repeats at later error lines.
- [387-pair-estimand](387-pair-estimand/README.md): which paired summary of the hidden-state shift to report.
- [388-per-head-attention](388-per-head-attention/README.md): attention read per head.
- [389-rejection-cases](389-rejection-cases/README.md): pair-by-pair cases; token and state marks co-occur at the independent rate (44-50%).
- [390-own-lines](390-own-lines/README.md): the rejected line against the same proof's accepted lines with the same tactic (about 17% less likely per token).
- [394-attention-cross](394-attention-cross/README.md): do the token, state and attention marks coincide?
- [396-error-depth](396-error-depth/README.md): do first-error marks predict error type, depth or repair?
- [398-internals-cells](398-internals-cells/README.md): hidden state and attention at later error lines.

## 4. Next move: where should the next attempt or check go?

Retrying, repairing and pricing the retry:

- [154-false-lemma-census](154-false-lemma-census/README.md): how many failed attempts contain a false lemma.
- [160-splicing](160-splicing/README.md): splicing checked lemmas between attempts solves few new theorems.
- [166-reformalise](166-reformalise/README.md): resampling only the final Lean block of an attempt versus a fresh attempt.
- [176-f1-replication](176-f1-replication/README.md): that comparison on held-out banks.
- [178-f2-cheap-candidates](178-f2-cheap-candidates/README.md): reasoning reuse or cheaper Lean candidates?
- [214-noncot-heldout](214-noncot-heldout/README.md): DeepSeek without chain of thought on held-out miniF2F-test.
- [224-verifier-currency](224-verifier-currency/README.md): the re-formalisation gain under a matched Lean-check budget.
- [238-gpu-currency](238-gpu-currency/README.md): measured generation cost for the re-formalisation replay.
- [240-joint-price](240-joint-price/README.md): a joint token and Lean-check price.
- [250-measured-currency](250-measured-currency/README.md): the replay priced in measured generator seconds.
- [254-check-budget](254-check-budget/README.md): a cheaper per-check Lean budget loses none of the banks' solved theorems.
- [335-charge-curve](335-charge-curve/README.md): where the retry stops paying as reused tokens are charged more.
- [336-measured-charge](336-measured-charge/README.md): where measured service time sits on that curve.
- [213-e-revision](213-e-revision/README.md): does Lean's error message help the next block?
- [213b-g4prime](213b-g4prime/README.md): the within-theorem control for 213.
- [237-plan-revision](237-plan-revision/README.md): does the error message change the next plan?
- [337-diagnostic-test](337-diagnostic-test/README.md): the error-message test on the test banks.
- [319-rloop](319-rloop/README.md): rewrite with the error message (2.8% to 6.1%) versus a fresh attempt (10.5%).
- [231-verdict-allocation](231-verdict-allocation/README.md): ordering failed attempts by their error count.
- [400-prefix-resample](400-prefix-resample/README.md): restarting just before the error did worse than fresh attempts (draws capped at 8).
- [402-search-decision](402-search-decision/README.md): likelihood-guided tactic allocation (+1.3 pp) and repair-parent choice (+1.1 pp).

The exception: checking whether the statement is false:

- [197-misformalisation](197-misformalisation/README.md): a failed check's signature does not reveal a false statement.
- [323-negation](323-negation/README.md): proving the negation certifies 10 of 60 audited-false ProofNet# statements, 0 of 60 true ones.
- [362-resample-vs-refute](362-resample-vs-refute/README.md): after 16 failures, resample the statement or search its negation?
- [367-resample-forecast](367-resample-forecast/README.md): forecast of the resample arm from the 16-check outcomes.
- [368-resample-population](368-resample-population/README.md): resampling on the full true-hard population (1 of 188).
- [369-failure-depth](369-failure-depth/README.md): how the false share grows with the number of failed checks.
- [370-refutation-allocation](370-refutation-allocation/README.md): spread negation checks across statements rather than many on one.
- [371-refutation-confidence](371-refutation-confidence/README.md): the prover's confidence does not route its negation search.
- [372-refutation-reach](372-refutation-reach/README.md): how far failed negation attempts get.
- [374-refutation-census](374-refutation-census/README.md): what failed negation checks fail on.
- [378-formalisation-tax](378-formalisation-tax/README.md): elaboration failures are a cost, not a wall.
- [377-check-cost](377-check-cost/README.md): a negation check costs 1.33x the tokens of a retry.
- [397-disproof-price](397-disproof-price/README.md): negation pays once more than about 5% of unproved statements are false.
- [375-audit-relabel](375-audit-relabel/README.md): sensitivity to the external audit's label version.
- [376-four-current-false](376-four-current-false/README.md): the four statements the current audit calls false: 0 of 4 refuted.
- [320-mobench-retest](320-mobench-retest/README.md): the retry on MathOlympiadBench test, stopped by its pilot gate.
