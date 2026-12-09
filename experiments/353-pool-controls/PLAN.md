# 353: what carries the pool's agreement signal - length, generic style, or theorem-specific consensus?

**Status: declared descriptive control read. Not a new frozen confirmation.** The three banks were
already read by 340 and 344; this record asks a *control* question about the same saved attempts
and makes no new outcome-bearing measurement. Every read below is fixed in this file before the
module is run, and `freeze` hashes this plan, the module and the three bank inputs.

## Why

The submission's pool claim is that a finished attempt becomes identifiable through agreement with
its siblings, and 340/344/345 report `text5` at AUROC 0.623 / 0.669 / 0.621 on the three sealed
banks while proof-body length (`body`) is a weaker, separate signal (0.577 / 0.562 / 0.569). Two
objections are not answered by that table:

1. **Length.** Are the two scores the same thing? A proof that passes may be shorter, and shorter
   proof bodies may also agree more with their siblings; `text5` has never been read *controlling
   for* `body`.
2. **Generic style.** `text5` compares an attempt only with its own theorem's siblings, so a proof
   that simply "looks like a Lean proof of anything" (common tactics, common Mathlib names) scores
   high on it. Is the signal theorem-specific consensus, or generic proof style? 345's tactic-only
   and statement-echo ablations do not separate these: they restrict *which* tokens are compared,
   never *which proofs* are the reference.

The goal is a robustness statement for the talk ("the agreement signal is not just length") and a
mechanism bound: how much of `text5` is agreement about *this theorem*.

## Population

The identical loaded-attempt populations and mixed-theorem sets of the two records:

| bank | run folder | source record |
| --- | --- | --- |
| `goedel-minif2f-test` | `data/002-rollouts-v2-20261114` | 340 (sealed) |
| `deepseek-minif2f-test` | `data/054-second-prover-test-20261114` | 340 (sealed) |
| `lean-workbook-test` | `data/129-lean-workbook/bank` | 344 (sealed) |

Loaded attempt = 144's rule: `finish_reason == stop`, the code restores with `full_code`, and the
restored code's sha256 equals the verifier row's `code_sha256`. Mixed theorem = at least one pass
and one failure among the loaded attempts; only mixed theorems enter the read. The split is `test`
for all three banks.

## Features (all label-free, computed from saved generation only)

- **`text5`** = 340's instrument: mean Jaccard of the attempt's proof-body 5-word shingles with
  each sibling's. Proof body = the code after `theorem_header_end`, statement excluded.
- **`body`** = proof-body whitespace-token count; read as a negative-length signal (shorter ranks
  higher), as in 340's secondary.
- **`text5_cross`** = mean Jaccard of the attempt's proof-body 5-word shingles with a **fixed
  reference set `R`** of 16 attempts drawn from *other theorems of the same bank*. `R` is built by
  `random.Random(353)` sampling 16 distinct mixed-theorem names (sorted) of the bank and taking
  each one's lowest sample id; every attempt in the bank is compared with the same `R`, minus any
  reference attempt belonging to its own theorem (at most one). This is the same proof-text
  instrument with a reference pool that shares only the prover, not the theorem; it measures
  "how much this proof looks like this prover's other proofs".
- **`text5_specific`** = `text5 - text5_cross` (raw difference; both are mean Jaccards, so the
  subtraction is on one scale). Reported descriptively; the decision read for the cross question is
  the paired within-vs-cross AUROC difference, which does not depend on the scale.

## Reads (fixed before the run)

1. **Reproduction gate (hard).** Recompute `text5` and `body` AUROC and the keep-max-`text5` policy
   counts on each bank and require an exact match to the committed records (1e-9 on AUROC, exact on
   solved/expected): Goedel `0.6230243485689876` / `0.5774241777018368` / `80` of `73.549`;
   DeepSeek `0.6694033935413246` / `0.5617131910235359` / `67` of `56.969`; Lean Workbook
   `0.6207253886010363` / `0.5694300518134715` / `52` of `44.339`. If any gate fails the read
   stops and nothing is written.
2. **Length control.**
   - `corr_text5_logbody`: mean within-theorem Spearman correlation between `text5` and
     `log(body)` over theorems with at least 3 attempts and non-degenerate values; equal weight per
     theorem.
   - `auroc_resid_text5`: within each theorem, ordinary least squares of `text5` on `log(body)`;
     the residual's within-theorem pass/fail pair AUROC. **SURVIVES LENGTH** if, on both sealed
     miniF2F banks, the point is at least 0.55 and the 95% lower bound is above 0.50;
     **ATTENUATED** otherwise. (0.55 is the project's AUROC floor; 0.50 is chance.)
   - `auroc_matched_text5`: the same AUROC restricted to pass/fail pairs whose proof-body ratio is
     inside `[0.8, 1.25]` (a matched comparison, ties 1/2). Reported with pair and theorem counts;
     the same SURVIVES LENGTH / ATTENUATED rule applies to this read.
3. **Cross-theorem control.**
   - `auroc_text5_cross`: within-theorem pair AUROC of the cross-theorem score.
   - `delta_within_minus_cross`: theorem-clustered paired bootstrap of
     `auroc(text5) - auroc(text5_cross)` over the same theorem set (4,000 replicates, percentile 95%).
   - `auroc_text5_specific` and the keep-max-cross policy, descriptive.
   - **THEOREM-SPECIFIC** if, on both sealed miniF2F banks, the cross point is below 0.55 and the
     within-minus-cross difference's lower bound is above 0; **PARTLY GENERIC** otherwise.
4. **Policies (decision-relevant).** For each bank, keep-the-best solved count and gain over the
   theorem's own pass rate, theorem-clustered bootstrap (4,000, seed 353): max `text5` (gate),
   shortest body (`-body`), and an equal-weight within-theorem rank sum
   `rank(text5) + rank(-body)` (average ranks for ties). The combined policy is the one read that
   would show whether length adds anything to `text5` at the decision level; a positive combined
   gain minus the `text5` gain is a descriptive estimate, not a verdict.

All intervals are 95% percentile theorem-clustered bootstraps unless stated. `body` reads are
oriented so that higher means shorter (the direction the AUROC points).

## What this read cannot say

- It is **post hoc on already-read banks**: no verdict here is confirmatory and none may be quoted
  as a frozen result. It bounds the mechanism of `text5` on these three synthetic/benchmark pools.
- Matching on body ratio and residualising on log body control for length **as measured**, not for
  difficulty, lemma content, or memorisation; a theorem's own proof idioms can still be length-linked.
- `text5_cross` uses 16 reference proofs of other theorems; it is a *generic-style* probe, not a
  theorem-independent "quality" measure. A low cross score does not prove the within score is about
  the mathematics of the theorem; it bounds how much of it is shared with other theorems' text.
- Lean Workbook Plus is synthetic and may share idioms with the provers' training data (344), so
  that bank bounds a family, not external human benchmarks.
- No GPU, Lean verification, generation or model call; reads only committed generation and
  verifier rows.

## Compute plan

CPU only: three bank loads (~1.4k generation and 1.4k verify files), shingle computation, and
4,000-replicate bootstraps. Expected wall time under 15 minutes on the login host; no Lean, no GPU,
no API. Storage: the record and its one JSON, well under 1 MiB.
