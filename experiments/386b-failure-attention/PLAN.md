# 386b: where does the prover's attention go when Lean says no?

**Pre-registration, written before any attention weight is read.** Observation only: the
direction (2026-11-26) asks for the prover's confidence, log-probability and
**attention** signals around the Lean failure, described, with no usability bar and no
verdict. This record is item 2 of that map: the attention read, the one signal never
measured here. Module: `leansignal/features/failure_attention.py`. Run folder outside Git:
`work/leansignal-386b-attention`. The token-signal half of the same direction
is a separate record (the live `exp/386-map` track).

## Question

At the line Lean rejects, where does the prover's attention go — to the theorem statement,
to its hypotheses, to its own earlier proof lines, to the tokens immediately before the
line — and how does that compare with the same relative position of the same theorem's
passing attempt? Does it move as the failing line is approached? Reported as observations
of what is there.

## Population

The matched population of the hidden-state read (361, `data/pairs.json` there): the rows
are 361's own, rebuilt through `error_states.bank_pairs` so they are row-identical to
361's, and the read is a subset of the token-signal map's attempts (the token map, 386,
accepts 72 more failures on its own exact-span rule) — not the identical rows. For a failed
attempt with a first Lean error in the proof body, un-truncated saved messages, a restorable
code block and
a token alignment, the target is the last token before the error line, which must be a line
boundary; the passing siblings are one to two passing attempts of the same theorem with a
line boundary within **±2%** of the failed target's relative position. The population is
rebuilt by `pairs` (which imports `error_states.bank_pairs`, so the rows are the same by
construction) and extended with the token span of every raw code line. Banks:

| bank | split | failed attempts | sibling plants | role in the read |
| --- | --- | ---: | ---: | --- |
| Goedel miniF2F | valid | 371 | 678 | both provers, valid |
| DeepSeek miniF2F | valid | 354 | 588 | both provers, valid |
| Goedel miniF2F | test (sealed) | 567 | 1,002 | both provers, sealed |
| DeepSeek miniF2F | test (sealed) | 455 | 810 | both provers, sealed |
| ProofNet# | test (Goedel only) | 146 | 245 | descriptive third bank (hard) |

2,666 unique saved attempts, 5,216 role instances. Valid and sealed banks are kept
separate in every table. Attempts whose prompt has no parseable theorem declaration are
excluded and counted; no row is imputed. (This table is the population the plan first froze;
[AMENDMENT.md](AMENDMENT.md) records the printed-error rebuild — 2,847 attempts, 5,668 role
instances — that superseded it before any attention weight was read and is the frozen
population now.)

## Query sets

For an attempt and its target line index `i` (the error line for a failure; the matched
line for a sibling), the query tokens are:

| set | tokens |
| --- | --- |
| `dec` | the token immediately before line `i`'s first token: the token whose row predicts the line's first token (the newline token before the line in essentially all roles) |
| `-2`, `-1` | the first 16 tokens of raw code lines `i-2`, `i-1` |
| `0` | the first 16 tokens of line `i` |
| `+1` | the first 16 tokens of line `i+1` |

A line's query tokens are the line's own bytes: the token containing its first byte through
the token containing its last byte (`359`'s `error_tokens` span is not used here — it keeps
the preceding newline token and drops the last content token). The newline before the line
is the `dec` frame instead, so `dec` and the line's first token are distinct queries.
A token straddling the line boundary counts in the line it starts, so a merged newline stays
with the line it opens.

`+1` is declared **post-hoc as the generated continuation**: it is not information the
model had at the failing step, so it is reported separately and never used to characterise
the failure locus. A set that does not exist (line missing or empty) is reported, not
imputed. Capping each line at 16 tokens bounds the query rows to at most 65 per role
(four 16-token line frames plus `dec`).

## Key partition

For a query token `q` with its own line start `L(q)`, the keys `0..q` are partitioned into
six contiguous ranges (so the six masses sum to 1 per head):

1. `prompt_pre` — the prompt before the theorem declaration (chat template, instruction,
   imports, docstring);
2. `statement` — the theorem declaration, from `theorem` to `:=` in the rendered prompt,
   parsed by bracket depth so a `:` inside binders is not mistaken for the type colon;
3. `prompt_post` — the prompt after the declaration;
4. `own_far` — the prover's own output before the 20 tokens immediately preceding its line;
5. `own_recent` — the 20 tokens immediately before its line;
6. `own_line` — the current line's tokens already generated, `L(q)..q`.

Within `statement`, two sub-masses are reported: `binders` (the theorem name and its
argument binders, up to the depth-0 `:`) and `type` (the type after that colon). For `dec`,
`q = L-1`, so `own_line` is empty by construction. The statement span is computed from the
chat-templated prompt text with the model's own tokenizer and byte lengths
(`lemma_analysis.token_bytes`); a theorem whose declaration cannot be parsed excludes its
attempts and is counted.

## Signals

