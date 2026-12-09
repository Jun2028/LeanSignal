# Experiment 178 (F2): reasoning reuse or cheaper Lean candidates?

Status: **frozen** by the merge that adds this file and `freeze.json`, before
any F2 candidate is generated. Record 178. **Exploratory**:
development banks, already used by 166. No sealed bank remains to confirm a
winner, so no arm becomes a claim beyond "descriptive".

## What was read before this plan

- 166's plan, record, `analysis.json`, sample, token boundaries and per-block
  rows (`work/r1/`), and the development banks' saved attempts
  (text and token ids), to place the cuts. The sample's strata (never/mixed)
  come from 166, which read the development verdicts.
- Label-free counts from `cut` (below). No F2 candidate has been generated or
  verified. The harness GPU drive generated 12 samples of six
  development theorems for the recipe's fixture. They are not part of F2 and
  were not verified.
- Nothing from any test bank.
- DeepSeek-Prover-V2's prompts: its paper (appendix A.1 non-CoT, A.2 CoT) and
  the Goedel-Prover-V2 harness (`src/utils.py` at `2e9036e`), hashed in
  `freeze.json`.

## Question

R1 found that resampling only the final Lean block after an attempt's full
reasoning (U) beats fresh sampling at equal generated tokens on Goedel. Is the
full reasoning trace worth re-formalising, or would any cheap Lean candidate do
as well? The candidates cost less because they keep less of the reasoning (a
cut trace) or write none (DeepSeek's native non-CoT mode).

## Sample (frozen; 166's)

- **Theorems.** Every theorem not always solved in the three 166 banks:
  - Goedel miniF2F-valid, 139;
  - Goedel ProofNet# valid, 153;
  - DeepSeek miniF2F-valid, 144.

  Always-solved theorems enter every policy from the bank: 105, 1 and 100.
- **Cut attempts.** A theorem's first 4 in-scope attempts by sample index (the
  in-scope attempts that have a 166 boundary): 556, 610 and 576 attempts.
- **Non-CoT theorems.** The 144 DeepSeek theorems.

## Arms

| arm | candidates | generated | prefix charged |
| --- | --- | --- | --- |
| Fresh | the bank's 16 attempts | no | 0 |
| U (166) | 4 final blocks after the full reasoning, attempts 0-7 | no (166's rows) | full reasoning |
| U4 | U's blocks k = 0, 1, the 4 cut attempts only | no (166's rows) | full reasoning |
| c50, c25 | 2 blocks after the reasoning cut at 0.5 / 0.25 of its tokens, header forced | yes | tokens before the cut + forced header |
| N | DeepSeek non-CoT whole attempts, 64 per theorem | yes | 0 |

### Cut (frozen; `boundary-<bank>-c50|c25.jsonl`, written before this freeze)

- **Cut point.** The reasoning is the attempt's generated text before 166's
  boundary. The cut is 176's rule (`reformalise.cut_point`, moved there
  unchanged from F1): the sentence end (`.`, `!` or `?` before whitespace, or a
  blank line, outside fenced code) nearest the character position of
  ⌊f × reasoning tokens⌉ tokens, ties earlier. It maps to the longest token
  prefix whose decoding is a prefix of the text up to that position.
