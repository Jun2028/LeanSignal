# Experiment 036: clean miniF2F-valid bank health and the primary bank

Status: plan and rules frozen 2026-11-14 at about 05:55 +08, **before any
verdict of the clean bank was read**. At that time `ls-verify-valid` (login-2)
was still labelling and generation was still running. Only lengths and finish
reasons had been read, for planning. No verdict,
pass count or simulation output had been read. Record 036.

## Question

1. Is the regenerated bank (`002-rollouts-v2-20261114`, Goedel-Prover-V2-8B,
   vLLM without prefix caching or preemption) free of the first bank's
   corruption, and does it measure the prover?
2. Which bank, miniF2F-valid or ProofNet# valid, is primary for the 006 gate
   and the 025 claims (C4/C5)?
3. Are 16 samples per theorem enough for those analyses on miniF2F-valid?

Evidence behind it: the first bank failed (005: 40% truncated, garbage windows,
0-or-16 damage per theorem, pass@16 0.49 against about 85% published). The
clean bank's lengths are short (2% truncated, median 2.2K tokens at 2,714
samples), which raises the saturation risk named in the strategy: too few
at-risk mixed theorems at 4,096 tokens for the gate and C4.

## Inputs

Run directory
`data/002-rollouts-v2-20261114`,
valid only. 244 theorems, 16 samples each (3,904 samples). Labels: the last row
per sample in `verify/valid/`, written by the running `ls-verify-valid` unit
under the frozen 016 policy (`--heartbeats 400000 --cpu-limit 300 --timeout 3600`).
Success iff `passed is True`; timeouts, Lean errors and truncation are failures
(the frozen 006 rule). No other Lean pass runs on these samples. The script
hashes every input file; the test split is never opened.

Definitions reused unchanged from 005's `bank_report.py`:

- loop: fewer than 100 distinct token ids in the last 2,000 output tokens;
- garbage window: a 600-character window of at least 75% digits, parentheses,
  `=` or spaces.

Duplicate: a sample whose output token ids equal those of a lower-index sample
of the same theorem.

## 1. Corruption screen (text only, no verdicts)

`health.py screen` reads `gen/valid` only. It runs as soon as valid generation
ends and is posted on the issue before test generation starts. **It passes
only if all of these hold:**

| measure | threshold | first bank |
| --- | --- | --- |
| truncation rate (finish reason not `stop`) | <= 10% | 40% |
| loop rate, all samples | <= 5% | ~40% |
| garbage-window rate, all samples | <= 5% | 28% |
| exact duplicate rate | <= 5% | not measured |
| share of complete theorems with >= 8 of 16 samples looping or with a garbage window | <= 5% | 17 of 47 had 15-16 degenerate |

Why these values: each is several times below the first bank and well above
what independent sampling at temperature 1 should give. A clean model can
still loop on hard theorems, so the loop and clustering thresholds allow a
few such theorems. The garbage measure was built to catch digit soup and may
fire on long legitimate arithmetic, hence 5% rather than 0.

## 2. Acceptance (needs every verdict)

The bank is **accepted** only if the screen passes and:

- **pass@16 >= 0.70** (unbiased estimator, mean over all 244 theorems).
  Goedel-Prover-V2-8B reports about 85% pass@32 on miniF2F-test with this
  decoding. pass@16 is a few points lower, valid and test differ, and the
  pinned Lean 4.9 verifier and our extraction may cost a few more points, so
  0.70 leaves about 15 points of slack. The first bank reached 0.49.
- **At least 3 of the 4 theorems that went 0/16 in the first bank are solved
  at least once**: `mathd_numbertheory_132`, `mathd_numbertheory_188`,
  `mathd_algebra_73`, `induction_divisibility_3divnto3m2n`. They are trivial
  statements; one may be legitimately hard to close in Lean.

If the bank is not accepted, no 006 gate or 025 verdict is read on it, and the
primary-bank rule below gives "not primary".

Reported descriptively, with no threshold: pass@1/4/16, the success-count
histogram (never, strictly between, always), output tokens of passing and
failing samples, verdict kinds, and verified samples that loop or contain a
garbage window.

## 3. Primary-bank rule

Computed only from the output of the 025 command run unchanged on the full
clean labels:

    python3 scripts/internal_signals.py simulate --run R \
      --out experiments/025-internal-signals/simulation-clean-valid.json

