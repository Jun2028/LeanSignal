# 340: does sibling proof-text agreement pick the passing attempt on the sealed test bank?

**NOT CONFIRMED at the frozen primary; CONFIRMED on the second prover.** On the sealed Goedel
miniF2F-test bank, keeping the attempt whose proof text agrees most with its siblings solves **80 of
121** mixed theorems against **73.5** expected from a uniform pick: the ranking is real
(within-theorem AUROC **0.623**, 95% 0.576-0.667, outside the paper's ±0.10 margin) but the
solved-count gain is **+5.3 pp, 95% -1.6 to +12.3** and the frozen rule required its lower bound to
clear zero. On the sealed DeepSeek bank the same rule is confirmed: **67 vs 57.0 solved
(+10.7 pp, 95% 4.1-17.0)**, AUROC **0.669** (0.621-0.719). Pooled across both sealed banks
(post-hoc, descriptive): **+16.5 of 215 mixed theorems (+7.7 pp, 95% 2.7-12.5)**.

The universal line in the submission — "no tested signal ranks its attempts" — is therefore false.
The defensible claim is about **availability**: no signal available *before the attempt completes*
ranks it; once the 16-sample pool is complete, agreement among the proofs ranks it, modestly, on
both sealed banks.

- **Question.** 339 found on the development banks that keeping the max-text-agreement attempt
  solved 124 of 161 mixed theorems against 101.7 expected. Is that a development artifact? This
  module runs the identical read **once** on the sealed miniF2F-test banks, after a freeze hashed the
  module, the plan and every test file it reads.
- **Plan and freeze.** [PLAN.md](PLAN.md) frozen before the read; [freeze.json](freeze.json) pins
  module `986062ef…`, plan, both manifests and a digest over all 976 gen/verify test files. One run;
  no re-read, no subgroup selection.
- **Population.** The sealed miniF2F-test banks 051/107 read: Goedel-ProVer-V2-8B
  (`002-rollouts-v2-20261114`, 244 test theorems, 3,813 loaded attempts, **121 mixed**) and
  DeepSeek-ProVer-V2-7B (`054-second-prover-test-20261114`, 3,875 loaded attempts, **94 mixed**).
  Loaded attempt = 144's population (finish_reason `stop`, restorable code, sha256 equal to the
  verifier row's `code_sha256`). Mixed theorem = at least one pass and one failure among the loaded
  attempts. (This is broader than 051's 77 mixed, which was at a 4,096-token prefix.)
- **Signals.** `text5` (primary) = mean Jaccard of the attempt proof body's 5-word shingles with each
  sibling's, where the body starts after the theorem's `:= by`; `support` = mean share of siblings
  stating each of the attempt's normalised non-trivial `have` lemmas; `jacc` = mean lemma-set
  Jaccard; `body` = proof-body token count, read as a negative-length signal.
- **Rule.** CONFIRMED iff, on the Goedel sealed bank, the keep-max-`text5` policy's gain over the
  theorem's own pass rate has a 95% theorem-clustered lower bound > 0 **and** the `text5` AUROC is at
  least 0.60 with a 95% lower bound above 0.55. The DeepSeek bank is a replication under the same
  rule, reported separately; the banks are not pooled in the frozen read.

## Frozen result

| sealed bank | mixed theorems | `text5` AUROC (95%) | solved / expected | gain (95%) | verdict |
| --- | ---: | --- | ---: | --- | --- |
| Goedel miniF2F-test | 121 | 0.623 (0.576-0.667) | 80 / 73.5 | +5.3 pp (-1.6, +12.3) | **NOT CONFIRMED** |
| DeepSeek miniF2F-test | 94 | 0.669 (0.621-0.719) | 67 / 57.0 | +10.7 pp (4.1, 17.0) | **CONFIRMED** |

Secondaries on the Goedel sealed bank: `jacc` 0.526, `support` **0.506**, `body` 0.577 AUROC
(shorter passes more often). The `policy()` helper keeps the **maximum** raw body value, i.e. the
longest attempt, which solves **55 of 121** against 73.5 expected; the shortest solves 69 of 121
(-3.8 pp, -11.0 to +3.3, unresolved). **Corrected 2026-11-25:** earlier versions of this record
called 55 the "keep-the-shortest" number; see
[348](../348-length-policy-correction/README.md). The direction the AUROC points to is not resolved
as a decision gain, and the extreme against it is clearly harmful; the policy read is what decides
usefulness. On DeepSeek the secondaries are `jacc` 0.590, `support` 0.580, `body` 0.562 (keep-longest
40 vs 57.0; keep-shortest 52 vs 57.0).

Pooled post-hoc over the 215 mixed theorems of both banks: **147 solved vs 130.5 expected, +16.5
(+7.7 pp, 95% 2.7-12.5)**. Per theorem, the kept attempt passed in 147 of the 215 theorems
(68%) against a 61% uniform rate; a theorem with many passes can contribute only a small positive
difference (+1/16 at 15 passes), so the solved-count total is the readable number.

## What it means

- **For the paper.** The four model-internal families stay at chance; this is a fifth, *pool-level*
  family that ranks attempts and pays in solved theorems. The honest pattern is the availability
  split: the theorem is legible before any attempt; an attempt is legible only after the pool is
  complete, and then only through agreement, not through the prover's own confidence. The abstract's
  first sentence and the word "interchangeable" need this qualifier before the deadline, and the
  title's "Not the Proof" is now too strong. That is an authors' decision, not a record edit.
- **For 144.** Agreement does not predict *lemma truth* (0.535). It does rank *attempts* through
  the raw proof text (0.62-0.67 sealed). The two units do not contradict: a lemma can be true in a
  failing proof, and a proof's text can resemble its siblings for reasons other than lemma truth.
- **Decontamination (done, [340b](../340b-clean-attempt-shape/README.md)).** On the 72 sealed
  theorems with no public near-duplicate the ranking holds and is if anything stronger: `text5`
  AUROC 0.647 (0.562-0.734) on Goedel and 0.690 (0.579-0.787) on DeepSeek, at 30 and 21 mixed
  theorems; the solved-count gain there is positive but unresolved. The signal is not only a
  memorised-template detector, though that subgroup cannot say *why* consensus works.
- **What it does not say.** Not why the consensus works (standard proof idioms, memorised templates,
  or correct reasoning); not whether a cheaper policy (fewer samples, check the top two) keeps the
  gain; not whether a different pool statistic does better. Those are the follow-ups.

## Definition used by the table

`text5(a)`: mean Jaccard between the 5-word shingle set of attempt `a`'s proof body and each
sibling's. `support(a)`: mean over `a`'s normalised non-trivial `have` lemmas of the share of the
other loaded attempts that state it. Features are label-free and read only the saved generation.

## Compute

CPU only; no GPU, Lean, API, generation or model call. Two sealed banks re-read from
`data/` (read-only): 3,813 + 3,875 loaded attempts, 976 files.
One `analyse` run: about 6 min wall and 35 CPU-min on the GPU cluster's login node; the pooled post-hoc read
is a 4,000-replicate bootstrap over the saved per-theorem differences. Storage: [analysis.json](analysis.json)
(about 8 KB) and this record; no new scratch tree.
