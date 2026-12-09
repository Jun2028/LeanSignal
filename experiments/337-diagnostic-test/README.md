# Experiment 337: a held-out test of the failed-check diagnostic on the test banks

- **Question.** 213b read E4 − G4′ on the two development banks: **+0.38 pp (95% −0.56 to +1.27;
  prospective MDE 1.38 pp)** over 210 theorems, a NO DETECTABLE EFFECT. Does the same contrast
  reproduce on the test banks, where this diagnostic contrast has not been read?
- **Status.** **Frozen pre-registration (re-frozen 2026-11-25 before any 337 block)**, superseding the
  earlier freeze. `freeze.json` pins the new plan
  and module hashes, population digest `eb13b9a4…`, the `filler-*.jsonl` hashes and
  `filler-meta.json` (corpus hash, tokenizer files, realised count range): 920 attempts / 273
  theorems / 7,360
  blocks, **0 additions and 0 drops** against the census projection; boundary 933/933 (0 skips);
  diagnose 1,024 re-captures (3.30 Lean CPU-h of compiles, 1 h 15 m unit wall, 181 GB peak RSS);
  sibling draws 920 (621 same-class, 299 fallback; 893 pool-only / 27 supplemental); filler rows
  920, token-matched to the own diagnostic. **Generation submitted 2026-11-25 22:56 SGT** as two one-GPU jobs
  (`XXXXXX` miniF2F-test 6 h, `XXXXXX` ProofNet#-test 9 h); **both were
  cancelled on 2026-11-26 for 319's pilot slot** (bank 2 queued, 0 GPU spent; bank 1 at 4 h) and
  the study is postponed; both finish units, `ls-337-read-gpu` and `ls-337-resume-gpu`, were
  stopped with it. Re-arm them when the study resumes: the read chain drains verification with
  `verify --follow`, then runs the frozen `analyse`. No contrast outcome is read before
  `analyse`.
- **Population.** The first 4 in-scope failed attempts of every sample theorem (in scope: stopped
  normally, ≥2 Lean blocks):
  933 failed cut attempts over 281 theorems → **920 attempts / 273 theorems** after 213b's
  empty-capture and no-sibling exclusions (6 empty captures + 11 no-sibling attempts, overlapping on
  the four `amc12a_2020_p4` attempts: 13 unique; ProofNet#-test 569/149, miniF2F-test 351/124). The re-capture
  reproduced it exactly. **7,360 blocks; 1,840 paired blocks** for the primary. The census/population JSON still say 5,520
  (three arms); `freeze.json` carries the four-arm budget.
- **Arms (213b's templates plus the pre-generation FILL amendment).** `F4` the bare failure cue;
  `E4` the cue plus the attempt's own truncated diagnostic (first 6 Lean messages, then 1,200
  characters); `G4′` the cue plus a same-theorem sibling's capture under 213b's same-class /
  closest-truncated-length / seeded rule; `FILL` the same cue/label/heading with a neutral
  task-irrelevant English message, a prefix of `leansignal/studies/filler_corpus.txt` chosen so the
  **full appended prompt** has exactly E4's token count (BPE boundary merges mean the isolated body
  is not enough; a one-character suffix covers the count values the direct prefix skips). Lean text
  is ~2.5 chars/token and English ~4.6, so a character-matched filler would be far shorter in tokens. The attempt's reasoning
  prefix is held fixed and fed as token ids; M = 2 final blocks per attempt and arm. The banks store
  only the last 4,000 characters of Lean output, so the capture is **re-made** by one compile per
  attempt under the study policy (016 + 144's 300 s silence watchdog; no attempt is re-generated).
  The failed block is never shown; near-copies are reported.
- **Reading.** Primary E4 − G4′ pooled, theorem-clustered stratified bootstrap (2,000 reps, 95%
  percentile), paired by `(theorem, sample, k)`; prospective MDE80 = 2.802 × theorem-level sign-flip
  null SD, never the observed interval's half-width. Pre-generation MDE bound ≈**1.21 pp** on 273
  clusters (213b: 1.38 pp on 210). Secondaries: E4 − F4, G4′ − F4, **FILL − F4** (a long neutral
  message vs the bare cue: length/presence), **E4 − FILL** (the own Lean diagnostic vs a
  matched-length neutral English message: a diagnostic-text bundle including format and relevance,
  read only while `filler_length.length_match_ok`), G4′ − FILL (descriptive, length-mismatched),
  per bank, the same-class and fallback subgroups, the **similarity-excluded E4 − G4′** sensitivity
  (drop sibling draws with similarity ≥0.9, which includes the exact copies; projected 64 attempts /
  128 paired blocks / 6 theorems) and the complementary **near-copy subgroup**, the shallow/semantic
  class split, near-copy/exact-copy, truncation and no-checkable-block rates. The two FILL components
  are dependent by E4 − F4 = (E4 − FILL) + (FILL − F4); the primary E4 − G4′ remains the
  content/specificity contrast. **INCOMPLETE (primary)** unless every frozen-population attempt
  carries E4 and G4′ × 2 verified rows, every E4/G4′ stored appended text equals its frozen arm
  text, and the population floor (≥874 attempts / ≥260 theorems) is met; F4/FILL coverage and the
  FILL token equality gate the FILL secondaries only. No verdict on a partial primary; the verify
  unit stops at 40 CPU-h / 12 h wall.
- **What a null bounds.** The development point (+0.38 pp) is below the ~1.21 pp MDE, so a null here
  does **not** confirm 213b's null; it bounds the contrast at ~1.2 pp on a second population and
  does not exclude a +0.4 pp effect. A positive is a held-out replication for this contrast.
- **Scope.** ProofNet#-test was generated once under 145, but F1 (176) read its outcomes and says
  it is no longer sealed; 335 calls the split open. miniF2F-test was read for F1's U − Fresh.
  **Both test banks have been read; this contrast has not.** A positive is a held-out contrast on
  previously read banks, not proof the prover never saw them (the statements are public and
  Goedel-ProVer-V2 trained on public data). Fixed prefix, one final block, M = 2: this is not
  multi-turn repair, not the planning channel (237/319), and not a stronger prover. This is a
  fresh four-arm generation, not a re-analysis of 213b's blocks; no G4 foreign arm is run. FILL is
  neutral landscape prose, so E4 − FILL carries Lean-format/relevance differences as well as content;
  the record scopes it as a matched-length neutral-message contrast and does not claim pure content,
  attention/use, or generalization beyond this filler family.

## Compute

Planned and measured so far; the run's actual GPU/Lean/CPU numbers are added when it lands.

| item | status |
| --- | --- |
| GPU | **both banks cancelled 2026-11-26, study postponed**: bank 2 (`XXXXXX`, 4,552 blocks, 9 h) while queued, 0 GPU spent; bank 1 (`XXXXXX`, 2,808 blocks, 6 h) at 4 h, rows retained. 15 GPU-h requested, the PBS accounting is the record |
| Lean | **diagnose done** on login-2: 1,024 re-captures, 3 workers, **3.30 CPU-h of compiles** (unit 3.64 CPU-h), **1 h 15 m wall**, **181 GB peak RSS**; verify 7,360 rows after generation, 3 workers; ≤40 CPU-h, ≤12 h wall; this track's own staged cache 3.41 GB (`/var/tmp/leansignal-lean49-1v0vpg_i`), removed after use |
| CPU | census + boundary + match + filler in the study container, minutes; analysis on the frozen rows |
| storage | `work/e-337/work` outside Git: **8.8 MB** after diagnose (captures 6.7 MB, sibling text 1.2 MB, boundary/census ~1 MB), plus generated text and verify messages after the run; no copy of the banks or the Lean cache in Git |
| unavailable | GPU utilisation, PBS queue wait, Lean slot wait, per-worker CPU |
| retention | the work folder (captures, sibling text, generated text, verify messages, `analysis-cases.jsonl`) stays until the record merges; after that it is reduced to text-free rows, so a full rerun from the reduced folder is impossible (as 213/213b); `freeze.json` pins the exact bytes the run used |

## Reproduce

```sh
W=work/e-337/work
python3 -m leansignal.studies.test_diagnostic census --work $W
# boundary in the study container; diagnose on login-2 with this track's staged cache
python3 -m leansignal.studies.test_diagnostic match --work $W
# the token-matched filler needs the tokenizer (study container), before the freeze
python3 -m leansignal.studies.test_diagnostic filler --work $W --model <model>
python3 -m leansignal.studies.test_diagnostic freeze --work $W
python3 -m leansignal.harness.submit --job-dir work/e-337/jobs/<bank> \
  --module leansignal.studies.test_diagnostic --hours <h> -- generate --work $W --model <model> \
  --bank <bank> --max-seconds <s>
# start after the second generation job ends; ~5.5 h at 3 workers, under the 12 h wall
systemd-run --user --unit=e-337-verify --same-dir python3 -m leansignal.studies.test_diagnostic \
  verify --work $W --project <cache> --workers 3
python3 -m leansignal.studies.test_diagnostic analyse --work $W \
  --out experiments/337-diagnostic-test/analysis.json
```
