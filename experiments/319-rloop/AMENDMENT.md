# 319 amendments

## 2026-11-25 00:10 SGT — every arm's prompt ends with the plan heading (before any sample)

**What changed.** `appended_text` ended at the instruction sentence
(`Provide a new detailed proof plan, then the complete corrected Lean 4 code.`). Every arm now ends
with `PLAN_HEAD = '\n\n### New Proof Plan\n\n'` after it. The cue, shown code, diagnostic/`Notes:`
slot, instruction and every difference between arms are unchanged; the suffix is arm-symmetric, so
no arm gains or loses content. `Cue` remains byte-identical to 237's amended arm B string.

**Why.** 237's first generation run — same model (Goedel-Prover-V2-8B), same engine, same bank
protocol — was aborted by its frozen extraction pilot: 18 of its first 310 blocks (5.8%) were empty
completions (`output_tokens=1`, `finish_reason='stop'`, `text=''`, with 31k–40k tokens of context
left), spread over its three arms (7/104, 6/102, 5/102) and over 11 of the 16 theorems that partial
run reached. E's protocol, whose appended text ends with the heading `### Complete Lean 4 Proof` and
an open ```` ```lean4 ```` fence, has **0 empty completions in 4,998 blocks** on the same model and
engine. The free text ended with no determinate first token, so the model could end its turn; the
plan-first cell needs the plan, so it ends with a plan heading instead of a fence. This study's arms
had exactly the same ending, and its pilot's frozen `no-code < 5%` gate would have fired on the
artifact (a ~5.8% rate) rather than on the design.

**What this does not change.** The population (826 attempts / 248 theorems), the arms, the round
template's shown code and text, the two co-primaries and their α = 0.025 split, the token charge and
budget, the pilot subset and its gates, the analysis and every seed. No sample of this study existed
before or after the amendment: the re-freeze hashes a module that has generated nothing.

**Re-freeze.** Record and work copy both re-issued by `python3 -m leansignal.studies.rloop freeze`:

| field | before | after |
| --- | --- | --- |
| `created` | 2026-11-24T21:51:15+0800 | 2026-11-25T00:12:37+0800 |
| `module` | `54d5edfb09d2…` | `3e8813bfa4ae…` |
| `plan` | `88fd7237111a…` | `830e2326bea3…` |

All input hashes (PLAN inputs, population digest, 237's captures, the 788 digest, the Foreign draw,
the token units) are unchanged. The self-test now asserts that every arm's text ends at the heading
and not at the instruction.

**Residual risk (stated, not hidden).** The heading is propagated from 237's pilot, not yet
verified inside this study; if the pilot's empty/no-code rate is still high, the pilot is the gate
and the design returns to amendment before the full run. The heading also gives the model a place to
write the plan, which may lengthen plans; the plan share and output length remain reported
descriptives, and the co-primary contrast compares arms that all carry the heading.

## GPU-cluster host amendment (2026-11-25, before any sample)

**Why.** The GPU work moved from the H200 cluster to the A40 cluster and the frozen pilot will be submitted
there. the GPU cluster's KV cache is 184,448 tokens, so the frozen engine width 18 x 40,960 cannot start
(`harness/engine.py` raises rather than preempt; this is the error that lost 323's first GPU-cluster
submission). This study needs no path repoint: its `freeze_inputs()` hashes content, not paths, and
the re-freeze below moves only `created` and `module`.

**What changes.** `generate` takes `--max-num-seqs` (default: the frozen value 18, so every old
invocation is unchanged); the GPU-cluster pilot passes 4 (4 x 40,960 = 163,840 <= 184,448). The width is a
throughput parameter, not a sampling one: every cell carries its own seed
(`seed_of('e-319', ...)`), so batching cannot change a cell's sampled distribution, and the width is
written into the generation record.

**What does not change.** The population (826 attempts / 248 theorems), the arms, the round
template's shown code and text, the two co-primaries and their alpha = 0.025 split, the token charge
and budget, the pilot subset and gates, the analysis and every seed. `check_freeze` and
`check_frozen_code` pass against the staged work folder after the re-freeze. No sample exists.

**Re-freeze.** Run with the study's own `freeze` phase (`python3 -m leansignal.studies.rloop
freeze --work work/p319/work`); record and work copies re-issued together:

| field | before | after |
| --- | --- | --- |
| `created` | 2026-11-25T00:12:37+0800 | 2026-11-25T16:19:36+0800 |
| `module` | `3e8813bf...` | `083d9f1c...` |

All `inputs` (PLAN, population digest, 237's captures, the 788 digest, the Foreign draw, the
token units), `work_inputs`, `sample_sha256` and `population.digest` are unchanged.

**Launch (GPU-cluster, width 4).** Add `--max-num-seqs 4` to the frozen pilot command
(`generate --work work/p319/work --round 0 --pilot ...`). The pilot measures s/block at
that width, and the full-run estimate (20-25 GPU-h at the H200-cluster rates) is re-derived from the pilot
before any full round is submitted.
