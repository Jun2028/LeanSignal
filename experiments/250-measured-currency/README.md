**Under measured per-request generator seconds, F1's U − Fresh on the sealed ProofNet# bank is +3.89 pp
(95% +1.10 to +7.11) — the token-priced +2.98 keeps its sign and grows, because a U candidate's measured
service time is about half a fresh candidate's on the timed banks (mean 110.6 vs 197.6 s); F1's PARTIAL
verdict and every published number stand unchanged.**

# Experiment 250: price F1's frozen replay in measured per-request generator seconds

- **Question.** C (224) and Q (240) re-price F1's replay at Lean checks and at a modelled tokens+CPU
  exchange rate; both rest on a cost model. What is F1's `U − Fresh` when each candidate is charged the
  **measured** service seconds of a real generation request, with no cost model in the price?
- **Status.** Done. Design frozen in `PLAN.md` (Amendment 1 before any row: 6 theorems per bank instead
  of 16, to fit the frozen 2 GPU-h). One run per arm, one analysis. Descriptive, post hoc: it does not
  change F1's frozen verdict, the paper's charge or any published number.

## What ran

- **Banks timed.** The three *valid* banks, never a test prompt: Goedel miniF2F-valid and Goedel
  ProofNet#-valid (`002-` and `038-` protocols, `max_num_seqs` 18), DeepSeek miniF2F-valid (`054`,
  `max_num_seqs` 7). Six theorems per bank selected by the frozen `selection()` rule; each selected
  theorem contributes its prompt plus the first in-scope `U` attempt's prefix (`m_u = 4` requests per
  theorem), mixed `fresh`/`u` in full batches. **82 timed requests** (54 Goedel = 3 batches of 18;
  28 DeepSeek = 4 batches of 7), full-length generation (`max_tokens = max_model_len − input`), the bank
  protocol's own temperature/seed rule.
- **What happened.** Job `XXXXXX` finished the Goedel arm (54 rows, every row
  `metrics_present: true`, H200 recorded in `timing-goedel-meta.json`) then died at the second engine: a
  vLLM `torch.OutOfMemoryError` because Goedel's 128.6 GiB KV cache was never released — plumbing, not
  design. The DeepSeek arm was run in its own process (job `XXXXXX`); the
  batch-index resume left the 54 Goedel rows untouched.
- **Service time.** `service_s = finished_time − first_scheduled_time` per request: the GPU work the
  request waited through, excluding time queued behind other requests. The price is
  `service_s = a·generated + b·prefilled + d·generated·(prefilled + generated/2)/1e6`, fitted per model
  without intercept. DeepSeek's form fit had a non-positive coefficient, so the pre-declared secondary
  price (per-arm mean service seconds) is used and declared `fallback: true` in `analysis.json`.

| timed bank | arm | n | mean service s | median service s |
| --- | --- | ---: | ---: | ---: |
| Goedel miniF2F-valid | fresh | 6 | 154.5 | 119.9 |
| Goedel miniF2F-valid | U | 22 | 29.6 | 20.8 |
| Goedel ProofNet#-valid | fresh | 5 | 249.3 | 49.7 |
| Goedel ProofNet#-valid | U | 21 | 195.4 | 28.1 |
| DeepSeek miniF2F-valid | fresh | 6 | 36.0 | 30.7 |
| DeepSeek miniF2F-valid | U | 22 | 8.7 | 7.4 |

| model | price | a | b | d | R² | median / max residual |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Goedel | form | 0.022107 | 0.0001051 | 0.044820 | 0.9995 | 1.0 s / 28.6 s |
| DeepSeek | arm mean (`fallback`) | — | — | — | 0.9639 (form) | 1.7 s / 10.0 s |

## The replay and its join gate

The budget is **16 × the theorem mean fresh-candidate measured seconds**; F1's frozen candidate sequences,
200 seeded orderings and three policies (`fresh`, `R`, `U`) are replayed unchanged. The token join is an
exact gate: recomputing F1's published token totals from the retained rows with the
measured **token** price recovers all 18 cells (3 banks × 3 policies × 2 charges) with **worst |delta| =
0** (`analysis.json` `joins`).

U − Fresh (pp of theorems, 95% theorem-bootstrap interval; `theorems` in parentheses), at an equal
budget of 16 fresh-candidate measured seconds per theorem:

