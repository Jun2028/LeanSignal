# 339: can agreement between attempts rank the passing attempt inside a theorem?

**Pre-registered 2026-11-25, frozen before the feature was joined to any outcome.** The read tests
the one attempt-level signal family the synthesis (338) does not cover: not a score read from one
attempt, but how much an attempt agrees with its siblings of the same theorem. 144 killed agreement
as a predictor of **lemma truth** (AUROC 0.535); the paper's claim lives at the **attempt** unit, and
that cell has not been read.

## Question

Inside a theorem whose samples contain both passes and failures, does an attempt that agrees more
with its sibling attempts tend to be the passing one? This is the attempt-level analogue of
DeepConf-style voting, and a 2026-11-16 candidate direction ("agreement between attempts on
intermediate lemmas, as a Lean counterpart of DeepConf's voting") at the unit where the paper's
attempt-level null is stated.

## Population

Four development banks, each 16 samples per theorem, the same population 144 read (`valid` split
only; the sealed test split is not read):

| bank | prover | theorems | loaded attempts | mixed theorems | pass/fail pairs |
| --- | --- | ---: | ---: | ---: | ---: |
| `goedel-minif2f` | Goedel-ProVer-V2-8B | 244 | 3,816 | 97 | 3,430 |
| `goedel-proofnet` | Goedel-ProVer-V2-8B | 154 | 2,151 | 27 | 968 |
| `goedel-leanworkbook` | Goedel-ProVer-V2-8B | 202 | 1,546 | 37 | 409 |
| `deepseek-minif2f` | DeepSeek-ProVer-V2-7B | 244 | 3,888 | 92 | 2,832 |

- **Loaded attempt**: a saved generation with `finish_reason == "stop"` whose code block restores
  through `harness.rollouts.full_code` to the exact code the verifier compiled; its sha256 must equal
  the verifier row's `code_sha256`, else the read refuses. This is 144's population.
- **Label**: the bank's frozen 016 verifier verdict (`passed` true/false); an attempt with no
  verifier row is an error, not a silent drop.
- **Mixed theorem**: at least one pass and one failure among its loaded attempts. Only mixed theorems
  enter the within-theorem read (a theorem with a single outcome has no pair).
- **Primary**: Goedel pooled (three banks). **Replication**: DeepSeek, reported separately.

## Features (label-free)

For theorem `t` with `n` loaded attempts and attempt `a`'s set `L_a` of normalised non-trivial
`have` lemma statements (the 144 extractor: `lemma_extract.parse_haves`, `normalise`, `MIN_CHARS`,
drop hypotheses and the goal):

- **`support(a)` (primary)** = mean over `ℓ ∈ L_a` of `|{b ≠ a : ℓ ∈ L_b}| / (n − 1)`; `0` when
  `L_a` is empty. The mean fraction of siblings that state each of my intermediate lemmas.
- **`jacc(a)`** = mean Jaccard of `L_a` with each sibling's `L_b`.
- **`text5(a)`** = mean Jaccard of the attempt proof body's 5-word shingles with each sibling's.

Baselines, each oriented in the direction its own data favours (the project's convention, which
favours the baseline): `n_lemmas` = `|L_a|`; `output_tokens` = the generation's output length;
`position` = the sample index.

## Metric and inference

Within-theorem AUROC over every (pass, fail) pair of the same theorem: the probability that the
passing attempt has the higher score, ties 1/2. Point estimate pooled over all pairs; 95% and 90%
intervals from a theorem-clustered bootstrap (2,000 replicates, seed 339), which resamples theorems,
not pairs. The paired gain over the best baseline (the highest oriented baseline AUROC) uses the
same pairs and the same bootstrap.

## Decision rule (frozen)

- **GO** iff `support` point AUROC ≥ **0.60**, its 95% lower bound > **0.55**, and the paired gain
  over the best baseline ≥ **+0.03** with a 95% lower bound > 0. Then the sealed replication is
  designed and frozen before it reads the sealed minority bank (051 Goedel, 107 DeepSeek).
- **EQUIVALENT-TO-CHANCE** iff the 90% interval lies inside **(0.40, 0.60)** — the paper's
  pre-declared ±0.10 margin. Then this family joins the paper's attempt-level null as measured at
  this power; no paper claim changes.
- **UNDECIDED** otherwise: report point and interval, claim neither.

`jacc` and `text5` are reported under the same names but are descriptive; only `support` decides.
Sensitivity: the same read on pairs where both attempts have at least one non-trivial lemma (the
score is degenerate for empty-lemma attempts, 23% of loaded attempts on Goedel miniF2F).

## Power (pre-freeze, label structure only)

Simulated on the observed theorem/pair structure, planting a latent score with the target
within-theorem AUROC, 200 replications, 500 bootstrap draws each; the paired-gain leg is not
simulated, so the real GO rate is at most these numbers:

| true AUROC | GO rate | EQUIVALENT rate |
| ---: | ---: | ---: |
| 0.50 | 0.0% | 100% |
| 0.55 | 0.0% | 97.5% |
| 0.60 | 49.5% | 5.5% |
| 0.65 | 100% | 0% |

So the read is well powered to declare equivalence at a true 0.50, and a true signal of 0.65 would
be detected; a true 0.60 is a coin flip at the GO boundary. A null read therefore means "below a
usable ranker at this power", not "no agreement effect anywhere".

## What it cannot say

- Only four development banks and two 7-8B provers; nothing about scale, other provers, or the sealed
  test split.
- Agreement is computed on the full 16-sample pool; an online loop would compute it from the siblings
  already drawn, which is noisier. This is a selection signal for a fixed draw pool, not a pruning rule.
- The label is the frozen verifier verdict, not human truth; a "failure" may be a good proof that the
  verifier's budget rejected.
- A null does not kill consensus in other forms (final-answer voting over a different task, lemma
  pool construction, cross-model agreement).

## Frozen files and commands

- Module: `leansignal/analysis/attempt_consensus.py` (self-test registered in `tests/test_self_tests.py`).
- Freeze: `freeze.json` (module sha, plan sha, bank manifest/protocol sha and a digest over every
  gen/verify file the read touches).
- Read: `python3 -m leansignal.analysis.attempt_consensus analyse --banks goedel-minif2f,goedel-proofnet,goedel-leanworkbook,deepseek-minif2f --freeze experiments/339-attempt-consensus/freeze.json --out experiments/339-attempt-consensus/analysis.json`
- Power: `... power --banks <same> --out power.json` (already run; output in the table above).
- Compute: CPU only; no GPU, Lean, API or new generation. The four bank trees are read-only inputs
  under `data/`.
