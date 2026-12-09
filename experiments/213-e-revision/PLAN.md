# Experiment 213 (E): what should a failed Lean check change?

Status: **frozen** by the commit that adds this file and `freeze.json`, before any original block is
re-diagnosed or any new block is generated. **Amended once, before any contrast was computed**
(verification is anchored at the appended fence; see [AMENDMENT.md](AMENDMENT.md)); the arms, prompts,
pool and reading are unchanged by that amendment. Record 213. The
issue's body and **all** of its comments are binding; the four arms below, the pool, the matching
rule and the reading are fixed here and were posted on 213 before this freeze.

## What was read before this plan

- 166's plan, record, sample, boundary rows, per-block rows and replay code
  (`work/r1/`, read-only); F2's (178) plan, record and replay; the two Goedel
  development banks' generation and verification rows and `protocol.json`.
- Label-free counts only: the cut attempts, their original verdicts, the token lengths of 166's
  blocks on the same attempts, and the banks' stored verification kinds and messages (to size the
  GPU and Lean projections and to check the canonical-heading scan).
- Nothing from miniF2F-test, ProofNet# test, the sealed Lean Workbook part or 145.

## Question

After a failed Lean check, what changes the next block, beyond the bare fact of failure, at equal
generated tokens? Four revisions of the same failed attempt, each two blocks:

- **U4** a blind redraw (166's existing blocks, no new prompt),
- **F4** the bare failure cue,
- **E4** the cue plus the attempt's **own** Lean diagnostic,
- **G4** the cue plus a **wrong** diagnostic drawn from another theorem under a pre-declared rule.

Primary contrast: **E4 − G4** (does the *correct* explanation beat a plausible wrong one?).
Secondaries: **G4 − F4** (does extra error text help at all?) and **E4 − F4**; **F4 − U4** names the
failure-cue effect.

### Prior-art constraints carried into the record

- Goedel-Prover-V2 was trained on self-correction that keeps the prior CoT and compiler errors
  (RELATED_WORK, Goedel 3.5): a positive E4 − F4 is partly in-distribution behaviour.
- 2610.22698 (*Repair, Retry, and the Cost of Hindsight*) reports that, **without the failed proof**
  in the prompt, correct compiler diagnostics have no resolved advantage over **wrong-diagnostic
  controls**, and no one-step feedback condition beats instruction-only resampling at equal token
  budgets. G4 is that control here: a matched wrong diagnostic from **another theorem** of the same
  bank. E4 − G4 is a direct whole-proof test of it, but because the wrong diagnostic is foreign to
  the target theorem's goals and hypotheses it cannot separate "correct" from "target-coherent";
  the record carries that confound and does not call G4 "plausible".
- 2610.26942 (*Fix, Not Just Resample*) finds step-level repair gains from compiler errors, mostly
  from shallow tactic-execution failures. E is whole-proof, and the pre-declared shallow/semantic
  class split below is the descriptive test of whether that mechanism transfers.
- LEAP reports that Goedel-32B revisions do not beat one-shot. The failure-cue contrast F4 − U4 is
  reported for that reason.
- Repair-Retry reports copying the failed proof when it is shown. The failed block is **never** in
  our prompt; near-copy and exact-copy rates against the attempt's own final block are reported.

## Data (development banks only)

| bank key | bank | theorems | always solved | sample theorems | cut attempts | of which passed | **pool (failed)** |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `goedel-minif2f` | miniF2F-valid, `002-rollouts-v2-20261114` | 244 | 105 | 139 | 556 | 274 | **282** |
| `goedel-proofnet` | ProofNet# valid, `038-proofnet-valid-20261114` | 154 | 1 | 153 | 610 | 59 | **551** |

Goedel-Prover-V2-8B, 16 attempts per theorem under the 016 policy. The sample is 166's: every
theorem not always solved. A **cut attempt** is one of a theorem's first 4 in-scope attempts (166's
`scope`: stopped normally, at least two Lean blocks).

