# 344: does the sealed pool-agreement signal replicate on Lean Workbook?

**Pre-registered 2026-11-25, frozen before any verdict of this bank is joined to a feature.** This
is the first *sealed, non-miniF2F* read of the pool-level signal that 339 found and 340/340b
confirmed on miniF2F. It runs once.

## Why

The submission's fifth signal family is text agreement between sibling attempts: keep the proof
that looks most like its siblings and check only that one. It ranked attempts on the Goedel and
DeepSeek sealed miniF2F-test banks (AUROC 0.623 and 0.669; 340) and survived the no-public-
near-duplicate subgroup (340b). Both banks are miniF2F-test, and the open question is whether
the signal is a property of that benchmark family. If it replicates on Lean Workbook — a different
generator and distribution, and a bank whose sealed half was built and verified in 129 before the
feature existed — the pattern is not a miniF2F artifact. If it does not, the claim is bounded to
miniF2F, which the package must then say.

The feature is not tuned here: `text5` and the two reads are 340's, unchanged.

## Population

The sealed half of the 129 Lean Workbook bank (Lean Workbook Plus; `bank.json` split `test`):
**448 theorems × 8 samples**. Population is 144's — `finish_reason == "stop"`, code restorable
through `full_code`, sha256 equal to the verifier row's `code_sha256`. A **mixed** theorem has at
least one pass and at least one failure among its loaded attempts. 130 reports 85 mixed theorems
(at its 4,096-token condition) over this bank; that count is a design quantity, not an outcome of
this read.

No attempt of this split entered 339's development read (that used the bank's `valid` split, 202
theorems) or 340's miniF2F reads. The bank's declarations, generations and verifier verdicts were
frozen by 129/130; this read only joins them.

## Signals (label-free, computed from the completed 8-sample pool)

- **`text5` (primary)**: mean Jaccard of the attempt proof body's 5-word shingles with each
  sibling's proof body's; the body starts after the theorem's `:= by` and excludes the statement.
- **`support`**: mean fraction of siblings stating each of the attempt's normalised non-trivial
  `have` lemmas (the 339 primary).
- **`jacc`**: mean Jaccard of the attempt's lemma set with each sibling's.
- **`body`**: the proof body's whitespace-token count, read as a negative-length signal.

## Reads and decision rules

- **Primary — ranking.** Within-theorem pass/fail pair AUROC for `text5`, ties 1/2,
  theorem-clustered 95% interval (4,000 replicates, seed 344).
  **RANKING REPLICATES** iff the point is at least **0.60** and the 95% lower bound is above
  **0.55** — the same bar 340 used for the ranking. Otherwise **NOT REPLICATED AT THIS POWER**.
- **Secondary — decision value.** For each mixed theorem, keep the attempt with the highest
  `text5`; count it solved if it passed; subtract the theorem's own pass rate (the expected count
  of a uniform pick). The mean difference is bootstrapped over theorems (same replicates).
  **POLICY GAIN RESOLVED** iff its 95% lower bound is above 0; otherwise the point and interval are
  reported as **UNRESOLVED**.
- The ranking is primary because this bank has about 85 mixed theorems: the policy's interval is
  expected to be roughly ±8 pp here, so at this size it cannot resolve a gain below that, while the
  AUROC is the quantity the package's cross-bank sentence uses. The choice is made before the read,
  from 130's design count and 340's effect sizes, not from this bank's outcome.
- `support`, `jacc` and `body` are descriptive secondaries. No subgroup, no pooling with miniF2F,
  no second run.

## What it cannot say

- One prover (Goedel-ProVer-V2-8B), one benchmark family (Lean Workbook Plus), 8 samples per
  theorem. 8 is the practical recipe 341 prices, not 340's 16; a difference from 340 can be a
  pool-size effect.
- The bank's statements are synthetic `lean_workbook_plus` rows; their proofs may share idioms
  with the prover's training data, and this read cannot separate that from reasoning. 340b's
  clean-subgroup design is not available here.
- A win does not say *why* agreement works; a loss does not kill agreement features elsewhere.

## Frozen files and commands

- Module: `leansignal/analysis/attempt_shape_lw.py` (self-test registered in
  `tests/test_self_tests.py`).
- Plan: this file.
- Freeze: `freeze.json` — this module, this plan, the helper modules it imports, the bank manifest
  and protocol, and a digest over every `gen/test` and `verify/test` file read.
- Pilot (plumbing, no outcome): `python3 -m leansignal.analysis.attempt_shape_lw pilot`
- Read: `python3 -m leansignal.analysis.attempt_shape_lw analyse --freeze experiments/344-sealed-leanworkbook-shape/freeze.json --out experiments/344-sealed-leanworkbook-shape/analysis.json`
- Compute: CPU only; no GPU, Lean, API, generation or model call. The bank tree is read-only under
  `data/129-lean-workbook/bank/`.
