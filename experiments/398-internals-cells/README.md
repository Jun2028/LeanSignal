# 398: hidden-state and attention at later error lines

**Status: read. The token mark repeats at later lines; the state and attention marks do not follow the same shape.** [PLAN.md](PLAN.md) fixed the population and cells; [analysis.json](analysis.json) holds every cell. The headline uses the deepest layer and (for attention) the line query `0`.

## What the read found

At a refused tactic step, hidden-state movement across the line and attention to the preamble were compared with the same attempt's accepted lines sharing the first word and length within 2 tokens. Intervals resample theorems (2,000 replicates, seed 398).

**Hidden-state shift (site minus reference mean, deepest layer, pooled later `k > 1`).** Goedel-ProVer-V2-8B finds a smaller shift at later refused steps: **−101.9 (−159.8, −47.9), n = 452, 138 theorems, 0.881× (0.817, 0.943)**; at `k = 1` the cell is +0.3 (−64.9, +64.4, ratio 1.000), at `k = 2` −76.4 and at `k = 3+` −116.0. DeepSeek-ProVer-V2-7B is smaller and includes zero: later −6.4 (−15.2, +3.3), ratio 0.972 (0.935, 1.014); `k = 1` +8.3, `k = 2` −9.5, `k = 3+` −4.2. The overall later cell −56.1, ratio 0.899, mixes two scales (Goedel levels ~752/854, DeepSeek ~226/233) and is reported for completeness; the per-prover ratios are the comparable summary. Against the position-nearest accepted line (pseudo-control) the later cells stay negative (Goedel −69.9, DeepSeek −6.8), so position alone does not account for the later dip; at `k = 1` the pseudo cells are positive (+94.0, +24.0).

**Attention (site minus reference mean, deepest layer, query `0`).** Prompt-preamble mass is lower at refused steps in every `k` cell, and own distant-transcript mass is higher: overall later **−0.0062 (−0.0088, −0.0034) preamble, +0.0180 own_far, entropy +0.112 nats, n = 868, 249 theorems**. By `k`: `k = 1` −0.0079 / +0.0141 / +0.071, `k = 2` −0.0072 / +0.0159 / +0.100, `k = 3+` −0.0055 / +0.0193 / +0.120. Goedel later −0.0052, DeepSeek later −0.0073, each separated. The `dec` query set (the token before the line) shows the same signs with wider intervals; the deepest layer has the smallest preamble shift by layer (−0.014, −0.025, −0.013, −0.006 across the four layers, overall later). Against the pseudo line the preamble later cell is +0.0019 (−0.0014, +0.0048, n = 608), so the nearest accepted neighbour already carries the later position's lower preamble; own_far and entropy leave +0.007/+0.032 there.

The first-error attention contrast in [386b](../386b-failure-attention/README.md) (failed attempt versus a passing attempt at the same relative position) reports a preamble gain (+0.008 to +0.023). The sign here is different because the reference is the same attempt's *earlier* accepted lines, which sit nearer the prompt and have shorter own prefixes; the two contrasts are different questions and are compared cell by cell, never pooled.

## Inventory (what saved data actually exists)

**(a) DeepSeek-ProVer-V2-7B on ProofNet#: no saved attempts exist.** Both
ProofNet# generation banks (038 valid, 145 test) ran Goedel-ProVer-V2-8B only
(each `protocol.json` names that model; the 32B ProofNet bank is Goedel-32B).
No DeepSeek generation on any ProofNet bank exists in the saved runs, so there is
nothing to forward-pass: the commissioned DeepSeek ProofNet# cell is blocked,
not merely unrun. The Goedel half of ProofNet# is already complete on all
three channels — token ([386k](../386k-proofnet-mark/README.md), 153 failures /
254 plants / 25 theorems), hidden state ([361](../361-step-states/README.md)
descriptive, AUROC 0.655 on the same 153/254), attention
([386b](../386b-failure-attention/README.md) proofnet-test, same rows). The
honest alternative, pre-registered here: a DeepSeek ProofNet# cell needs
fresh generation (16 samples × 156 test theorems, `max_num_seqs=1` on the GPU cluster)
plus Lean verification — a generation study with its own freeze, not an
internals extraction. It is described but **not queued** in this record.

**(b) Later error lines (386p sites): token log-probabilities only.** The
frozen 386p population (`work/leansignal-386p/population.json`,
2,786 attempts, 6,483 later sites, four miniF2F banks) carries saved token
arrays; the saved boundary states and attention arrays cover only the **first**
error line (386 captured the first line's window; 386b queried the first
line). State and attention at later sites are genuinely missing and are what
this record reads.