Per query token, per selected layer, per head: mass to each of the six key groups (and the
two statement sub-masses), the entropy (nats) of the full key distribution, and the largest
single-key mass. Selected layers are the quarter depths (1-based 9/18/27/36 for Goedel's
36-layer Qwen3, 8/15/23/30 for DeepSeek's 30-layer Llama). Stored as float16 per attempt.

## Aggregation (what the record reports)

For each bank, prover, role (failed target / matched sibling), query set and layer: the
mean over its query tokens and heads of each group mass, entropy and top-1 mass; and, for
failed minus sibling at the same line offset, the paired theorem-clustered mean difference
with a 4,000-replicate bootstrap 95% interval. The movement across `-2 .. +1` is the same
averages by query set. No AUROC, no threshold, no usability bar, no decision rule: the read
is descriptive, and a difference between a rejected line and a passing line is reported as
an observation about the two kinds of line, not as a cause of the failure.

### Error-class split (added 2026-11-27, before any attention weight was read)

The pooled cells mix two line kinds that 386c/386d separate: a refused flat tactic step
and a block opener whose `unsolved goals` summary is emitted when the proof ends. The same
cells are therefore also reported within each failure class, for every bank:

- **Class** is the header at the aligned line under the map's own convention — the first
  header Lean **printed**, classified by `386c`'s `class_of_printed` vocabulary
  (`tactic-failed`, `unsolved-goals`, `type-mismatch`, `unknown-name`, `parse`, `other`).
- **Cells.** The identical `query_set × layer × metric` cells and failed-minus-sibling
  theorem-clustered intervals, computed separately for each class, from the same
  per-attempt arrays and the same bootstrap seed.
- **Reporting threshold.** A class is reported in a bank when it has at least 20 failures
  there — the class's own count, not each query label's. A reported class's cell for one
  label can have fewer rows (the `-2`/`-1` labels need earlier lines before the target);
  the cell's own `n` says how many, and no row is imputed. Every class's total and every
  skipped class with its count are written into `observations.json` (`class_failures`,
  `classes_skipped`), so nothing is dropped silently. The two main classes clear the
  threshold in every miniF2F bank; the residual classes appear only where they are large
  enough. The population is a subset of the token map's (2,847 vs 2,897 unique attempts),
  so the per-bank counts are close but not identical.
- **What it is for.** Whether an attention difference at the rejected line is carried by
  one line kind or holds across both — the separation test 386i still faces for the token
  mark. It adds no threshold, verdict or decision rule.

The split was specified while the extraction was queued and before any attention weight
was read; the freeze below pins this plan, the module that computes it, the classifier that
assigns each failure its class, and the 20-failure reporting threshold.

### Length control (added 2026-11-27, before any attention weight was read)

A group mass is a fraction of the query's attention over every earlier key, and the failing
attempt is longer than its plant at the same relative position: the median per-pair ratio of
the failure's own-prefix length (generated tokens before the query at label `0`) to its
plants' is 1.05-1.22 across the five banks, and only 17-23% of pairs agree within 10%. If attention were spread over the
context, a longer own transcript would mechanically raise the `own_*` fractions and lower the
`prompt_*`/`statement` fractions, so a failed-versus-plant difference in a group mass is not
by itself an allocation difference. Every label therefore also reports:

- **Own-prefix length.** For the failure and the mean of its plants, the mean generated-token
  index of that label's query tokens (the number of the model's own tokens before the query).
  Medians only; no test, no bar.
- **Length-matched cells.** The identical `query_set × layer × metric` paired cells and
  theorem-clustered intervals recomputed on the pairs whose failure and mean-plant own lengths
  agree within 5, 10 and 20% of the larger. The rule is pair-level (failure against the mean
  of its plants); a kept pair keeps every plant; a tolerance with no rows is omitted, and each
  cell carries its own n. No class crossing: the class split and this control are two separate
  sensitivities, not one crossed table. The full-population cells are unchanged.

The control removes the key-count component only; it does not match line content, tactic, or
length beyond the query prefix, and the matched subsets are small (17-23% of the pairs at 10%,
about a third to a half at 20%), so the full-population cells remain the primary description
and the matched ones price the confound. It adds no threshold, verdict or decision rule.

Specified while PBS `XXXXXX` was queued and before any attention weight was read; the freeze
pins this plan, the module that computes it, and the population.

## Extraction

One teacher-forced forward pass per unique attempt through the prover, cut at the last
query token (the model is causal, so every earlier position's attention is unchanged). The
attention output is the model's own `scaled_dot_product_attention`; the attention rows for
the selected query positions are recomputed from the same q/k inside the attention call and
aggregated immediately, so the full `n x n` weight matrix is never materialised. Every
attempt's pass aborts the job on a broken invariant before any row is written: all selected
frames filled, six group masses summing to 1 (±2e-3), query positions inside the cut
sequence, and the attempt's statement span equal to the frozen one. The extraction is
resumable and stops before the job's wall limit. The self-test compares the selected-row masses, entropy and top-1 against a
directly materialised reference on tiny random-weight Qwen3 and Llama models, and the
attention output against the stock eager path.

## Freeze and read discipline

`freeze` hashes this plan, the module, the tokenizers and the population file (rows,
sibling plants, line spans, statement spans, exclusions) before any attention weight is
read. `extract` and `analyse` refuse a mismatch. The record's result is written once, by
`analyse`, from the frozen extraction.

## Compute

Free `auto_free` queue on the GPU cluster: one A40-class GPU, one job of at most 5.5 h wall; the
extraction resumes in a second job if it is cut short. 2,666 forward passes at roughly 1-2 s
each, no generation, no Lean call, no API. Storage about 1 GB outside Git for the per-attempt
arrays. CPU work (population, analysis) is minutes on the login node.
