The sealed ProofNet# test bank for Goedel-Prover-V2-8B is complete under 038's protocol: 156 theorems x 16 samples (2,496), every sample with a 016-policy verdict row (none timed out), prefill-v1 features for all 2,496, and the text screen passes (7.7% garbage, no all-degenerate theorem). Done in 14.43 GPU-h; no solve rate, verdict summary or lemma label has been read.

## Question

A sealed confirmation bank for lemma-level consensus
(stages A and B, 144 and its stage B). ProofNet# test (156 statements, frozen
in [009](../009-hard-bank/README.md)) had never been generated. Record 145.
Protocol frozen and merged before any sample: [PLAN.md](PLAN.md),
[protocol.json](protocol.json). Log:
dev_log.md.

## What was done

- **Run** `data/145-proofnet-test/`:
  `bank.json` is a link to the 009 bank (sha256 `9354f352…6885`, checked),
  `protocol.json` is this folder's copy. 038's model, decoding, engine and
  verification fields unchanged.
- **Generation**: jobs XXXXXX (`--shard 0/2`) and XXXXXX
  (`--shard 1/2`), `rollouts.py generate --split test --family proofnet
  --samples-start 0 --samples-end 16 --max-seconds 30900`, 9 h walltime. Both
  finished their shards themselves (exit 0, not stopped early, no duplicate
  discarded). A helper job XXXXXX (`--shard 0/2 --descending`) was submitted
  when shard 1 ended. It never started (no free GPU) and was deleted when
  shard 0 was complete.
- **Labels:** 129's verify_loop.sh
  as the systemd user unit `ls145-verify-test` on login-2, `--heartbeats
  400000 --cpu-limit 300 --timeout 3600`, six workers, Lean through
  `lean_slots.py`. It used a disposable cache, `/var/tmp/leansignal-lean49-xlk9u3x3`
  (3,410,287,001 bytes, staged from the pinned archive and checked on a
  known-verified valid sample). 144 shares this cache and removes it when
  its Lean work ends (agreed with the 144 worker).
- **Features:** job XXXXXX, `prefill_features.py gpu-run --split test`
  (`prefill-v1`, feature hash `3b05d7f2f5a4…`, the same as 038's valid
  features), output `…/leansignal/145-features/bank/test`. The consistency
  check (`compare-test.json`, 8 regenerated samples, 32,768 tokens) gives a
  median nucleus |Δ| of 4e-9, and 5 tokens fall outside the teacher's nucleus.
  The regenerated samples are fresh vLLM continuations. They are not
  verified and not part of the bank.
- **Screen:** [038's screen.py](../038-proofnet-valid/screen.py) `--split test`,
  output [screen.json](screen.json) (counts only).

## Result

| | ProofNet# test (this run) | ProofNet# valid (038) |
| --- | --- | --- |
| theorems x samples | 156 x 16 | 154 x 16 |
| output tokens total / mean / median / p90 | 26.35M / 10,555 / 5,887 / 40,678 | 27.59M / 11,198 / 6,746 / 40,680 |
| truncated at the cap | 306 (12.3%) | 313 (12.7%) |
| loop / garbage (005 definitions) | 258 / 191 (7.7%) | 278 / 182 (7.4%) |
| degenerate (any) | 496 (19.9%) | 499 (20.3%) |
| duplicate outputs, all-degenerate theorems | 0, 0 | 0, 0 |
| verdict rows (016 policy) | 2,496 of 2,496; 0 timeout; contents unread | 2,464 of 2,464 |
| prefill-v1 feature files | 2,496 | 2,464 |

The early screen of the first 12 complete theorems (4.7% garbage) and the
final one both pass 038's stop rule. Median garbage onset is 7,335 tokens,
late as on valid.

## Cost

| | |
| --- | --- |
| GPU (scheduler walltime, one H200 per job) | generation 7:42:42 (XXXXXX) + 6:04:59 (XXXXXX); prefill 0:38:01 (XXXXXX); XXXXXX never ran. **Total 14.43 GPU-h** (cap 24) |
| model tokens | 26,345,760 output tokens generated (shard 0: 14,641,464 in 27,692 s; shard 1: 11,704,296 in 21,838 s); prefill read 26,917,840 tokens (prompt plus output) in 2,132 s; regen 8 x 4,096 tokens. Generation prompt tokens are in the rows, not summed |
| Lean (login-2) | 12,557 s CPU, 21,062 s wall over 10 verify passes. Wall time includes about 4 h of waiting for slots held by 144. Cache staging and one check: not recorded separately (minutes) |
| CPU analysis | screens and counts: seconds, not recorded |
| storage (outside Git) | run 263.5 MB (224 MB samples, 4.7 MB verdicts); features 1.6 GB; cache 3.41 GB (temporary, removed by 144). Run and features kept until the paper is submitted (2027-01-11) |
| wall | freeze 13:52 +08 2026-11-16 to features 03:23 +08 2026-11-17 (13.5 h, of which about 5 h was the prefill waiting for a GPU) |
| API | 0 paid calls |

## Interpretation

The bank exists, is clean by the frozen screen, and looks like ProofNet#
valid in every count read: the same trace lengths, truncation and degeneracy
rates. Unread outcomes are therefore likely to be as sparse as valid's
(pass@16 0.18), but this is not shown here. The bank holds many long
attempts, which suits lemma lifting.

What this does not show: how many theorems are solved or mixed, how many
non-trivial lemmas the attempts contain, or how many of those Lean can label.
These are sealed until a frozen stage A/B analysis runs once.

## Hand-off

- Run `…/leansignal/145-proofnet-test` (`gen/test`, `verify/test`), bank
  sha256 `9354f352…`, protocol in this folder.
- Features `…/leansignal/145-features/bank/test` (`prefill-v1`, hash
  `3b05d7f2f5a4…`, `features.json` sha256 `c776e688…`).
- Do not run `rollouts.py summary --unseal` or count verdict kinds before the
  confirmation analysis is frozen.

## Next

- Stage A confirmation: freeze the analysis that reads this bank (lemma
  extraction, labels, agreement rule), then run it once.
- `lean_slots.py` gives a slot to whichever process polls first. A pool that
  takes a freed slot back at once starves a loop that polls every 2 s: this
  loop got 3 checks in 90 minutes while 144 ran six workers. A FIFO ticket
  or a per-task slot share would prevent it. Until then, tasks that share a
  host should agree on worker counts.
- `qstat` on login-1 often hangs past 30 s at night. Wait loops must
  treat a hung or empty `qstat` as "still running".
