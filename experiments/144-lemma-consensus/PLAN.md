# Experiment 144: does agreement between attempts predict kernel-labelled lemma truth? (stage A)

Status: **frozen** 2026-11-16 by the commit that adds `freeze.json` (sha256 of
the four scripts below), before any lemma label was read. Record 144; the GO/KILL gate of the lemma-consensus
direction (note).
Prior art and comparisons: [RELATED_WORK](../../docs/related-work.md), part
"Lemma-level consensus".

## What was read before this plan

- The saved attempts' text (label-blind `have` counts), the banks' published
  attempt-level verdicts, and toy Lean files (not from any bank) to test the
  harness.
- Two pilots on 3 + 6 development theorems fixed two instrumentation bugs
  (nested wraps; `obtain`-consumed `have`s counted ambiguous) and measured
  throughput; they printed only harness health, never a label or result, and
  are deleted before the real run.
- Nothing from miniF2F-test, the sealed Lean Workbook part or ProofNet# test.

## Question and hypothesis

Within a theorem, is a `have` lemma stated by more independent attempts more
likely to be true, as labelled by the Lean kernel? Hypothesis: yes, beyond
what token confidence, length, position, text alone and Lean's own cheap
evidence (in-place compile status, automation) already say. Risk: agreement
may be near chance unfiltered, or may only mark easy lemmas.

## Data (development only)

| bank key | prover | bank | attempts with code | unique non-trivial lemmas |
| --- | --- | --- | --- | --- |
| `goedel-minif2f` | Goedel-Prover-V2-8B | miniF2F-valid, 244 × 16 (`002-rollouts-v2-20261114`) | 3,816 | 10,850 |
| `goedel-proofnet` | Goedel-Prover-V2-8B | ProofNet# valid, 154 × 16 (`038-proofnet-valid-20261114`) | 2,151 | 13,467 |
| `goedel-leanworkbook` | Goedel-Prover-V2-8B | Lean Workbook training part, 202 × 8 (`129-lean-workbook/bank`) | 1,546 | 8,973 |
| `deepseek-minif2f` | DeepSeek-Prover-V2-7B | miniF2F-valid, 244 × 16 (`054-second-prover-valid-20261114`) | 3,888 | 5,771 |

Paths are under `data/`;
only `split == valid` rows are read (the code refuses others). An attempt
stopped normally and yields `rollouts.full_code`.

## Method (frozen with this plan)

Code: `scripts/lemma_extract.py`, `scripts/lemma_labels.py`,
`scripts/lemma_harness.lean`, `scripts/lemma_analysis.py`; each has a
self-test. Hashes in `freeze.json`.

### Lemmas, normaliser, non-trivial filter

- **Extractor.** Every line-start `have NAME [binders] : T := proof` tactic
  (optionally after bullets); `obtain`, `suffices` and `have`s not at line
  start, or untyped, are not lemmas. Statement: `binders : T`.
- **Normaliser.** NFC; ASCII notation unified (`->` `<=` `>=` `!=` `=>`
  `<->` `λ`); single-spaced tokens; binders of `∀ ∃ ∃! fun ∑ ∏ ⋃ ⋂ ⨆ ⨅ ∫`
  renamed `_b0, _b1, …`; redundant outer parentheses dropped; no
  kernel-checked equivalence.
- **Non-trivial filter.** Drop lemmas whose normalised text, spaces removed,
  has 8 characters or fewer, or equals a hypothesis' type or the theorem
  conclusion.
- **Agreement** = number of *other* attempts of the theorem stating the same
  normalised non-trivial lemma; label-free.

### Lifting (mechanical, in Lean)

