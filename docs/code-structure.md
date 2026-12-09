# Structure

A map of the `leansignal` package and the architectural boundaries enforced by `tests/test_structure.py`.

## `leansignal/`: one package, four layers

Each runnable module runs as `python3 -m leansignal.<layer>.<module> <phase> ...`
from the repository root.

| Folder | What it is | May import |
| --- | --- | --- |
| `harness/` | Execution boundary: `engine` (single vLLM generation wrapper with prefix caching disabled), `lean` (slotted Lean 4 launcher with silence and wall-clock watchdogs), `submit` + `study.pbs` (cluster job helpers), `rollouts` (bank build, generate, verify, summary), and `lean_workbook`. | `harness` |
| `analysis/` | CPU analyses of saved outputs: re-pricing, internal signals, allocation, dissociation, lemma extraction (`lemma_bank`). | `harness`, `analysis`; never `harness.engine`, `harness.lean`, or `harness.submit` |
| `features/` | Model forward passes over saved banks and engine timing (GPU jobs). | `harness`, `analysis`, `features` |
| `studies/` | Studies that generate or verify new material through the harness: negation and resample runs, plan and loop revisions, diagnosis, lemma labels, splicing, sketches, re-formalisation; their Lean harness files (`*.lean`) sit beside them. | everything above |

Enforced by `tests/test_structure.py`:

- **Layered imports (`test_layers`):** analyses never import GPU/Lean/scheduler machinery directly.
- **Slotted Lean execution (`test_lean_only_through_harness`, `test_lean_limits_are_required`):** Lean only starts via `leansignal.harness.lean.run_lean`, which requires explicit `silence` and `wall` keyword-only limits.
- **Unpreempted vLLM engine (`test_engine_only_through_harness`):** vLLM engines are built only via `leansignal.harness.engine.generation_engine` with `enable_prefix_caching=False`.

## Other folders

- `tests/`: `tests/run.sh` runs the structure, release, feature-contract, and self-test registry checks. `tests/test_self_tests.py` also provides full module-level self-tests (`SELF_TESTS`).
- `talk/`: the TRUST-Search 2026 [slide deck](../talk/slides/index.html) and the 10 verified counterexample certificates ([talk/refutations.md](../talk/refutations.md), `talk/refutations/`, `talk/refutations.py`).
- `experiments/<N>-<slug>/`: per-experiment records (plan, README summary, small JSON/CSV outputs). Historical records cite the exact git commit they were run on; the final synthesis across the signal studies lives in [experiments/338-signals-synthesis/README.md](../experiments/338-signals-synthesis/README.md).

Release note: the SHA-256 hashes stored in `freeze.json` files and records refer to the pre-release originals; paths, host names and scheduler job ids were redacted for this release, so a redacted file no longer matches its stored hash. Commit ids cited in the records refer to the private development history and are not in this repository.
