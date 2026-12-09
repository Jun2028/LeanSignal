Inconclusive, leaning towards prover training adding something (development, miniF2F-valid, out of fold). On the identical prompt, the base model Qwen/Qwen3-8B's prompt-only state at layer 27 separates Goedel-Prover-V2-8B's never-solved from solvable theorems at AUROC 0.905 (0.846-0.951), against 0.939 for Goedel's own state. The gap is +0.033 (−0.006 to 0.074), and the base model sits +0.020 (−0.017 to 0.056) above the best statement-only baseline `STE:cv`. The miniF2F-test comparison enters 051 as B4, a declared secondary (power 0.45 at 244 theorems).

# 086: base-model control for the between-theorem signal

Record 086. Status: **done**. This is development
work on valid outcomes read before (045, 053). It is not a confirmation. Record:
[plan](PLAN.md) (written before any base feature existed),
dev log, [valid.json](valid.json) (with out-of-fold scores),
[pipeline-check.json](pipeline-check.json), extraction records (`*.json`),
[analyze.py](analyze.py), [subsets.py](subsets.py) (post hoc). Amendment:
[051 amendment 3](../051-test-confirmation/PLAN.md#amendment-3-b4-the-base-model-control-86).

## Question

The prover's prompt state reads
which theorems it will never solve (0.939), +0.054 above strong statement
baselines (053). Is that knowledge from prover training, or does the model it
was fine-tuned from read the same difficulty off the same prompt? The base is
`Qwen/Qwen3-8B` per Goedel's model card (the post-trained hybrid release, not
`Qwen3-8B-Base`).

## What was done

- `scripts/prompt_states.py` (new; self-test passes): prompt-only forward
  pass, the last prompt token's state at quarter layers. Prompts are rendered
  with Goedel's tokenizer and template; Qwen3-8B's own template gives
  identical ids. Label-free state files for miniF2F valid and test (sealed,
  not opened) and for the 038 run's 325 dev statements (ProofNet# valid and
  MathOlympiadBench dev), outside Git in
  `data/086-prompt-states/`.
- Pipeline check: the same code on Goedel reproduces its cached GPU states
  (cosine ≥ 0.99984 at layer 27; AUROC difference −0.001, −0.006 to 0.005).
- `analyze.py`: 053's M1 pipeline (045's folds, PCA-32 logistic on s/16,
  2,000 paired theorem resamples) for Goedel, the base model at four layers,
  `STE:cv` and S; B4 power by resampling out-of-fold scores.
- `scripts/dissociation_test.py` gains B4 (declared secondary), and the
  freeze pins both base-state files (051 amendment 3).

Machine and cost: login-2 user systemd units in the study container
(torch 2.6.0, transformers 4.51.3), CPU only. The four extractions took
119 to 197 s wall each, 17,947 CPU-s in total. Analysis 92 s wall and
102 CPU-s. Dry runs and self-tests took under 2 minutes. Download: 97 s.
**GPU: none** (the allotted GPU was not reserved). No Lean, no API, no
tokens generated. 0.06 M prompt tokens per miniF2F bank were read by the
model (59,242 valid, 60,547 test), 93,454 for the 038 bank, plus 59,242 for
the Goedel check. Storage outside Git: 16 GB of weights at
`models/Qwen__Qwen3-8B` (removed after reads the
test states) and 67 MB of states (kept with the study's features). In Git:
about 0.2 MB.

## Result

| out of fold (valid, 244 theorems, 42 never) | never vs solvable (95%) | Goedel minus it | base minus it |
| --- | --- | --- | --- |
| Goedel prompt state H (053's M1) | **0.939** (0.890-0.977) | - | −0.033 |
| **Qwen3-8B prompt state, layer 27** | **0.905** (0.846-0.951) | **+0.033 (−0.006 to 0.074)** | - |
| Qwen3-8B, best layer (18, exploratory) | 0.912 (0.863-0.953) | +0.026 (−0.010 to 0.063) | |
| Goedel + Qwen3-8B states | 0.943 | −0.004 (−0.024 to 0.013) | |
| `STE:cv` (best statement-only) | 0.885 (0.837-0.927) | +0.054 (0.008 to 0.101) | **+0.020 (−0.017 to 0.056)** |
| S (length + source) | 0.834 | +0.104 | +0.071 (0.029 to 0.112) |

- On pass-rate Spearman the gap is resolved: 0.762 against 0.693, +0.069
  (0.009 to 0.129). On never vs mixed it is +0.051 (−0.007 to 0.110).
- The base state adds nothing to Goedel's (H + Q 0.943).
- Post hoc (exploratory): the gap is concentrated in valid theorems without
  public full solutions. On those 153 it is +0.057 (0.014 to 0.109); on the
  91 listed it is −0.026 (−0.130 to 0.038), with only 5 never solved.
- B4 power on test: 0.45 at 244 theorems, 0.80 on 160 unlisted (valid pool).

## Interpretation

Most of the between-theorem signal is already in the base model's reading
of the prompt. Qwen3-8B, never trained on these proofs, reaches 0.905, and
is at least as good as the strongest statement baseline. The prover's state
is better on every metric, but only the rank correlation with pass rate
excludes zero. So "the prover knows which theorems it will fail" holds on
valid only in a weak form. The prover's edge over its base is about +0.03
AUROC. Its edge over statement text (+0.054) is partly base-model
knowledge. The post hoc split suggests that the extra knowledge from prover
training is in the theorems whose solutions are not public. There a
statement reader and the base model do worse, and the prover does not. This
is a hypothesis, not a finding.

What this does not show: one base checkpoint (the post-trained release, not
the pretrained `Qwen3-8B-Base`), one prompt rendering (the prover's
template, which the base model was not trained to answer as a prover), one
layer chosen in advance. The valid gap is not a test result.

## Next

- 051's single test run reads B4 with the pinned states. Then remove
  the Qwen3-8B weights and record it here.
- ProofNet# (088 found the drop to 0.775 mostly difficulty): the base
  states for the 154 ProofNet# valid theorems exist
  (`qwen3-8b-proofnet-valid.npz`, select them by name). Whether the base
  model also drops there, and whether prover minus base is larger on that
  harder bank, is a cheap CPU check.
- If the paper keeps "self-knowledge", it needs B4 on test, or a
  `Qwen3-8B-Base` row (pretrained only), to say what prover training adds.