Let `F` be its floor (the smallest planted within-theorem AUROC with mean
realized headroom >= 0.15 at 4,096 tokens, tau = 1), and `M` the bank's number
of at-risk mixed theorems at 4,096 (`pool_mixed_theorems`). `P(a, M)` is the
simulated power at planted AUROC `a`, read at the simulated size nearest to
`M` (025's lookup: sizes 6/18/50/100, ties to the smaller size).

**miniF2F-valid stays primary** for the 006 gate and the 025 claims only if all
four hold:

1. the bank is accepted (section 2);
2. a floor exists and `F <= 0.90`;
3. `P(F, M) >= 0.80` (025's own "underpowered" line);
4. `P(0.70, M) >= 0.80`.

Why: within-question AUROCs reported for confidence and probe signals on
informal reasoning mostly lie between 0.6 and 0.85 (RELATED_WORK). If the
floor is above 0.90, no realistic signal can show a practical saving on this
bank. If a 0.70 signal cannot be detected, a null on this bank says nothing.

**Otherwise** ProofNet# valid (038) becomes primary, provided the same rule
(conditions 2-4 on its own simulation, and its own corruption screen) passes
there. miniF2F-valid is then reported as a secondary bank with the same
frozen analyses. If both banks fail, the bank with the larger `P(0.70, M)` is
primary (a tie goes to miniF2F), and C4 is reported as underpowered on both.
The 006 gate and the 025 analysis run unchanged on both banks either way.

## 4. Are 16 samples per theorem enough? (miniF2F-valid)

There are 2,000 theorem-clustered bootstrap resamples (seed 0) over the 244
theorems:

- **Headroom precision:** the 95% interval of the oracle headroom at 4,096
  tokens against the best length cap (006's `headroom`, target 0.95) has
  half-width `<= 0.15`. The 006 gate needs `H >= 0.30` with a lower bound
  `>= 0.15`; with a wider interval, even a true 0.30 cannot pass.
- **Theorem count under resampling:** with `M_low` the 2.5% bootstrap
  quantile of the at-risk mixed count at 4,096, `P(0.70, M_low) >= 0.80`
  (same lookup).

**16 samples suffice** only if both hold. Otherwise the verdict is "16 do not
suffice". The report then says which condition failed, and how many theorems
are never solved or always solved (the only ones more samples could turn
mixed). Whether to extend the bank or rely on ProofNet# is a recommendation,
not part of this rule.

This rule replaces the separate pool-size study (strategy, Stop).

## 5. Truncated traces

These are counted on the full bank: truncated samples, their share of output
tokens, their loop rate, and how many contain a garbage window. Then come the
extractable candidates under the protocol's extractor (026's
`truncated.py count`, unchanged, snapshot written outside Git) and how many of
them contain `sorry`. If any candidate has no `sorry`, the candidates are
checked with 026's `truncated.py verify` (frozen 016 flags, through
`lean_slots.py`). This does not change any label, since truncation is a
failure by protocol. It is reported only as whether truncation hides proofs.

## Commands

    python3 experiments/036-clean-valid-health/health.py --self-test
    python3 experiments/036-clean-valid-health/health.py screen --run R \
      --out experiments/036-clean-valid-health/screen.json
    python3 scripts/internal_signals.py simulate --run R \
      --out experiments/025-internal-signals/simulation-clean-valid.json
    python3 experiments/036-clean-valid-health/health.py report --run R \
      --simulation experiments/025-internal-signals/simulation-clean-valid.json \
      --out experiments/036-clean-valid-health/report.json
    python3 experiments/026-truncated-proofs/truncated.py count --run R \
      --model <prover dir> --out <outside Git>/036-truncated

`report` refuses to run unless all 3,904 samples have a verdict, and unless the
simulation was run on the same input hashes.

## Cost and retention

CPU only, with no GPU, no API and no model inference. Lean runs only if
section 5 finds a candidate without `sorry`. The simulation and the bootstrap
run on login-2 as a user systemd unit if the login-node CPU cap makes them
slow. Outputs are small JSON files in this folder and 025's. The truncated
snapshot stays outside Git.

## What this does not show

Health on valid says nothing about test, which stays sealed. The simulation
uses planted signals, not real features. Its floor and power are properties
of the bank's labels and lengths, not evidence for any signal.
