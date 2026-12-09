# 386b: where does the prover's attention go when Lean says no?

**Status: read.** One teacher-forced attention pass over all 2,847 saved attempts of the
first-printed population (free `gpu` queue, 54 GPU-minutes); the cells are in
`observations.json` and described below. Observation only — no AUROC, no usability bar, no
verdict. The attention half of the signal map: one pass per saved attempt over
the matched population of the hidden-state read (361), describing where the prover's
attention goes at the line Lean rejects. See [PLAN.md](PLAN.md) for the pre-registered
population, query sets, key partition and aggregation.

## What the attention shows

Except the budget line (a failing-role level, not a difference), the cells below are
**failure minus its matched plant** at the deepest layer, query set `0` (the rejected line's
own tokens) or `dec` (the token before it), with theorem-clustered 95% intervals.

**The budget.** At the deepest layer, on the line it is writing, a failing attempt spends
47-63% of its attention on the prompt's preamble, 17-28% on its own distant transcript, 14-18%
on the line itself, about 6% on the 20 tokens before it, and **0.2-1.0% on the theorem
statement**.

**At the rejected line** the failure moves mass to the prompt preamble (+0.008 to +0.023,
separated in all five banks) and off its own distant transcript (-0.005 to -0.020, separated
in four), with a sharper distribution where that resolves (entropy -0.030 to -0.056,
separated in three of five banks; top-1 +0.004 to +0.009, in four).
The statement loses 0.0005-0.0015 in every miniF2F bank. Its own line takes less in four
banks (-0.005 to -0.020, separated in two of those four); ProofNet# is the exception
(+0.014, separated).

