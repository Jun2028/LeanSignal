# Experiment 131: near-duplicate audit of miniF2F-test, test abort headroom, clean-subset B1-B3

Status: **frozen** 2026-11-15 by the commit that adds `freeze.json` (hashes of
`scripts/near_duplicates.py` and `posthoc.py`), before any overlap was
computed and before anything was joined to outcomes; **run once**
([result](README.md)). Record 131, under the
**recorded exception** of 2026-11-15 in strategy.md.
Everything on the two used test banks is **post hoc, descriptive**, computed
after the sealed analyses (051, 107), reported whatever it shows; it changes
no confirmatory claim.

## What was read before this plan

- The 244 miniF2F-test statements (identical `lean4_code` in the 051 and 107
  banks) and their published outcomes; no corpus overlap was computed or
  looked up.
- Corpus metadata only (Hugging Face listings, sizes, README cards, parquet
  schemas, one DeepSeek-V1 row). No corpus row was matched to a test
  statement; the test side was parsed once to check every theorem yields one
  declaration and a non-empty docstring (it does).

## Questions

1. **Audit.** Which miniF2F-test statements have a near-duplicate, formal or
   informal, in the public corpora the two provers report training on?
2. **Test headroom.** What is 006's oracle abort headroom `H(4096)` (and its
   curve) on the two sealed test banks, beside valid's 0.080?
3. **Clean-subset sensitivity.** Do B1-B3 hold on the theorems the frozen
   rule below marks clean?

Why: review-11 W4 (near-duplicates) and W6/Q10 (test headroom)
(review).

## Corpora (acquisition, purpose and retention recorded before download)

| key | source (Hugging Face dataset) | size | why |
| --- | --- | --- | --- |
| `lean_workbook` | `internlm/Lean-Workbook`, `lean_workbook.json` (Workbook 57,321 + Plus 82,893) | 94 MB | STP and Goedel train on it; already on disk from 129 (`…/leansignal/129-lean-workbook/source`), read in place |
| `goedel_pset` | `Goedel-LM/Goedel-Pset-v1` (1.73 M, formal + informal) | 827 MB | Goedel-Prover-V2's statement source |
| `deepseek_v1` | `deepseek-ai/DeepSeek-Prover-V1`, `dataset.jsonl` | 20 MB | DeepSeek-Prover's released training data |
| `stp` | `kfdong/STP_Lean_0320` (3.26 M rows) | 1.74 GB | STP's final training set; Goedel distils DeepSeek on STP |
| `numina_lean` | `AI-MO/NuminaMath-LEAN` (104 K, formal + informal) | 78 MB | further public formal corpora of the same Numina problems |

Downloads go to `data/131-corpora`
(about 2.7 GB), each file's sha256 recorded. Retention: disposable; the corpora
and derived statement tables are deleted once this record is merged. Git keeps
the hashes, counts and matched pairs (names and similarity only). DeepSeek-Prover-V2's
own training data, Goedel-Prover-V2's own synthetic data and any pretraining
data are not released and cannot be audited.

## Method (frozen with this plan)

Code: `scripts/near_duplicates.py` (`extract`, `match`, `--self-test`);
its sha256 is recorded in `freeze.json` with this plan's commit.

**Test side.** For each of the 244 bank theorems: the formal statement is
the `theorem` declaration of `lean4_code`; the informal statement is its
`/-- … -/` docstring.

