**One clean, reproducible number base for the TRUST-Search 2026 abstract: the signal ceilings exactly as each record states them, and a cost ledger that re-prices Fresh / U / N / cut in Lean CPU-seconds and GPU-seconds from the reduced rows. Re-priced in Lean CPU-s, Fresh solves 1.5-2.0x as many theorems per 1,000 CPU-s as re-formalisation (U), 1.2-1.5x as many as the cut arms, and 3.2x as many as non-CoT (N); on the sealed ProofNet# test bank, where no theorem is skipped, the U ratio is 1.58x. Per GPU-second the same rows point the other way.**

# Experiment 215: the evidence pack for the TRUST-Search 2026 abstract

- **Question.** The abstract needs one table of headline numbers and one cost ledger, both
  traceable to a record and an input hash. Which numbers can be recomputed from the reduced, text-free
  rows, and which can only be quoted from a record?
- **Status.** Done. Two tables, a one-command build, a JSON record of every input and every number
  that could not be recomputed. No new experiment, no label read, no tuning.
- **Plan and scope.** Record 215. CPU only; no GPU and no Lean.

## What this pack is

- **Table 1, the signal ceilings.** One row per family from records 006, 045, 051, 107, 130, 144, 154,
  160, 165, 166, 176, 178 and 167: its bank, frozen rule, number and verdict, all quoted from the
  record. The build fails if a quote is no longer in the record, so the table cannot drift from it.
  The 166/176 charge table (charges 0 / 0.3 / 1.0, pooled and sealed) is inside this table, as are
  178's N − U and Goedel cut contrasts and 167's 32B reading.
- **Table 2, the cost ledger and equal-Lean-budget reading.** From the reduced rows and the records'
  replay totals, per bank and policy (Fresh / U / N / cut): generated tokens, Lean candidates,
  Lean CPU-s per candidate, solved theorems per 1,000 Lean CPU-s and per GPU-s.
- **The files.** [evidence.md](evidence.md) is the one-page human table; [evidence.json](evidence.json)
  is the machine record (all numbers, every input path and sha256, every mark); [build.py](build.py) is
  the one command.

## The two tables, in one sentence each

- **Table 1** reproduces the records' own verdicts without reinterpretation: six negative ceilings
  (006 NO-GO; 045, 144 and 160 KILL; 165 seventh ceiling; 130 no useful signal), two confirmations of
  a between-theorem dissociation with a within-theorem null (051, 107), one flagged census (154), one
  descriptive re-formalisation result on development banks (166), its PARTIAL held-out replication
  (176), one cheap-candidate result that is DeepSeek-only (178), and an inconclusive 32B reading (167).
- **Table 2** re-prices the records' 16-fresh-equivalent replay in Lean CPU-seconds instead of
  generated tokens. The token and GPU savings of re-formalisation and non-CoT are real; the Lean-CPU
  ledger does not share them. U submits 1.5-1.7x Fresh's Lean candidates at a similar CPU per compile,
  so it buys its small theorem gain with more Lean work; N submits 64 short non-CoT draws per theorem
  and pays for every compile. Cut blocks are longer than the record's U blocks and compile about as
  often, so they sit between Fresh and U. The paragraph under Table 2 in [evidence.md](evidence.md)
  gives the measured ratios. On the sealed ProofNet# test bank no theorem is skipped, so its 1.58x is
  the clean comparison; the other banks' Fresh mean includes always-solved theorems the replay skips,
  and `cpu_basis` in `evidence.json` prices that selection. Even with every skipped attempt at zero
  CPU, the U ratio stays at 1.32-1.58x, so the direction does not rest on the selection.

**This is a re-pricing, not a new test.** The candidate basket, the order and the solved counts are
the records' own; only the currency changes. The records' token-currency claims stand as written. In
particular, 166's "cheaper Lean draws" is a statement about generated tokens per draw, and the CPU
ledger shows that a final block is not a cheaper Lean compile than a whole attempt: Lean recompiles
the whole file around the new block.

## What was recomputed and what was not

- **Recomputed from the reduced rows:** every arm's row count, generated tokens, Lean CPU-s, CPU per
  candidate, pass rate, kinds and the number of theorems with a passing candidate. These are exact
  sums over the text-free rows.
- **Recomputed from the records' analysis.json:** the replay's expected solved theorems, expected
  candidate counts and generated tokens at budget 16 and charge 0.3 (and the arm-run aggregates in
  `evidence.json`).
