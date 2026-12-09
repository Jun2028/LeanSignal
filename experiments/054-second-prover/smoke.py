#!/usr/bin/env python3
"""CPU smoke test for the second prover: chat rendering, prompt lengths, special tokens, RoPE.

usage: smoke.py <tokenizer dir> <bank.json> <out.json> [--rope]
Reads only bank statements and prompts (no outcome). With --rope, compares vLLM's YaRN
cos/sin cache with transformers' for the model config (no weights)."""
import hashlib
import json
from pathlib import Path
import statistics
import sys

tok_dir, bank_path, out_path = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
from transformers import AutoTokenizer, AutoConfig
import transformers
tok = AutoTokenizer.from_pretrained(str(tok_dir), local_files_only=True)
theorems = [t for t in json.loads(bank_path.read_text())['theorems'] if t['split'] == 'valid']
lengths, first = [], None
for t in theorems:
    ids = tok.apply_chat_template([{'role': 'user', 'content': t['prompt']}], tokenize=True, add_generation_prompt=True)
    lengths.append(len(ids))
    if first is None:
        first = dict(name=t['name'], ids_head=ids[:6], ids_tail=ids[-6:],
                     text=tok.decode(ids, skip_special_tokens=False))
special = {s: tok.convert_tokens_to_ids(s) for s in ['<｜User｜>', '<｜Assistant｜>', '<｜begin▁of▁sentence｜>',
                                                    '<｜end▁of▁sentence｜>']}
single = {s: len(tok.encode(s, add_special_tokens=False)) for s in special}
out = dict(transformers=transformers.__version__, tokenizer_dir=str(tok_dir),
           bank_sha256=hashlib.sha256(bank_path.read_bytes()).hexdigest(), valid_theorems=len(theorems),
           prompt_tokens=dict(min=min(lengths), median=statistics.median(lengths), max=max(lengths),
                              mean=statistics.mean(lengths)),
           special_token_ids=special, special_token_pieces=single, eos_token_id=tok.eos_token_id,
           bos_token_id=tok.bos_token_id, example=first)
if '--rope' in sys.argv:
    import torch
    from transformers.modeling_rope_utils import ROPE_INIT_FUNCTIONS
    from vllm.model_executor.layers.rotary_embedding import get_rope
    cfg = AutoConfig.from_pretrained(str(tok_dir), local_files_only=True)
    inv_freq, scale = ROPE_INIT_FUNCTIONS['yarn'](cfg, 'cpu')
    pos = torch.tensor([0, 1, 4095, 4096, 16384, 32767, 40959], dtype=torch.float32)
    hf = torch.outer(pos, inv_freq)
    hf_cos, hf_sin = hf.cos() * scale, hf.sin() * scale
    rope = get_rope(cfg.head_dim, rotary_dim=cfg.head_dim, max_position=cfg.max_position_embeddings,
                    base=cfg.rope_theta, is_neox_style=True, rope_scaling=cfg.rope_scaling, dtype=torch.float32)
    cache = rope.cos_sin_cache[pos.long()]
    half = cfg.head_dim // 2
    out['rope'] = dict(vllm_class=type(rope).__name__, hf_attention_factor=float(scale),
                       max_abs_cos_diff=float((cache[:, :half] - hf_cos).abs().max()),
                       max_abs_sin_diff=float((cache[:, half:] - hf_sin).abs().max()),
                       rope_scaling=cfg.rope_scaling)
Path(out_path).write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n')
print(json.dumps({k: v for k, v in out.items() if k != 'example'}, indent=1, ensure_ascii=False))
