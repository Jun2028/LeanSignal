# The frozen 368 read

**NEGATION AHEAD.** Primary: **1 of 188** audited-true-hard statements yield a verified proof in 8 fresh draws after failing 16 (**0.5%, exact 95% 0.0-2.9**).

The combined 248-statement reading waits on 362's frozen analysis; the 188-statement rate above is complete on its own.

## What it bounds

One prover (Goedel-ProVer-V2-8B), one audited ProofNet# population, one decoding configuration and 8 further checks per statement, conditioned on the 16/16 failure. It estimates P(verified in 8 further draws | 0/16), not a general resample rate, not a proving queue and not another prover. The conservative rule cannot certify negation at the audited 19.5% false share even with all 248 statements: a zero result bounds q8 at 1.48% against a 1.44% threshold. The pre-declared posterior reading is the decision the paper can state; the measured rate is the primary.

## Compute

- **Generation**: 1504 draws, 3777 GPU-min of A40 walltime across 4 shard job(s), 19.3M output tokens.
- **Verification**: 4.52 Lean CPU-hours; no GPU, no new model call in this read.

