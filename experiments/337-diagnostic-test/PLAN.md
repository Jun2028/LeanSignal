# Experiment 337: a held-out test of the failed-check diagnostic on the test banks

Status: **frozen pre-registration (re-frozen 2026-11-25 before any 337 block).** The freeze is the
commit that adds this file, `leansignal/studies/test_diagnostic.py`, `freeze.json`, and the
census/population/capture/draw/filler inputs it hashes — **before any 337 block is generated**. The
design below is the one posted on the 337 issue; the issue body and its decision comments are
binding. This second pre-registration supersedes the 2026-11-25T09:36 freeze;
**no 337 block existed at either freeze** and the primary is unchanged. It adds the pre-generation
fourth `FILL` arm, the full-prompt token-matched filler phase, the similarity-excluded sensitivity,
the corrected status line and the critic findings 2/7 fixes.

## What was read before this plan

- 213's and 213b's plans, records, modules and freeze files; 213b's sibling rule and reading
  (`experiments/213-e-revision/`, `experiments/213b-g4prime/`).
- 320's plan (test-bank conventions: no verdict read before `analyse`, sealed/unsealed statement),
  166's plan (`scope`, boundary and the 016 policy), 016's record (the verifier policy), 319's memo
  (the repair-loop line, not this study), `structure.md`, `instructions/`, `strategy.md`, and the
  ninth-pass critic whose finding 2 asked for the length-matched filler arm and the
  similarity-excluded sensitivity; finding 7 is the status line above.
- The raw **test** rows of the two banks: `gen/test` and `verify/test` of
  `data/145-proofnet-test` and
  `.../002-rollouts-v2-20261114`; their `bank.json` and `protocol.json`.
- Counts and stored labels only (in-scope/failed/captured, stored kinds and message class names) to
  freeze the conditional population and size the compute. **No 337 block exists; no test-bank
  diagnostic contrast outcome has been read.**

## Question

On the two test banks, does a failed attempt's **own** Lean diagnostic (E4) change the next final
Lean block's pass rate more than a **same-theorem sibling's** wrong diagnostic (G4′), with the
attempt's reasoning prefix held fixed and the number of candidate blocks equal?

This is 213b's primary (`E4 − G4′`) repeated on held-out material. 213b read it on the two
development banks: +0.38 pp (95% −0.56 to +1.27; prospective MDE 1.38 pp) over 210 theorems, a
**NO DETECTABLE EFFECT** whose interval did not resolve a +1 pp effect. 213's Next names enlarging
the theorem population; 213b's Next says no new experiment is needed for the paper, so this test is
this record's own decision, not a request from either record. The two test banks together project 273
theorems for the same contrast, so this run either finds a held-out positive or **bounds** the
same-theorem diagnostic at ~1.2 pp on a second population. The three-arm fixed-plan recipe is
213b's; this record claims the **test population**, not a new mechanism.

**What this run can decide.** At the projected 273 theorem clusters the pre-generation MDE is ~1.21 pp, while the
development point is +0.38 pp. A null here is therefore **not a confirmation of 213b's null**: it
bounds the contrast at ~1.2 pp on a second population and does not exclude a +0.4 pp effect. A
positive (interval entirely above 0) is a held-out replication; a null is a two-population bound at
its realised MDE. The record states this before any outcome is read.

**What the fourth arm adds.** 213b's E4 − F4 (−0.19 pp) is length-confounded: E4 appends up to
1,200 characters of Lean diagnostic that F4 does not, and the two prompts also differ in remaining
output budget. `FILL` shows the same cue, label and heading with a neutral task-irrelevant English
message chosen so that the **full appended prompt** has exactly E4's token count. Then F4 → FILL
measures a long neutral message against the bare cue, and E4 → FILL measures the own Lean diagnostic
against a matched-length neutral English message. Both are pre-registered secondaries, never the
headline, and they are **dependent components of the identity**
E4 − F4 = (E4 − FILL) + (FILL − F4), not independent evidence.