## Read cells (both provers, all four miniF2F banks)

Primary sites: first site `tactic-failed` (1,711 attempts); first sites plus
later `tactic-failed` sites (3,437 sites; k = 1: 1,711, k = 2: 737,
k = 3+: 989), each with its 386p reference lines and pseudo-control line
extracted on the same attempt. Built by [build_specs.py](build_specs.py)
with zero exclusions (every site's stored span asserted against the rebuilt
line grid). [freeze.json](freeze.json) pins both specs and both frozen
modules. Reproduce from the repository root:

```
python3 experiments/398-internals-cells/build_specs.py self-test
python3 experiments/398-internals-cells/build_specs.py build \
    --attn-data work/leansignal-398/attn-data \
    --state-data work/leansignal-398/state-data \
    --freeze experiments/398-internals-cells/freeze.json
python3 experiments/398-internals-cells/read.py self-test
python3 experiments/398-internals-cells/read.py check \
    --state-data work/leansignal-398/state-data \
    --state-features work/leansignal-398/state-features \
    --attn-data work/leansignal-398/attn-data \
    --attn-features work/leansignal-398/attn-features \
    --freeze experiments/398-internals-cells/freeze.json
python3 experiments/398-internals-cells/read.py read \
    --state-data work/leansignal-398/state-data \
    --state-features work/leansignal-398/state-features \
    --attn-data work/leansignal-398/attn-data \
    --attn-features work/leansignal-398/attn-features \
    --freeze experiments/398-internals-cells/freeze.json \
    --out experiments/398-internals-cells/analysis.json
```

| cell | extractor | data / features | extraction job |
| --- | --- | --- | --- |
| later-site hidden-state shift | `failure_state_shift` | `work/leansignal-398/state-data`, `.../state-features` | PBS `XXXXXX` (`job-state-paid`) |
| later-site attention (386b method) | `failure_attention` | `work/leansignal-398/attn-data`, `.../attn-features` | PBS `XXXXXX` (`job-attn-paid`) |

Both jobs ran on the paid `auto` queue (the free queue was full; the 150 GPU-h
cap decision governs paid use). Coverage was refused until complete and then verified:
1,711 / 1,711 attempts on each channel, 36,204 required state positions with zero missing,
1,711 attention index rows, and zero bounds mismatches against the frozen line grids.
The state `index.jsonl` carries duplicate rows across the died and paid jobs (unique
attempts are 736 Goedel / 975 DeepSeek); the read loads by file, so the duplicates do not enter. Sites with
references are 1,512 (k = 1: 644, k = 2: 336, k = 3+: 532); with a pseudo line 1,010
(k = 1: 402, k = 2: 224, k = 3+: 384). One `goedel-minif2f` `k = 1` site sits at line 0,
so its shift is undefined and it enters counts only. Per-bank, per-prover and pooled
cells with theorem counts are in [analysis.json](analysis.json).

The token channel at these same later sites is in [386p](../386p-later-errors/README.md):
word window −0.079 nats later (−0.123, −0.041) and −0.110/−0.107/−0.061 at
k = 1/2/3+, labelled all-error-lines. Whether a later internal mark is a per-line reply
or a position trend is therefore answered channel by channel here: state stays negative
later against both reference sets, attention leaves ~0 against the position-nearest line.

## Compute

CPU only so far: the spec build took ~3 minutes wall on the login node
(`gpu-login`); `check_freeze` and `submit self-test` pass. The read
(`read.py read`) took ~3 minutes wall on the login node for 1,711 attempts on
both channels; CPU seconds are unavailable, not zero. GPU on paid `auto`: PBS
`XXXXXX` used 0.68 GPU-h of its 1.0 h booked (Goedel 736 samples / 6,124,093
prefill tokens / 1,303 s and DeepSeek 975 / 6,394,640 / 1,078 s on gpu-node)
and PBS `XXXXXX` used 0.74 of 3.0 (Goedel 736 / 5,507,577 / 2,156 s and
DeepSeek 255 / 1,475,679 / 415 s on gpu-node), per the paid ledger. Their
outputs include the predecessor partials XXXXXX (Goedel state 736, DeepSeek
100 before it died) and XXXXXX (DeepSeek attention 720 attempts, 0.33 GPU-h,
qdel before the cap decision); the final feature sets are 1.2 GB attention and
1.9 GB state outside Git under `work/leansignal-398/`. Model
input/output tokens: no generation ran; the counts above are teacher-forced
prefill tokens. No Lean,
API or free-queue use for the read.
