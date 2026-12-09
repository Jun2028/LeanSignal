# 347: does pool agreement rank attempts on ProofNet#?

**It does, on a third benchmark family — but this bank is not sealed for the feature, so the result
is a generalization, not a confirmation.** On `145-proofnet-test` (156 undergraduate textbook
exercises × 16 Goedel-ProVer-V2-8B samples, 26 mixed theorems), keeping the attempt whose proof text
agrees most with its siblings ranks success at within-theorem AUROC **0.665** (95% 0.573-0.750) and
solves **17** of the 26 mixed theorems against **11.53** expected from a uniform pick: **+21.0 pp,
95% 8.1-34.2**. The frozen rule was 344's, unchanged (bar 0.60, floor 0.55): **RANKING GENERALIZES;
POLICY RESOLVED**.

The label matters: the bank's generations and verdicts were read for other questions (176, 224,
254, 268), so a positive here is weaker than 344's sealed Lean Workbook read. What was unread is
the feature: `text5` had never been computed on this bank. The record and any paper sentence that
cites it must carry that distinction.

- **Question (open question 2).** The pool-agreement signal has ranked attempts on sealed
  miniF2F-test (Goedel 0.623, DeepSeek 0.669; 340/340b) and on the sealed Lean Workbook half (0.621;
  344). All are competition-style or synthetic rows. ProofNet# is a different distribution —
  undergraduate textbook exercises, harder (pass@16 0.18 on its valid half; 050), with a sparser
  passing set. This bank is the next discriminant: does the feature transfer to a bank
  where a passing proof is rarer?
- **Plan and freeze.** [PLAN.md](PLAN.md) frozen before `text5` was evaluated; [freeze.json](freeze.json)
  pins the module, plan, four helper modules, `bank.json`, `protocol.json` and a digest over all 312
  `gen/test` + `verify/test` files. One run; no subgroup, no pooling, no tuning.
- **Population.** 144's loaded-attempt rule, unchanged: `finish_reason == "stop"`, code restorable
  through `full_code`, sha256 equal to the verifier row's `code_sha256`. 2,496 generation rows; 306
  `length` stops (12.3%); 0 hash mismatches; **2,190 loaded attempts**. A mixed theorem has at least
  one pass and one failure among its loaded attempts. **26 mixed**; 30 theorems solve at the bank
  level under this rule, so its pass@16 is 30/156 = 0.192 (26 of the 30 are mixed; the other four
  pass all 16 loaded attempts and have no fail to contrast). `analysis.json`'s `solved_theorems` is
  26 because it counts only the mixed table; `count.theorems` is 661 because that `bank.json` holds
  both benchmark families and both splits, and the read's population is the 156 `gen/test` files.

## Frozen result

| read | value | 95% interval | frozen verdict |
| --- | ---: | --- | --- |
| `text5` within-theorem AUROC (primary) | **0.665** | 0.573-0.750 (1,091 pairs, 26 theorems) | **GENERALIZES** |
| keep max-`text5`, solved / expected (secondary) | **17 / 11.53** | **+21.0 pp, 8.1-34.2** | **RESOLVED** |

Descriptive secondaries on the same 26 theorems:

| | `support` | `jacc` | `body` (shorter passes) |
| --- | ---: | ---: | ---: |
| AUROC | 0.462 | 0.479 | 0.636 |
| keep-the-best policy, solved / 11.53 | 9 | 11 | 8 (keeps the **longest**) |

The lemma-based statistics are at chance here (0.462, 0.479), as on the sealed Goedel miniF2F bank
(`support` 0.506). Proof length ranks better than chance (0.636, shorter passes more often), but
`policy()` keeps the maximum raw body value, which is the **longest** attempt: 8 of 26 solved. The
opposite extreme — keeping the shortest — is computed in
[348](../348-length-policy-correction/README.md): 13 of 26, +5.7 pp (95% -10.8 to +22.3), not
resolved. The length ranking is real and neither extreme turns it into a resolved decision gain.

## Is `text5` just length here?

Post hoc and descriptive ([length-control.py](length-control.py), [length-control.json](length-control.json)):
a within-theorem linear probability model of `passed` on standardised `text5` and standardised
`log(1 + body)`, with a theorem-clustered bootstrap (4,000 replicates, seed 347). On ProofNet#
`text5` adds **+7.7 pp per SD** (95% 2.2-13.1) after length is controlled, and length adds -5.2 pp
(-11.1 to +0.3); on the Goedel miniF2F comparator bank the same fit gives `text5` +6.2 pp per SD
(3.5-8.9) and length -2.5 pp (-5.3 to +0.2). Attempt-level Spearman(`text5`, `body`) is -0.30 here.
So the agreement feature is not a length proxy in this bank, though the check is associative and
post hoc, not a mechanism.

## What it means

- **The pattern is not tied to miniF2F-style statements.** The fifth signal family now has a third
  benchmark family and its largest measured decision gain: +21.0 pp on 26 mixed theorems, against
  +5.3/+10.7 on the 121/94-theorem miniF2F banks and +9.0 on the 85-theorem Lean Workbook bank. The
  sparse pool is where being able to tell the passing attempt from its failing siblings matters most:
  a uniform pick solves 44% of these mixed theorems, the agreement pick 65%.
- **The unsealed caveat is not cosmetic.** A reader who wants blind confirmation gets it from 344,
  not here. This bank was read for solved set and cost (254), reuse policy (176) and prompt-state
  ranking (268); only the generation text was unread for this feature. The honest sentence for the
  paper is "the feature also ranks on a third, textbook-exercise family (0.665; unsealed for this
  feature)", never "a fourth sealed bank".
- **The decision gain is large but the bank is small.** 26 mixed theorems; the policy interval spans
  8.1-34.2 pp. It is the right sign and resolved at the frozen bar, not a precise estimate.
- **The length caution is weaker than the records currently say.** The four-bank correction in
  [348](../348-length-policy-correction/README.md) shows the published "keep the shortest solves 55
  of 121" is the keep-**longest** number; keeping the shortest solves 69 of 121 (-3.8 pp, -11.0 to
  +3.3). The paper's caution must be restated, not repeated.

## Caveats

- **Not sealed.** See above; this is the record's central limitation.
- One prover (Goedel-ProVer-V2-8B), one pool size (16), one hard bank, 26 mixed theorems.
- ProofNet# statements are public textbook exercises; the bank is not a memorisation control, and a
  win does not separate shared proof idioms from correct reasoning (345's question).
- The theorem-level prompt-state signal on this bank was already read by 268; this read is only the
  pool-level (post-completion) family.
- The length control is post hoc and associative; no causal claim.

## Reproduce

```bash
python3 -m leansignal.analysis.attempt_shape_pn plumbing
python3 -m leansignal.analysis.attempt_shape_pn freeze --out experiments/347-proofnet-shape/freeze.json
python3 -m leansignal.analysis.attempt_shape_pn analyse \
  --freeze experiments/347-proofnet-shape/freeze.json \
  --out experiments/347-proofnet-shape/analysis.json
PYTHONPATH=. python3 experiments/347-proofnet-shape/length-control.py
```

The bank tree is read-only at `data/145-proofnet-test/`.

## Compute

CPU only; no GPU, Lean, API, generation or model call. The one frozen read took 14 s wall and 25 CPU-s
on a login node; the post-hoc length control about 1 min wall. Storage: `analysis.json` (3 KB),
`length-control.json` (1 KB), `freeze.json` (1.3 KB) and this record; nothing new outside Git.
Model input/output tokens: not applicable (no model call).
