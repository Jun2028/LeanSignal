# Experiment 176 (F1): held-out replication of re-formalisation

Status: **frozen** by the merge that adds this file and `freeze.json`, before
any block is generated. Record 176. The recipe and the
verdict rule are the issue's; its open points are fixed here.

## What was read before this plan

166's plan, harness and record, and [sample-counts.json](sample-counts.json).
The banks' generation rows were read to place each attempt's boundary and cut
point. No verdict of the sealed ProofNet# test bank (145) was opened: the
harness refuses to read its `verify/` folder outside `analyse`, so its files are
hashed, not read. A mock harness check ran (development ProofNet# bank posing as
sealed; dev log).

**Disclosure.** Goedel-Prover-V2-8B and DeepSeek-Prover-V2-7B on miniF2F-test
were labelled and read before, by 051, 107, 122 and 131. No U-recipe choice
used those labels: 166 froze it on development banks and F1 copies it.
ProofNet# test (145) has had no outcome read and is reported on its own.

## Question

Does 166's compression gain hold on held-out banks? Branch each attempt at its
own reasoning→code boundary, resample only its final Lean block (no error
feedback), and compare the outcome-blind U arm with fresh sampling at equal
generated tokens.

## Banks (hashes in `freeze.json`)

| key | prover | bank | theorems | status |
| --- | --- | --- | --- | --- |
| `goedel-proofnet-test` | Goedel-Prover-V2-8B | ProofNet# test, `145-proofnet-test` | 156 | **sealed** |
| `goedel-minif2f-test` | Goedel-Prover-V2-8B | miniF2F-test, `002-rollouts-v2-20261114` (`gen/test`) | 244 | read before |
| `deepseek-minif2f-test` | DeepSeek-Prover-V2-7B | miniF2F-test, `054-second-prover-test-20261114` | 244 | read before |

16 attempts per theorem (016 policy); Goedel pooled = the first two (400
theorems).

## Sample (frozen; `sample.jsonl`, `boundary-*.jsonl`)

