#!/usr/bin/env python3
"""197-A1: prompt-only states for the audit-false bank, one file per theorem, resumable.

The 61 audit-false statements of the 197 bank are prompts only; this script computes the
Goedel-ProVer-V2-8B `prompt_last` state (layers 9/18/27/36) for each, exactly as
`leansignal.features.prompt_states extract` does, but writes each theorem as it finishes so a
long CPU run cannot lose work, and appends `index.jsonl` atomically.

It reads no outcome: bank.json, the theorem prompts, the model and the tokenizer only.

    python3 experiments/197-prompt-state/extract_false.py \
      --run <197 bank-20261124b> --out <states dir> \
      --model <Goedel 8B> --render-model <Goedel 8B> [--limit 1]

Written and run before any label of the prompt-state analysis was read.
"""
import argparse
import json
import os
import resource
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from leansignal.features import prefill_features as pf  # noqa: E402
from leansignal.features.prompt_states import prompt_state, sha_ids, sha_file  # noqa: E402


def read_index(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--run', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--model', type=Path, required=True)
    ap.add_argument('--render-model', type=Path, required=True)
    ap.add_argument('--device', default='cpu')
    ap.add_argument('--dtype', default='bfloat16', choices=('bfloat16', 'float32'))
    ap.add_argument('--attn', default='sdpa')
    ap.add_argument('--limit', type=int, default=0, help='smoke test: first N missing theorems only')
    ap.add_argument('--name', action='append', default=[], help='only these theorem names (repeatable)')
    a = ap.parse_args()

    started, cpu0 = time.monotonic(), time.process_time()
    a.out.mkdir(parents=True, exist_ok=True)
    state_dir = a.out / 'states'
    state_dir.mkdir(exist_ok=True)
    index_path = a.out / 'index.jsonl'
    done = {r['name'] for r in read_index(index_path)}
    bank = json.loads((a.run / 'bank.json').read_text())
    todo = [t for t in bank['theorems'] if t['name'] not in done
            and (not a.name or t['name'] in a.name)]
    if a.limit:
        todo = todo[:a.limit]
    print('%d/%d states missing; %d to do' % (len(done), len(bank['theorems']), len(todo)), flush=True)
    if not todo:
        return 0

    from transformers import AutoTokenizer
    render = AutoTokenizer.from_pretrained(str(a.render_model), local_files_only=True)
    own = AutoTokenizer.from_pretrained(str(a.model), local_files_only=True)
    config = json.loads((a.model / 'config.json').read_text())
    layers = pf.quarter_layers(config['num_hidden_layers'])
    model = pf.load_model(a.model, a.device, a.attn, a.dtype)
    import torch
    print('model loaded %.1fs; layers %s; threads %d' % (time.monotonic() - started, layers,
                                                       torch.get_num_threads()), flush=True)

    with open(index_path, 'a') as index:
        for i, t in enumerate(todo, 1):
            t0 = time.monotonic()
            ids = list(pf.chat_prompt_ids(render, t['prompt']))
            own_ids = list(pf.chat_prompt_ids(own, t['prompt']))
            if ids != own_ids:
                raise SystemExit('own template ids differ for ' + t['name'])
            hidden = prompt_state(model, ids, layers)
            name = t['name']
            npz = state_dir / (name + '.npz')
            tmp = npz.with_name(npz.name + '.tmp.npz')
            np.savez(tmp, hidden=hidden.astype(np.float32), layers=np.array(layers),
                     name=np.array(name), split=np.array(t['split']),
                     prompt_tokens=np.array(len(ids)), prompt_ids_sha256=np.array(sha_ids(ids)))
            os.replace(tmp, npz)
            row = dict(name=name, split=t['split'], file=str(npz.relative_to(a.out)),
                       prompt_tokens=len(ids), prompt_ids_sha256=sha_ids(ids),
                       layers=layers, seconds=time.monotonic() - t0)
            index.write(json.dumps(row) + '\n')
            index.flush()
            os.fsync(index.fileno())
            print('%d/%d %s %.1fs' % (i, len(todo), name, time.monotonic() - t0), flush=True)

    meta = dict(script='experiments/197-prompt-state/extract_false.py', run=str(a.run),
                bank_sha256=sha_file(a.run / 'bank.json'), model=str(a.model),
                render_model=str(a.render_model), device=a.device, dtype=a.dtype, attn=a.attn,
                layers=layers, theorems=len(read_index(index_path)),
                compute=dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                             cpu_seconds=time.process_time() - cpu0, threads=torch.get_num_threads(),
                             peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                             gpu_seconds=0, api_calls=0, lean_processes=0, tokens_generated=0),
                versions=dict(torch=torch.__version__,
                              transformers=__import__('transformers').__version__))
    (a.out / 'extract-meta.json').write_text(json.dumps(meta, indent=1) + '\n')
    print(json.dumps(meta['compute'], indent=1), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
