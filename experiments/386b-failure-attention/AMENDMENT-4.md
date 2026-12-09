# 386b AMENDMENT-4: the extraction died on the image's flash-attn; module guarded, freeze re-made

**2026-11-27 06:31-06:59 SGT.** PBS `XXXXXX` finally started at 06:31 and left the queue in
**28 s with no array**: `transformers.modeling_utils` imports
`.integrations.flash_attention`, whose `is_flash_attn_2_available()` sees the GPU-cluster GPU
image's `flash_attn` (built against another torch) and the C++ import aborts
(`undefined symbol: _ZN3c105ErrorC2ENS_14SourceLocationENSt7__cxx1112basic_stringIcSt11char_traitsIcESaIcEEE`).
`prefill_features.load_model` blocks that probe with `sys.modules['flash_attn'] = None`, but
the attention module imported `transformers.modeling_utils` before `load_model` ran, so on a
CUDA host the guard came too late. The login-node smoke test (CPU) never saw it:
`is_flash_attn_2_available()` returns false without CUDA.

**Fix.** `block_flash_attn()` sets `sys.modules.setdefault('flash_attn', None)` before the
`modeling_utils` import in `phase_extract`, and before the interface test in `self_test`. The
module self-test passes in the study container. No population, plan, classifier, query set,
aggregation or analysis code changed; the extraction command is the same.

**Re-freeze.** `freeze-printed.json` is re-made over the fixed module: module
`b6eb3fb3…`, freeze `48dc41a8…` (was module `dcee2852…`, freeze `168926b5…`); the plan
`2a60904c…`, pairs `ce1d0292…` and the classifier are unchanged. No attention weight had
been read when the freeze was re-made: the failed job wrote no array and its stderr is kept
under `work/leansignal-386b-attention/jobs/extract-printed-free2/`.

**Re-run.** The extraction is resubmitted as PBS **`XXXXXX`** (free
`gpu`, 5.5 h, same arguments) and the finish chain is re-armed on it. The paid queue is not
used. Compute: the failed job used 28 s wall and 0 GPU-hours (the free queue).