E4 → FILL is **not a pure content effect**: the Lean diagnostic differs from English prose in
content, format (code, identifiers, goal states, file/line references), and relevance, and the
primary E4 → G4′ already holds format and theorem fixed and is the record's content/specificity
contrast. What the amendment does **not** identify: presence independent of length and the label;
content independent of Lean format/style; content independent of relevance; correctness independent
of relevance; attention or use; generalization beyond this one neutral filler family; character or
byte length. A format-matched control (a redacted or synthetic Lean message) is a named follow-up,
not part of this freeze. Pre-written readings: a null FILL − F4 and a null E4 − FILL bound those
components at the realised MDE on this population; they do not show that "the message does nothing"
and they do not change the primary.

### Prior-art constraints carried into the record

- 2610.22698 (*Repair, Retry, and the Cost of Hindsight*): without the failed proof in the prompt,
  correct compiler diagnostics have no resolved advantage over wrong-diagnostic controls. E4 − G4′
  is the same-theorem version of that control; a positive here is a whole-proof, equal-candidate
  replication on new theorems, not a refutation of the paper's step-level setting.
- 2610.26942 (*Fix, Not Just Resample*): step-level repair gains are mostly shallow tactic-execution
  failures. The pre-declared shallow/semantic split is the descriptive transfer test.
- E/213b found the **own** message neutral against the bare cue and the **foreign** one harmful, so
  E4 − G4′ isolates correctness/specificity from foreignness. A null here is about the same-theorem
  diagnostic at this prover, budget and block unit; it is not "the message does nothing".

## Banks, scope and disclosure

| key | bank | run | split | theorems | attempts/theorem | prover |
| --- | --- | --- | --- | ---: | ---: | --- |
| `goedel-proofnet-test` | ProofNet# test (156 statements of the 009 hard bank) | `145-proofnet-test` | test | 156 | 16 | Goedel-Prover-V2-8B |
| `goedel-minif2f-test` | miniF2F test | `002-rollouts-v2-20261114` | test | 244 | 16 | Goedel-Prover-V2-8B |

- **Both test banks have been read, but not for this contrast.** ProofNet#-test was generated once
  under 145's frozen protocol; F1 (176) then read its outcomes and states that the bank "is no
  longer sealed for any later question", and 335 calls the split open. miniF2F-test was read for
  F1's U − Fresh contrast. **No diagnostic contrast (E4 − G4′) has been read on either bank.** A
  positive here is a **held-out contrast on previously read banks**, not a sealed-bank replication;
  no sealed-bank claim is made. Goedel-ProVer-V2 trained on public data and the statements are
  public, so even a never-read bank would not prove the prover had not seen them.
- Both runs store the generated text, saved token ids, finish reasons and verifier rows under the
  **frozen 016 policy** (Lean 4.9.0 / Mathlib `f0957a7`, heartbeats 400,000, 300 CPU-s, 3,600 s
  wall, axioms within `propext`, `Classical.choice`, `Quot.sound`). The protocol is the banks' own
  (vLLM 0.8.5.post1 V0, BF16, temperature 1.0, top-p 0.95, no prefix caching, `max_model_len`
  40,960, `max_num_seqs` 18, seeds `sha256(name/sample)[:8]`). No 337 GPU run has happened.

## Population (frozen; census from the raw rows)

