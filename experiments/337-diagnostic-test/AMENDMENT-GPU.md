# GPU-cluster host amendment (2026-11-25, before any block exists)

**Why.** The freeze (2026-11-25 10:58 SGT) predates the GPU move to GPU-cluster (
merged 14:44 SGT). The move repointed this study's `ROOT` and `ARCHIVE`/the queue in
`harness/lean.py` and `harness/submit.py`, so four pinned code hashes no longer match `main` and
`check-freeze` would refuse at launch. Two further host facts: the GPU cluster's KV cache is 184,448 tokens,
so the frozen engine width 18 x 40,960 cannot start (the same error that lost 323's first GPU-cluster
submission; `harness/engine.py` raises rather than preempt), and the migrated data tree's
`145-proofnet-test/bank.json` was still a symlink into the retired H200-cluster path, now repointed to
the same file at the new root (sha256 unchanged, `9354f352...`).

**What changes.** Engineering only:

1. `generate` takes `--max-num-seqs` (default: the frozen value 18, so every old invocation is
   unchanged); GPU-cluster launches pass 4, which fits the cache (4 x 40,960 = 163,840 <= 184,448).
   The width is throughput, not sampling: every block carries its own seed
   (`seed_of('e-337', ...)`), so batching cannot change a block's sampled distribution, and the
   width is written into the generation record.
2. `freeze.json` is re-issued: `created`, `module`, the four moved code pins and the archive path;
   `lean.archive_sha256` is unchanged (`d48db361...`).

**What does not change.** The population (920 attempts / 273 theorems), boundary, re-captured
diagnostics, sibling draw, filler, seeds, arms, the 1,840 paired-block primary, the reading and
every threshold. `check-freeze` passes against the staged work folder after the re-freeze. No
generated block, and no sample of any kind, existed before or after the amendment.

**Re-freeze.**

| field | before | after |
| --- | --- | --- |
| `created` | 2026-11-25T10:58:05+0800 | 2026-11-25T16:19:17+0800 |
| `module` | `807a8a48...` | `5fba2a5a...` |
| `code.leansignal/harness/lean.py` | `a016f393...` | `638f170c...` |
| `code.leansignal/harness/submit.py` | `594549b5...` | `c759924c...` |
| `code.leansignal/studies/reformalise.py` | `4528e899...` | `26bad77a...` |
| `code.leansignal/studies/test_diagnostic.py` | `807a8a48...` | `5fba2a5a...` |
| `lean.archive` | (old project path) | `work/...` |

All `inputs`, `population`, `sample_sha256`, `census_sha256`, `boundary_sha256`, `diag_sha256`,
`sibling_sha256`, `filler_sha256` and `expected` fields are unchanged. The record copy and the
work copy `work/e-337/work/freeze.json` are byte-identical.

**Launch (GPU-cluster, width 4).** From this commit, with the work folder in place:

```sh
W=work/e-337/work; M=models/Goedel-LM__Goedel-Prover-V2-8B
python3 -m leansignal.harness.submit --job-dir work/e-337/jobs/minif2f \
  --module leansignal.studies.test_diagnostic --hours 12 -- generate --work $W --model $M \
  --bank goedel-minif2f-test --max-seconds 41400 --max-num-seqs 4
python3 -m leansignal.harness.submit --job-dir work/e-337/jobs/proofnet \
  --module leansignal.studies.test_diagnostic --hours 12 -- generate --work $W --model $M \
  --bank goedel-proofnet-test --max-seconds 41400 --max-num-seqs 4
```

The generator is resumable (`gen_done` minus the scheduled cells), so a job that reaches
`--max-seconds` stops cleanly and the next job continues; do not drop blocks. The earlier 6 h / 9 h
walls were sized for the H200 cluster's width 18; the first rows at width 4 give the realised rate.
