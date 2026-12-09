# 340b: does the sealed attempt-shape signal survive decontamination?

**Pre-registered sensitivity on the 72 sealed miniF2F-test theorems with no public near-duplicate,
frozen before the subgroup outcome is joined.** No new primary and no GO rule: it repeats 340's
keep-the-most-agreeing-attempt read and its AUROC on the clean subgroup only.

## Why

340 found that keeping the attempt whose proof text agrees most with its siblings (`text5`) solves
more of the mixed sealed theorems than a uniform pick: Goedel 80/121 vs 73.5 expected (AUROC 0.623),
DeepSeek 67/94 vs 57.0 (AUROC 0.669). The standing objection is that miniF2F-test is 70% exposed to
public corpora (131): if the signal is a memorised-template detector, it should carry little on the
72 theorems with no near-duplicate. 131's overlap rule and labels were computed from statements
only, before any outcome was joined; that list is the subgroup.

## Population and read

- The sealed Goedel (`002-rollouts-v2-20261114`, split test) and DeepSeek
  (`054-second-prover-test-20261114`, split test) banks, restricted to `131 overlap.json .clean`
  (72 theorem names; the file's sha is frozen).
- Exactly 340's population per theorem (loaded attempts, mixed theorems only), features and reads:
  keep the max-`text5` attempt, count a mixed theorem solved against its own pass rate; within-theorem
  pass/fail AUROC for `text5`. Theorem-clustered 95% intervals, 4,000 bootstrap replicates, seed 341.
- Reported per bank. The question is whether the interval excludes chance and whether the effect is
  materially smaller than on the full bank; a small subgroup cannot settle it either way, and no
  claim is made from this read alone.

| | 340 full sealed bank | this clean subgroup |
| --- | ---: | ---: |
| Goedel miniF2F-test mixed theorems | 121 | reported |
| DeepSeek miniF2F-test mixed theorems | 94 | reported |

## What it cannot say

- The clean subgroup has far fewer mixed theorems than the full bank, so a wide interval is expected;
  a null here would be "not resolved", not "no signal on clean theorems".
- It tests one operationalisation (5-word shingle agreement over the proof body) at one pool size.
- It moves no 340 verdict and no paper claim by itself; it is the decontamination sensitivity that
  the 340 record names as the follow-up.

## Frozen files and commands

- Module: `leansignal/analysis/attempt_shape_clean.py` (self-test registered in `tests/test_self_tests.py`).
- Freeze: `freeze.json` — this module, this plan, `experiments/131-test-bank-audit/overlap.json`, the
  two bank manifests and a digest over every `gen/test` and `verify/test` file.
- Read: `python3 -m leansignal.analysis.attempt_shape_clean analyse --freeze experiments/340b-clean-attempt-shape/freeze.json --out experiments/340b-clean-attempt-shape/analysis.json`
- Compute: CPU only; no GPU, Lean, API, generation or model call.
