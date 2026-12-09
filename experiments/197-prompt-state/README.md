**A1 (deferred prompt-state arm of 197): the prover's prompt state separates solved from hard-true statements on the sealed ProofNet# bank (0.94), but its apparent mis-formalisation signal is textbook-specific (0.72 shared-book, 0.58 leave-one-textbook-out) and is not resolved beyond the statement text.**

# Experiment 197-A1: does the prover's prompt state see a mis-formalised statement?

- **Question.** Among ProofNet# statements Goedel-ProVer-V2-8B fails at 16/16, does its
  **prompt-only hidden state** — read before any generated token — separate the audited
  provability-false (mis-formalised) statements from the audited-true hard ones? This is the deferred
  prompt-state channel of 197, run on CPU alongside the
  check-side arm.
- **Status.** Done. Design frozen in [PLAN.md](PLAN.md); hashes in [freeze.json](freeze.json)
  before the one-shot test read; analysis in [analysis.json](analysis.json) with the compute.
- **Population.** 60 mis-formalised (31 valid + 29 test; the audit-conflict row excluded) vs 248
  audited-true hard (123 + 125); all fail 16/16, so difficulty is held fixed. 57 audited-true solved
  rows are the positive control, not the comparison.
- **States.** `prompt_last`, Goedel-ProVer-V2-8B, layers 9/18/27/36, 4,096-d. The true rows read
  the existing `038`/`145` `prefill-v1` caches; the false rows come from a new CPU extraction of the
  61 audit-false prompts ([extract_false.py](extract_false.py), 61.5 min wall, 2,083 CPU-s, no GPU).
  The two paths are joined on one known 038 theorem: cosine **0.99991** at layer 27 (0.99999 /
  0.99997 / 0.99991 / 0.99993 over layers 9/18/27/36; relL2 0.0136 at 27).
- **Read.** Verdict rule in `PLAN.md`: one-shot transfer (train on 154 valid false-vs-hard rows,
  read the 154 test rows once), state vs the four 197 text baselines, with the same-head
  solved-vs-hard control. A pooled leave-one-textbook-out read was declared before the test read as
  a higher-power descriptive secondary. [sensitivity.json](sensitivity.json) adds the same split for
  the control and the per-textbook counts (post hoc, reproduces the truth LOTO exactly).

## Result

### Valid, out of fold (development)

| representation | AUROC | 95% |
| --- | ---: | --- |
| prompt state, layer 27 | 0.713 | 0.593–0.820 |
| textbook prior | 0.634 | 0.507–0.756 |
| text_tfidf | 0.624 | 0.507–0.744 |
| text_tfidf_length | 0.607 | 0.488–0.718 |
| text_length | 0.429 | 0.319–0.538 |

State − textbook **+0.079 (−0.073 to +0.218)**; state − text_tfidf +0.089 (−0.031 to +0.198);
state − text_tfidf_length +0.106 (−0.014 to +0.221). The state carries a truth signal on valid, but
the increment over the statement text is not resolved.

### Test, one shot (the reading)

| representation | AUROC | 95% |
| --- | ---: | --- |
| prompt state, layer 27 | **0.724** | 0.613–0.827 |
| text_tfidf | 0.622 | 0.510–0.723 |
| text_tfidf_length | 0.617 | 0.504–0.717 |
| textbook prior | 0.616 | 0.504–0.716 |
| text_length | 0.569 | 0.439–0.686 |

Best valid baseline: `textbook`. State − textbook **+0.108 (−0.025 to +0.250)**; state − text_tfidf
+0.102 (−0.012 to +0.221); state − text_tfidf_length +0.107 (−0.006 to +0.229); state − text_length
+0.155 (−0.008 to +0.318). Detection floor at 29/125: AUROC 0.648 (SE 0.060). The state's point
estimate replicates the valid 0.713 almost exactly, but the increment over text is not resolved: the
pre-registered verdict is **INCONCLUSIVE**.

### Positive control: solved vs hard-true, same state and head

| | AUROC | 95% |
| --- | ---: | --- |
| valid, out of fold | 0.805 | 0.707–0.890 |
| valid → test transfer | **0.941** | 0.888–0.983 |
| leave-one-textbook-out | **0.902** | — (`sensitivity.json`) |

The state clearly reads difficulty on the same bank, and that signal survives an unseen textbook.
That is what makes the truth result interpretable: the representation is informative, it is the
*generalised truth* signal that is not there.

### Pooled leave-one-textbook-out (declared before the test read)

| representation | AUROC | 95% |
| --- | ---: | --- |
| prompt state, layer 27 | 0.583 | 0.496–0.669 |
| text_tfidf | 0.560 | 0.480–0.638 |
| text_tfidf_length | 0.540 | 0.460–0.617 |

State − text_tfidf +0.023 (−0.067 to +0.120); state − text_tfidf_length +0.043 (−0.046 to +0.137).
Holding out a whole textbook removes the shared-book truth signal: the state falls to near the text
baselines, while the difficulty control under the same split stays at 0.902.

