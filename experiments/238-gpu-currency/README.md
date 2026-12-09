**The frozen two-parameter price is NOT IDENTIFIED: the linear fit misses its R² ≥ 0.99 gate on both models (Goedel 0.916, DeepSeek 0.945), and the Goedel grid runs 2.2x faster per output token than the real bank jobs it is meant to price. The pre-declared interaction form fits (0.992 / 0.999) and puts one prefilled token at 0.10 / 0.03 of a generated one, and the descriptive replay at equal measured GPU-seconds gives U − Fresh +3.56 pp (95% +0.99 to +6.61) on the sealed bank, but no measured-currency claim enters the paper and the abstract is unchanged. The generator's cost has to be read off real mixed batches, not a homogeneous grid; 250 does that with vLLM's per-request timings.**

# Experiment 238 (G2): the measured generator currency for the re-formalisation replay

- **Question.** F1 (176) charges a reused prefix token at 0.3 of a generated one; C (224) re-priced
  the same replay in verifier calls. What does a prefilled token actually cost beside a generated one
  on our engine, and does F1's held-out gain survive when both arms are priced in **measured
  generator seconds**?
- **Status.** Done; frozen design, one GPU job `XXXXXX`, one replay. The frozen fit
  gate **fails**, so the record is a measured **negative**: the grid does not identify the real
  workload's generator currency. The descriptive replay is reported and not claimed.
- **Design.** [PLAN.md](PLAN.md), [freeze.json](freeze.json). Post hoc and descriptive: F1 already
  opened the sealed bank. Related 176, 215, 224, 238.

## What ran

`leansignal.features.engine_timing` on both models and their own bank protocols (Goedel-Prover-V2-8B
18 sequences x 40960; DeepSeek-Prover-V2-7B 7 x 32768; prefix caching off, as in every bank run —
`harness.engine` never caches prompt blocks, 005). A frozen 3 x 3 grid of prompt tokens P and
**forced** output tokens G (8 / 256 / 2048), 3 repetitions, one full batch per cell, synthetic ids.
Then `leansignal.studies.gpu_currency` fits `seconds = a*generated + b*prefilled + c` per batch and
replays F1's frozen draws with each candidate costed `a*output + b*input`, budget = 16 fresh
equivalents in measured seconds; the token replay at charges 0 and 0.3 is the join check.

## The grid: median seconds per full batch

| model | G \ P | 1024 | 4096 | 8192 |
| --- | ---: | ---: | ---: | ---: |
| Goedel-8B (B = 18) | 8 | 0.67 | 2.59 | 5.59 |
| | 256 | 3.21 | 5.84 | 11.36 |
| | 2048 | 23.27 | 30.35 | 52.58 |
| DeepSeek-7B (B = 7) | 8 | 0.23 | 0.79 | 1.66 |
| | 256 | 2.06 | 3.23 | 5.13 |
| | 2048 | 16.51 | 22.13 | 31.71 |

Repetitions agree within ~1%. The rows are *not* linear in P: the marginal cost of a prompt token
grows with G, because decode gets slower as context grows. That is the whole finding.

## The frozen fit gate fails

| model | a (s/generated) | b (s/prefilled) | c (s/batch) | R² | charge b/a [95%] |
| --- | ---: | ---: | ---: | ---: | ---: |
| Goedel-8B | 8.87e-4 | 1.11e-4 | −6.07 | **0.916** | 0.125 [0.079, 0.175] |
| DeepSeek-7B | 1.59e-3 | 1.31e-4 | −3.34 | **0.945** | 0.082 [0.044, 0.122] |

The PLAN's fallback: *if a model's primary fit has R² < 0.99 or b ≤ 0, its charge and replay are
reported as not identified and the abstract is not changed from it.* Both models fail. A negative
per-batch intercept is the symptom: the fixed batch overhead is being forced into the slopes.

The pre-declared **secondary** form, which adds the attention work `d*generated*(prefilled +
generated/2)`, fits where the linear form does not: Goedel R² 0.9916 with charge **0.104**,
DeepSeek R² 0.9993 with charge **0.032**; coefficients are in [cost-model.json](cost-model.json). It
was frozen as "reported, not used for the primary replay", and is not used here.

## The anchor: the grid is not the workload

