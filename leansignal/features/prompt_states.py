#!/usr/bin/env python3
"""Prompt-only hidden states: the last prompt token's state for every theorem of a bank split.

Label-free: reads only the run's bank.json prompts. Each prompt is rendered with the
tokenizer of --render-model (the prover's chat template, so every model reads the identical
token ids the prover saw), run once through --model without any output tokens, and the
state of the last prompt token is kept at the model's quarter layers (as prefill-v1's
prompt_last; layer L is the output of decoder block L, the last one before the final norm).

Commands:
  extract --run R --split S --model M --render-model P --out F.npz [--device cpu --dtype bfloat16]
      writes F.npz (names, hidden [n, 4, d] float32, layers, prompt_ids_sha256) and F.json
  compare --states F.npz --features D
      cosine similarity per layer with cached prefill-v1 prompt_last states of the same model
  --self-test
      tiny random-weight Qwen3: the kept state equals the full-sequence hidden state at that position
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

from leansignal.features import prefill_features as pf


def sha_ids(ids):
    return hashlib.sha256(json.dumps(list(map(int, ids))).encode()).hexdigest()


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def prompt_state(model, ids, layers):
    """Hidden states of the last prompt token at 1-based decoder layers: array [len(layers), d] float32."""
    import torch
    device = next(model.parameters()).device
    captured, hooks = {}, []
    blocks = model.model.layers
    for layer in layers:
        def hook(_m, _i, output, layer=layer):
            h = output[0] if isinstance(output, tuple) else output
            captured[layer] = h[0, -1].float().cpu()
        hooks.append(blocks[layer - 1].register_forward_hook(hook))
    try:
        with torch.inference_mode():
            model.model(input_ids=torch.tensor([list(ids)], device=device), use_cache=False)
    finally:
        for h in hooks:
            h.remove()
    return torch.stack([captured[layer] for layer in layers]).numpy()


def extract(a):
    import numpy as np
    from transformers import AutoTokenizer
    started, cpu0 = time.monotonic(), time.process_time()
    bank = json.loads((a.run / 'bank.json').read_text())
    theorems = [t for t in bank['theorems'] if t['split'] == a.split]
    render = AutoTokenizer.from_pretrained(str(a.render_model), local_files_only=True)
    own = AutoTokenizer.from_pretrained(str(a.model), local_files_only=True)
    ids = [list(pf.chat_prompt_ids(render, t['prompt'])) for t in theorems]
    own_ids = [list(pf.chat_prompt_ids(own, t['prompt'])) for t in theorems]
    differ = sum(x != y for x, y in zip(ids, own_ids))
    config = json.loads((a.model / 'config.json').read_text())
    layers = pf.quarter_layers(config['num_hidden_layers'])
    model = pf.load_model(a.model, a.device, a.attn, a.dtype)
    hidden, seconds = [], []
    for i, x in enumerate(ids, 1):
        t0 = time.monotonic()
        hidden.append(prompt_state(model, x, layers))
        seconds.append(time.monotonic() - t0)
        if i % 25 == 0:
            print('%d/%d  %.1fs' % (i, len(ids), time.monotonic() - started), flush=True)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    tmp = a.out.with_name(a.out.name + '.tmp.npz')
    np.savez(tmp, names=np.array([t['name'] for t in theorems]), hidden=np.stack(hidden).astype(np.float32),
             layers=np.array(layers), prompt_ids_sha256=np.array([sha_ids(x) for x in ids]))
    os.replace(tmp, a.out)
    import torch
    import transformers
    record = dict(script='leansignal/features/prompt_states.py', run=str(a.run), split=a.split,
                  bank_sha256=sha_file(a.run / 'bank.json'), model=str(a.model), render_model=str(a.render_model),
                  model_revision=(a.model / 'REVISION').read_text().strip() if (a.model / 'REVISION').exists() else None,
                  theorems=len(theorems), layers=layers, prompt_tokens=sum(map(len, ids)),
                  own_template_ids_differ=differ, device=a.device, dtype=a.dtype, attn=a.attn,
                  out=str(a.out), out_sha256=sha_file(a.out),
                  compute=dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                               cpu_seconds=time.process_time() - cpu0, forward_seconds=sum(seconds),
                               threads=torch.get_num_threads(),
                               peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                               gpu_seconds=0, api_calls=0, lean_processes=0, tokens_generated=0),
                  versions=dict(torch=torch.__version__, transformers=transformers.__version__))
    a.out.with_suffix('.json').write_text(json.dumps(record, indent=1) + '\n')
    print(json.dumps(record, indent=1))


def compare(a):
    """Cosine similarity with cached prefill-v1 prompt_last states (mean over samples, as 045)."""
    import numpy as np
    z = np.load(a.states)
    names, hidden, layers = list(z['names']), z['hidden'], list(z['layers'])
    spec = json.loads((a.features.parent / 'features.json').read_text())
    flayers = spec['features']['layers']
    index = {}
    for line in open(a.features / 'index.jsonl'):
        r = json.loads(line)
        index.setdefault(r['name'], []).append(r)
    cos = {L: [] for L in layers}
    rel = {L: [] for L in layers}
    for i, n in enumerate(names):
        acc = 0
        for r in index[n]:
            f = np.load(a.features / r['file'])
            acc = acc + f['hidden'][list(f['positions']).index('prompt_last')].astype(np.float64)
        acc = acc / len(index[n])
        for j, L in enumerate(layers):
            u, v = hidden[i, j].astype(np.float64), acc[flayers.index(L)]
            cos[L].append(float(u @ v / np.linalg.norm(u) / np.linalg.norm(v)))
            rel[L].append(float(np.linalg.norm(u - v) / np.linalg.norm(v)))
    q = lambda v: dict(min=float(np.min(v)), median=float(np.median(v)), mean=float(np.mean(v)))  # noqa: E731
    out = dict(states=str(a.states), features=str(a.features), theorems=len(names),
               cosine={str(L): q(cos[L]) for L in layers}, relative_l2={str(L): q(rel[L]) for L in layers})
    print(json.dumps(out, indent=1))
    if a.out:
        a.out.write_text(json.dumps(out, indent=1) + '\n')


def self_test():
    import numpy as np
    import torch
    model = pf.tiny_model()
    n_layers = len(model.model.layers)
    layers = pf.quarter_layers(n_layers)
    ids = list(range(5, 17))
    got = prompt_state(model, ids, layers)
    with torch.inference_mode():
        hs = model.model(input_ids=torch.tensor([ids]), output_hidden_states=True, use_cache=False).hidden_states
    for j, L in enumerate(layers):
        ref = hs[L][0, -1].float().numpy() if L < n_layers else None
        if ref is not None:
            assert np.allclose(got[j], ref, atol=1e-5), L
    _, _, full = pf.prefill(model, ids, [3, 4, 5], chunk=2)
    assert np.allclose(full[0], got, atol=1e-5)
    print('self-test passed')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('command', nargs='?', choices=('extract', 'compare'))
    ap.add_argument('--run', type=Path)
    ap.add_argument('--split', default='valid')
    ap.add_argument('--model', type=Path)
    ap.add_argument('--render-model', type=Path, help='model whose tokenizer and chat template render the prompt')
    ap.add_argument('--device', default='cpu')
    ap.add_argument('--dtype', default='bfloat16', choices=('bfloat16', 'float32'))
    ap.add_argument('--attn', default='sdpa')
    ap.add_argument('--states', type=Path)
    ap.add_argument('--features', type=Path, help='compare: cached prefill-v1 split directory')
    ap.add_argument('--out', type=Path)
    a = ap.parse_args()
    if a.self_test:
        self_test()
    elif a.command == 'extract':
        extract(a)
    elif a.command == 'compare':
        compare(a)
    else:
        ap.error('a command or --self-test is required')


if __name__ == '__main__':
    sys.exit(main())
