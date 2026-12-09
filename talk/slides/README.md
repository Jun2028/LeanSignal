# Slides

[index.html](index.html) is the deck for the TRUST-Search 2026 talk: one self-contained HTML file
with no external requests. Open it in a browser; the arrow keys or the mouse wheel move between
slides and `f` toggles full screen.

Goedel = Goedel-Prover-V2-8B, DeepSeek = DeepSeek-Prover-V2-7B. Each number on a slide comes from
the records below.

| Slide | Content | Records |
| --- | --- | --- |
| 1 | Title | |
| 2 | Proof search as four decisions; benchmarks, solve rates | [051](../../experiments/051-test-confirmation/README.md), [107](../../experiments/107-deepseek-test/README.md), [347](../../experiments/347-proofnet-shape/README.md), [130](../../experiments/130-within-reader-sealed/README.md) |
| 3 | The prompt-state score and one worked theorem | [051](../../experiments/051-test-confirmation/README.md) |
| 4 | The base model Qwen3-8B and the statement text as baselines; allocation at 10% of the budget | [051](../../experiments/051-test-confirmation/README.md), [107](../../experiments/107-deepseek-test/README.md), [086](../../experiments/086-base-control/README.md) |
| 5 | After writing: six signals ranked within a theorem; keeping the attempt most like the others | [051](../../experiments/051-test-confirmation/README.md), [107](../../experiments/107-deepseek-test/README.md), [365](../../experiments/365-body-confidence/README.md), [403](../../experiments/403-api-proof-rescoring/README.md), [340](../../experiments/340-sealed-attempt-shape/README.md) |
| 6 | Token probability at the rejected line | [386](../../experiments/386-failure-map/README.md), [389](../../experiments/389-rejection-cases/README.md), [390](../../experiments/390-own-lines/README.md) |
| 7 | Hidden-state movement across the rejected line | [386](../../experiments/386-failure-map/README.md), [398](../../experiments/398-internals-cells/README.md) |
| 8 | Attention at the rejected line | [386b](../../experiments/386b-failure-attention/README.md), [398](../../experiments/398-internals-cells/README.md) |
| 9 | Steering the next attempt against plain baselines | [400](../../experiments/400-prefix-resample/README.md), [319](../../experiments/319-rloop/README.md), [402](../../experiments/402-search-decision/README.md) |
| 10 | Even a weak prover disproves 10 mis-formalised statements | [323](../../experiments/323-negation/README.md), [197](../../experiments/197-misformalisation/README.md), [refutations](../refutations.md) |
| 11 | Summary | as above |
| 12 | Open problems | as above |
