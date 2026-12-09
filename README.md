# LeanSignal

**What the Output Leaves Out: Looking Inside Lean Provers.** Code, experiment
records and slides for a talk at [TRUST-Search 2026](https://trust-search-2026.github.io/workshop-sigir-ap-2026/)
(SIGIR-AP, Singapore, 13 December 2026).

Proof-search systems built on language models decide which attempts to try,
keep and repair using only the text the model writes and Lean's verdict. The
model's internal numbers (the probability of each token, its hidden states,
its attention) never enter the search. This project opens them up for two open Lean
provers, Goedel-Prover-V2-8B and DeepSeek-Prover-V2-7B, on miniF2F, ProofNet#
and Lean Workbook, and ask what they reveal at each decision of a search. In
short: they say a lot about how hard a theorem is and where a proof breaks,
and almost nothing about whether a finished proof is correct.

[Slides](https://jun2028.github.io/talks/trust-search-2026/) ·
[Slide sources](talk/slides/README.md) ·
[Ten certified false benchmark statements](talk/refutations.md) ·
[All records](experiments/README.md)

## Findings

A Lean prover's internals know how hard a theorem is and where a proof broke, but not whether a
finished proof is right (Goedel-Prover-V2-8B, miniF2F test).

![Findings](docs/findings.png)

Sources: [051](experiments/051-test-confirmation/README.md), [389](experiments/389-rejection-cases/README.md),
[365](experiments/365-body-confidence/README.md). DeepSeek-Prover-V2-7B: 93%, 75%, 55%.

Percentages are the share of pairs a score ranks the right way round (a random
order gets 50%). Each number links to the record it comes from; test-bank
results were read once, after the analysis was fixed on development banks.

**Before writing: will the theorem be solved?**
- The hidden state at the end of the prompt ranks never-solved below solvable theorems in 92% of pairs (Goedel) and 93% (DeepSeek) ([Goedel](experiments/051-test-confirmation/README.md), [DeepSeek](experiments/107-deepseek-test/README.md)).
- Goedel's base model Qwen3-8B, before any proof training, reads Goedel's outcomes about as well: 91% against 92%. The signal is problem difficulty, not acquired self-knowledge ([record](experiments/051-test-confirmation/README.md), [development](experiments/086-base-control/README.md)).

**After writing: which attempt is correct?**
- Within a theorem, the prover's token probabilities rank passing above failing attempts in 46-54% of pairs, no better than proof length (57%) ([synthesis](experiments/338-signals-synthesis/README.md#attempt), [length](experiments/365-body-confidence/README.md)).
- Goedel's token probabilities on 35,749 proofs written by GPT-5.4 Mini and DeepSeek V4 Flash do no better: 46-53% ([record](experiments/403-api-proof-rescoring/README.md)).
- The other attempts do better: the attempt most similar to the rest (5-word overlap) ranks right in 62-67% of pairs. Keeping only that attempt solves 67 of 94 theorems against 57.0 for a random pick with DeepSeek (+10.7 points, confirmed) and 80 of 121 against 73.5 with Goedel (+5.3 points, interval includes 0) ([record](experiments/340-sealed-attempt-shape/README.md)).

**At the rejected line: where did the proof break?**
- Each token is about 17% less likely than on accepted lines with the same tactic in the same proof ([record](experiments/390-own-lines/README.md)).
- The deepest-layer hidden state changes 8-15% more across the line than across the matching line of a passing attempt; against the same tactic accepted earlier in the same proof, the difference vanishes ([record](experiments/386-failure-map/README.md), [same proof](experiments/398-internals-cells/README.md)).
- Against passing attempts, attention moves 0.8-2.3 percentage points toward the prompt before the theorem; against earlier accepted lines of the same attempt it moves 0.6 points away ([record](experiments/386b-failure-attention/README.md), [same attempt](experiments/398-internals-cells/README.md)).

**Next move: where should the next attempt go?**
- Continuing a rejected attempt from the line before the error solves 36 of 200 such attempts; fresh attempts solve 79 (the continuations used 36% of the fresh attempts' tokens) ([record](experiments/400-prefix-resample/README.md)).
- Showing Lean's error message raises a one-shot rewrite from 23 to 50 of 826 passing, still below the about 86 a fresh attempt is forecast to pass ([record](experiments/319-rloop/README.md)).
- Steering extra attempts by token likelihood adds 1.3 points and choosing which failed proof to repair adds 1.1, neither significant ([record](experiments/402-search-decision/README.md)).
- The exception: asking the prover to prove the statement's negation certifies 10 of 60 ProofNet# statements an external audit found mis-formalised, and 0 of 60 hard true ones ([record](experiments/323-negation/README.md), [certificates](talk/refutations.md)). It beats more proof attempts once more than about 5% of unproved statements are false ([record](experiments/397-disproof-price/README.md)).

## Setup

| Benchmark | Test theorems | Attempts each | Solved by Goedel | Solved by DeepSeek |
| --- | ---: | ---: | ---: | ---: |
| miniF2F (high-school competitions) | 244 | 16 | 82% | 73% |
| ProofNet# (undergraduate textbooks) | 156 | 16 | 19% | - |
| Lean Workbook (competition-style) | 448 | 8 | 32% | - |

Solved means at least one attempt passes Lean. Lean 4 `v4.9.0`, Mathlib
`f0957a7`.

## Repository layout

| Path | Contents |
| --- | --- |
| [`talk/`](talk/README.md) | The talk: slide deck with the record behind each slide, and the ten Lean disproof certificates with their check script. |
| [`experiments/`](experiments/README.md) | One folder per experiment: plan, result summary and small JSON/CSV outputs, indexed by decision. |
| [`leansignal/`](leansignal/) | The Python package: `harness/` (generation and Lean checking), `features/` (model forward passes), `analysis/` (CPU analyses of saved outputs), `studies/` (studies that generate or verify new attempts). See [docs/code-structure.md](docs/code-structure.md). |
| [`docs/`](docs/) | [Code structure](docs/code-structure.md), [related work](docs/related-work.md), and the figure above ([`findings_figure.py`](docs/findings_figure.py) redraws it from the records). |
| [`tests/`](tests/) | Structure, release and contract checks. |

## Reproduce

Python 3.10 or later.

**Check the released artefacts (CPU, no data needed):**

```sh
pip install -e .
bash tests/run.sh # structure, release and contract checks
python3 talk/refutations.py --check # the ten certificates match their index
```

Each `.lean` file in [`talk/refutations/`](talk/refutations/) compiles on
its own with `import Mathlib` under Lean `v4.9.0` and Mathlib `f0957a7`.

**Re-run analyses and studies.** Generated attempts, extracted features and
model weights are not in the repository. Code expects them under
three folders at the repository root, which can be symlinks: `data/` (attempt
banks and features), `work/` (per-study working folders) and `models/` (model
weights, e.g. `models/Goedel-LM__Goedel-Prover-V2-8B`). A record's README and
PLAN describe the inputs it read and how it was run. Modules run as
`python3 -m leansignal.<layer>.<module> ...` from the repository root.

GPU work needs the optional dependencies (`pip install -e ".[gpu]"`: torch,
transformers, vLLM). Lean checks read:

- `LEANSIGNAL_LEAN_BIN`: the `lean` binary (default: `lean` on `PATH`, else `~/.elan/toolchains/leanprover--lean4---v4.9.0/bin/lean`).
- `LEANSIGNAL_LEAN_PROJECT`: a built Lake project with Mathlib `.olean` files.
- `LEANSIGNAL_LEAN_SLOT_DIR`: folder for host-wide Lean concurrency locks (default `/var/tmp/leansignal-lean-slots`).
- `LEANSIGNAL_LEAN_ARCHIVE`: optional tar of prebuilt Mathlib `.olean` files for `leansignal.harness.lean stage`.

## Citation

```bibtex
@misc{leansignal2026,
  title = {What the Output Leaves Out: Looking Inside Lean Provers},
  author = {Zhai, Jun},
  howpublished = {Presentation at TRUST-Search 2026, SIGIR-AP},
  year = {2026},
  url = {https://github.com/Jun2028/LeanSignal}
}
```

## Licence

[MIT](LICENSE).
