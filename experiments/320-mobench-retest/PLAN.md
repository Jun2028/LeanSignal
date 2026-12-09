# P320: the retry on new theorem clusters — MathOlympiadBench test, frozen before any sample

**Status: frozen 2026-11-24, before any MOBench generation or verdict exists; amended 2026-11-25
after the valid pilot STOPPED on truncation (16.4% against a 10% line) and before any test-split
sample; scheduling re-issued 2026-11-25 before any test sample.** This record and `freeze.json` are
the pre-registration for the test of the retry line's charge curve
(320) inside the compute window. The pilot's
valid samples are outside the primary; no sample of any MOBench **test** theorem exists in this
project. [AMENDMENT.md](AMENDMENT.md) records why the test proceeds with the format cost declared
and what does not move.

## Why this test, and why this bank

F1's frozen primary — U − Fresh at 16 fresh-sample equivalents, prefix charge 0.3, 400 held-out
Goedel theorems — is **+1.36 pp (95% −0.25 to +3.00), PARTIAL**. 320's
decision memo shows the point is not reachable on those 400 theorems: 71% of the variance is
between-theorem heterogeneity (d_t = 0 for 366/400), and even with zero U-block noise the pooled
lower bound is **−0.004 pp**. The already-resolved part of the curve is the low-charge /
small-budget region (charge 0 and 0.1 at both budgets on all four banks; 4/0.3 pooled +0.87,
+0.17 to +1.60). Only new theorem clusters can make a charge-0.1 retry claim decisive.

MathOlympiadBench test is the only population in the repository that is **sealed and never
generated**: 180 theorems, frozen 2026-11-13 by [009](../009-hard-bank/README.md) with the official
statement split (7 statements unrestorable by the official split and 2 namespaced statements
dropped before the freeze), every kept statement `sorry`-compiles under the pinned Lean 4.9.0 /
Mathlib `f0957a7`. Its 171-theorem valid half is the development split used for the headroom pilot.

**Disclosure: contamination.** MathOlympiadBench ships in the Goedel-ProVer-V2 dataset
(`Goedel-LM/Goedel-ProVer-V2@2e9036e`, `dataset/MOBench.jsonl`), so the prover was probably trained
on these statements. A positive here is **not** a clean held-out replication; it tests whether the
charge curve's shape survives on harder, memorisation-exposed theorems, and a null bounds its
generality. The paper's clean sealed number stays F1's ProofNet#-test bank. This is stated on the
record and in any write-up; it is not a new held-out claim.

## Population (frozen)

- `bank.json` = the `family == mobench`, `split == test` rows of the 009 bank
  (`sha256 9354f352…6885`; source `MOBench.jsonl` `f286b894…`), 180 rows.
- Population digest **`d951fad5045c29019c1d80bb978c5820f5f03c11320dfe6d6be8112a2fce9ca9`**: sha256 over
  the sorted `name sha256(lean4_code)` lines, stored in [population.json](population.json) with
  every row's statement hash. The 171-theorem valid pilot population digest is
  `3d5f90a383e30d3cca69badc94acfa97102817045cee1044ccb4d191e516af43`.
- No skipping: every theorem is generated. A theorem with fewer than four complete fresh samples
  or than `M_MIN` redraws is dropped from every arm and reported (never silently shrunk).

## Design

