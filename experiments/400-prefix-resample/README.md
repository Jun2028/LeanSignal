# 400: failure-boundary prefix resampling

**Read complete: the prefix arm hurts on both splits.** Keeping a failed proof
up to the line Lean rejects and resampling continuations solves far fewer
attempts than fresh draws, at lower token cost per draw and per certified
proof. The frozen design is [400](PLAN.md); the freeze is
[freeze.json](freeze.json); the reads are [analysis-valid.json](analysis-valid.json)
and [analysis-test.json](analysis-test.json).

> **Caveat (decision of 2026-11-30): the frozen read is `HURTS` on
> both splits, but the prefix arm is capped at `M_PREFIX = 8` draws and spent
> only 31% (valid) / 36% (test) of the fresh arm's output tokens, so the
> pre-registered matched budget `B` was never reached; per solved attempt the
> prefix arm used fewer tokens (64k vs 85k valid, 72k vs 92k test). The read
> therefore compares 8 short continuations with 4 full draws, not matched
> tokens. The question was judged not worth more compute: no extension
> will be run.

## Design in one table

| item | frozen choice |
| --- | --- |
| Bank | Goedel miniF2F `002-rollouts-v2-20261114`; `valid` then sealed `test` |
| Population | `tactic-failed` first-error failures with a token-aligned boundary, prefix and remainder each `>= 100` tokens, hash-ordered cap 200 per split |
| Realised | valid 412 eligible (83 theorems), test 574 eligible (98 theorems); both capped at 200; boundary exact 200/200 each split |
| Means | valid `L = 7,283`, `P = 6,077` tokens; test `L = 7,244`, `P = 5,973` tokens |
| Arms | `prefix` 8 continuations from `prompt + token_ids[:P]`; `fresh` 4 full-prompt draws |
| Framing | [319](../319-rloop/README.md) (error text vs redraw) and [386](../386-failure-map/README.md) / [390](../390-own-lines/README.md) (marks at the refused line) |

The prefix is `text[:c0]` before the rejected raw-block line, rebuilt from
saved gen rows only. Messages fix the line and class and never enter a
prompt, so no error text leaks. Generation uses one engine from
`leansignal.harness.engine` (`40960` tokens, width 4, `1.0`/`0.95`) with
saved-token-id splicing; verify rebuilds each whole text, restores it with
`full_code`, and compiles unique codes once through
`leansignal.harness.lean` under the 016 policy via
`leansignal.studies.splice`. The frozen primary is solve within
`B = 4 * L` actual output tokens (the 8-draw prefix arm never approaches it),
paired difference with 95%
theorem-clustered intervals, verdict at plus or minus 1 pp; secondaries are
solve-within-4, per-draw rates and cost per certified. No AUROC is read.

## The read

Coverage, both splits: 2,400 scheduled blocks generated and verified, 0
missing, 0 duplicate keys. (Raw check over `gen-*.jsonl` / `verify-*.jsonl`:
`verify` keys equal the frozen scheduled set from `boundary` rows, 8 prefix
+ 4 fresh per attempt, exactly once each.)

| split | primary (prefix − fresh, within B) | solves within B (prefix / fresh) | secondary solve-within-4 |
| --- | --- | --- | --- |
| valid (200 attempts, 83 theorems) | −24.5 pp [−33.9, −15.8], `HURTS` | 34 / 83 | −28.5 pp [−37.7, −19.7], `HURTS` (30 / 87) |
| test, sealed (200 attempts, 98 theorems) | −21.5 pp [−30.8, −13.4], `HURTS` | 36 / 79 | −30.5 pp [−39.6, −21.9], `HURTS` (32 / 93) |

Per-draw pass rates are 6.2% prefix (99/1,600) against 25.8% fresh (206/800)
on valid, and 8.7% (139/1,600) against 23.5% (188/800) on test. Verify kinds
match passes exactly (`verified` 305 valid, 327 test); the rest are
`lean_error` (2,043 / 2,022), `truncated` (40 / 44, every non-`stop` draw),
`cpu_limit` (9 valid), `silence` (3 / 7). Fresh draws truncate at 4.4% /
4.3% (`length` finish) against 0.3% / 0.6% for prefix continuations.

