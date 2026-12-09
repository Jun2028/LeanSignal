A harder second bank of 661 statements (MathOlympiadBench 171 dev / 180 sealed; ProofNet# 154 dev / 156 sealed) is frozen. Every kept statement compiles with `sorry` under the pinned Lean 4.9/Mathlib verifier and runs under the study 002 protocol unchanged. Recommendation: generate ProofNet# valid first. Done; no generation and no difficulty measurement yet.

## Question

The study 002 bank is miniF2F, which Goedel-Prover-V2-8B largely solves. If few
theorems fall between always-solved and never-solved, early abort has little
to save and little power (this record challenges the assumption "miniF2F is the right data"). Can a harder bank be frozen now, on
CPU, so that it is generated as soon as a GPU frees?

## What was done

- Inventory (dev log): MathOlympiadBench (Goedel-Prover-V2@2e9036e
  `dataset/MOBench.jsonl`, 360 Olympiad statements, native to this prover and
  toolchain) and ProofNet# (PAug/ProofNetSharp@a8da405, 185 valid / 186 test,
  undergraduate textbooks). Both are filtered with the ProofNet-Verified audit
  (marcusm117/ProofNet-Verified@1604143). PutnamBench was set aside: the 32B
  Goedel model solves 43/644 at pass@32, so the 8B model at 16 samples would
  give the opposite of saturation.
- `scripts/rollouts.py hard-bank` builds the rows, drops audit-unprovable and
  pipeline-unrestorable statements, and compiles exactly the statement the
  verifier restores, closed by `sorry` (exit 0, one sorry warning, `sorryAx`
  under the bare theorem name). It writes `bank.json` in the existing format.
  Rows carry `family` and the Lean `theorem` name, which `verify` now uses for
  the axiom check. Lean runs through the shared slots (`lean_slots.py`).
- Splits, fixed without any outcome: ProofNet# keeps its own valid/test.
  MathOlympiadBench is split by `sha256('hard-bank-split/' + name)`, even to
  `valid` (development) and odd to `test` (sealed). The miniF2F `summary` seal
  applies to `test` unchanged.
- [manifest.json](manifest.json) (from [manifest.py](manifest.py)): source hashes
  and origins, kept/dropped counts with names, per-statement hashes, compile
  compute, category mix and the cost table. [protocol.json](protocol.json) is
  the run's frozen protocol: the 002 settings unchanged, plus the bank hash.

| | dev (`valid`) | sealed (`test`) | dropped |
| --- | --- | --- | --- |
| MathOlympiadBench | 171 | 180 | 7 unrestorable by the official statement split, 2 namespaced (axiom check cannot match) |
| ProofNet# | 154 | 156 | 61 labelled unprovable by the audit; 0 compile failures |

Config and command: `run-statement-check.sh` in
`data/009-hard-bank/`.
Bank `bank-20261113/bank.json` (sha256 `9354f352…6885`) and
`bank-20261113/protocol.json` (`cab2aff7…0a2f`); sources in `sources/`. Code is
Machine: login-1 (CPU).
Cost: Lean CPU 1,865 s over 663 checks and about 1.5 h wall. The first,
stopped 16-worker pass is not recorded. GPU 0, paid API 0, 6.2 MB scratch.


## Generation cost (estimate, not measured)

GPU-hours = theorems × samples × mean output tokens / tokens per second. The
rate assumption is the completed-token rate of the 002 valid job, 867 to
1,566 tok/s on one GPU in its first 98 minutes. Its final record will replace
this. Hard statements likely produce longer traces than miniF2F.

| subset (16 samples) | 20K tok mean, 900 tok/s | 40K tok mean (cap), 900 tok/s |
| --- | --- | --- |
| ProofNet# valid (154) | 15.2 GPU-h | 30.4 GPU-h |
| MathOlympiadBench valid (171) | 16.9 GPU-h | 33.8 GPU-h |

64 samples cost four times as much; the full grid is in the manifest. Each
GPU job's walltime limit is 12 h, so a subset at 16 samples needs one or two
jobs per GPU (generation resumes per sample).

## Recommendation

Generate **ProofNet# valid (154 × 16)** first, on one GPU, when the valid-bank
report (005) or the oracle-headroom gate (006) shows saturation. Reasons:

- It has a published, externally defined sealed split (ProofNet# test, 156),
  so no test is made up after the fact.
- The audit removes the 61 statements it labels unprovable, so never-solved
  theorems are failures of the prover rather than of the statement.
- Its expected difficulty is between the extremes. DeepSeek-Prover-V2-7B (CoT)
  reaches 23.0% on ProofNet-test at pass@32 (its Table 4; a different port and
  prover). This is an indication, not a measurement for this model.
- Undergraduate textbook mathematics differs in domain from miniF2F
  competition problems, which gives the paper a generality axis.

MathOlympiadBench is second. It is likely harder (no 8B number could be read
from the Goedel paper's figure) and may leave most theorems never-solved. It
was built by the prover's authors, and their training data is not stated to
exclude it. Its split is our hash split.

**Sealed:** ProofNet# test (156) and the MathOlympiadBench `test` half (180).
Their statements were compiled; no sample exists. Treat them like miniF2F-test:
no outcome is summarized until the selectors, features, thresholds and analysis
script are frozen and committed.

## Limitations

- No difficulty is measured. Whether these banks fix saturation is unknown
  until a dev generation runs.
- ProofNet# rows add `set_option maxHeartbeats 0` (as in miniF2F) and the
  informal statement as a docstring, so they are not the benchmark verbatim.
  Five kept ProofNet# rows have no audit entry.
- Two MathOlympiadBench prompts (Imo2008P2a, P2b) nest a code fence in their
  docstring, as the official pipeline would. Upstream `solved`/`tags` fields
  were not used.
- ConfEvolve generated on ProofNet# valid with other models. Those outcomes were
  not opened. Valid is development material either way.

## Next

- After 005 and 006: if saturation is confirmed, submit `generate --split valid
  --family proofnet` with this bank's run directory on one GPU (MOBench
  valid if a second GPU is free), then `verify`.
- Replace the cost assumption with the 002 valid job's final tokens and rate.
- If MathOlympiadBench is used, decide whether its upstream `solved` flag
  (meaning not checked) may be reported descriptively; it must not select rows.
