# Experiment 213b (G4′): is E's own-vs-foreign contrast really about the diagnostic?

Status: **frozen** by the commit that adds this file, `freeze.json` and
`leansignal/studies/g4prime.py`, **before any G4′ block is generated**. The design below was
posted on 213 before this freeze; the population counts are computed from E's committed work rows
(read-only) and are re-derived by `populate`. This record owns one arm; it does not edit E's
record, module, plan or work folder and does not edit `paper/`.

## What was read before this plan

- E's `experiments/213-e-revision/{PLAN.md,AMENDMENT.md,dev_log.md,freeze.json,reduce.py}`, its
  module, and its read-only work rows in `work/e/work`
  (`sample.jsonl`, `boundary-*.jsonl`, `diag-*.jsonl`, `wrong-*.jsonl`, `gen-*.jsonl`,
  `verify-*.jsonl`, `freeze.json`).
- All of 213's comments (critic finding 1), `instructions/`, `strategy.md`, `structure.md`, and the
  harness modules `submit.py`, `engine.py`, `lean.py`, `study.pbs`, `splice.py`.
- E's four arm rows are complete for the population below, so no E outcome is being predicted:
  E's rows are the comparator. **No G4′ block existed when this plan was written.**

## Question

E's primary is **E4 − G4**, where E4 shows the attempt's own Lean diagnostic and G4 shows another
theorem's diagnostic. The 2026-11-24 critic (213 finding 1) named the confound: the G4
diagnostic is foreign, so it also changes target coherence, source leakage and format, and
E4 − G4 cannot separate "the diagnostic is correct" from "the diagnostic belongs to this theorem".

**G4′** is the missing control: the prompt is exactly E's G4 template, but the wrong diagnostic is
a **sibling attempt of the same theorem** (different sample), preferably of the same pre-declared
error class. The prompt therefore stays target-coherent and in the model's format; what is wrong is
that the diagnostic is not *this* attempt's own. E4 − G4′ isolates correctness/specificity from
foreignness. This is a new arm, not a re-reading of E; E4 − G4 is reported on the same population
as the decomposition, never as this arm's primary.

## Population (frozen; no shrinking)

E's pool is the **833 failed cut attempts** (282 miniF2F / 551 ProofNet#, 248 theorems). Two
pre-declared exclusions leave the G4′ population:

1. **Empty own capture** — the attempt has no diagnostic to match against and no sibling diagnostic
   could be shown by this arm's template. 7 attempts: 4 miniF2F (3 `cpu_limit` + 1 `silence`) and
   3 ProofNet# (2 `cpu_limit` + 1 `silence`).
2. **No sibling capture** — every attempt of that theorem with a non-empty own capture is alone
   (the theorem has fewer than two such attempts). 38 attempts over **38 theorems** (32 miniF2F,
   6 ProofNet#); each of those theorems has exactly one non-empty attempt, which is the listed
   attempt.

The result is exactly **788 attempts over 210 theorems**: **246 miniF2F / 69 theorems** and
**542 ProofNet# / 141 theorems**. Pool-size distribution over the 210 theorems: miniF2F
49/10/10 theorems with 4/3/2 attempts, ProofNet# 125/10/6; total 174/20/16. Each attempt
contributes **2 blocks** (k = 0, 1): **1,576 blocks**.

Every excluded attempt is listed in `analysis.json` (`exclusions.attempts`), with its theorem,
sample and reason; the 38 excluded theorems are listed too. The population list is written once to
`population.json` outside Git and its sha256 is in `freeze.json`. The reading is conditional on
"the theorem had at least two pooled attempts with a non-empty diagnostic"; it is not over E's 248
pooled theorems and not over all 292 Goedel sample theorems.

## Matching (frozen; CPU, before freeze)

For every in-scope attempt `(bank, theorem, sample)` with own truncated diagnostic text `d`:

1. Candidates are the **same theorem's** other in-scope samples (`source_sample != sample`);
   `source_theorem` is therefore always `theorem`.
2. If at least one candidate has the **same pre-declared `diagnostic_class`** (E's
   `error_class`/`diagnostic_class`, never a gate), restrict to those and set
   `class_match = true`; otherwise use every candidate and set `class_match = false`.
3. Among the restricted candidates choose the smallest
   `|len(truncated sibling diagnostic) − len(d)|`; ties are broken by the deterministic seed
   `seed_of('e-g4p-sibling', bank, theorem, sample, source_theorem, source_sample)`.
4. The row's `seed` is `seed_of('e-g4p-sibling', bank, theorem, sample)`.

`truncated` means E's frozen `diag_text` (first 6 Lean messages, then 1,200 characters, fences
defused). The draw is written once to `sibling-<bank>.jsonl`; every later phase checks its count and
hash. The record reports the class-match count, the own/sibling class agreement matrix, the length
delta distribution, source reuse (samples per source, distinct sources) and the truncated lengths;
the full text stays outside Git. The pre-freeze derivation of these counts is 522 same-class /
266 fallback; `populate` must reproduce it and `freeze` refuses if it does not.