The prefix arm spends less: output tokens 2.18M prefix against 7.04M fresh
on valid, 2.60M against 7.23M on test, about 1.4–1.6k tokens per prefix draw
against about 8.8–9.0k per fresh draw. Cost per certified proof is therefore
also lower under prefix (63,984 against 84,832 tokens on valid; 72,311
against 91,569 on test), but it buys roughly half as many solves within the
budget `B`, which the 8-draw cap leaves unspent (31% valid / 36% test of the
fresh arm's tokens; see the caveat above). Keeping the pre-error text anchors
the sample on the failing approach: the saving per draw does not convert into
more solves at the same total. The sealed test repeats the valid verdict with the same
sign and size, as the freeze requires for a confirmatory read.

## Runs: generation and verification

Work folder `work/leansignal-400/work` (outside Git).

Generation — eight paid `auto` shards, 600/600 each, exit 0.
`valid-0 XXXXXX`, `valid-1 XXXXXX`, `valid-2 XXXXXX`, `valid-3 XXXXXX`,
`test-0 XXXXXX`, `test-1 XXXXXX`, `test-2 XXXXXX`, `test-3 XXXXXX`.
The pre-registration queued `auto_free` only; the four
shards stuck on the free queue were moved to paid, so all eight
ran on paid. Each shard logged `pending 600 blocks` and
`done 600`, with its totals later reproduced from `gen-*.jsonl`
(valid input 10.40M / output 9.22M; test input 10.23M / output 9.84M;
prefix input is dominated by the saved prefix tokens).

Lean verification — CPU compute nodes, frozen module unchanged: the source
is a `git archive` of the verify revision, extracted at
`work/leansignal-400/verify-src`, `check-freeze` passes
against it, and the module file is byte-identical to this branch. The first
verify drive ran on the GPU cluster's login node and died with its user session,
losing one batch; verification moved off the login node. Later runs
staged a node-local Lean cache with `leansignal.harness.lean stage` and
called `prefix_resample.verify` through
`work/leansignal-400/run_verify400.py` (the CLI has no
`--project` flag), one generation shard at a time so each shard's rows are
saved as it finishes. Jobs: `verify400.pbs` for the first quarter of each
split (`XXXXXX` valid, `XXXXXX` test), then `verify400p.pbs` with the
remaining three shards side by side per node, each shard with its own six
Lean slots and 4 workers (`XXXXXX` test, `XXXXXX` valid), plus a final
`all` pass that found nothing left. All rows for a split came from one
host at a time.

## Reproduce

From the repository root. The frozen module is byte-identical
(sha256 `0d29ae98…`) at the generation revisions and on this
branch, so `check-freeze` and `analyse` reproduce from any of them:

```bash
python3 -m leansignal.studies.prefix_resample check-freeze --work work/leansignal-400/work
python3 -m leansignal.studies.prefix_resample analyse --work work/leansignal-400/work --split valid --out experiments/400-prefix-resample/analysis-valid.json
python3 -m leansignal.studies.prefix_resample analyse --work work/leansignal-400/work --split test --out experiments/400-prefix-resample/analysis-test.json
```

The frozen `analyse` writes one file per split; `generated`/`verified`
coverage and the interval are in each file. Generation commands are in
[PLAN.md](PLAN.md) and [freeze.json](freeze.json). Verify on CPU ran as
follows (the frozen CLI has no `--project` flag, so
`work/leansignal-400/run_verify400.py` builds the parser's
args and sets `args.project` to the staged cache; `freeze.json`'s
`--project` line is that planned form):

```bash
# on a CPU compute node, with SRC=work/leansignal-400/verify-src
# (git archive of the verify revision), W=work/leansignal-400/work,
# E=work/leansignal-400/verify-$SPLIT-$PBS_JOBID, SPLIT=valid|test
cd "$SRC"; export PYTHONPATH="$SRC"
python3 -m leansignal.harness.lean stage --record "$E/lean-cache.json"
P=$(python3 -c "import json;print(json.load(open('$E/lean-cache.json'))['project'])")
for k in 0/4 1/4 2/4 3/4 all; do
  python3 work/leansignal-400/run_verify400.py "$W" "$SPLIT" $k "$P"
done
```

That is `verify400.pbs` (first quarter of each split); `verify400p.pbs`
ran shards `1/4`–`3/4` side by side on one node per split, each with its
own `LEANSIGNAL_LEAN_SLOT_DIR` and 4 workers, then the same `all` pass.
`self-test` passes on this revision.

## Compute

- Generation: paid `auto` queue on the GPU cluster, 8 × 1 A40 GPU, 12 h requested
  each (96 GPU-h requested), 57.78 GPU-h actual (ledger
  `work/leansignal-paid-gpu-hours.jsonl`: valid shards
  6.98/5.32/7.45/8.14, test shards 6.86/8.07/8.42/6.54, all exit 0).
  Model tokens above; no free-queue GPU time was used (the original
  `auto_free` jobs were deleted before running).
- Lean verification: CPU compute nodes (`auto_free`, no GPU), `verify400.pbs`
  8 CPUs / 48 GB and `verify400p.pbs` 16 CPUs / 96 GB, 12 h requested each.
  Per-shard verify seconds from the job logs: valid 3,536 + 2,522/2,494/2,802
  (final pass 0s); test 3,006 + 2,925/3,148/4,026 (final pass 0s). Lean
  CPU-seconds were not separately metered: unavailable, not zero. The
  disposed node-local Lean caches were removed by each job's trap; the one
  3.4 GB archive staging per job is transient, not retained.
- Analysis: frozen `analyse` on the login node, CPU only, seconds of wall
  time per split; `check-freeze` seconds. No API or model call. Work
  storage `work/leansignal-400/work/` (18 MB of JSONL),
  retained outside Git for reproduction; this record folder holds the two
  analysis files.
