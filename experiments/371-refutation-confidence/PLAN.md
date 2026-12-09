# Pre-registration: can the prover's own confidence route the refutation search?

**Frozen before any feature of this study was computed.** The negation attempts and their Lean
verdicts are saved and public (record 323); what does not exist yet is the per-token probability
of any of them. This page fixes the statistic, the two reads and their verdict rules before that
feature exists, so the read cannot be steered by the numbers it produces.

## Question

After a failed Lean check a loop can buy a *refutation check*: ask the prover for a proof of the
statement's negation, and let Lean certify it. Record 323 generated 16 such attempts for each of
60 audited-false ProofNet# statements under a prompt that says a proof of the negation is a
counterexample ("cued"); Lean verified 43 of the 960 attempts, over 10 statements. The channel is
sound but low-recall.

A refutation check is one generation plus one Lean verdict, and the generation is the expensive
part: about 13,400 tokens per attempt against seconds of Lean CPU. A loop that has already decided
to generate a batch of attempts can choose which to verify, but that saves Lean checks, not
generation, and the saving is small in absolute cost. The question this record reads is the
*signal* question behind that choice: do the prover's own token probabilities rank the attempts
Lean will accept above the ones it will reject, on a task whose label is a machine-checked
certificate? If they do, the model's own numbers carry information about its counterexamples that
a loop could use for verification order or early stopping; if they do not, the natural
self-confidence signal does not transfer to this setting. The ordering read is reported as a
decision read beside it, with its small absolute saving stated rather than sold.

## Population, labels and bank

- The frozen `cued-false` arm of record 323: 60 audited-false ProofNet# statements (31 valid, 29
  test), 16 samples each, 960 attempts. Bank, prompts and protocol are record 323's
  (`work/leansignal-323/cued-false/`), unchanged.
- **Verified** = a row in the frozen 016 verify folder with `passed is true`: Lean accepted the
  candidate and its axioms are within `{propext, Classical.choice, Quot.sound}`. Every other
  attempt is a failure, including truncated generation (`finish_reason != 'stop'`) and attempts
  whose final Lean block does not align to the saved token ids. The frozen counts are **43
  verified attempts over 10 statements**; the other 50 statements have no verified attempt.
- No generation, no sampling and no new label is created by this study.

## Feature (frozen definition)

`prefill-v1` per-token arrays from `leansignal.features.prefill_features extract`: one
teacher-forced forward pass per saved attempt, same model (Goedel-ProVer-V2-8B, local BF16 copy),
the exact prompt reconstructed from the run's `bank.json` and the exact saved output token ids.
The extract refuses a prompt whose token length differs from the saved `prompt_tokens`, so the
prompt alignment is checked rather than assumed.

From the saved `logprob` array, with 365's definition:

- `confidence_body` = mean chosen-token log-probability over the tokens of the final Lean block's
  proof body, from just after the main theorem's `:= by` to the end of the block, the byte
  boundaries mapped to token ids through the tokenizer's byte pieces. Attempts with no fenced
  Lean block, no `:= by`, fewer than 20 body tokens are **undefined**. A feature-index mismatch (ids, prompt length, output count, logprob length) refuses the read; it is not undefined.
- Free baselines, same alignment, no parameter: `body_tokens` (body length, oriented shorter =
  more likely to pass), `code_frac` (fenced Lean block share of the output, larger = better),
  `output_tokens` (shorter = better). These are the free structure the parameter has to beat.

All directions are fixed before the read: higher `confidence_body` ranks first; shorter
`body_tokens` ranks first; larger `code_frac` ranks first; shorter `output_tokens` ranks first.
An undefined attempt ranks after every defined attempt of the same statement, by sample index; ties among defined attempts also break by sample index.

## Read 1 (parameter ranker, attempt level)

Within each of the 10 statements that have at least one verified and at least one failed defined
attempt, take every (verified, failed) pair and score 1 if the verified attempt has the higher
`confidence_body`, 0.5 on a tie. The statistic is the pair-weighted mean over statements; its
interval is a 2,000-replicate bootstrap that resamples the 10 statements with replacement (seed 371); the paired-gain intervals use seed 371 + len(baseline name). Reported beside it: the same AUROC for `body_tokens`, `code_frac` and `output_tokens`, and
the paired gain of `confidence_body` minus each free baseline on the same pairs.

