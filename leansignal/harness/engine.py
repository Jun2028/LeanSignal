"""The one way to build a vLLM generation engine; import this inside the GPU job only.

`generation_engine` never shares cached prompt blocks and refuses a KV cache that could preempt a
sequence: with prefix caching and RECOMPUTE preemption, vLLM 0.8.5 V0 corrupted whole theorems'
samples (experiments/005-valid-bank). tests/test_structure.py fails when code elsewhere builds `LLM`.
"""
import os


def patch_uuid_lookup(cuda):
    """vLLM 0.8.5's NVML device lookup ignores a CUDA mask of GPU UUIDs, which PBS sets; map them itself.

    Adapted from ConfEvolve c6332952/scripts/research/launch_vllm.py.
    """
    original = cuda.device_id_to_physical_device_id

    def physical_device(device_id):
        visible = os.environ.get('CUDA_VISIBLE_DEVICES', '').split(',')
        if device_id >= len(visible) or not visible[device_id].startswith('GPU-'):
            return original(device_id)
        uuid = visible[device_id]
        cuda.pynvml.nvmlInit()
        try:
            handle = cuda.pynvml.nvmlDeviceGetHandleByUUID(uuid)
            actual = cuda.pynvml.nvmlDeviceGetUUID(handle)
            if isinstance(actual, bytes):
                actual = actual.decode()
            if actual.lower() != uuid.lower():
                raise RuntimeError('NVML resolved a GPU outside the allocation')
            return cuda.pynvml.nvmlDeviceGetIndex(handle)
        finally:
            cuda.pynvml.nvmlShutdown()
    cuda.device_id_to_physical_device_id = physical_device


def generation_engine(model, max_model_len, max_num_seqs, gpu_memory_utilization=0.92):
    """A bf16 single-GPU engine (seed 0, the model's own generation config is ignored) that fits
    max_num_seqs sequences of max_model_len tokens in its KV cache, so nothing is ever preempted."""
    from vllm import LLM
    import vllm.platforms.cuda as cuda
    patch_uuid_lookup(cuda)
    engine = LLM(model=str(model), tokenizer=str(model), dtype='bfloat16', tensor_parallel_size=1,
                 gpu_memory_utilization=gpu_memory_utilization, max_model_len=max_model_len,
                 max_num_seqs=max_num_seqs, enable_prefix_caching=False, trust_remote_code=False,
                 disable_log_stats=True, generation_config='vllm', seed=0)
    cfg = engine.llm_engine.cache_config
    cache_tokens = cfg.num_gpu_blocks * cfg.block_size
    if max_num_seqs * max_model_len > cache_tokens:
        raise ValueError('KV cache holds %d tokens; %d sequences of %d could be preempted'
                         % (cache_tokens, max_num_seqs, max_model_len))
    return engine