Per-textbook false / hard counts (the audit's 10 books):

| book | false | hard | | book | false | hard |
| --- | ---: | ---: | --- | --- | ---: | ---: |
| Artin | 1 | 23 | | Munkres | 11 | 44 |
| Axler | 6 | 16 | | Pugh | 3 | 9 |
| Dummit–Foote | 8 | 59 | | Putnam | 1 | 11 |
| Herstein | 5 | 39 | | Rudin | 11 | 29 |
| Ireland–Rosen | 7 | 9 | | Shakarchi | 7 | 9 |

## Reading

**INCONCLUSIVE, and the inconclusive result is informative.** The prompt state orders mis-formalised
above hard-true statements at **0.71/0.72 on two independent splits**, but the increment over the
statement text / textbook prior is **+0.08/+0.11 with an interval crossing 0** in both splits, and
the out-of-fold **leave-one-textbook-out** estimate is **0.583** (text 0.560): the shared-book signal
is a textbook/source cue, not a general mis-formalisation detector. The same head and representation
read difficulty at **0.94** (transfer) and **0.90** (leave-one-book-out), so the null is about truth,
not a broken feature.

For the loop: a failed check does not supply a resolved statement flag. The check-side signature
rules out a ≥0.70 separator (0.534; upper 0.647; floor 0.648); the prompt-state arm is INCONCLUSIVE
over text (0.724 test, +0.108, −0.025 to +0.250; 0.583 leave-one-book-out descriptive). Neither
supplies a resolved book-general statement flag; the explicit statement test is open (323).

## Threats

- **Post hoc on test.** The 145/038 caches predate this question and their outcomes have been read
  for other questions; the false-bank states are new and label-free, and the script refuses to
  overwrite its output. This is a descriptive read of a frozen population, not a confirmation on a
  fresh bank.
- **Domain join.** The false states are CPU bf16; the true states are GPU bf16 vLLM caches. The join
  check says the two paths agree to cosine 0.99991 at layer 27, but a systematic implementation
  difference correlated with the class could inflate a *positive*. This makes the shared-book
  0.72 provisional, not the book-general null: a confound of that sign can only make the state look
  better, so the **0.583/0.902 dissociation is conservative**. The matched CPU re-extraction of a
  hard-true sample remains the check before any shared-book positive is claimed.
- **Contamination.** ProofNet# may be in Goedel's training data, and Goedel-ProVer-V2 trains on
  negations of LLM-judged incorrect statements; a positive would be less surprising and less
  generalisable. The book-general null is the stronger reading for that reason too.
- **Leave-one-textbook-out is descriptive** and pools 10 folds of 60 positives; two books contribute
  only one false row and two contribute 11. The per-book table is reported so the reader can see
  where the signal lives.
- **One prover, one benchmark, descriptive rates.** No deployment rate, budget claim or second model.

## What this does not say

- Not a detector for a proving queue; the audit's 16.7% base rate is not a deployment stream.
- Not a re-test of the check-side arm; the two channels are separate records.
- Not a claim that the audit is perfect; the self-contradicting row is excluded.
- Not a claim about other provers or benchmarks.

## Compute

- **Prompt-state extraction** (CPU, login-1, systemd user unit `ls197-false-states`): 61.5 min
  wall, 2,083 CPU-s (0.56 core), 14.3 GB peak RSS, 61 prompt-only forwards, 0 tokens generated,
  0 GPU-seconds, 0 Lean, 0 API calls. Artifact: 61 npz outside Git under
  `data/197-misformalisation/prompt-states/`
  (about 4 MB, hashes in `freeze.json`); the model weights are the shared Goedel 8B cache.
- **Analysis** (CPU, study container): 613 s wall, 382 CPU-s, 278 MB peak RSS, 0 GPU-seconds, 0 Lean,
  0 API calls; `analysis.json` is small.
- **Sensitivity** (CPU, study container, [sensitivity_control_loto.py](sensitivity_control_loto.py)):
  10 truth + 10 control leave-one-book-out folds; 809 s wall, 428 CPU-s, 264 MB peak RSS,
  0 GPU/Lean/API.
- **GPU/Lean budget:** this arm used none; 197's generation and verification compute is recorded in
  [197-misformalisation](../197-misformalisation/README.md).

## Files

| File | Role |
| --- | --- |
| `PLAN.md` | frozen design and reading |
| `extract_false.py` | resumable CPU prompt-state extraction (one file per theorem) |
| `freeze.py`, `freeze.json` | input/code hashes and the frozen reading |
| `leansignal/analysis/prompt_truth.py` | join, baselines, reads, control, pooled LOTO, verdict |
| `analysis.json` | one-shot output |
| `sensitivity_control_loto.py`, `sensitivity.json` | leave-one-book-out control and per-book counts |