- **Forced header.** `\n\n### Complete Lean 4 Proof\n\n```lean4\n` is
  tokenised on its own and appended. It is every prover's own heading before
  its final block: on 166's in-scope attempts, 1,077 of 1,078 (Goedel
  miniF2F), 1,069 of 1,069 (ProofNet#) and 1,152 of 1,152 (DeepSeek).
- **Counts.** Every cut attempt has a cut point at both fractions. The cuts
  fall at 0.24-0.27 and 0.49-0.51 of the reasoning tokens (10th-90th
  percentile), and no attempt's two cuts coincide.
  - Token-exact cuts: DeepSeek 576 of 576 at both fractions; Goedel miniF2F
    368 (c25) and 363 (c50) of 556; ProofNet# 470 and 473 of 610.
  - The other cuts lose at most 4 characters at the token edge, a merged token
    such as `.␣`, as in F1.
  - Mean cut length: 1,063 / 2,118 tokens (Goedel miniF2F, c25 / c50), 1,340 /
    2,680 (ProofNet#), 853 / 1,704 (DeepSeek).
- **Blocks.** `m = 2` per cut attempt and fraction (k = 0, 1). The issue asked
  for 4. `m = 2` is what fits the 10 GPU-h allotment (projection below). U4
  uses 166's blocks k = 0, 1 of the same attempts, so C and U4 have the same
  pool, slots and block count.

### Non-CoT (frozen)

- **Prompt.** The bank's CoT prompt (`DeepSeekCoTHandler.prover_inference`)
  without its plan instruction (`COT_SUFFIX`):
  `Complete the following Lean 4 code:\n\n```lean4\n{statement := by sorry}```
  This is the paper's A.1 non-CoT input, and its CoT input (A.2) is the same
  plus the instruction. It is rendered with the model's chat template, as the
  bank's CoT prompt was.
  - DeepSeek's own repository publishes only the CoT prompt (README, at
    `e598a57`).
  - Goedel-Prover-V2's `DeepSeekNonCoTHandler` instead sends a raw completion
    without the chat template, cut at `:= by`. That is a different template.
    The paper's form is used because it is the model's own and differs from
    the bank's prompt only by the instruction.
- **Draws.** d = 0-63 per theorem.
- **Engine.** `max_model_len` 8,192 (the paper reports 442.6 mean output
  tokens for the 7B in this mode), so 28 sequences fit the KV cache without
  preemption. A draw that reaches the cap is truncated and counts as a
  failure; truncations are reported.

### Common protocol (the banks' and 166's)

- vLLM 0.8.5.post1 V0, BF16, temperature 1.0, top-p 0.95, no stop string.
- Prefix caching off; no preemption (the engine refuses otherwise).
- `max_tokens` = the remaining context: Goedel 40,960 with 18 sequences,
  DeepSeek 32,768 with 7 (cut). Non-CoT as above.
- Seed `sha256("f2/<arm>/<theorem>/<sample or draw>/<k>")[:8]`.
- Models:
  - Goedel-Prover-V2-8B: `models/Goedel-LM__Goedel-Prover-V2-8B`;
  - DeepSeek-Prover-V2-7B: `confevolve/cache/models/DeepSeek-Prover-V2-7B`, the copy F1 used.

### Generation order and GPU budget

- **Order** (`reformalise_f2.queue`). Each job runs from a snapshot through
  `leansignal.harness.submit`, one at a time.
  1. **DeepSeek non-CoT:** draws 0-15 of every theorem, then 16-31, 32-47 and
     48-63; theorems in the seeded order `sha256("f2-order/<arm>/<theorem>")`.
  2. **Goedel cut:** theorems of both banks in the seeded order; inside a
     theorem, its attempts, c50 then c25, k = 0, 1.
  3. **DeepSeek cut,** in the same way.
- **Projection** at F1's measured 1.9-2.0 ms per output token. Cut blocks are
  taken as 1.17 times 166's blocks (F1's cut-to-U length ratio):
  - non-CoT, about 4.1M tokens: about 1 GPU-h;
  - Goedel cut, about 12.2M: about 6.8 GPU-h;
  - DeepSeek cut, about 3.0M: about 1.6 GPU-h;
  - with the 0.10 GPU-h drive, about 9.5 GPU-h.
- **Cap: 10 GPU-h, the drive included.** Before each submission, the
  walltime already used plus the new job's requested walltime must be at most
  10 h. `--max-seconds` stops a job 20 minutes before its walltime.

## Verification (frozen; 166's)

- **Policy:** the 016 policy.
  - Lean 4.9.0 and Mathlib `f0957a7`, from the pinned archive `d48db361…`.
  - `maxHeartbeats` 400,000 and 300 CPU-s.
  - Pass: return code 0, and axioms within `propext`, `Classical.choice` and
    `Quot.sound`.