## Prompt and generation (frozen)

- **Prompt**: exactly E's `appended_text('G4', sibling_diagnostic)` template —
  `\n\n` + E's `CUE` + `\n\n` + E's `DIAG_LABEL` + `\n\n` + the sibling diagnostic + E's `CANON`.
  The prefix is E's frozen `boundary-<bank>.jsonl` token prefix (bank prompt ids + the attempt's
  saved `token_ids[:prefix_tokens]`). The prompt is validated against the bank's
  `prompt_tokens`; the appended text is tokenised on its own with no special tokens.
- **Blocks**: `m = 2` per attempt, k = 0, 1; **1,576 new blocks**, no shared/copied rows (every
  in-scope attempt has a non-empty sibling diagnostic).
- **Protocol**: the bank's, unchanged (vLLM 0.8.5.post1 V0, BF16, temperature 1.0, top-p 0.95,
  no stop string, prefix caching off, no preemption, `max_model_len` 40,960, `max_num_seqs` 18,
  `max_tokens` = remaining context). Seed
  `seed_of('e-g4p', bank, theorem, sample, 'G4P', k)` — a distinct prefix from E's `'e'` seeds.
- **Order**: theorems by `seed_of('e-g4p-order', bank, theorem)` (label-independent), attempts by
  sample index, then k = 0, 1 inside an attempt. The order is attempt-complete, so a stopped job is
  resumed, never shrunk.
- **Job**: one GPU through `leansignal.harness.submit`, job dir
  `work/e-g4p/jobs/goedel-1`, `--hours 4 --max-seconds 12000` (3 h 20 m of generation
  time, leaving resume headroom under the 5 GPU-h cap). At E's measured 9.5 blocks/min the
  projection is ≈2.8 h for 1,576 blocks; the job is resumable.

## Verification (frozen; same policy as E)

Every generated block is compiled once under the 016 policy: Lean 4.9.0 / Mathlib `f0957a7`
(pinned archive, already-staged cache `/var/tmp/leansignal-lean49-wjgbdgm9` on login-2),
`maxHeartbeats` 400,000, 300 CPU-s, wall 3,600 s, return code 0 and `#print axioms` within
`propext`, `Classical.choice`, `Quot.sound`, plus 144's 300 s silence watchdog (one retry). Code is
compiled once per hash; identical code takes the bank's or E's already-verified verdict under the
same policy. The candidate's Lean block is extracted with E's `candidate_block`, which parses from
the appended fence (`whole[bound − 9:]`), never by searching the whole text (AMENDMENT.md). A
truncated or blockless candidate is a verified failure, not a dropped row.