The **pool is the 833 failed cut attempts**: 282 over **101 of 139** miniF2F-valid sample theorems
and 551 over **147 of 153** ProofNet#-valid ones (248 theorems). The other 38 miniF2F-valid and 6
ProofNet#-valid sample theorems (all first four in-scope attempts passed) carry **no revision arm**;
the replay scores them from fresh attempts exactly as 166/F2 do, and the record reports them as
dropped theorems. The pool-size distribution over the 248 pooled theorems is miniF2F 31/10/9/51
theorems with 1/2/3/4 failed attempts and ProofNet# 6/6/7/128. The all-cut-attempt U4 (1,166
attempts) stays a reported reference, never part of the reading.

### Canonical heading and the pre-declared exclusion

The prefix ends at the attempt's own `\n\n### Complete Lean 4 Proof\n\n` heading before its final
Lean block. `boundary()` **skips and counts** any pooled attempt whose text does not end with that
heading (it never aborts the phase); a skipped attempt leaves every contrast. The pre-freeze scan of
all 833 pooled attempts found **0** non-canonical headings (the one non-canonical attempt in F2's
1,078 in-scope miniF2F attempts is outside the first-4 pool), so the frozen pool is **833** and the
frozen pool after any run-time exclusion is **833 − skipped**, with every skip listed in the record.

### Why the pool is the failed attempts

F4's cue says the previous block failed and E4 needs a diagnostic; on the 333 cut attempts that
passed their own check both would be false or empty. U4/F4/E4/G4 therefore share the 833 failed cut
attempts. Telling the model that a passing attempt failed would be false, and the revision decision
only exists after a failure.

### What the model actually sees (fixed here)