Predicted vs observed generator seconds per output token of the real jobs this model is meant to
price (`a*mean_output + b*mean_input + c/B` vs the job's `seconds/output_tokens`):

| job | mean input | mean output | observed | predicted | ratio |
| --- | ---: | ---: | ---: | ---: | ---: |
| ProofNet#-test bank fresh | 229* | 9,378 | 1.87e-3 | 8.5e-4 | 2.2x |
| F1 U-block job, Goedel | 4,825 | 2,291 | 2.02e-3 | 9.7e-4 | 2.1x |
| F1 U-block job, Goedel | 2,990 | 2,940 | 1.88e-3 | 8.8e-4 | 2.1x |
| DeepSeek bank fresh | 259* | 4,318 | 1.59e-3 | 1.48e-3 | 1.07x |
| F1 U-block job, DeepSeek | 4,534 | 1,320 | 1.93e-3 | 1.67e-3 | 1.15x |

\* the old bank records have no input-token field; the mean prompt of the bank's boundary rows is
used (estimated, flagged in [analysis.json](analysis.json) `anchors`).

The Goedel grid is **2.1-2.2x optimistic** for the real jobs: homogeneous batches do not pay the
heterogeneous mix's prefill/decode interleaving, and the bank runs to far longer contexts than the
grid's 10k maximum. DeepSeek is nearly calibrated. So the grid cannot price the Goedel replay in
absolute seconds, and its `b` is read off batches where prefill runs alone — the *favourable* case
for a reused prefix. The design, not the idea, is what failed.

## The descriptive replay (not a claim)

U − Fresh, pp of theorems (95% interval), exactly 224's populations and F1's draws:

| currency | sealed ProofNet# (156) | pooled Goedel (400) | Goedel miniF2F (244) | DeepSeek miniF2F (244) |
| --- | ---: | ---: | ---: | ---: |
| tokens, charge 0.3 | **+2.93 (+0.63, +5.72)** | +1.36 (−0.26, +3.00) | +0.35 (−1.78, +2.39) | +1.02 (−0.78, +3.04) |
| measured GPU-s (linear) | **+3.56 (+0.99, +6.61)** | +1.86 (+0.25, +3.65) | +0.77 (−1.33, +3.15) | +1.47 (−0.37, +3.48) |

R − Fresh and U − R are in [analysis.json](analysis.json) `contrasts`; the same-seconds spend per
theorem to first success or the budget on the sealed bank is Fresh 143.8 s / 11.5 checks and U
134.5 s / 23.9 checks. The direction — a larger gain per measured second than per charged token —
is what a charge below 0.3 predicts, but the gate above means it is **not a finding**. The anchor
also makes it *less* trustworthy: if the grid under-prices prefill in mixed batches, the true charge
is above the modelled 0.125.

**Join check.** The token replay reproduces F1's `analysis.json` totals **exactly** on all 18
bank/policy/charge cells (max |delta| 3e-14) and its token contrasts equal C's (224) revision 2
(+2.93 pp sealed, +1.36 pp pooled). This replay is C's replay plus a cost model, not a new one.

## What is not identified, and why

The charge and hence the measured currency are not identified: the linear form fails its gate, the
fitting interaction form was pre-declared secondary and unused, and the anchor shows the grid is not
the real workload for Goedel. Prefix caching is forbidden for correctness (005), so the cached
direction cannot be measured here.

## Compute

- **GPU.** PBS `XXXXXX` (1 x H200, `gpu-24`): 12 min 19 s wall, 12 min 02 s CPU, 44.6 GB host
  memory, 1 GPU. Requested 1.5 h; the job stopped itself at the frozen grid. Two earlier
  submissions of the same job (`XXXXXX`, `XXXXXX`) died on argument-wiring bugs 30 s in, before any
  timing row: 60 s GPU wall and 24 CPU-s total, no generation.
- **Tokens.** 54 timing batches, 754 s of timed generation, **520,200 generated** and **2,995,200
  prefilled** tokens (Goedel 374,544 / 2,156,544; DeepSeek 145,656 / 838,656).
- **CPU.** Fit < 1 min. Replay ~3 min wall (data load + 200 orderings x 644 theorems), 4 threads.
- **Storage.** Timing rows 8 KB and their two meta files, outside Git at
  `work/g2/work/timing-*.jsonl` (sha256 `0bee786a…` Goedel, `c19d8c5f…` DeepSeek);
  [cost-model.json](cost-model.json) 3.6 KB, [analysis.json](analysis.json) 13 KB in Git.
- **Not recorded:** GPU power draw.

## Reproduce

```bash
# frozen design + modules (fit/replay fixes before any valid replay: see freeze.json)
python -m leansignal.features.engine_timing run --work <work> \
  --model goedel=<Goedel path> --model deepseek=<DeepSeek path> --max-seconds 4200 # GPU
python -m leansignal.studies.gpu_currency fit --work <work> --out cost-model.json
python -m leansignal.studies.gpu_currency replay --cost cost-model.json --out analysis.json
```

**Next.** 250: instrument a real generation job with vLLM's `RequestOutput.metrics`
(`arrival_time`, `first_token_time`, `finished_time`) and price the replay with **measured
per-request times** — no cost model, no homogeneous grid, no extrapolation from 10k context to 40k.