- **What is compiled.** `rollouts.full_code` of the whole text: the last Lean
  block, with the statement restored and `apply?`/`exact?` rejected. For a cut
  block the text is the cut prefix, the forced header and the continuation;
  for a non-CoT draw, the draw. A candidate that does not stop normally fails.
- **How it runs.**
  - `splice.compile_code` through `harness.lean.run_lean`, with the 300 s
    silence watchdog (one retry; a second silence fails).
  - On login-2 as the systemd user unit `f2-verify`, with **2 workers**.
- **Caching.** Identical code is compiled once. Code identical to a
  development bank attempt or a 166 block takes that verdict.
- **Order and limit.** Verification follows the generation order. The Lean
  limit is **30 h** of wall time from the unit's start.

## Policies (frozen)

- **Replay.** 166's replay at equal generated tokens, 200 seeded orderings
  per theorem.
  - **Unit:** the theorem's mean fresh output tokens.
  - **Budgets:** 4 and 16 units.
  - **Prefix charges:** λ ∈ {0, 0.1, 0.3, 1.0}; a candidate costs g + λ·p.
  - **Stop:** at the first item that would exceed the budget.
  - **Score:** the share of orderings solved, summed over all theorems.
- **Fresh, R and U.** Exactly 166's: its generator `sha256("r1-replay/<bank>/<theorem>")`,
  its draws and its rows. The analysis checks that F2 reproduces 166's
  totals.
- **The other policies.** A second generator, `sha256("f2-replay/<bank>/<theorem>")`,
  draws one permutation of the 4 cut attempts and a block order per attempt,
  shared by U4, c50 and c25 so that the three are paired, then the N order.
  - **U4, c50, c25:** after each failed in-scope fresh attempt (index 0-7),
    as in U, slot i spends both blocks of the i-th attempt of that
    permutation. Slots after the 4 attempts are spent stay empty. U4 uses
    166's blocks; c50 and c25 use the cut blocks.
  - **N:** the theorem's non-CoT draws in a seeded random order, then the
    bank's fresh attempts in Fresh's order.
    - A draw is about a tenth of a CoT attempt, so 64 draws are about 6
      equivalents. At budget 16, N therefore continues with fresh attempts;
      at budget 4 it is non-CoT only.
    - Always-solved theorems have no draws, and N scores them as Fresh. At
      budget 16 this is exact whenever the draws and one fresh attempt fit the
      budget; at budget 4 it is an upper bound on N. The share of sample
      theorems whose 64 draws cost at most 8 units is reported.
- **Interval.** A theorem-clustered paired bootstrap of Σ(A − B)/n in pp,
  2,000 replicates, stratified by bank, seeded, 95% percentile.
  - Goedel pooled = miniF2F + ProofNet# (398 theorems).
  - Contrasts with U4, c50 or c25 drop the theorems whose cut rows are
    incomplete (see the shrink rule).

## Frozen reading (applied once; budget 16, λ = 0.3)

The contrasts are like-for-like:
- a cut arm against U4: the same attempts, slots and block count, with only
  the reasoning kept before the Lean differing;
- N against U: both are whole policies at equal tokens.

| prover | contrasts |
| --- | --- |
| Goedel (pooled) | c50 − U4, c25 − U4 |
| DeepSeek | c50 − U4, c25 − U4, N − U |

Per prover:
- **CHEAP CANDIDATES** if the best contrast's point is ≥ −0.5 pp: "cheap Lean
  candidates, not reasoning reuse".
- **FULL TRACE** if every contrast's point is ≤ −1.0 pp with its 95% upper
  bound < 0: "a full reasoning trace is worth re-formalising".
- **NOT RESOLVED** otherwise.
- **INCOMPLETE** if no contrast of that prover could be computed.

The issue states "within 0.5 pp of U" and "U beats every cheaper arm by ≥ 1 pp
with lower bound > 0". This plan reads them per prover, with U4 as the
comparator for cut arms. Against U, a cut arm would also lose U's 4 extra
attempts and 2 extra blocks per attempt, confounding pool size with reasoning
kept. C − U and U − U4 are reported. Taking the best of two or three contrasts
favours CHEAP. R1's gain rests on about 11 Goedel theorems, so NOT RESOLVED is
the likeliest outcome, and it is a result.

