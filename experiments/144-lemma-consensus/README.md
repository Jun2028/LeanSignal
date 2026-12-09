**KILL (development banks, frozen rule).** Within a theorem, how many other attempts state the same `have` lemma barely predicts whether the lemma is true as labelled by the Lean kernel. On Goedel-Prover-V2-8B's three development banks (26,346 labelled unique non-trivial lemmas, 428 theorems with both kinds), agreement reaches AUROC 0.535 (95% 0.527-0.544) for proved vs not proved. That is below every Lean-free baseline: a text-only model 0.609, length 0.593, the proof rate of other attempts 0.584, token confidence 0.575. On lemmas the automation portfolio does not close, it reaches 0.546 (0.532-0.559), at or below the frozen kill line of 0.55. DeepSeek-Prover-V2-7B gives the same picture: 0.526 (0.499-0.549).

# Experiment 144: does agreement between attempts predict kernel-labelled lemma truth? (stage A)

- **Question.** Is a lemma that more independent attempts state more likely to be true, beyond confidence, length, position, text and Lean's own cheap evidence? This is the lemma-consensus GO/KILL gate.
- **Plan.** [PLAN.md](PLAN.md), frozen by merge, with two mid-run amendments (run-time limits only), all before any lemma label was read. Hashes in [freeze.json](freeze.json). Log: dev_log.md.
- **Status.** Done. Round 1 covered all four banks (two Lean Workbook theorems unfinished, four giant Goedel miniF2F theorems partial); round 2 ran for three banks; round 3 did not run.

## What was done

- **Lemmas.** Every line-start `have NAME [binders] : T` in each attempt's verified-code block, statement normalised (notation, spacing, bound-variable names, outer parentheses). Dropped: 8 characters or fewer, restated hypotheses, the theorem's goal. Agreement = the number of other attempts of the theorem stating the same normalised lemma.
- **Lifting and labels** (`scripts/lemma_harness.lean`). Each `have` is checked inside a re-run of its own attempt (Lean 4.9.0, Mathlib `f0957a7`, the 016 budget of 400,000 heartbeats); earlier `have`s the lemma does not mention are cleared. On a separate thread (heartbeats are thread-local, checked) the harness runs the attempt's own proof, the portfolio `norm_num`, `simp`, `linarith`, `positivity`, `omega`, `decide`, `nlinarith`, `aesop`, and if neither closes the lemma, the portfolio on its negation; each success is kernel-checked as a closed theorem under the standard three axioms. **Proved** = own proof or portfolio; **refuted** = negation closed; **unknown** otherwise.
- **Unit.** A unique lemma (theorem, normalised statement), labelled from one representative instance: its first occurrence in the lowest-numbered attempt, or in round 2 the next attempt's if the first was not reached.
- **Baselines.** DeepConf-style lowest-window (8 tokens) confidence over the statement's tokens; position; length; an out-of-fold TF-IDF text model; the proof rate of the lemma's other attempts. Reported as strata, because they are nearly components of the label: in-place compile status and portfolio closability.
- **Metric.** Within-theorem AUROC (all proved × not-proved pairs inside a theorem), theorem-clustered bootstrap (2,000 replicates).

## Results

`analysis.json` (numbers only; per-lemma rows with statement text stay outside Git).

**Labels.** Unknown share on Goedel is 0.363, below the kill line of 0.5.

| bank | unique non-trivial lemmas | labelled | proved | refuted | unknown |
| --- | --- | --- | --- | --- | --- |
| Goedel miniF2F-valid | 10,850 | 9,443 | 6,783 | 198 | 2,462 |
| Goedel ProofNet# valid | 13,467 | 8,785 | 4,044 | 137 | 4,604 |
| Goedel Lean Workbook (training part) | 8,973 | 8,118 | 5,460 | 148 | 2,510 |
| DeepSeek miniF2F-valid | 5,771 | 5,093 | 3,439 | 110 | 1,544 |

**Within-theorem AUROC, proved vs not proved** (95% intervals; baselines oriented by the data, which favours them).

| | Goedel pooled (primary) | portfolio does not close | in-place proof fails | DeepSeek |
| --- | --- | --- | --- | --- |
| lemmas (theorems with both kinds) | 26,346 (428) | 15,454 (378) | 7,957 (172) | 5,093 (119) |
| **agreement** | **0.535** (0.527-0.544) | **0.546** (0.532-0.559) | 0.483 (0.458-0.510) | **0.526** (0.499-0.549) |
| token confidence | 0.575 (0.558-0.590) | 0.566 | 0.510 | 0.542 |
| position | 0.523 | 0.542 | 0.527 | 0.524 |
| length (shorter is likelier proved) | 0.593 | 0.537 | 0.537 | 0.586 |
| text-only model | **0.609** (0.588-0.632) | 0.550 | 0.546 | 0.577 |
| other attempts' proof rate | 0.584 (0.573-0.595) | **0.576** | 0.543 | **0.610** |
| in-place status (label component) | 0.834 | 0.836 | — | 0.822 |
| closed by portfolio (label component) | 0.823 | — | 0.956 | 0.806 |
| agreement − best baseline | −0.074 (−0.100 to −0.049) | −0.030 (−0.049 to −0.014) | −0.064 | −0.084 (−0.107 to −0.063) |