Runner: systemd user unit **`e-g4p-verify`** on login-2, **2 workers** (ls214-verify holds 3 of
the host's 6 Lean slots; e-verify is not running), `--follow --poll 60`, against the staged cache.
Caps: **≤20 CPU-h, ≤6 h wall**. The unit polls until every generated block has a verify row and
`verify-stop` exists or all 1,576 blocks are generated.

## Reading (frozen; applied once)

**Primary**: **E4 − G4′ per-candidate pass rate** on the fixed 788-attempt population, 2 blocks
each, paired by `(theorem, sample, k)`, pooled over both banks.

- Estimator: `100 × (Σ E4 pass − Σ G4′ pass) / 1,576` percentage points.
- Interval: theorem-clustered paired bootstrap, resampling theorems with replacement **within each
  bank** (stratified), 2,000 replicates, seeded `seed_of('e-g4p-boot', label)`, 95% percentile
  interval (2.5th/97.5th).
- **DIAGNOSTIC HELPS**: the 95% interval lies entirely above 0 (E4 > G4′).
  **DIAGNOSTIC HURTS**: entirely below 0 (E4 < G4′).
  **NO DETECTABLE EFFECT**: the interval contains 0. Never "no effect"; the record states the
  interval and what effect it would have detected.
- **MDE (prospective)**: simulate the null on this fixed population with 2,000 theorem-level
  sign-flip replicates of the observed paired per-block differences (each theorem's vector of
  E4 − G4′ differences multiplied by a random ±1), and report
  `MDE80 = (z_0.975 + z_0.8) × SD_null = 2.802 × SD_null` in pp. This is a prospective design
  quantity computed under H0, **never the observed interval's half-width**.
- Absolute per-arm pass rates, blocks and passes are reported per bank and pooled.

**Secondaries** (same estimator/interval unless stated):

1. **E4 − G4** restricted to the same 788 attempts (E's foreign-diagnostic rows; the
   decomposition of foreignness from correctness), pooled and per bank.
2. **G4′ − F4** and **E4 − F4** on the same population (E's F4 rows), pooled and per bank: is any
   sibling-diagnostic text better than the bare cue?
3. **Same-class subgroup** (522 attempts) and **fallback subgroup** (266 attempts):
   E4 − G4′ within each, pooled.
4. **Own/sibling class agreement**: counts and the own-class × sibling-class matrix for the 788
   draws; per bank.
5. **Per bank** for every contrast above.
6. **Descriptive recurrence** (pre-declared optional secondary, mirrors 213's recurrence test):
   for a failed revised block (`kind == lean_error`) with a non-empty own capture, the revised
   block's first error class (E's `error_class` on the normalised messages) is compared with the
   class of the diagnostic the prompt cited — the own class for E4, the sibling class for G4′.
   Reported per arm as `P(cited class recurs | failed revision)`, with computability counts; the
   E4 − G4′ contrast on blocks where both revisions failed and are computable is reported with the
   same theorem-clustered bootstrap. If computability is below 95% in either arm, the contrast is
   not run and the shortfall is reported. This is descriptive, never a gate or a second verdict.

**Completeness**: the reading is **INCOMPLETE** unless all 788 attempts carry E4, G4, F4 and G4′
k = 0, 1 verified rows (E's comparator rows and 1,576 G4′ rows). No attempt, theorem or block is
dropped to make the reading run; coverage and every missing key are reported. A stopped generation
job is resumed, not shrunk.

## Reported, not in the reading

- Per arm and bank: blocks, passes, pass rate, mean generated tokens, truncations
  (`finish_reason != stop`), blockless/`no_code_block` failures, verification kinds.
- Matching: draws, class match/fallback, length deltas (mean/median/max), distinct sources, source
  reuse, truncated length at the 1,200-character cap, and the own/sibling class matrix.
- Class table: E4 and G4′ pass rate by the attempt's own pre-declared error class and by the
  shallow/semantic split; E4 − G4′ per class (descriptive, no interval at class level).
- Population: the 788 attempts, 210 theorems, pool-size distribution, all 45 excluded attempts and
  38 excluded theorems.
- Compute: GPU scheduler job id/walltime/actual seconds, generated and prefilled tokens, Lean CPU
  and wall per phase and per compile, storage; unavailable measurements marked "not recorded".
- The exact `gen-*`/`verify-*`/`sibling-*`/`population.json` paths and sha256s (text stays outside
  Git).

## Compute and limits

- **GPU**: one study GPU at a time, **≤5 GPU-h**, requested walltime 4 h, `--max-seconds 12000`;
  no paid API. E's job XXXXXX has finished and holds no reservation.
- **Lean**: `harness.lean.run_lean` on login-2, systemd unit `e-g4p-verify`, **2 workers**,
  **≤20 CPU-h**, **≤6 h wall**; the staged cache is reused (no new staging).
- **Storage**: sibling text and generated text in `work/e-g4p/work`, outside Git;
  estimated ≈20 MB of generated text + ≈0.6 MB of sibling diagnostics.
- **Deadline**: record by 2026-11-27 18:00 SGT; one line to after the record merges.

## Commands

```sh
W=work/e-g4p/work
M=models/Goedel-LM__Goedel-Prover-V2-8B
python3 -m leansignal.studies.g4prime populate --work $W # CPU: population + sibling draws
python3 -m leansignal.studies.g4prime freeze --work $W # CPU: hash and write freeze.json
python3 -m leansignal.harness.submit --job-dir work/e-g4p/jobs/goedel-1 \
  --module leansignal.studies.g4prime --hours 4 -- generate --work $W --model $M --max-seconds 12000
systemd-run --user --unit=e-g4p-verify --same-dir python3 -m leansignal.studies.g4prime verify \
  --work $W --project /var/tmp/leansignal-lean49-wjgbdgm9 --workers 2 --follow --poll 60
python3 -m leansignal.studies.g4prime analyse --work $W --out experiments/213b-g4prime/analysis.json
```

## Fixed here (issue and critic)

1. Population = 788 attempts / 210 theorems, 2 blocks each; the 7 empty-capture attempts and the 38
   single-attempt theorems are excluded and listed; no silent shrinking.
2. Matching = same theorem, different sample; same class preferred (522) else any sibling (266,
   `class_match=false`); closest truncated length; seeded tie-break; one draw, text outside Git.
3. Prompt = E's exact G4 template with the sibling diagnostic; prefix = E's frozen boundary token
   prefix; protocol and seed family as E, distinct `e-g4p`/`G4P` strings.
4. Primary = E4 − G4′ per-candidate pass rate, paired, theorem-clustered 2,000-rep bootstrap, 95%
   percentile; point, interval, absolute per-arm rates, prospective MDE; null = no detectable
   effect.
5. E4 − G4 (788), G4′ − F4, E4 − F4, same-class/fallback subgroups, per bank, class agreement and
   the descriptive recurrence test are secondaries; none changes the primary.
6. Uniform completeness at the block level; INCOMPLETE without 1,576 G4′ verified rows and E's
   comparator rows.
7. This is not a paper sentence; the number goes to only after the record merges.