A **sample theorem** is one not solved by all 16 attempts. Its **cut attempts** are the first 4
in-scope attempts among samples 0–15, where in scope is 166's rule: `finish_reason == 'stop'` and at
least two closed Lean blocks (`rollouts.extract_code`'s patterns). A **failed cut attempt** is a cut
attempt whose stored verdict is not `passed`; it is the unit of the revision contrast (a passing
attempt has no failed check to report, and E4 would have no diagnostic).

| | miniF2F-test | ProofNet#-test | both |
| --- | ---: | ---: | ---: |
| theorems | 244 | 156 | 400 |
| always solved (16/16) | 76 | 4 | 80 |
| sample theorems | 168 | 152 | 320 |
| cut attempts (first 4 in scope) | 672 | 608 | 1,280 |
| of which passed | 308 | 39 | 347 |
| **failed cut attempts (pool)** | **364** | **569** | **933** |
| pool theorems | 132 | 149 | **281** |
| pool attempts with a stored compiler message | 358 | 569 | 927 |
| theorems with ≥2 non-empty captures anywhere in their 16 attempts | 124 | 149 | **273** |
| **population attempts** (own capture non-empty and a same-theorem sibling exists) | **351** | **569** | **920** |
| pool-size distribution over the 273 population theorems | 26/24/17/57 (1/2/3/4) | 1/7/10/131 | 27/31/27/188 |

The table is the **census projection** from the banks' stored messages; it sizes the diagnose set
and the compute. The **frozen population is what `match` writes after the re-capture** (the capture
decides which diagnostics are non-empty); **that N is authoritative**, and every addition and
exclusion relative to the census is listed in `population.json` and `freeze.json`. Nothing is
dropped silently. **Floor:** below 874 attempts (95% of 920) or 260 theorems, `analyse` reports
**INCOMPLETE** and claims no verdict.

The two 213b exclusions, as the census projects them: (1) **empty own capture** — 6 pool attempts
(4 on `amc12a_2020_p4`, all sixteen attempts `cpu_limit`, plus 2 elsewhere); (2) **no same-theorem
sibling capture** — 8 theorems / 11 pool attempts (one theorem has four empty-capture attempts;
seven have a single failed cut attempt with a capture and no other failed in-scope capture). The four
`amc12a_2020_p4` attempts are **also** among the 11 no-sibling attempts, so the unique census
exclusion is 6 + 11 − 4 = **13**, leaving 920 attempts over 273 theorems (2 blocks per attempt × 4
arms = **7,360 generated blocks**; the primary contrast denominator is the **1,840 paired blocks**).
The census and population JSON were written before the FILL amendment, so their `blocks` field still
holds the three-arm projection (5,520); the attempt, theorem and exclusion counts are unchanged, and
`freeze.json`'s `population.counts.blocks` and `expected.total.blocks` carry the four-arm budget.

- **Canonical heading.** The prefix ends at the attempt's own `\n\n### Complete Lean 4 Proof\n\n`
  heading before its final Lean block. `boundary()` skips and counts an attempt whose text does not
  end with that heading; the pre-freeze scan found **0 non-canonical** pool attempts (0 of 933). A
  skip would be listed and would stop the freeze (every population attempt must carry a non-skipped
  boundary row); none occurred.
- The population is **conditional** on the theorem having two failed in-scope attempts with a
  non-empty diagnostic, exactly as 213b's was conditional on two pooled attempts. It is not over all
  320 sample theorems or all 1,280 cut attempts, and the record says so.

### Captures (diagnose; the banks' stored messages are not the capture)

The benchmark rows save only the **last 4,000 characters** of Lean's output (`rollouts.check_one`'s
`messages=out[-4000:]`; `splice.MSG_CAP`), while 213/213b's capture is the **first six Lean
messages** of the full output. Reusing the stored tails would silently change the E4/G4′ prompts
(many start mid-goal) and the frozen truncation rule. So, exactly as 213 did:

- For every pool attempt and every supplemental sibling candidate (1,024 attempts), compile
  `rollouts.full_code` of its original final block **once** with `splice.compile_code` through
  `harness.lean.run_lean` (3 workers, login-2). No attempt is re-generated. **The recompile
  policy is the study policy, not the banks' stored one**: `splice.compile_code` adds 144's 300 s
  silence watchdog on top of the 016 heartbeats/CPU/wall limits, while the bank test rows' `policy`
  records the three 016 fields and no silence. The object is therefore a **re-capture**, not the
  bank's stored diagnostic; a bank `lean_error` can in principle recompile as `silence`/`cpu_limit`
  and leave the population, and a `cpu_limit` can recompile `lean_error` and enter.