**Verdict.** **ABOVE CHANCE** iff the bootstrap 95% interval's lower bound is > 0.50; **USABLE**
iff it is at least 0.55 (record 365's bar); otherwise **NOT DETECTED**. The verdict is on the
parameter statistic; the free baselines are reported beside it and do not change it.

## Read 2 (router, decision level)

The decision read. The loop has 60 failed statements and a generated batch of 16 negation attempts
for each. At a Lean budget of `m` checks per statement, it checks the first `m` attempts of each
statement in confidence order and certifies the statement if one is verified. The observed count is
`N_m`; the pre-declared read is **`m = 1`**, with `m = 2, 4, 8` reported descriptively. This is the
usability check on the ranking, not an economic claim: the generation is already paid for, and the
Lean checks saved are cheap against it.

**Null.** If confidence carries no ordering information, the first `m` attempts of a statement are
a uniform `m`-subset of its `n_i` defined attempts, so the statement is certified with
probability `1 - C(n_i - h_i, m) / C(n_i, m)`, where `h_i` is its verified defined attempts (if
`n_i < m`, the statement is checked in full and the probability is 1 when `h_i > 0`). The null
distribution of the sum over the 60 statements is the Poisson-binomial convolution of those
probabilities; the p-value is one-sided, `P(N_m >= observed)`.

**Verdict.** **ROUTES** iff the `m = 1` p-value is below 0.05; otherwise **NO ROUTING
DETECTED**. The sample-order arm (attempts 0..m-1, the loop's natural order) and the same router
built from each free baseline are reported beside it with their own counts and null p-values, but
the verdict is on `confidence_body`.

## Secondaries (no verdict)

The whole-output mean log-probability and the first-fifth-of-body mean (at least 20 tokens, record 365's `confidence_early`), the test-half-only version of both reads, the confidence of the first verified attempt against the statement's maximum, the per-statement hit counts, the ranks of its verified attempts in confidence order (`router_ranks`), and the count of attempts dropped as undefined with the reason. These are reported as descriptives; none is allowed to change a verdict.

## Power

Under the null at `m = 1` the expected number of certified statements is `sum h_i / n_i = 2.82`, from the frozen verify rows before any feature. The exact upper tail is P(N≥5) = 0.088, P(N≥6) = 0.018, so ROUTES needs at least 6 certified at one check; 5 sits above the 2.82 mean but does not clear 0.05 and reads NO ROUTING DETECTED; a perfect router certifies 10. In rank terms the study detects a router ranking a verified attempt first on at least 6 of 10 refutable statements; it maps no AUROC to a certification count. The 10 positive statements are the effective sample; an AUROC of 0.6 on read 1 will read NOT DETECTED. The earlier draft's "5-6 at AUROC about 0.75" is withdrawn: no rank profile behind it was registered.

## What this cannot say

One bank, one prover, one cued prompt, and 10 statements with a verified attempt. Teacher-forced confidence is not generation-time log-probability, though it is the same distribution on the same tokens; it does not claim the cue transfers to a bare prompt (record 323's plain-false contrast measures that). A null bounds this statistic on this bank; it does not close the attempt-selection question for a larger population.

## Freeze and files

`freeze.json` hashes this plan, the analysis module, the run's `bank.json` and `protocol.json`,
every generation file and every verify file. The `analyse` phase refuses to run without the
freeze, refuses a feature index that does not cover all 960 generation rows, and refuses a row whose feature index disagrees with the generation record. The extraction writes
outside Git to `work/leansignal-371/features-<split>`, one directory per job. Record files: this plan,
[README.md](README.md), [freeze.json](freeze.json), `analysis.json` (written by the read),
dev_log.md. The analysis module is
`leansignal/analysis/refutation_confidence.py`.

## Compute

The feature pass is the only GPU work: teacher-forced prefill over 960 attempts (about 13.4M
tokens) on the paid `auto` queue, one job per split, 2.5 GPU-hours requested each (5 GPU-hours
booked against the 200-hour window; 80 are already booked by record 368). The read is CPU only:
no Lean, generation or model call. Measured tokens, wall time and the GPU name come from the
extract records and are written into `analysis.json`; an unavailable measurement is recorded as
unavailable, not as zero.