| population | n | U − Fresh | theorems |
| --- | ---: | --- | ---: |
| Goedel pooled (miniF2F + ProofNet# test) | 400 | **+2.19** (+0.38, +3.97) | 8.76 |
| sealed ProofNet# | 156 | **+3.89** (+1.10, +7.11) | 6.07 |
| Goedel miniF2F-test | 244 | +1.10 (−1.12, +3.58) | 2.69 |
| DeepSeek miniF2F-test | 244 | +2.05 (0.00, +4.10) | 5.00 |

F1/C's token-priced `U − Fresh` at charge 0.3 is **+2.98** (+0.52, +5.82) on the sealed bank and +1.32
(−0.32, +2.91) on Goedel pooled; the budgets are different units, so the columns are two prices, not one
number.

R − Fresh is the same shape (sealed **+3.80**, +0.96 to +7.17); U − R is ≈ 0 everywhere (sealed +0.09,
−0.19 to +0.42), as in F1. Measured spend per bank at the primary budget: U 1,038 s vs fresh 1,113 s
(Goedel miniF2F), 3,415 vs 3,671 s (ProofNet#), 181 vs 197 s (DeepSeek).

## What this says

- **The measured per-request price keeps the token-priced sign on every population and makes the gain
  larger, not smaller.** The token charge prices a U candidate's prefix at 0.3; the measured service
  price makes prefilled tokens much cheaper than generated ones (Goedel `b/a = 0.005`), and a U
  candidate's service time is about half a fresh candidate's on the Goedel timed banks — the token model
  was conservative about U's cost, not generous.
- **This is what a measured price changes: the size, not the verdict.** The measured price moves the
  sealed interval from (+0.52, +5.82) to (+1.10, +7.11) and the pooled Goedel from (−0.32, +2.91) to
  (+0.38, +3.97). The sign and the verdict are unchanged; F1's PARTIAL verdict was about the held-out
  *token*-priced bar and the S/C currencies, and it stands.
- **No paper number changes:** tokens, Lean checks and Lean CPU-seconds keep their own records; measured
  generator seconds are a descriptive fourth currency, not in the abstract.

## What this does not say

- **Six theorems per bank, not the frozen sixteen.** The amended workload is 82 requests; the original
  221 could not fit 2 GPU-h (the 13-minute first batch that produced zero rows is in the dev log).
  Coverage diagnostics show how far the replay's candidates sit outside the measured token ranges (per
  bank in `analysis.json` `coverage`) — a transfer caveat, not a filter.
- **The price models service time, not money:** no queueing, preemption, batching interference,
  wall-clock contention or scheduler cost; `service_s` is the request's own GPU interval. The timed
  banks are the valid banks — no sealed test prompt is timed, so the price transfers across banks by
  construction.
- **DeepSeek uses the declared fallback** (arm mean price, a fitted coefficient was not positive); this
  re-prices F1's frozen sequences, seeds and policies with only the unit changed.

## Compute

| item | detail |
| --- | --- |
| job `XXXXXX` | 1 GPU (H200, gpu-18), 12 CPUs, wall 39:23, **0.6564 GPU-h**, 54 Goedel rows, exit 1 (OOM at the second engine) |
| job `XXXXXX` | 1 GPU (H200, gpu-17), 12 CPUs, wall 3:36, **0.06 GPU-h**, 28 DeepSeek rows, exit 0 |
| timing tokens | 31,158 input + 341,609 output over the 82 requests (full-length generation) |
| analysis | CPU, host Python 3.9.25 + numpy: wall **1:26**, user 15.2 s + sys 1.0 s, peak RSS 1.08 GB; 0 GPU-h |
| Lean / API | 0 Lean processes, 0 API calls, 0 test-bank prompts timed |
| storage | 82 JSONL rows + 2 meta files, < 1 MiB; the source snapshot is deleted with the job dirs when the record lands |

## Reproduce

```
# Goedel arm (job XXXXXX source; the arm is complete in work/g3/work2)
python3 -m leansignal.harness.submit --job-dir <dir> --module leansignal.studies.measured_currency \
    --hours 2 -- run --work work/g3/work2 \
    --model goedel=models/Goedel-LM__Goedel-Prover-V2-8B \
    --model deepseek=models/DeepSeek-Prover-V2-7B
# DeepSeek arm alone (job XXXXXX)
python3 -m leansignal.harness.submit --job-dir <dir> --module leansignal.studies.measured_currency \
    --hours 2 -- run --work work/g3/work2 \
    --model deepseek=models/DeepSeek-Prover-V2-7B
python3 -m leansignal.studies.measured_currency analyse --work work/g3/work2 \
    --out experiments/250-measured-currency/analysis.json
```

The study's `main()` returns the result dict, so `python3 -m leansignal.studies.measured_currency
analyse` writes the JSON and then exits 1 (a cosmetic CLI quirk, present before this run; the code hash
is frozen at `e5d0b17a…`). A timed rerun wrote a **byte-identical** `analysis.json` (sha256
`c0e5ebdc…`), which is the reproducibility check: every field, including all 18 join cells and all
12 contrasts, is unchanged.

## Next

The measured service price can enter Q's (240) joint tokens × CPU × measured-seconds curve, but no
paper claim needs it; the remaining gap is a measured price on a *held-out* bank, out of scope here.
