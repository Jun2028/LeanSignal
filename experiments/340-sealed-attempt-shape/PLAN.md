# 340: does sibling proof-text agreement pick the passing attempt on the sealed test bank?

**Pre-registered 2026-11-25, frozen before any sealed verdict is joined to a feature.** This is the
one confirmatory read of the development finding in [339](../339-attempt-consensus/README.md); it
runs once and its result is final.

## Why

339 read cross-attempt agreement on the development banks. Its frozen primary (`support`, the
share of siblings stating each of an attempt's lemmas) was small: 0.569, UNDECIDED. But two
post-hoc descriptives were much larger, and one of them is decision-relevant:

| read on the Goedel development pool (161 mixed theorems) | result |
| --- | --- |
| mean 5-word proof-text agreement with siblings (`text5`), within-theorem AUROC | 0.677 [0.644, 0.715] |
| keep the max-`text5` attempt: solved theorems | **124 of 161**, versus **101.7** expected from a uniform pick |
| same, DeepSeek development pool (92 mixed theorems) | 69 versus 65.0 |
| proof-body length alone (shorter is better), same policy | 103 versus 101.7 |

If that survives on the sealed bank, then "no tested signal ranks its attempts" is false in the way
that matters: a loop that samples 16 proofs, keeps the one that looks most like its siblings, and
checks only that one would solve materially more of the theorems where a failure is possible. If it
does not survive, the development gain was a bank-specific or noise effect and the paper's line
stands. Either way the read is cheap (CPU, saved generations) and decisive for the submission.

## Population

The sealed miniF2F-test banks, the same ones 051 and 107 read (only their Lean verdicts are read
here; no model call):

| bank | prover | theorems | mixed theorems |
| --- | --- | ---: | ---: |
| `goedel-minif2f-test` (`002-rollouts-v2-20261114`, split test) | Goedel-ProVer-V2-8B | 244 | the read reports it |
| `deepseek-minif2f-test` (`054-second-prover-test-20261114`, split test) | DeepSeek-ProVer-V2-7B | 244 | the read reports it |

Loaded attempt: `finish_reason == "stop"`, code restorable through `full_code`, sha256 equal to the
verifier row's `code_sha256` (the 144 population). Mixed theorem: at least one pass and one failure
among its loaded attempts.

## Signals (label-free, computed from the completed 16-sample pool)

- **`text5` (primary)**: mean Jaccard of the attempt proof body's 5-word shingles with each sibling's
  proof body's. The body starts after the theorem's `:= by` and excludes the shared statement.
- **`support`**: mean fraction of siblings stating each of the attempt's normalised non-trivial
  `have` lemmas (the 339 primary).
- **`jacc`**: mean Jaccard of the attempt's lemma set with each sibling's.
- **`body`**: the proof body's whitespace-token count, read as a negative-length signal.

## Reads and decision rule

- **Policy (primary)**: for each mixed theorem, keep the attempt with the highest `text5` and count
  it solved if it passed; subtract the theorem's own pass rate. The mean over theorems (equivalently
  the solved total minus the expected total of a uniform pick) is bootstrapped over theorems (2,000
  replicates, seed 340).
- **AUROC (secondary)**: within-theorem pass/fail pair AUROC for `text5`, ties 1/2, theorem-clustered
  95% interval.
- **CONFIRMED** iff, on the Goedel sealed bank, the policy gain's 95% lower bound > 0 **and** the
  `text5` AUROC point ≥ **0.60** with 95% lower bound > **0.55**. Otherwise **NOT CONFIRMED**.
- The DeepSeek sealed bank is a replication under the same rule, reported separately; the two banks
  are not pooled and neither is dropped. `support`, `jacc` and `body` are descriptive secondaries.

## What it cannot say

- Two 7-8B provers, one benchmark family (miniF2F-test), 16 samples per theorem; nothing about
  scale, other provers or other banks.
- The policy consumes the whole 16-sample pool; it is a selection rule for a fixed pool, not an
  early-abort rule, and its price (16 generations per theorem, one check) is not compared with
  checking more attempts here. 236/268 price check ordering; this read does not.
- A win does not say *why* the consensus works (standard proofs, memorised templates, or correct
  reasoning). The 72 sealed test theorems with no public near-duplicate (131) are the place to ask,
  but that subgroup is not this pre-registered primary and would need its own frozen read.
- A loss does not kill agreement features elsewhere; it kills this operationalisation at this pool
  size.

## Frozen files and commands

- Module: `leansignal/analysis/attempt_shape.py` (self-test registered in `tests/test_self_tests.py`).
- Freeze: `freeze.json` — this module, this plan, both banks' manifest and protocol, and a digest
  over every `gen/test` and `verify/test` file read.
- Read: `python3 -m leansignal.analysis.attempt_shape analyse --banks goedel-minif2f-test,deepseek-minif2f-test --freeze experiments/340-sealed-attempt-shape/freeze.json --out experiments/340-sealed-attempt-shape/analysis.json`
- Compute: CPU only; no GPU, Lean, API, generation or model call. The sealed bank trees are read-only
  under `data/`.