## Reported, not in the reading

- Every contrast (U, U4, c50, c25, N against Fresh; c50, c25 against U4 and U;
  N − U; U − U4; R − U) per bank and Goedel pooled, at both budgets and every λ.
- Per-stratum totals (never, mixed) at 16, λ 0 and 0.3.
- Per arm:
  - mean output tokens and pass rate, by stratum and, for cut arms, by the
    original attempt's verdict;
  - verdict kinds and truncations;
  - **parse failures after a forced cut:** no closed Lean block written after
    the header;
  - near-copies (normalised edit similarity ≥ 0.9 to the attempt's own final
    block; 166's definition) and exact copies;
  - realised cut fractions;
  - Lean CPU and wall.
- Expected candidates and generated tokens spent per policy at 16 equivalents
  (λ 0, 0.3).
- **Generator GPU-seconds per solved theorem.** Bank attempts are charged at
  the bank's own per-token rate (its `generate-valid-*.json`), and new
  candidates at F2's job rate. 166's U blocks are charged at the cut rate of
  the same model, an approximation stated as such.
- **Charge 1.0.** Full re-prefill, which charges a cut block much less than a
  U block.

## Shrink rule (label-independent)

- **GPU cap or Lean limit reached.**
  - **Cut arms:** a theorem whose cut rows (both fractions, k = 0, 1) are not
    all generated and verified leaves every contrast involving U4, c50 or c25
    in its bank. A bank whose cut arms never started has no such contrasts.
  - **Non-CoT:** analysed with the largest D ∈ {64, 48, 32, 16} for which
    every theorem's draws below D are generated and verified. N is not
    analysed if D < 16.
  - Drops come from the end of the frozen order, so they do not depend on any
    label.
- **Reported.** Every drop; CHEAP or FULL TRACE on fewer than 75% of a
  prover's sample theorems is flagged in the record's first line.

## Compute and limits

- **GPU.** One study GPU (167 holds the other), at most 10 GPU-h with the
  drive, reserved only while generating. No paid API.
- **Lean.**
  - `harness.lean.run_lean` on login-2, as systemd user units, with
    2 processes while 176 and 167 verify.
  - At most 30 h of Lean wall.
  - One disposable verifier cache from the pinned archive, metered and removed
    after use (dev log).
  - Projection: about 16,200 candidates, at 166's 11 CPU-s per compile less
    cache hits, about 25 h of wall with 2 workers.
- **Storage.** Generated text stays in `work/f2/work`, outside
  Git. After the record merges, it is reduced to per-candidate rows without
  text, as 166 did.

## Commands

```sh
S=$PWD; W=work/f2/work
work/f2/container.sh $S cut --work $W --model-key goedel --model <Goedel-8B> # done before the freeze
work/f2/container.sh $S cut --work $W --model-key deepseek --model <DeepSeek-7B> # done before the freeze
python3 -m leansignal.harness.submit --job-dir work/f2/jobs/noncot-1 --module leansignal.studies.reformalise_f2 \
  --hours <h> -- generate --work $W --arm noncot --model-key deepseek --model <DeepSeek-7B> --max-seconds <h·3600 − 1200>
python3 -m leansignal.harness.submit --job-dir work/f2/jobs/goedel-cut-1 --module leansignal.studies.reformalise_f2 \
  --hours <h> -- generate --work $W --arm cut --model-key goedel --model <Goedel-8B> --max-seconds <h·3600 − 1200>
python3 -m leansignal.harness.submit --job-dir work/f2/jobs/deepseek-cut-1 --module leansignal.studies.reformalise_f2 \
  --hours <h> -- generate --work $W --arm cut --model-key deepseek --model <DeepSeek-7B> --max-seconds <h·3600 − 1200>
systemd-run --user --unit=f2-verify --same-dir python3 -m leansignal.studies.reformalise_f2 verify \
  --work $W --project <cache> --workers 2 --follow # login-2
python3 -m leansignal.studies.reformalise_f2 analyse --work $W --out experiments/178-f2-cheap-candidates/analysis.json # once
```