- The capture is the full stdout, then 213's frozen normalisation and truncation: compile path
  normalised, every ``` → `'''`, trailing whitespace stripped, cut at the 7th Lean message start
  (keep the first 6), then at the first **1,200 characters**.
- A capture is **non-empty** iff the recompile kind is `lean_error` and the normalised text is
  non-empty; `cpu_limit`/`silence`/`timeout` originals have no compiler message. The actual
  population is decided by these re-captured diagnostics; the census's expected counts above are
  sized from the stored messages and every difference is listed in `population.json`.
- Provenance check: the recompiled code's `sha256` must equal the bank verify row's `code_sha256`
  for the same attempt; a mismatch stops the phase. (Code identity is checked for every row, not
  just sampled; it is **not** diagnostic identity.) The record reports stored-kind ×
  recompiled-kind transitions, the membership changes in both directions, the bank's stored first
  error versus the capture with its denominator, and the **cue-misleading** count (`rc == 0` but
  failed, i.e. a `sorry`/axiom warning) as E did (10/833 there).
- The full capture text stays in `work/e-337/work/diag-*.jsonl`, outside Git.

### Sibling draw (G4′; 213b's matching rule on an extended candidate set)

For every population attempt `(bank, theorem, sample)` with own truncated diagnostic `d` and
pre-declared class `cls`:

1. **Candidates** are the same theorem's other **re-captured failed in-scope attempts** with a
   non-empty diagnostic: its scored pool, plus — only for the 27 theorems whose scored pool has
   fewer than two captures — the theorem's later failed in-scope attempts that were re-captured for
   this purpose (91 attempts). This is **not 213b's letter**: 213b drew siblings from its own
   788-attempt population, but the 273-theorem population here includes theorems whose second
   capture is later than the first-4 pool. Re-capturing every failed in-scope attempt of every
   theorem (3,225 compiles) would be ~11 CPU-h; restricting to the 27 short theorems adds 91
   compiles and keeps the **matching rule** same-theorem, different-sample, same-class preferred and
   closest truncated length. The record pre-registers a **sensitivity contrast** on the pool-only
   subset (expected 246 theorems / 893 attempts) and the supplemental subset (expected 27 / 27),
   plus `source_sample − sample` (earlier/later) and own-versus-sibling text similarity (exact and
   ≥0.9). Neither changes the primary.
2. Prefer candidates with the same `diagnostic_class`; if none, use all candidates and set
   `class_match=false` (reported, never silently hidden).
3. Among the candidates choose the smallest `|len(sibling truncated) − len(d)|`; ties broken by
   `seed_of('e-g4p-sibling', bank, theorem, sample, theorem, source_sample)` (213b's seed family,
   verbatim).
4. The draw is written once to `sibling-<bank>.jsonl` (text outside Git); `freeze.json` hashes it.
   The record reports the class-match count, the own/sibling class matrix, the length-delta
   distribution, distinct sources and maximum reuse.

The pre-declared error classes are 213's: `unsolved_goals`, `unknown_identifier`, `type_mismatch`,
`heartbeat_timeout`, `tactic_failure`, `parse_error`, `no_goals`, `other`; `shallow` =
tactic_failure/unknown_identifier/parse_error/no_goals, `semantic` = the rest and the non-Lean
kinds. Descriptive only, never a gate.

## Arms, prompt and generation (frozen)

The prefix is the attempt's own generated text up to, not including, the heading above its final Lean
block, fed as token ids: the bank's prompt token ids re-rendered with the model's chat template
(validated against the stored `prompt_tokens`) followed by the attempt's saved `token_ids` up to the
longest token prefix whose decoding is a prefix of that text (166's `token_boundary`). `p` is that
prefix token count; exactness is tabulated.

- **F4**: `\n\nYour previous final Lean block failed to compile. Write a corrected complete Lean 4
  proof.\n\n### Complete Lean 4 Proof\n\n```lean4\n`.
- **E4**: F4's cue, then `\n\nThe Lean 4 compiler reported:\n\n<own truncated capture>`, then the
  heading and opening fence (exactly 213b's `appended_text('E4', ...)`).
- **G4′**: exactly E4's template with the sibling's truncated capture in place of the own.
- **FILL**: exactly E4's template with a neutral task-irrelevant English message in place of the
  diagnostic. The filler is a prefix of a fixed corpus beside the module
  (`leansignal/studies/filler_corpus.txt`, ~1,060 tokens of landscape prose with no Lean, theorem or
  checker words, no fence or heading), decoded to text and matched **on the full appended prompt**:
  for each attempt the source cut and an optional one-character suffix are chosen so that
  `len(tokenize(arm_text('FILL', …)))` equals `len(tokenize(arm_text('E4', …)))` exactly. Matching the
  isolated body is not enough because BPE merges across the label/text/heading boundaries shift the
  count; a trailing space hits the count values the direct prefix skips. `filler-meta.json` pins the
  corpus hash, the tokenizer files and the realised count range; the `filler` phase asserts every
  row and refuses once any generated row exists. Character length is reported, never matched (Lean
  diagnostics tokenize at ~2.5 chars/token, English at ~4.6). Analysis gates the FILL secondaries on
  per-row appended-token equality (`filler_length.length_match_ok`), never the primary.
- The failed block is **never shown**; only the compiler's text (or the filler) is. A near-copy of
  the attempt's own failed block is still possible and is reported.
- **M = 2** blocks per attempt and arm, `k = 0, 1`: **7,360 new blocks**, no shared or copied rows.
  Seeds `seed_of('e-337', bank, theorem, sample, arm, k)`; theorem order
  `seed_of('e-337-order', bank, theorem)`, attempt by sample index, then F4 k=0,1, E4 k=0,1,
  G4′ k=0,1, FILL k=0,1. The order is attempt-complete; a stopped job is resumed, never shrunk.
- **This is a fresh four-arm generation, not a re-analysis of 213b.** 213b reused E's E4/F4 rows and
  generated only G4′; 337 generates all four arms with its own seeds, so the comparison is not
  pair-matched to 213b's generation batch. The within-attempt order above always runs E4 before G4′
  and FILL last (F4→E4→G4 was E's order); any order effect is a property of the deployed sequence and
  is not separated here. **No G4 foreign arm is run**, so 213b's E4 − G4 and G4′ − G4 decomposition
  is not replicated.
- **Jobs**: two one-GPU jobs through `leansignal.harness.submit`, one per bank, resumable.
  miniF2F-test 2,808 blocks, walltime 6 h (`--max-seconds 19800`); ProofNet#-test 4,552 blocks,
  walltime 9 h (`--max-seconds 30600`). The single-GPU projection is ~4.3 + ~7.0 = ~11.3 GPU-h
  (213b's 5.51 s/block), inside the frozen **≤15 GPU-h** used-time cap. The job directory, PBS id,
  work folder and cache are recorded on the issue at submission.

## Verification (frozen; the 016 policy)

- Every generated block is compiled once: `rollouts.full_code` of the whole produced text, the block
  parsed from the **appended** fence (`candidate_block`, never searched in the prefix), the original
  statement restored, `apply?`/`exact?` rejected. A truncated block (`finish_reason != 'stop'`) or a
  blockless candidate is a verified failure, not a dropped row.
- Lean 4.9.0 / Mathlib `f0957a7` from the pinned archive (`d48db361…`), `maxHeartbeats` 400,000,
  300 CPU-s, 3,600 s wall, return code 0 and `#print axioms` within `propext`,
  `Classical.choice`, `Quot.sound`, plus 144's 300 s silence watchdog (one retry).
- `splice.compile_code` through `harness.lean.run_lean` on login-2, systemd user unit
  **`e-337-verify`**, **3 workers** against this track's own staged cache. **Start it after the
  second generation job ends** (`--follow` is unnecessary once 7,360 gen rows exist): 7,360 rows at
  ~16.5 CPU-h over 3 workers ≈5.5 h want, leaving headroom under the 12 h wall; a `--follow` unit
  started with the first job would spend the 12 h wall on generation+verify and can stop short.
- Identical code is compiled once (code hash); code identical to a test-bank row under the same 016
  policy takes that row's verdict, and our diagnose rows seed the same cache. Nothing is dropped;
  truncations and parse failures are failures and are reported.

## Reading (frozen; applied once)

**Primary**: **E4 − G4′ per-candidate pass rate** on the frozen population (the `match` N, 2 blocks
each), paired by `(theorem, sample, k)`, pooled over both banks.

- Estimator: `100 × (Σ E4 pass − Σ G4′ pass) / (2 × N)` percentage points — the **paired blocks**
  (1,840 at the census projection), not the 7,360 generated blocks.
- Interval: theorem-clustered paired bootstrap, resampling theorems with replacement **within each
  bank** (stratified), **2,000** replicates, seed `seed_of('e-337-boot', label)`, 95% percentile
  interval (2.5th/97.5th).
- **DIAGNOSTIC HELPS** iff the 95% interval lies entirely above 0 (E4 > G4′);
  **DIAGNOSTIC HURTS** iff entirely below 0; **NO DETECTABLE EFFECT** iff the interval contains 0.
  Never "no effect"; the record states the interval and the effect a null bounds.
- **MDE (prospective)**: theorem-level sign-flip null on this fixed population, 2,000 replicates of
  the paired per-block differences (each theorem's difference vector multiplied by a random ±1);
  `MDE80 = 2.802 × SD_null` in pp, seed `seed_of('e-337-mde', 'E4', 'G4P')`. This is a design
  quantity under H0, **never the observed interval's half-width**. Pre-generation **projection**:
  `1.38 × sqrt(210/273) ≈ 1.21 pp` (213b's prospective 1.38 pp at 210 theorem clusters), assuming
  equal theorem-level variance; a null bounds at the **realised** MDE, not at 1.21. Per bank,
  ProofNet#-test has 149 clusters (projected ≈1.6 pp), so a per-bank null is weaker than the pooled
  one and is reported as a secondary.
- Absolute per-arm pass rates, blocks and passes are reported per bank and pooled.
- **INCOMPLETE (primary) unless (a) every frozen-population attempt carries E4 and G4′ rows for both
  k; (b) every E4/G4′ generated row's stored `appended_text` equals the frozen arm text for its arm
  (a prompt/arm-label mismatch is not a data point); and (c) the population floor above is met. F4
  and FILL coverage and the FILL token equality gate the **FILL secondaries only**, never the
  primary. The verify unit stops and writes `verify-stop` at 40 CPU-h or 12 h wall; the analysis
  then reports the affected part INCOMPLETE. Coverage, every missing key and the floor decision are
  reported; a stopped generation job is resumed, not shrunk. No verdict is claimed on a partial
  run.

**Secondaries** (reported, never headline): E4 − F4 and G4′ − F4 (same estimator; per bank and
pooled) — these are **diagnostic-versus-no-diagnostic bundles**, not prompt-length-matched message
content; **FILL − F4** (a long neutral message versus the bare cue: length/presence);
**E4 − FILL** (the own Lean diagnostic versus a matched-length neutral English message: a
diagnostic-text bundle including Lean-vs-English format and relevance, read only when
`filler_length.length_match_ok`); **G4′ − FILL** (descriptive and length-mismatched); E4 − G4′ per
bank; the same-class and fallback subgroups; the **pool-only / supplemental sensitivity**; the
**similarity-excluded sensitivity** (E4 − G4′ recomputed after dropping the sibling draws with
similarity ≥0.9, which includes the exact copies; projected 64 attempts / 128 paired blocks / 6
theorems, realised denominators reported) and the complementary **near-copy subgroup** (E4 − G4′
within those draws); the shallow/semantic split and the per-class table (descriptive, no
class-level interval); near-copy and exact-copy rates against the attempt's own failed final block
(166's normalised-edit similarity ≥ 0.9); truncation and no-checkable-block rates by arm and bank;
the capture provenance (stored × recompiled kinds, membership transitions, first-error agreement,
cue-misleading); the sibling matching report (class, length, earlier/later, text similarity); the
boundary exactness/skip counts; the realised MDE, pooled and per bank, including the two filler
contrasts.

**Scope of a verdict.** A positive on ProofNet#-test is a **held-out contrast on a previously read
bank** (own vs same-theorem sibling diagnostic, fixed prefix, one final block, M = 2); both test
banks have been read before (F1/176; 335 calls the ProofNet# split open), so this is not a
sealed-bank replication, and it is not proof the prover never saw the bank. It is also not a claim
about multi-turn repair, the planning channel, or a stronger prover. No number enters `paper/` or
the abstract from this run; record and talk only.

## Compute and limits

| item | frozen limit / estimate |
| --- | --- |
| GPU | ≤**15 GPU-h used**, two one-GPU jobs (6 h + 9 h walltime, resumable); no paid API. Only after 323's test, 320's test and 319 have released their slots (queue order in `strategy.md`); 323's test must not be delayed |
| Lean | login-2, systemd units, **3 workers**, ≤**40 CPU-h** and ≤12 h wall: diagnose 1,024 compiles (test-bank final blocks measure ~37 CPU-s on miniF2F vs ~12 on the valid bank) ≈7 CPU-h; verify 7,360 rows at the banks' own test means (12.0 s miniF2F, 5.7 s ProofNet#) ≈16.5 CPU-h; ≈24 CPU-h projected, the higher cap covers the candidate blocks being slower than bank proofs |
| CPU | census/boundary/match/analyse in the study container, minutes to ~20 min |
| storage | work folder `work/e-337/work` outside Git, ~50–100 MB (captures, sibling text, generated text, verify messages); one disposable verifier cache 3.41 GB from the pinned archive, metered and removed after this track's Lean work |
| deadline | compute window closes 2026-12-02 20:00 SGT; abstract due 2026-12-01 AoE. If no GPU slot exists by 2026-12-01 12:00 SGT, land the frozen plan + population + launch command and report that the run did not execute |

## Commands

```sh
W=work/e-337/work; M=models/Goedel-LM__Goedel-Prover-V2-8B
C=images/pytorch_2.6.0_cuda_12.8.sif
P=work/vllm/venvs/clean-pytorch_2.6.0_cuda_12.8_vllm_0.8.5/bin/python

python3 -m leansignal.studies.test_diagnostic census --work $W
singularity exec --cleanenv --bind /scratch --pwd $PWD $C $P \
  -m leansignal.studies.test_diagnostic boundary --work $W --model $M
# login-2, after staging this track's own cache:
python3 -m leansignal.studies.test_diagnostic diagnose --work $W --project <cache> --workers 3
python3 -m leansignal.studies.test_diagnostic match --work $W
singularity exec --cleanenv --bind /scratch --pwd $PWD $C $P \
  -m leansignal.studies.test_diagnostic filler --work $W --model $M
python3 -m leansignal.studies.test_diagnostic freeze --work $W # commit before generating
python3 -m leansignal.harness.submit --job-dir work/e-337/jobs/minif2f \
  --module leansignal.studies.test_diagnostic --hours 6 -- generate --work $W --model $M \
  --bank goedel-minif2f-test --max-seconds 19800
python3 -m leansignal.harness.submit --job-dir work/e-337/jobs/proofnet \
  --module leansignal.studies.test_diagnostic --hours 9 -- generate --work $W --model $M \
  --bank goedel-proofnet-test --max-seconds 30600
# login-2, after the second generation job ends (long job as a systemd user unit):
systemd-run --user --unit=e-337-verify --same-dir python3 -m leansignal.studies.test_diagnostic \
  verify --work $W --project <cache> --workers 3
python3 -m leansignal.studies.test_diagnostic analyse --work $W \
  --out experiments/337-diagnostic-test/analysis.json
```

## Fixed here

1. The census projects 933 failed cut attempts / 281 theorems and 920 scored / 273 after 213b's
   empty-capture and no-sibling exclusions; the 27 short theorems take their sibling from 91
   re-captured later failed in-scope attempts. **The `match` population after re-capture is
   authoritative**; every addition and exclusion is listed; below 874 attempts or 260 theorems is
   INCOMPLETE.
2. Captures are **re-made** by one compile per attempt with the study policy (016 + 144's silence
   watchdog), not the banks' stored tails; 213's frozen normalisation and
   first-6-messages/1,200-character truncation; provenance (code hash, stored-kind transitions,
   first-error agreement, cue-misleading) is reported.
3. Sibling = **213b's matching rule on an extended candidate set**, with the pool-only/supplemental
   sensitivity and text-similarity report pre-registered.
4. Arms F4/E4/G4′ with 213b's exact templates and FILL with the E4 template and the token-matched
   filler; M = 2; 7,360 new blocks; seeds `e-337`; a **fresh four-arm generation**, not a re-analysis
   of 213b; no G4 foreign arm.
5. Primary = E4 − G4′ over the 1,840 paired blocks, theorem-clustered stratified bootstrap, 2,000
   reps, 95% percentile; HELPS/HURTS/NO DETECTABLE EFFECT on the interval; prospective MDE80
   (projected 1.21 pp; realised at analysis). Secondaries FILL − F4, E4 − FILL, G4′ − FILL and the
   similarity-excluded E4 − G4′; the primary and its interval are unchanged.
6. INCOMPLETE without full coverage, prompt integrity and the population floor; no verdict on a
   partial run; the verify unit stops at 40 CPU-h / 12 h wall.
7. No 337 block outcome is read before `analyse`; stored original verdicts/class names are read to
   define the conditional population. Both test banks were read before for other contrasts; this
   contrast was not. No number enters `paper/`.
8. The FILL text is frozen before generation and cannot be tuned to outcomes; it is matched to the
   own diagnostic on the full appended prompt token count, and per-row equality gates the FILL
   secondaries only. Character length is reported, never claimed. `filler-meta.json` pins the corpus
   hash and tokenizer files. The FILL components are dependent (E4 − F4 = (E4 − FILL) + (FILL − F4));
   the primary E4 − G4′ is the content/specificity contrast and is unchanged.