- **Not recomputable, and marked in `evidence.json`:** a true replay under a Lean-CPU budget; Fresh's
  per-reached-candidate CPU (only a bank-level mean exists, and on the non-sealed banks it includes
  always-solved theorems the replay skips, so every row carries a `fresh_cpu_s_per_candidate_bound`);
  the fresh/new candidate split inside a 178 basket (only a token split is stored); per-policy
  GPU-seconds (the records' token-rate model); the U arm's Lean CPU at charge 1.0; the 32B and
  ceiling-record numbers (quoted, not recomputed); rows with no compile (cached or truncated), which
  have no CPU.

## Inputs and hashes

The build verifies all 18 sha256s before it writes anything. Paths are absolute for the read-only
`work` rows and repository-relative for the records.

| input | bytes | sha256 |
| --- | ---: | --- |
| `experiments/166-reformalise/analysis.json` | 28986 | `a60e5afecfc3435a9c9dbf81892dcf7609b11a4f3fae1079c60e788ac28635f9` |
| `experiments/176-f1-replication/analysis.json` | 50853 | `2a0a5bb912415b412f72bd52a42a4d71b918c5c9335a2db74c4c4ba29a77cd39` |
| `experiments/178-f2-cheap-candidates/analysis.json` | 100425 | `94e065d9463508a04195f654522ee31351a5756e864d788eb6ae03f0e622f0d6` |
| `experiments/167-ledger-32b/ledger.json` | 157354 | `b067f797879af242fd9477e2d756c3f0a9351ab0b4110e2dd1a648b9ff630e30` |
| `work/f1/blocks/blocks-goedel-proofnet-test.jsonl` | 1134109 | `a7b2583467b2812d96d5820dc0b788918900ee19700555f10a33274c3f9f5450` |
| `work/f1/blocks/blocks-goedel-minif2f-test.jsonl` | 1277987 | `fe39449b7b448a9c1934da16758f2a6741419b2316e7159be7c06efa71fdba7e` |
| `work/f1/blocks/blocks-deepseek-minif2f-test.jsonl` | 1254313 | `bc0e36526d6304e2b7c507f9db770cf8cda53f9270b24828c3e9f39379d77588` |
| `work/f1/blocks/blocks-goedel-proofnet-test-cut.jsonl` | 643079 | `72d1a1641d8bd4b24734bef957b8578848202667780c1cd5a854336b54790c96` |
| `work/r1/blocks/blocks-goedel-minif2f.jsonl` | 1057184 | `621bb8ae46c2fc1a0977705292650cc7217fd68cd2a5938cbd81bdbc3263395c` |
| `work/r1/blocks/blocks-goedel-proofnet.jsonl` | 1109333 | `bddd43131fc98794347b9112d34bdee9e73029ed87c2d93bc3b6d5d6c3661cdb` |
| `work/r1/blocks/blocks-deepseek-minif2f.jsonl` | 1128136 | `f308242d31cb2f227475515cd108dd1b69542f8b3670d15bcd4ec052785075fd` |
| `work/f2/candidates/candidates-goedel-minif2f-c50.jsonl` | 383715 | `d9f82de679c17532eb8a826b8169da6c1fa66c7bece4692b891248bb021add98` |
| `work/f2/candidates/candidates-goedel-minif2f-c25.jsonl` | 383338 | `86943b131e5db142062c3f75d8189b4b5cd3bd83119a404ad4d547c35535f3d5` |
| `work/f2/candidates/candidates-goedel-proofnet-c50.jsonl` | 437112 | `2d951e32fa7061eeb66db366ed62c0a671b02aa3a1181e3b659bad78654e1a84` |
| `work/f2/candidates/candidates-goedel-proofnet-c25.jsonl` | 435355 | `2dcde92061a5af39edf0621fd2131136908f0df11d378fff76499d0e52e778e0` |
| `work/f2/candidates/candidates-deepseek-minif2f-c50.jsonl` | 398774 | `8f164a8e2541fcad4870f410761b842d9d0c4efd739f53f1843450bd707ed469` |
| `work/f2/candidates/candidates-deepseek-minif2f-c25.jsonl` | 398378 | `a2623b8b14594b3b04245024e651650ca94a9e7452c968151dfb5c13f80ba17a` |
| `work/f2/candidates/candidates-deepseek-minif2f-noncot.jsonl` | 2654175 | `84897dd6b0e17b658f6f19dcbdbea35473982da672b375bd2358bbde9d8b4c94` |

The row files are read-only inputs, not copies: nothing is duplicated into Git. The generated text
was deleted by the records' own `reduce.py`; these files are the text-free residue. The `work/`
files are outside Git, so a later move breaks the build by design rather than silently producing
different numbers.

## Reproduce

```bash
python3 experiments/215-evidence/build.py
```

It verifies the 18 hashes and every quoted sentence, then rewrites `evidence.json` and `evidence.md`.
`python3 -m leansignal.analysis.evidence self-test` runs the synthetic arithmetic checks and the
record-quote checks without the row files.

## Reusable code

The tables are built by [`leansignal/analysis/evidence.py`](../../leansignal/analysis/evidence.py),
registered in `tests/test_self_tests.py`. It is analysis-layer code: it reads saved JSON and text, and
imports no GPU, Lean or PBS machinery. `build.py` is a 12-line wrapper so the one command works from
the repository root; the logic is not duplicated in the record.

## Compute

| | |
| --- | --- |
| CPU | `build.py` 0.3-0.4 CPU-s, 3-5 s wall (18 inputs, 13.0 MB read; the wall is I/O and hashing). Self-test under 1 s. |
| GPU | **none** |
| Lean | **none** (no compile, no verifier cache, no Lean process) |
| Model tokens | none generated |
| API | none; no paid calls |
| Storage | tracked: `evidence.json` 69,244 B, `evidence.md` 10,673 B, this file; module 45,959 B. All under the 1 MiB limit. Row inputs stay in `work/` outside Git (read-only, 13.0 MB total). |

## What this pack does not do

- It does not add a claim, a baseline, a contrast or a label. The only arithmetic is cost per
  candidate, cost per solved theorem and the ratios between them.
- It does not fix a disagreement between a record and its rows; where one exists it is reported, and
  the pack does not choose a side silently. (No such disagreement was found in these inputs: the row
  sums reproduce the records' `lean` totals to floating-point summation order, differences below 1e-9 CPU-s.)
- It does not re-run a budget under a Lean-CPU currency; it reports the re-priced rate and why the
  re-run is not reconstructable.
- It does not read a sealed label. The F1 ProofNet# test bank was unsealed once by 176; this pack
  reads its reduced rows' `passed` field only to reproduce 176's own replay total, never for a new
  comparison.

## Next

- The abstract takes Table 1 and the Table 2 rate. The two currencies must be reported
  together: GPU/tokens favour U and N, Lean CPU favours Fresh.
- If the abstract wants a true equal-Lean-budget replay, the cheapest route is to save the fresh
  attempts' per-row CPU next to the reduced rows in a future GPU run, not to re-derive it here.