**Corpus side.** Every `theorem`, `lemma` or `example` declaration found in
any string field of a row (Lean text of statements, proofs and prompts) is a
formal statement. Informal statements are the corpus's informal field
(any string field whose name contains `informal` or `natural`, which
covers `natural_language_statement` and `informal_statement`, and
NuminaMath-LEAN's `problem`, passed as `--informal-field problem`) plus every Lean
docstring or block comment `/- … -/` in its Lean text. Identical normalised
statements are counted once per corpus.

**Formal normalisation.** Strip comments; take the text after the
declaration name up to the first `:=` (or `where`) at bracket depth 0 that
does not belong to a `let x := v` inside the statement;
apply a fixed spelling table (ASCII operators to Unicode, `fun`/`λ`, `=>`/`↦`
to `,`, `Nat`/`Int`/`Real`/`Rat`/`Complex` to ℕ ℤ ℝ ℚ ℂ, and strip the
namespaces `Real.`, `Nat.`, `Int.`, `Rat.`, `Complex.`, `Finset.` from
identifiers); tokenise into identifiers, numbers and single symbols; rename
every name bound by the statement (identifiers in a binder group `( … : …)`,
`{ … : …}`, `{x | …}`, `[ … : …]`, `⦃ … : …⦄`, and the run of names after
`∀ ∃ ∃! λ ∑ ∏ Σ Π let`) to `v0, v1, …` in order of first occurrence, also as
the root of a dotted name (`a.den`). Shingles are token 3-grams (a statement
shorter than 3 tokens is one shingle).

**Informal normalisation.** Lowercase; drop `$`, braces, `\left`,
`\right`, `\displaystyle` and LaTeX spacing commands; map `\dfrac`/`\tfrac`
to `\frac`, `\le`/`\ge` to `\leq`/`\geq`; remove a final clause
`show that it is …` (miniF2F's answer convention); tokenise into words,
numbers, LaTeX commands and single symbols. Shingles are token 5-grams.

**Similarity**, with `A` the test statement's shingle set and `B` a corpus
statement's: Jaccard `J = |A∩B| / |A∪B|` and containment
`C = |A∩B| / |A|` (the test statement inside a longer corpus statement).
Computed exactly for every pair that shares at least one shingle of `A`'s
prefix filter (which loses no pair above the loosest threshold).

**Thresholds (frozen).**

| tier | formal (3-grams) | informal (5-grams) | use |
| --- | --- | --- | --- |
| exact | identical normalised token sequence | identical normalised token sequence | reported |
| **near (primary)** | `J ≥ 0.70`, or `C ≥ 0.90` with `|A| ≥ 10` | `J ≥ 0.50`, or `C ≥ 0.80` with `|A| ≥ 8` | **defines the clean subset** |
| loose | `J ≥ 0.50`, or `C ≥ 0.75` with `|A| ≥ 10` | `J ≥ 0.30`, or `C ≥ 0.60` with `|A| ≥ 8` | reported only |

**Clean-subset rule (frozen, outcome-blind).** A test theorem is *flagged*
if any corpus holds a primary-tier match, formal or informal. The **clean
subset** is the unflagged theorems. It is fixed by `match` from statements
alone, written to `overlap.json` and committed before any outcome is joined
to it.

Reported per corpus and in union: theorems matched at each tier (formal,
informal, either), the primary-tier names, and the best matching corpus
statement for each; matches are not hand-edited.

This is a **lower bound** on exposure: n-grams miss re-formalisations,
paraphrases and translations, unreleased data cannot be audited, and a match
shows availability, not training.

## Test headroom (exception item 1)

`scripts/early_abort.py` unchanged (sha256 `424031bc…`, as pinned by 051's
and 107's `freeze.json`): `load_bank(run, 'test', 16, sealed_ok=True)`
then `headroom(theorems, boot=2000)` (same `S*` = ceil(0.95 `S_max`), same
2,000-resample theorem bootstrap, seed 0), on

- Goedel: `R = …/leansignal/002-rollouts-v2-20261114` (051's bank);
- DeepSeek: `DT = …/leansignal/054-second-prover-test-20261114` (107's bank).

Reported: `H(p)` for every prefix with its interval, the 0.90 and 1.00
targets, classes and the random-abort row, as 006 reports them, beside
valid's `H(4096)` = 0.080 (0.007 to 0.254). As a check of the call path,
the same call on Goedel's valid bank must reproduce 006's `valid-clean.json`
headroom. No cost variants or feature baselines are computed.

## Clean-subset B1-B3 (exception item 2)

`scripts/dissociation_test.py` unchanged (sha256 `d6e3b247…`, 107's
`freeze.json`; it reproduces 051's output key for key, 107's plan). For each
prover, the inputs, loading and fits are exactly those of the frozen run
(051: layer 27, train pool 16, `R`, `R_FEAT`; 107: `--layer 23
--train-pool 16`, `DV`, `FV`, `DT`, `FT`; B3's pinned MiniLM revision
`1110a243`, every file hash checked against `ENCODER_SHA256`). Then, as
`part_public` does for the 160 unlisted theorems, with the clean subset in
their place:

    ste = ste_fit_apply(train, evalb, st) # fitted on valid only
    sub, sf = subset_by(evalb, ef, lambda t: t.name in clean)
    part_between(train, tf, sub, sf, BOOT, ste=ste[keep])

Only B1-B3 are kept from the output: the prompt, S and `STE:cv` AUROCs, the
two differences, the never/solvable counts and the three decisions, with
051's rules (B1 lower 95% bound > 0.75; B2 and B3 in fixed sequence, lower
bound > 0). The same call on the full test bank is run first as a check: it
must reproduce the frozen run's B1-B3 numbers in `test.json` (051, 107). No
within-theorem part, no B4, no allocation; the unchanged function's
within-family and never-vs-mixed rows are dropped unread.

**Stated in advance:** a small clean subset may make B1-B3 fail on power
alone; that is not evidence against the sealed results, nor is a pass a
confirmation.

## Order of operations

1. Commit this plan, `near_duplicates.py` (self-test passing), `posthoc.py`
   and `freeze.json` (script hashes); that commit is the freeze.
2. Download the corpora (sha256 each); `extract` each; check extraction counts
   and a sample of extracted statements (corpus side only); a bug found here
   is fixed as a logged amendment before step 3.
3. `match` once: writes `overlap.json` with the flagged list and the clean
   subset. Commit it.
4. Headroom on both test banks (valid reproduction first), and clean-subset
   B1-B3 for both provers, once each, CPU only (login-2 user units).
5. Write the result; delete the corpora.

## Compute

CPU only, no GPU, no Lean, no API. Wall, CPU and peak memory per step and
the storage used are recorded in the dev log.