Each lemma is checked inside a re-run of its attempt (Lean 4.9.0, Mathlib
`f0957a7`, 400,000 heartbeats per attempt on the main thread, the 016
policy), its `have` proof wrapped by `ls_run` (`lemma_harness.lean`). The
lifted context keeps the theorem's hypotheses and every local (`intro`,
`cases`, `obtain`) but drops in-scope earlier `have` hypotheses the lemma does
not name (the issue's rule). Names match by count: no same-named hypothesis
left clears nothing, any other mismatch makes the context **ambiguous**
(instance unlabelled); leak: destructured parts of unmentioned `have`s stay.
Nothing is re-parsed, so the lemma means what the attempt stated
(extract_goal-style, as AXLE).

### Labels

On a copy of the elaboration state, on its own thread (heartbeats
thread-local; the attempt's budget untouched), each check gets a fresh copy
and 400,000 heartbeats:

1. **own**: the attempt's own proof, lifted context;
2. **pos**: `norm_num`, `simp`, `linarith`, `positivity`, `omega`, `decide`,
   `nlinarith`, `aesop` in order, until one closes;
3. else **neg**: that portfolio on `¬T`;
4. if proved, **vac**: `norm_num at *`, `linarith`, `omega` on `False`.

Success requires no goal left, no logged error, no `sorry`/metavariable, the
closed theorem (`∀ context, T`, `¬T` or `False`) passing the kernel
(`addDecl`), axioms within `propext`, `Classical.choice`, `Quot.sound`. Label
**proved** if own or pos succeeds, else **refuted** if neg succeeds, else
**unknown** (in-context refutation sound but incomplete). The main thread also
records each non-trivial `have`'s **in-place status**: its unlifted proof
closes without error or `sorry` (2606.20068's first-error notion).

### Unit, representative, rounds

- **Unit:** unique lemma = (bank, theorem, normalised statement), labelled
  from one **representative instance**: its first occurrence in the
  lowest-index attempt (i.i.d., so label-independent).
- Unlabelled representatives (unreached, ambiguous, timeout) fall to the next
  attempt's instance, at most three rounds, on reachability only; round 1
  also records every other non-trivial instance's in-place status
  (proof-rate baseline).
- Timeouts: a batch file (one theorem) has 120 s + 900 s per attempt; the
  running check is `skipped`, the file reruns, and a main-thread hang drops
  the attempt.

### Features and baselines (per unique lemma, from the representative)

- `agreement` (the signal).
- `confidence`: DeepConf-style lowest-window (8 tokens) mean token confidence
  (`−top20_mean_logprob`) over the statement's tokens (`have` to `:=`);
  missing if the bytes do not reproduce the text.
- `position` (rank among typed `have`s, 0-1), `length` (non-space
  characters).
- `text_model`: TF-IDF character 1-4-gram logistic regression, out of fold
  (5 theorem-grouped folds per bank).
- `others_rate`: Seed-Prover 1.0's proof rate, the share of the lemma's
  *other* attempts compiling in place (0.5 if none), excluding the
  representative.
- `closed`/`situ_ok` are label components, reported as strata, not
  competitors; baselines are oriented by the data (AUROC below 0.5 flipped).

### Metric and intervals

Within-theorem AUROC (proved × not-proved pairs inside a theorem, ties half;
`internal_signals.within_stats`), theorem-clustered bootstrap, 2,000
replicates, 95% percentile interval, three Goedel banks pooled (theorem =
bank/theorem); differences by `paired_within_diff`.

### Analyses

- **Primary:** Goedel pooled, all labelled unique non-trivial lemmas, proved
  vs not proved (refuted + unknown), agreement against the five baselines.
- **Closability stratum:** the same on lemmas the portfolio does **not**
  close, where proved means the attempt's own lifted proof compiles —
  "agreement beats closability" where closability is constant.
- **In-place stratum** (reported): representatives failing in place.
- **Replication:** DeepSeek, all lemmas.
- **Correct-anchored variant** (reported; 2605.19228/ConsensusBench):
  agreement among passing attempts only, on theorems that have one.
- **Reported:** per bank; without vacuous contexts; label counts and unknown
  share; among majority-stated lemmas, refuted/proved counts; harness counts;
  Lean CPU and wall time.

### Decision (refined from the issue before the freeze)

- **KILL** if more than half of the labelled non-trivial Goedel lemmas are
  unknown; or if in the closability stratum agreement's AUROC is 0.55 or
  less.
- **GO** if all hold: primary AUROC ≥ 0.65; its 95% lower bound > 0.55;
  agreement minus the best baseline ≥ 0.05 with paired 95% lower bound > 0;
  closability-stratum lower bound > 0.5; DeepSeek AUROC ≥ 0.60 with lower
  bound > 0.50.
- **Inconclusive** otherwise.

Label-blind power (577 Goedel theorems, 33,290 lemmas): P(lower bound >
0.55) = 1.00 at true AUROC 0.60 and 0.65; the stratum's power is unknown
until labels exist.

## Compute and limits

No GPU. Lean only through `scripts/lean_slots.py` on login-1, at most six
processes, one disposable cache (`/var/tmp/leansignal-lean49-2pbs__17`,
3.41 GB), removed after the run. At most about 30 h of Lean wall time; about
3-7 s of Lean per lemma puts round 1 near 10 h on six slots. Banks run:
Goedel miniF2F, DeepSeek miniF2F, Goedel ProofNet#, Goedel Lean Workbook;
theorems in hash order. If the budget or
2026-11-18 18:00 SGT is reached first, the analysis uses the theorems whose
files finished; rounds 2-3 run only if time remains; both choices are
label-independent. Analysis writes
`experiments/144-lemma-consensus/analysis.json`.

## Amendment 1 (2026-11-17 06:20 SGT, mid-run, before any label was read)

- **Problem.** Some checks (mostly `aesop`, in the heartbeat-free kernel
  check) and some attempts ran for hours silently, each holding a slot to the
  per-file wall limit (120 s + 900 s per attempt, about 4 h for 16 attempts);
  throughput fell from about 30 to about 2 lemmas per minute.
- **Change.** A batch silent for 15 minutes is treated like a file timeout:
  the running check is `skipped` (failed) or, if none ran, the attempt is
  dropped; the retry limit per theorem goes from 8 to 40, and
  `label --resume` keeps finished files and attempts. The rule depends on run
  time only, never on a label.
- Only `scripts/lemma_labels.py` changed; new hash in `freeze.json` under
  `amendment_1`.

## Amendment 2 (2026-11-17 06:50 SGT, mid-run, before any label was read)

Amendment 1's limit still let heartbeat-ignoring checks run 15 minutes: 25
`norm_num` checks over 60 s took 3.5 h and 26 own-proof checks 2.9 h,
throughput near 6 lemmas per minute. The limit becomes 300 s of silence, the
016 policy's 300 CPU-second backstop per compile; checks still running at
300 s are `skipped` (failed), earlier results kept, and the rule depends on
run time only. New hash of `scripts/lemma_labels.py` in `freeze.json` under
`amendment_2`.