- **Per bank** (agreement): Goedel miniF2F 0.546 (0.532-0.560), ProofNet# 0.518 (0.509-0.528), Lean Workbook 0.542 (0.527-0.557). Every bank's best baseline beats agreement.
- **Correct-anchored variant** (agreement only with passing attempts; the 2605.19228 and ConsensusBench design): 0.523 (0.513-0.534) on 7,317 lemmas. Anchoring does not help.
- **Without vacuous contexts:** 0.536.
- **Decision** (frozen rule): **KILL**, because agreement on lemmas the portfolio does not close is 0.546 ≤ 0.55. Every GO condition fails too: 0.535 < 0.65, lower bound 0.527 < 0.55, a negative margin over the best baseline, and DeepSeek 0.526 < 0.60.

**Descriptive (Goedel, not part of the rule).** Proved rises 0.59 (agreement 0) to 0.74 (5 or more); refuted stays 1-2%. Of lemmas stated by at least half the other attempts, 10 of 1,010 are refuted and 730 proved (DeepSeek: 11 of 347, 284).

## Interpretation

- **What it shows.** Agreement is not a useful within-theorem truth signal on two provers and three Goedel banks: weaker than the lemma's text alone, its length, and whether other attempts' proofs of it compile, and once automation is held fixed little is left (0.546). It is the formal counterpart of 2605.19228's near-chance unfiltered consensus.
- **Why so weak.** Three quarters of lemmas are stated by one attempt only, so agreement ties on most within-theorem pairs. Where it varies, frequent lemmas are somewhat likelier proved (pooled 0.59 to 0.74) and seldom false (about 1-2% refuted at every level): consensus marks lemmas that are rarely wrong, but it does not separate true from unproved ones better than cheap alternatives.
- **What it does not show.** Labels are lower bounds on truth: "unknown" (36%) mixes true lemmas the portfolio and attempt could not prove with false ones it could not refute; a stronger prover could move them to proved, untested. Stage B (whether proved consensus lemmas help unsolved theorems) was not run, since the strategy requires a GO first. Coverage is uneven (ProofNet# labels 65% of its unique lemmas). Development banks only; no test bank was read.
- **Harness facts.** Contexts were ambiguous for 57 of 35,018 checked instances. `aesop` and `norm_num` can run for hours without hitting heartbeats (probably in kernel checks), so a wall-clock backstop is needed (amendments 1-2); 232 of 428,401 checks were skipped at it.

## Next

- **Stage B stays blocked.** The strategy's rule is not to write up stage A alone.
- The strategy names the runner-up: the prover's prompt state for false vs true-but-hard statements.
- Possible follow-ups, not run: label "unknown" lemmas with prover calls (GPU); kernel-checked semantic equivalence instead of text normalisation. Neither changes the within-theorem ranking against the cheap baselines here.
- The harness (`lemma_harness.lean`, `lemma_labels.py`) lifts and kernel-labels every `have` of saved attempts; is reusable for any lemma-level work, e.g. a lemma pool for stage B under another ranking.

## Config, commands, machine, cost

- **Code.** `scripts/lemma_extract.py`, `lemma_labels.py`, `lemma_harness.lean` and `lemma_analysis.py`, plus amendments 1-2 to `lemma_labels.py`; commands in [PLAN.md](PLAN.md). Analysis ran once in the study container (scikit-learn 1.6.1) on login-2.
- **Data.** Development banks only: `002-rollouts-v2-20261114`, `038-proofnet-valid-20261114`, `129-lean-workbook/bank` (split `valid`), `054-second-prover-valid-20261114`. The saved prefill arrays were used for confidence.
- **Lean.** Elapsed: 2026-11-16 14:47 to 2026-11-17 16:55 SGT, 26.1 h: the first 13 min on login-1 (one CPU, results discarded), the rest on login-2 with at most six processes via `lean_slots`, shared with 145 until it finished. Measured, [compute.json](compute.json): 49.1 h of check time over 428,401 checks, and at least 76.3 batch process-hours (lower bound: resumed theorems overwrote earlier run records); CPU ≈ wall per batch. The two pilots used roughly 1-2 Lean process-hours on login-1; not metered.
- **GPU.** None. **API.** None. **Model tokens.** None generated.
- **Storage.** Work files, 360 MB, at `work/ls144/work`, outside Git (proof text); after merge reduced to the instance, result and row tables. Verifier caches: one on login-1 (3,413,281,177 bytes) removed 2026-11-16; the shared one on login-2 (staged by 145, 3,410,287,001 bytes) removed 2026-11-17 at 16:55. No cache remains.
