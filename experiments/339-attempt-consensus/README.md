# 339: is agreement between attempts an attempt-level signal?

**UNDECIDED at the frozen bar, and the interesting part is the post-hoc read.** Within a theorem,
how much an attempt agrees with its sibling attempts is a small but real predictor of which attempt
passed: 0.569 within-theorem AUROC on 161 mixed Goedel development theorems (95% 0.533-0.605),
0.574 on the DeepSeek development bank. It does not reach the pre-declared usable bar, it adds
nothing to a count of how many lemmas the attempt states (+0.002, 95% -0.053 to +0.055), and the
equivalence call lands on the margin. The frozen primary is therefore not a finding. The
**post-hoc** descriptives are: raw proof-text agreement is much larger (0.677, 95% 0.642-0.717) and
keeping the most-agreeing attempt solves **124 of 161** mixed theorems against **101.7** expected
from a uniform pick; the sealed confirmation of that policy is in
[340](../340-sealed-attempt-shape/README.md) and **it returned**: the ranking replicates on both
sealed banks (AUROC 0.623 and 0.669) and the solved-count gain is +7.7 pp pooled (95% 2.7-12.5),
though the frozen rule's policy leg on the Goedel bank alone is not confirmed. The paper's "no
tested signal ranks its attempts" is contradicted by that pair of records, not by this one.

- **Question.** 144 killed agreement as a predictor of *lemma truth* (0.535). The paper's claim is
  at the *attempt* unit, and cross-attempt agreement there had not been read. It is the
  2026-11-16 candidate direction ("agreement between attempts on intermediate lemmas, as a Lean counterpart
  of DeepConf-style voting") at the unit where the paper's null lives.
- **Plan.** [PLAN.md](PLAN.md) frozen before the feature-outcome join; [AMENDMENT.md](AMENDMENT.md)
  records two reporting defects found after the first run (baseline orientation, nondeterministic
  ties) and what did and did not move. Freeze: [freeze.json](freeze.json) (module, plan, amendment,
  and every gen/verify file of the four development banks).
- **Population.** The four development banks of 144, `valid` split only: Goedel miniF2F-valid (244
  theorems, 97 mixed), Goedel ProofNet# valid (154, 27 mixed), Goedel Lean Workbook (202, 37 mixed),
  DeepSeek miniF2F-valid (244, 92 mixed). Attempts are 144's population (finish_reason `stop`,
  code restorable, sha256 equal to the verifier row's `code_sha256`). Primary: Goedel pooled;
  DeepSeek is a replication.
- **Features (label-free).** `support` (primary) = mean fraction of siblings stating each of the
  attempt's normalised non-trivial `have` lemmas; `jacc` = mean Jaccard of the attempt's lemma set
  with each sibling's; `text5` = mean Jaccard of the proof body's 5-word shingles with each sibling's.
  Baselines: `n_lemmas`, `output_tokens`, `position`, oriented in the direction their own data
  favours.
- **Power.** On the observed pair structure: a true 0.50 is called equivalent 100% of the time, a
  true 0.65 is detected 100%, a true 0.60 is a coin flip at the GO boundary ([power.json](power.json)).

## Frozen result (Goedel pooled: 161 mixed theorems, 4,807 pairs)

| read | value | 95% interval |
| --- | ---: | --- |
| `support` (primary), within-theorem AUROC | 0.569 | 0.533-0.605 (90% 0.538-0.600) |
| `jacc` | 0.582 | 0.546-0.618 |
| `text5` (descriptive) | 0.677 | 0.642-0.717 |
| `n_lemmas` (best baseline, oriented) | 0.567 | - |
| `support` - `n_lemmas` (paired) | +0.002 | -0.053 to +0.055 |

Verdict **UNDECIDED**: the rule needed a point of at least 0.60 with a 95% floor above 0.55; the
equivalence call missed by 0.00008 on the 90% upper bound. DeepSeek replication: `support` 0.574
(0.525-0.624), `text5` 0.615 (0.564-0.667). Sensitivity on pairs where both attempts state a
non-trivial lemma (26% of Goedel attempts state none): `support` 0.619, `jacc` 0.636, `text5` 0.659.

The honest reading is a small positive association (~0.57) that a lemma count already carries.
That is consistent with the paper's attempt-level wall; it is not the 0.5 the four model-internal
families sit at, and it is not a usable ranker.

## Post-hoc controls (moves no frozen claim)

[controls.py](controls.py), [controls.json](controls.json). Written after the frozen read, so every
number here is descriptive.

| Goedel development pool | all 4,807 pairs | length-matched 20% (1,360) | length-matched 10% (701) |
| --- | ---: | ---: | ---: |
| `text5` | 0.677 | 0.626 | 0.622 |
| `jacc` | 0.582 | 0.581 | 0.587 |
| `support` | 0.569 | 0.547 | 0.559 |
| proof-body length (shorter is better) | 0.613 | 0.528 | 0.527 |
| `output_tokens` (shorter is better) | 0.562 | 0.505 | 0.498 |
| `n_lemmas` (fewer is better) | 0.567 | 0.465 | 0.479 |

Two things follow. First, `text5` is not just proof length: it keeps about 0.62 when the passing and
failing attempts are within 10-20% of the same body length, while length itself collapses to 0.53.
Second, the descriptive text agreement is **decision-relevant**, which no AUROC in this record is:

| keep-the-best policy on mixed theorems | solved | uniform-pick expectation |
| --- | ---: | ---: |
| `text5`, Goedel pooled (161) | **124** | 101.7 |
| `jacc`, Goedel pooled | 113 | 101.7 |
| `support`, Goedel pooled | 107 | 101.7 |
| shortest proof body, Goedel pooled | 103 | 101.7 |
| `text5`, DeepSeek (92) | 69 | 65.0 |

Per bank for `text5`: miniF2F-valid 82/97 vs 68.2; ProofNet# 18/27 vs 13.9; Lean Workbook 24/37 vs
19.6. A within-theorem label permutation of the same policy returns 97-111 solved (mean about 102),
so the +22 is not a selection artifact of the code.

## What this means for the submission

The frozen primary does not contradict "no tested signal ranks its attempts". The post-hoc text
read does, in the form that matters (a loop that keeps the consensus attempt solves more of the
theorems where a failure is possible), and it becomes available only **after the pool is complete**.
That is why the sealed confirmation in [340](../340-sealed-attempt-shape/PLAN.md) was frozen before
it ran: if it confirms, the honest claim is about *availability* ("no signal available before the
attempt completes ranks it; the completed pool can be voted on"), not about absence; if it does not,
the development gain was a bank-specific or noise effect and the present sentence stands. **Do not
edit the abstract on this record alone.**

## Definition used by the table

`support(a)`: mean over an attempt's normalised non-trivial `have` lemmas of the share of the other
loaded attempts of the theorem that state it. `text5(a)` and `jacc(a)` are means over the other 15
attempts. All features are computed from the saved generation, never from the verdict.

## Compute

CPU only; no GPU, Lean, API or new generation. Four banks re-read from
`data/` (read-only): 3,816 + 2,151 + 1,546 + 3,888 loaded
attempts. Wall and CPU measured on the GPU cluster's login node: one power run 5 min 40 s wall / 52 CPU-min;
four full `analyse` runs about 5-6 min wall and 30-45 CPU-min each (BLAS threads); the controls three
passes about 3 min wall each. Storage: the committed JSONs (about 100 KB) and this record; no new
scratch tree. The bank-manifest symlinks repaired before the read are noted in the
dev log.