**Fresh arm (the bank's own protocol).** Four whole proofs per theorem from the bank's own prompt,
via `leansignal.harness.rollouts`: Goedel-ProVer-V2-8B, vLLM 0.8.5, BF16, T = 1.0, top-p 0.95,
`max_model_len` 40,960, prompt caching off, seed `sha256(name/sample)[:8]`. 720 samples. Verdicts
under the 016 policy (Lean 4.9.0 / Mathlib `f0957a7`; 400,000 heartbeats; 300 CPU-s; 3,600 s wall;
return code 0 and axioms within `propext`, `Classical.choice`, `Quot.sound`), verified by the
harness's own `rollouts verify`. **No verdict is read before `analyse`.**

**U arm (the 166 recipe, unchanged).** Each in-scope fresh attempt — stopped normally, at least two
Lean blocks — is branched at its own reasoning → final-Lean-block boundary. The prompt is the
bank's prompt tokens + the attempt's prefix tokens; the prover writes the final block again, no
error feedback, no sight of the failed block. Four blocks per attempt (k = 0..3), seeded
`sha256("p320/mobench-test/<theorem>/<sample>/<k>")[:8]`, attempt-major label-independent order,
`k < 2` first so the shrink floor is available if the walltime runs out. At most 2,880 blocks.

**Replay (F1's, at 4 fresh-sample equivalents).** Unit = the theorem's mean generated tokens over
its four fresh samples. Fresh draws the four attempts in a seeded order; U draws the same attempts
and, after each failed in-scope one, the four blocks of the next attempt in a seeded permutation of
the in-scope attempts (no outcome enters the draw). A block costs `generated + λ·prefix` tokens;
the walk stops at the first item that would exceed the budget. Prefix charges **λ ∈ {0, 0.1, 0.3}**.
200 seeded orderings per theorem; score = mean over orderings of solved (0/1).

**Primary:** U − Fresh at **4 equivalents, λ = 0.1**, pooled over the 180 theorems, theorem-clustered
paired bootstrap (2,000 replicates, 95% percentile). Named secondaries (reported, never headline):
λ = 0 and 0.3 at 4 equivalents; the fresh and redraw pass rates; the in-scope share; the truncation
and no-checkable-block rates by arm; the share of passing redraws that are near-copies of the block
that failed (166's ≥ 0.9 normalised-edit similarity); the realised MDE.

## Frozen rule

> **REPLICATED-DEPLOYED** iff the U − Fresh point at 4 equivalents, charge 0.1 is ≥ +1.0 pp and the
> 95% theorem-clustered lower bound is > 0. **PARTIAL** if point > 0 and lower bound > 0 but point <
> +1.0 pp, or point ≥ +1.0 pp and lower bound ≤ 0. **UNRESOLVED** if 0 < point < +1.0 pp and lower
> bound ≤ 0. **NO** if point ≤ 0.

This adds the **UNRESOLVED** branch to 320's prose, which named CONFIRMED, two PARTIAL cases and
NO but left 0 < point < +1.0 pp with a lower bound ≤ 0 unnamed. No sample existed when the branch
was added; the +1.0 pp bar and the primary are unchanged. The realised **MDE80** is reported
(`2.802 · SD(d_t) / √n`); a null is **INCONCLUSIVE at that MDE**, never "the retry does not work".

**Scope of the positive branch (declared 2026-11-25, before any test sample; it replaces
CONFIRMED).** The arms do not generate the same object: Fresh writes 720 whole proofs, U rewrites
the final block of an in-scope attempt. On this bank the pilot's whole-proof truncation is 16.4%,
and a final-block redraw is expected to truncate less, so part of a positive U − Fresh contrast is
the retry's smaller generation unit — a property of the retry as deployed — and not only prefix
content ([AMENDMENT.md](AMENDMENT.md), "How a verdict may be read"). The branch is therefore a
**deployed-contrast replication**: a positive licenses "the retry as deployed pays on these
theorems", not "prefix reuse is the cause". The record reports the per-arm truncation and
no-checkable-block rates (`fresh_kinds`, `redraw.kinds`) beside the verdict. Separating the two
channels on this bank needs a length-matched control (a fresh arm capped at the redraw's output
distribution, or a redraw from a fixed random prefix); no such arm is in this test, so the
prefix-content claim on MOBench stays open.

**Power.** If the paired variance matches F1's 4/0.1 Goedel cell (+1.90 pp, 95% +1.13 to +2.73;
SE = 0.408 at n = 400), then n = 180 gives SE ≈ 0.608 and MDE80 ≈ **1.70 pp**; an effect of +1.90
would clear the rule with ~90% power. If MOBench's variance is 1.5× F1's, MDE80 rises to ≈ 2.55 pp
and power at +1.90 falls to ≈ 65%. The realised MDE decides how to read a null; it never moves the
bar.

## Headroom pilot (the gate)

Before the test, generate **one** fresh sample for each of the 171 MOBench-valid theorems with the
same harness and verify it under the same policy (no redraws, no sealed outcomes read). The test
runs only if:

1. pooled **pass@1 ∈ [0.01, 0.15]** (neither hopeless nor saturated: at p = 0.05, pass@4 ≈ 0.19;
   at p = 0.15, pass@4 ≈ 0.48);
2. the truncated share is **< 10%** and the median output is below 20,000 tokens; and
3. the **in-scope share is ≥ 60%** (166's boundary rule: stopped normally and at least two Lean
   blocks). The historical in-scope shares are 87–99.8% on the Goedel/DeepSeek banks; MOBench is
   harder, so a low share would leave the redraw arm too thin for the contrast.

`mobench_retest pilot` reads the 171 samples, applies the gate, writes `pilot.json` **outside
Git in the pilot run directory**, and exits non-zero on STOP. The gate numbers are posted on 320;
they do not live in this record until the test's own `analysis.json`.

A failed gate parks the test and is reported on 320 with the pilot's own numbers. The pilot cannot
change the primary, the charges, the bar or the population; it only says whether this bank has room
for the contrast. Pilot estimate ≈ 2–5 GPU-h.

**Pilot result (2026-11-25): STOP on truncation only.** The 171-theorem valid pilot ran (PBS
`XXXXXX`, 171/171 verified, 1.54 GPU-h) and failed the truncation line: 28/171 = 16.4% of samples
hit the 40,960-token cap. The other four checks pass (pass@1 2.9%, in-scope 83.0%, median output
13,039, 0 unverified). The truncation is output-length, not statement-length (truncated and normal
prompts have the same median token count; the truncated outputs sit at the cap). [AMENDMENT.md](AMENDMENT.md)
records the decision to run the test with the format cost declared, on the frozen population,
primary, charges, rule and bar; it does not change any of them. [AMENDMENT.md](AMENDMENT.md)
"Scheduling" replaces the earlier "after the deadline" timing: the compute window closes
2026-12-02 20:00 SGT, one minute after the abstract deadline, so the test runs inside the window,
after 237's amended generation and 319's go/no-go slots (expected start 2026-11-27).

## Order of operations (frozen)

1. `prepare` — build `work/p320/run` from the pinned 009 bank; write `population.json`.
2. `freeze` — write `freeze.json` (module, plan, population, run bank/protocol and source-bank
   hashes; expected counts; rule). Check `check-freeze` against the committed inputs.
3. Pilot: `rollouts generate` (1 sample, `split=valid`, `family=mobench`) + `rollouts verify`;
   `mobench_retest pilot` applies the frozen gate and writes `pilot.json` in the pilot run directory;
   report the gate on 320. On STOP, amend the truncation handling in [AMENDMENT.md](AMENDMENT.md)
   and re-freeze before any test sample.
4. Fresh: `mobench_retest fresh` (4 samples, `split=test`) + `fresh-verify` (the harness's verify).
5. `sample`, `boundary` (tokenizer), `generate` (four redraws per in-scope attempt), `verify`.
6. `analyse` **once**, after every row exists; it reads the sealed verdicts for the first time and
   writes `analysis.json`. The record's README is written from it.
7. Reduction: keep per-row JSON without generated text in `work/p320/work` until the
   record merges; delete the disposable Lean cache and the 3.4 GB verifier cache after the record.

## Do not

- Do not pool MOBench with the read 400 theorems as one primary; report the sealed bank alone.
- Do not claim 16 equivalents, a second prover, or a held-out replication on this bank.
- Do not read a test verdict before `analyse`; do not re-freeze after the first sample.
- Do not move the +1.0 pp bar or switch the primary to a charge/budget that looks better.
- Do not use the pilot to choose the population, the charges or the bar; it is a go/no-go gate only.

## Compute and storage (planned, none used yet)

| item | estimate |
| --- | --- |
| fresh 720 whole proofs | 8–12 GPU-h (hard-bank traces; the conservative 320 estimate is 22 GPU-h for the whole test) |
| 2,880 redraw blocks | 4–7 GPU-h |
| Lean: 720 fresh + 2,880 redraws | 28–83 CPU-h, about 6–14 h wall at 6 workers |
| pilot 171 whole proofs | 2–5 GPU-h |
| storage | run + work outside Git; disposable verifier cache ≈ 3.4 GB, removed after the record |

The 200 GPU-h window has ~181 h left. Both GPUs are held by 237 (`XXXXXX`, `XXXXXX`); the pilot
and test queue behind it under the two-GPU cap. No paid API.

## What a result would mean

- **REPLICATED-DEPLOYED:** the charge-0.1 retry's **deployed** contrast reproduces on new, harder,
  contamination-exposed theorems; the workshop claim becomes a two-population *deployed-policy*
  result, stated with the contamination caveat and the unit asymmetry. It is not a prefix-content
  confirmation (see "Scope of the positive branch").
- **PARTIAL / UNRESOLVED / NO:** the curve's low-charge region is bounded at the realised MDE; the
  record says which cell failed and on which population, and does not close the retry question.
- **Pilot gate fails:** the bank cannot support the contrast; report it and move to a cleaner new
  population rather than weakening the design.

## Commands

```sh
S=leansignal/studies/mobench_retest.py; R=work/p320/run; W=work/p320/work
python3 -m leansignal.studies.mobench_retest prepare --run $R
python3 -m leansignal.studies.mobench_retest freeze --run $R --work $W
python3 -m leansignal.studies.mobench_retest check-freeze --run $R
python3 -m leansignal.studies.mobench_retest prepare --run work/p320/pilot --split valid

# pilot (valid, one sample) — a separate run dir, same harness
python3 -m leansignal.harness.rollouts generate --run <pilot-run> --model <Goedel-8B> --split valid \
  --family mobench --samples-start 0 --samples-end 1 --max-num-seqs 18 --window 64 --max-seconds 25000
python3 -m leansignal.harness.rollouts verify --run <pilot-run> --split valid --project <cache> \
  --workers 6 --heartbeats 400000 --cpu-limit 300 --timeout 3600 --silence 300
python3 -m leansignal.studies.mobench_retest pilot --pilot-run <pilot-run>

# test (only if the gate passes)
python3 -m leansignal.studies.mobench_retest fresh --run $R --model <Goedel-8B> --max-seconds 25000
python3 -m leansignal.studies.mobench_retest fresh-verify --run $R --project <cache> --workers 6
python3 -m leansignal.studies.mobench_retest sample --run $R --work $W
python3 -m leansignal.studies.mobench_retest boundary --run $R --work $W --model <Goedel-8B>
python3 -m leansignal.studies.mobench_retest generate --run $R --work $W --model <Goedel-8B> --max-seconds 25000
python3 -m leansignal.studies.mobench_retest verify --run $R --work $W --project <cache> --workers 6 --follow
python3 -m leansignal.studies.mobench_retest analyse --run $R --work $W
```

GPU phases run through `leansignal.harness.submit` (one GPU each, `LEANSIGNAL_MODULE` +
`LEANSIGNAL_ARGS`); Lean phases run as systemd user units on login-2 (see the
verify-harness skill).