A revision candidate is a **randomly drawn own failed attempt** (a seeded permutation of the
theorem's pool), and the replay holds that draw and block order fixed across arms. The
**cue/diagnostic the model sees belongs to that drawn attempt q**, not necessarily to the slot's
failed attempt s whose failure opened the slot; every arm difference is **prompt-only**. This is
F1's R-U ≈ 0 design and the reason the cue wording is generic ("Your previous final Lean block
failed to compile") rather than a claim about a specific compile error.

## Arms (2 blocks per attempt, block index k = 0, 1)

The prefix is the attempt's own generated text up to, not including, the heading above. It is fed
as token ids: the bank's prompt tokens followed by the attempt's saved `token_ids` up to the
longest token prefix whose decoding is a prefix of that text (166's `token_boundary`). `p` is that
token count; exactness is tabulated.

- **U4**: 166's existing blocks k = 0, 1 of the same attempts. No regeneration. Charged prefix =
  166's `prefix_tokens` (up to and including the original opening fence).
- **F4**, appended after the prefix (exact string, `\n` are newlines):
  ```
  \n\nYour previous final Lean block failed to compile. Write a corrected complete Lean 4 proof.\n\n### Complete Lean 4 Proof\n\n```lean4\n
  ```
- **E4**, appended after the prefix:
  ```
  \n\nYour previous final Lean block failed to compile. Write a corrected complete Lean 4 proof.\n\nThe Lean 4 compiler reported:\n\n<diagnostic>\n\n### Complete Lean 4 Proof\n\n```lean4\n
  ```
- **G4**: exactly E4's template with a **wrong** `<diagnostic>` in place of the attempt's own.

`<diagnostic>` is the truncated text below. The failed block itself is never shown; only a
diagnostic is, and a diagnostic is **not** evidence about the source — it is the compiler's text.

### Diagnostic capture (frozen; outside Git)

For every pooled attempt, `rollouts.full_code` of the attempt's own final block is compiled once
under the 016 policy (`splice.compile_code` through `harness.lean.run_lean`, 3 workers, on
login-2). The capture is the full stdout, then:

1. normalise the compile path: `/tmp/<any>/Candidate.lean` → `Candidate.lean`;
2. defuse fences: every ``` → `'''` (so the diagnostic can never be read as a Lean block);
3. strip trailing whitespace;
4. **truncate**: cut at the 7th Lean message start (`^Candidate.lean:<line>:<col>: error|warning: `),
   keeping the first 6 messages, then at the first **1,200 characters**; strip again.

The untruncated capture stays in `work/e/work/diag-*.jsonl`, outside Git. The record
keeps counts, lengths and classes only. The bank's stored messages (its last 4,000 characters) are
compared with the capture (kind and first error message) and the comparison is reported. The frozen
original kinds are **826 `lean_error` + 7 `cpu_limit`** (miniF2F 278+4, ProofNet# 548+3). A
`cpu_limit` (or otherwise non-`lean_error`) original has **no compiler message**: E4 **and G4** are
then exactly F4 (`shared` rows), 7 attempts / 28 rows, <= 0.85% of each arm; the record reports the
dilution and never implies every E4/G4 row carried an error text.

### Wrong-diagnostic draw for G4 (frozen matching rule; `match` phase, CPU)

For every pooled attempt with a **non-empty** capture (826 attempts), the wrong diagnostic is
another theorem's capture from the **same bank**, chosen as:

1. candidates are the other pooled attempts of the same bank with a non-empty capture and a
   **different theorem**; prefer the same pre-declared diagnostic class;
2. if that class has no candidate from another theorem, fall back to the closest length over the
   other classes and mark `class_match = false` (reported, never silently hidden);
3. among candidates choose the smallest `|len(wrong) − len(own)|` on the **truncated** texts (the
   exact strings the prompts would show); ties broken by the deterministic seed
   `sha256("e-wrong/<bank>/<theorem>/<sample>/<source-theorem>/<source-sample>")`.

The draw is written once to `wrong-<bank>.jsonl` (text outside Git) and every run checks its count.
The record reports the class-match count, the length-delta distribution, how many source theorems
were used, and the maximum source reuse. The 7 empty-capture attempts get no draw and their G4 is
the F4 row.

### Pre-declared error classes (descriptive; never a gate)

The class of a pooled attempt is the class of the **first** error message: `unsolved_goals`,
`unknown_identifier`, `type_mismatch`, `heartbeat_timeout`, `tactic_failure`
(linarith/omega/simp/ring/norm_num/nlinarith/polyrith), `parse_error`, `no_goals`, `other`; a
non-`lean_error` original takes its verify kind (`cpu_limit`, `silence`, ...) as its class.

Pre-declared split for 2610.26942's mechanism (descriptive only):
**shallow tactic-execution** = `tactic_failure`, `unknown_identifier`, `parse_error`, `no_goals`;
**semantic** = `unsolved_goals`, `type_mismatch`, `heartbeat_timeout`, `other`, and the non-Lean
kinds. The record tabulates E4 and G4 pass rates by class and by split, and the E4 − G4 difference,
without conditioning the draw on any outcome.

## Generation (frozen)

- **m = 2** blocks per pooled attempt for each of F4, E4 and G4: **4,998 rows** (F4 1,666; E4 1,652
  generated + 14 shared copies; G4 1,652 + 14 shared). **4,970 new blocks.**
- **Protocol of the bank** (166's, unchanged): vLLM 0.8.5.post1 V0, BF16, temperature 1.0, top-p
  0.95, no stop string, prefix caching off, no preemption (`harness.engine.generation_engine`
  refuses otherwise), `max_model_len` 40,960, `max_num_seqs` 18, `max_tokens` = remaining context.
  Seed `sha256("e/<bank>/<theorem>/<sample>/<arm>/<k>")[:8]`.
- **Prompt token ids**: bank prompt ids + attempt prefix ids + the appended template tokenised on
  its own (no special tokens). The prompt is validated against the bank's `prompt_tokens`.
- **Order** (`gen_queue`): theorems in the seeded label-independent order
  `sha256("e-order/<bank>/<theorem>")`, attempts by sample index; inside an attempt F4 k=0, F4 k=1,
  E4 k=0, E4 k=1, G4 k=0, G4 k=1. Every complete prefix of the order has complete arms per attempt.
- **Jobs**: one study GPU through `leansignal.harness.submit`, one job at a time, `--max-seconds`
  stopping 20 minutes before the walltime. Before each submission, GPU walltime used + the new
  job's walltime ≤ **12 GPU-h**. Planning estimate at 166/176's 1.9–2.0 ms per output token and
  2,796 mean tokens per block on the failed pool (measured on 166's U4 rows): 13.98M tokens ≈
  **7.4–7.8 GPU-h** with the drive; the 12 GPU-h cap leaves room for one restart.
- **No shrinking.** The job is resumable and the order pairs every attempt's arms; an incomplete
  attempt is a stopped job, so it is resumed, not dropped. If the job cannot be completed before
  the deadline, the record reports the per-attempt coverage and the reading is **INCOMPLETE** (no
  verdict).

## Verification (frozen; 016 policy)

- `rollouts.full_code` of the whole produced text: the Lean block the candidate wrote after the
  prompt's appended opening fence, with the original statement restored and `apply?`/`exact?`
  rejected; a candidate that does not stop normally fails. The failed block itself is never shown.
  Extraction is anchored at the appended fence, never searched in the whole text: the token boundary
  can drop 1–2 characters at the cut, and when the attempt's reasoning ends with a closing fence
  those characters are its last backtick(s) — 64% (miniF2F) and 74% (ProofNet#) of pooled attempts
  — so a whole-text search lets that truncated fence swallow the appended one (AMENDMENT.md).
- Lean 4.9.0, Mathlib `f0957a7` (pinned archive `d48db361…`), header `maxHeartbeats` 400,000, 300
  CPU-s, wall 3,600 s, return code 0 and `#print axioms` within `propext`, `Classical.choice`,
  `Quot.sound`; 144's 300 s silence watchdog (one retry, a second silence fails).
- `splice.compile_code` through `harness.lean.run_lean` on login-2, systemd user unit,
  **3 workers** (214 holds the other three of six host slots).
- Identical code is compiled once (code hash); code identical to a development bank attempt takes
  that bank's verdict under the same policy. Nothing is dropped; truncations and parse failures
  are failures and are reported.
- Verification follows the generation job in the same unit (poll 60 s); `verify-stop` ends the
  follow once generation is over.

## Policies replayed at equal generated tokens (frozen)

For each theorem, 166's fresh order (a seeded permutation of attempts 0–7, then 8–15); after each
failed in-scope fresh attempt a slot spends the 2 blocks of the next attempt in a seeded
permutation of the theorem's **complete** pool (the same permutation and block order for all four
arms), and the policy ends after the pool's last block.

- **Primary policy: 8 candidates (4 attempts × 2).** The policy walks the fresh order until its
  candidate pool is spent: at most 4 slots, 8 candidate blocks; fresh attempts cost no candidate
  budget. Score per theorem = solved within that walk (share over 200 seeded orderings). The fresh
  trigger prefix is identical across arms and orderings are shared, so the contrast is the
  candidates, charge-free by construction. **This is the primary reading.**
- **Secondaries: F2's token budgets** 4 and 16 units (unit = the theorem's mean fresh output
  tokens) at charges λ ∈ {0, 0.1, 0.3, 1.0} (a candidate costs `g + λ·p`; the charged prefix of an
  F4/E4/G4 block is `p` + its appended prompt tokens, F2's forced-header convention; the
  generated-only charge `p` only is also reported), walking the same items and continuing the
  fresh attempts after the pool as 166/F2 do. Primary pair for context: 16 units, λ = 0.3.
- **Interval**: theorem-clustered paired bootstrap over theorems, 2,000 replicates, stratified by
  bank, seeded, 95% percentile, of Σ(A − B)/n in percentage points; Goedel pooled = miniF2F +
  ProofNet# (248 pooled theorems for the primary contrast).

## Frozen reading (applied once)

Primary: **E4 − G4**, Goedel pooled, 8-candidate policy, 248 pooled theorems.

- **DIAGNOSTIC HELPS** if the point is ≥ **+1.0 pp** and the 95% lower bound is **> 0**.
- **DIAGNOSTIC HURTS** if the point is ≤ **−1.0 pp** and the 95% upper bound is **< 0**.
- **NO DETECTABLE EFFECT** otherwise (not "no effect": the interval and the minimum detectable
  effect, approximated as half the 95% interval width, are reported).
- **INCOMPLETE** if fewer than **100%** of the pooled attempts carry all four arms × M verified
  rows (U4's 166 rows count), or fewer than 75% of the pooled theorems survive, or the primary
  contrast cannot be computed; the record states the shortfall and no verdict is claimed.

**Uniform completeness gate.** `load_blocks` admits an attempt only when U4 k = 0, 1, F4/E4/G4
k = 0, 1 and their verification rows are all present; `analyse` reports the per-attempt coverage
and refuses the reading below 100% (INCOMPLETE). The generation order is attempt-complete, so a
100% run is one uninterrupted chain of resumed jobs.

`F4 − U4` is reported (per bank and pooled) and names the failure-cue effect; it is not a gate.
Every reported number is descriptive: development banks, no test bank, no arm becomes a claim
beyond this record.

## Reported, not in the reading

- Every contrast (E4−G4, G4−F4, E4−F4, F4−U4, E4−U4, G4−U4) per bank and pooled, at the 8-candidate
  policy and at both token budgets and all charges; per-stratum totals (never, mixed).
- Per arm and bank: blocks, pass rate, mean generated tokens, mean charged prefix, truncations,
  no-new-block, near-copies (normalised edit similarity ≥ 0.9 to the attempt's own final block,
  166's definition) and exact copies, shared (E4 = G4 = F4) rows.
- E4 and G4 pass rate by the pre-declared original error class and by the shallow/semantic split;
  diagnostic capture counts (kinds, classes, captured vs stored first message, truncation counts,
  mean length); wrong-draw counts (class match, length deltas, source reuse).
- **Lean** CPU and wall per phase (diagnose, verify) and per compile, against the banks' own
  verification; **generation** input/output tokens and scheduler walltime per job; GPU-seconds per
  solved theorem; storage.
- The pool-size distribution, every dropped attempt/theorem, and the pool after any boundary skip.

## Compute and limits

- **GPU**: one study GPU (214 holds the other), at most **12 GPU-h** with the harness drive,
  reserved only while generating; no paid API.
- **Lean**: `harness.lean.run_lean` on login-2, systemd user units, **3 workers**, at most
  **80 CPU-h** and **12 h wall**; one disposable verifier cache from the pinned archive (3.41 GB,
  metered and removed after use).
- **Storage**: generated text and full diagnostics in `work/e/work`, outside Git;
  after the record merges, reduced to text-free rows.
- **Deadline**: record by 2026-11-27 18:00 SGT; results to the abstract.

## Commands

```sh
S=$PWD; W=work/e/work; M=models/Goedel-LM__Goedel-Prover-V2-8B
python3 -m leansignal.studies.e_revision sample --work $W
python3 -m leansignal.studies.e_revision freeze --work $W
container.sh $S leansignal.studies.e_revision boundary --work $W --model $M # CPU, tokenizer
systemd-run --user --unit=e-diag --same-dir python3 -m leansignal.studies.e_revision diagnose \
  --work $W --project <cache> --workers 3 # login-2
python3 -m leansignal.studies.e_revision match --work $W # CPU
python3 -m leansignal.harness.submit --job-dir work/e/jobs/goedel-1 \
  --module leansignal.studies.e_revision --hours <h> -- generate --work $W --model $M --max-seconds <h*3600-1200>
systemd-run --user --unit=e-verify --same-dir python3 -m leansignal.studies.e_revision verify \
  --work $W --project <cache> --workers 3 --follow # login-2
python3 -m leansignal.studies.e_revision analyse --work $W --out experiments/213-e-revision/analysis.json
```

## Fixed here (issue body and comments)

1. Pool = the 833 failed cut attempts, paired across U4/F4/E4/G4; all-cut U4 reported as reference;
   dropped attempts and theorems and the 248-theorem coverage reported.
2. "Budget 8 candidates" = the 4 attempts × 2 pool policy above; F2's token budgets/charges are
   cost secondaries.
3. Charged prefix includes the appended cue/header/fence (+ diagnostic for E4/G4); a
   generated-only charge is also reported.
4. Diagnostic capture/truncation as above; the 7 `cpu_limit` originals share F4 for E4 and G4, and
   the dilution is reported.
5. Pre-declared error classes and the shallow/semantic split; descriptive only.
6. **G4** wrong-diagnostic arm with the frozen matching rule above; primary contrast E4 − G4.
7. `boundary()` skips and counts a non-canonical heading; exclusion pre-declared (0 of 833) and the
   pool after it is 833 − skipped.
8. A revision candidate is a randomly drawn own failed attempt; the cue/diagnostic belongs to that
   drawn attempt q, not the slot's failed attempt s; arm differences are prompt-only.
9. Uniform completeness: every pooled attempt needs all four arms × M verified rows, else the
   reading is INCOMPLETE with per-attempt coverage.