**One token before it** (the token that emits the line's first token): the preamble falls
0.018-0.032 on both Goedel banks and ProofNet# (each separated) and is unresolved on DeepSeek,
while the 20 preceding tokens gain in all five, separated in three. Entropy separates with opposite
signs: +0.061/+0.080 on Goedel and +0.103 on ProofNet#, -0.035 on DeepSeek-valid.

**The refused step carries it.** On refused tactic lines it is own line -0.009 to -0.025
(separated in all four miniF2F banks) and preamble +0.010 to +0.020 (in three of four); on
open-goal summary lines the own-line cell separates in one of four, the preamble in two.

**Length.** The failing prefix is 5-22% longer than its plant's, which pushes *towards*
larger own-text shares; the at-the-line difference runs against that. On pairs matched within
10% own-prefix length the preamble gain survives in four of five banks (+0.014 to +0.027) and
the entropy drop in four (-0.055 to -0.110); Goedel-valid's preamble and entropy cells at the
line are not resolved there, while its one-token-before entropy (+0.093) is.

- **Question.** At the line Lean rejects, how much attention goes to the theorem statement
  (and to its binders), to the hypotheses it was given, to the prover's own earlier proof
  lines, and to the tokens immediately before the line — and how does that compare with the
  same relative position of the same theorem's passing attempt? How does it move as the
  failing line is approached?
- **Population.** The 361 matched rows (rebuilt through `error_states.bank_pairs` on the
  first **printed** error header): Goedel and DeepSeek miniF2F valid and sealed test,
  plus ProofNet#-test (Goedel, descriptive); failed attempts with a first error line and one
  or two same-theorem passing siblings planted at ±2% relative position; the siblings are the
  first two passing samples by file order that fall inside the band, never a third
  ([AMENDMENT-3](AMENDMENT-3.md)). These are **not** the
  token map's rows and **not** 361's corrected freeze: [AMENDMENT-2.md](AMENDMENT-2.md) records
  both. The read is a **different** pair population from the map's: 2,058 of 7,232 failed attempts
  paired, 4,110 with no passing sibling, 1,001 with no parseable error line and 63 with no
  alignment. On the four miniF2F banks every failed attempt read here is also a map failure
  (1,905 of the map's 1,969; 64 map failures are not read here), the read also covers
  ProofNet#-test (153 failures the map leaves out), and the two sibling rules plant 721 of the
  1,905 shared failures at a different passing attempt (162 miniF2F plant attempts appear only
  here, 346 only in the map; 2,487 attempts are in both). The two channels are therefore
  compared cell by cell, never pooled as one population. 2,847 unique saved attempts, 5,668
  role instances; no new generation and no Lean call. The population change from the earlier
  earliest-position rule is in [AMENDMENT.md](AMENDMENT.md).
- **Signals.** Per query token, per quarter-depth layer and per head: mass to six contiguous
  key groups (`prompt_pre`, `statement` with binder/type sub-masses, `prompt_post`,
  `own_far`, `own_recent` = the 20 tokens before the line, `own_line`), attention entropy
  and largest single-key mass. Query sets: the token immediately before the target line's first
  token (the newline token before the line) and
  the first 16 tokens of lines −2, −1, 0 and +1 (line +1 is the generated continuation,
  declared post-hoc).
- **Error-class split.** The same cells are also reported within each failure class at the
  aligned line (first printed header, `386c`'s convention), for classes with at least 20
  failures in a bank: it says whether an attention difference is carried by the refused-tactic
  line kind or holds across both. Specified before any attention weight was read
  ([PLAN.md](PLAN.md), "Error-class split").
- **Length control.** A mass is a fraction over every earlier key, and the median per-pair
  ratio of own tokens before the same relative position is 1.05-1.22 (17-23% of pairs agree
  within 10%), so part of any group-mass difference is mechanical. Each label reports the
  failure's and the plants' median own-prefix length and repeats the same cells on the pairs
  whose failure and mean-plant lengths agree within 5/10/20%; the full-population cells stay
  the primary description. Specified while the extraction was queued, before any weight was
  read ([PLAN.md](PLAN.md), "Length control").
- **Module.** `leansignal/features/failure_attention.py` (`pairs`, `freeze`, `extract`,
  `analyse`, `self-test`). Run folder outside Git:
  `work/leansignal-386b-attention`.
- **Extraction.** One pass per attempt, cut at the last query token; the model's attention
  output comes from the fused `scaled_dot_product_attention`, and only the selected query
  rows' weights are recomputed from the same q/k — the full weight matrix is never
  materialised. Self-test: the selected-row masses, entropy and top-1 match a directly
  materialised eager reference on tiny Qwen3 and Llama models, and the interface's hidden
  states match the stock eager path.
- **What a null would bound.** At these two 7-8B provers on this population, the attention
  distribution at the rejected line does not separate it from the same position of a passing
  proof; it would not rule out other heads, other layers, or a signal that needs Lean's goal
  state, which the model never sees here.

## Closest external work

Two published lines already read attention as an error signal, and this record must be placed
against them. **Lookback Lens** (Chuang, Qiu, Hsieh, Krishna, Kim and Glass, EMNLP 2024,
[2024.emnlp-main.84](https://aclanthology.org/2024.emnlp-main.84/)) is the closest: its features
are the per-head ratio of attention to the provided context versus the model's own newly
generated tokens — the same partition this record reports as `statement`/`prompt_*` against
`own_far`/`own_recent`/`own_line` — and a linear classifier on that ratio detects contextual
hallucination as well as richer hidden-state or entailment detectors, transfers across tasks and
from a 7B to a 13B model, and guides decoding (9.6% fewer XSum hallucinations). This record is
not a detector: it trains nothing, makes no usability claim, and reports masses averaged over
heads at a definite verifier label, paired against the same theorem's passing sibling. A
head-averaged null therefore does not bound a per-head classifier of Lookback-Lens form; a later
usability claim would need that baseline, not these cells.
**Attention-Graph Curvature** (Kim, Lutzeyer and Guo, MATH-AI at NeurIPS 2026,
[arXiv 2610.16709](https://arxiv.org/abs/2610.16709)) appends the directed Forman curvature of
the attention graph to four per-step verifiers on ProcessBench and improves their mean
performance at 18% more forward-pass time: attention is already known to carry per-step error
information in natural-language mathematical reasoning. The open question here is narrower and
descriptive — what the two whole-proof Lean provers attend to at the exact line Lean rejects —
and its label is a kernel/verifier label, not ProcessBench's human-annotated earliest erroneous
step (Zheng et al., ACL 2025, [2025.acl-long.50](https://aclanthology.org/2025.acl-long.50/)).
Keyword searches of arXiv and the ACL Anthology on 2026-11-27 found no published reading of a
Lean prover's attention at its rejected line; repeat the search before any novelty claim.

## Compute

Population build: CPU only, minutes on the login node (no GPU, no Lean, no generation);
the corrected rebuild took 2 m 11 s wall. Extraction: free `gpu` queue on the GPU cluster, one
A40-class GPU, 5.5 h requested. PBS `XXXXXX` ran the 2,847 passes to
completion in **3,250 s of GPU wall** (Goedel 2,004 s over 1,610 attempts, DeepSeek 1,246 s
over 1,237), leaving 1.3 GB of per-attempt arrays outside Git; two earlier submissions spent
0 GPU-h ([AMENDMENT-4](AMENDMENT-4.md)). Analysis: CPU only, about a minute.