- **Attempts:** a theorem's first 8 by sample index, in scope if the attempt
  stopped normally and has at least two Lean blocks (166's `scope`).
- **Sealed bank: every theorem**, no verdict read (1,092 in-scope attempts of
  1,248; 156 not stopped).
- **Read banks: theorems solved 16 of 16 are skipped**, as 166 did (Goedel 76,
  DeepSeek 85); that uses verdicts read long ago and changes no reported number,
  since such a theorem never spends a slot and enters the replay solved under
  every policy. The skip saves about 3 GPU-h, keeping DeepSeek
  inside the cap. In-scope attempts: Goedel miniF2F-test 1,297 (168 theorems),
  DeepSeek 1,270 (159).
- **Boundary** (166's, unchanged): the prefix ends with the opening fence line
  of its last Lean block; token-exact against the saved `token_ids` (counts in
  `boundary-summary.json`).

## The cut arm (sealed bank only; `boundary-goedel-proofnet-test-cut.jsonl`)

- **Attempts:** each theorem's first 4 in-scope attempts by sample index.
- **Cut point:** the position just after `.`, `!` or `?` plus whitespace, or
  after a blank line, inside the prefix and outside fenced code, nearest the
  prefix's first ⌊0.5 × prefix tokens⌉ tokens (ties: earlier), mapped to the
  longest token prefix whose decoding is a prefix of the text there.
- **Forced header:** `\n\n### Complete Lean 4 Proof\n\n```lean4\n`, tokenised on
  its own and appended (Goedel's own heading, in all 1,856 two-block stopped
  development miniF2F-valid attempts).
- **Prefix tokens** charged to a cut block: generated tokens before the cut plus
  the forced tokens.

## Generation (frozen)

- **m = 4 blocks** per in-scope attempt (and per cut attempt), k = 0..3.
- **Protocol of the bank** (166's, unchanged): vLLM 0.8.5.post1 V0, BF16,
  temperature 1.0, top-p 0.95, no stop string, **prefix caching off**, no
  preemption (refuses if the KV cache cannot hold all sequences), `max_num_seqs`
  18 (Goedel, 006's clean settings) and 7 (DeepSeek, its bank's), `max_tokens` = the remaining context (40,960 /
  32,768). Seed per block `sha256("f1/<bank>/<theorem>/<sample>/<k>")[:8]`.
- **Order inside a model's jobs:** U blocks k ∈ {0, 1} of both Goedel banks,
  then k ∈ {2, 3}, theorems in the seeded order `sha256("f1-order/<bank>/<theorem>")`;
  then the cut arm the same way. **DeepSeek last.**
- **Jobs:** one study GPU via `submit_study.py`, one job at a time: Goedel one
  job of at most 12 h walltime (a second if needed), then DeepSeek. Before each
  submission, used GPU walltime + the new job's walltime must be ≤ **16 GPU-h**;
  `--max-seconds` stops it 20 minutes before its walltime.
- **Planning estimate** (166's block rates): Goedel U 9,540 blocks ≈ 9.6 h,
  cut ≤ 2,496 ≈ 2.5 h, DeepSeek 5,080 ≈ 2.8 h; total ≈ 14.9 GPU-h.

## Verification (frozen)

166's: the 016 policy (Lean 4.9.0, Mathlib `f0957a7`, pinned archive
`d48db361…`; `maxHeartbeats` 400,000; 300 CPU-s; return code 0 and axioms
within `propext`, `Classical.choice`, `Quot.sound`), `rollouts.full_code`
(last Lean block, statement restored, `apply?`/`exact?` rejected); a block
that does not stop normally fails. `splice.compile_code` through
`scripts/lean_slots.py`, 144's 300 s silence watchdog (killed, retried once;
a second silence fails). Identical code compiles once (cache by code hash); code
identical to a read bank's attempt takes that bank's verdict;
**the sealed bank's verdicts are never used as a cache.** Run on login-2
as a systemd user unit, **3 workers while 167 verifies** (5 otherwise).
Status checks count rows only; no pass count is looked at before `analyse`.

**Lean projection:** about 17,100 rows, about 15,000 compiles ≈ 45 CPU-h, about
16 h wall at 3 workers; limit 48 h of Lean wall.

## Policies replayed at equal generated tokens (frozen)

166's replay, unchanged for Fresh, R and U (`reformalise.replay`'s draws, in
order, self-tested), seeded `sha256("f1-replay/<bank>/<theorem>")`,
200 orderings per theorem. Unit = the theorem's mean output tokens over its
16 attempts. Budgets 4 and 16 units. **Prefix charges λ ∈ {0, 0.1, 0.3, 1.0}**
(1.0 = full re-prefill): a block costs `g + λ·p`. Stop at the first item
that would exceed the budget. Score = share of orderings solved, summed over
theorems (skipped and always-solved theorems included).

- **Fresh:** the bank's attempts (0-7 permuted, then 8-15 permuted).
- **U** (primary arm): after each failed in-scope fresh attempt (index 0-7),
  all 4 blocks of the next attempt in a seeded, outcome-blind permutation of
  the theorem's in-scope attempts.
- **R:** the 4 blocks of the attempt that just failed (reported).
- **U4:** U's slots, the pool limited to the first 4 in-scope attempts (the
  cut arm's attempts); slots after the pool is spent are empty.
- **C** (cut arm): U4's slots and pool with the cut blocks.

**Interval:** theorem-clustered paired bootstrap, 2,000 replicates,
stratified by bank, seeded, 95% percentile, of Σ(A − Fresh)/n in pp.

## Frozen rule (applied once, Goedel pooled, 16 equivalents)

- **CONFIRMED:** U − Fresh at λ = 0.3 ≥ +1.0 pp with 95% lower bound > 0,
  and the λ = 0.3 point estimate is positive in each Goedel bank separately.
- **PARTIAL** ("partially confirmed"): the pooled λ = 0 lower bound is > 0
  but CONFIRMED fails.
- **NOT CONFIRMED:** the pooled λ = 0 lower bound ≤ 0. R1 stays a
  development-bank finding.
- **INCOMPLETE:** a Goedel bank has no complete m ≥ 2 (see shrink rule).

The verdict is the record's first line. It feeds the venue decision of
2026-12-07.

## Named secondaries (reported, not in the rule)

- U − Fresh on each bank alone (sealed ProofNet# test, both miniF2F-test);
  every λ and both budgets.
- C − Fresh, C − U4 and C − U on the sealed bank (cut at half).
- R − Fresh and R − U per bank.
- **Cost:** Lean CPU and wall per arm against the banks'; expected Lean
  candidates and generated tokens per theorem per policy at 16 equivalents
  (λ 0 and 0.3); **generator GPU-seconds per solved theorem**: tokens spent ×
  per-token generator seconds from the banks' records (145's two shards,
  054-test); blocks from F1's jobs.
- Near-copies (≥ 0.9 normalised edit similarity to the attempt's own final
  block; 166's definition) per bank, arm and stratum; variance split
  (between/within plan) and block pass rate by the original verdict.

## Shrink rule (label-independent; 166's)

If the GPU cap or Lean limit would be passed, a bank (or cut arm) without all
k ∈ {2, 3} blocks generated and verified is analysed with m = 2; if m = 2 is
incomplete, theorems missing a k < 2 block are dropped from all arms of that
bank and the drop is reported. Never m < 2. DeepSeek is dropped entirely, and
said so, if fewer than 2 blocks per attempt fit.

## Compute and limits

- One study GPU (167 holds the other), at most 16 GPU-h; no paid API.
- Lean: `lean_slots.py`, login-2, systemd user units, ≤ 48 h wall; one
  disposable cache from the pinned archive, metered, removed after use.
- Generated text: `work/f1/work`, outside Git; reduced to
  per-block rows without text after the record merges, as 166 did.

## Commands

```sh
python3 scripts/reformalise_f1.py analyse --work work/f1/work \
  --out experiments/176-f1-replication/analysis.json # once
```

Other commands: `dev_log.md`.
