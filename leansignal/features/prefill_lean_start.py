#!/usr/bin/env python3
"""Teacher-forced features as prefill_features.py (prefill-v1), plus the state where the first Lean block starts.

Everything prefill-v1 stores is stored unchanged (same token arrays, layers, prefixes, prompt_last and end);
one hidden-state position is added:

  lean_start  the state after the output's first '```lean4' marker has been read: output prefix k = the
              number of tokens up to and including the token that completes the marker (early_abort's
              lean_at, so the text features at this prefix use the same k). Absent when there is no marker.

Phases:
  extract   (GPU) one .npz per sample and an index row, resumable, as prefill_features.py extract
  self-test (CPU) tiny random-weight Qwen3: positions equal prefill_features.prefill's; lean_start is causal

The feature definition (FEATURES) is frozen; change it only with a new version string and output directory.
"""
import argparse
import json
from pathlib import Path
import time

from leansignal.features import prefill_features as pf
from leansignal.harness.rollouts import read_jsonl, sha, write_new

FEATURES = dict(pf.FEATURES, version='prefill-v1-lean-start',
                extra_positions=pf.FEATURES['extra_positions'] + ['lean_start'], lean_marker='```lean4')


def features_for(num_layers):
    layers = pf.quarter_layers(num_layers)
    return dict(FEATURES, layers=layers)


def feature_hash(features):
    return sha(json.dumps(features, sort_keys=True))


def lean_start(pieces, marker=FEATURES['lean_marker'].encode()):
    """Output-token count k whose prefix first contains the whole marker, or None (pieces: bytes per token)."""
    raw, ends, total = b''.join(pieces), [], 0
    hit = raw.find(marker)
    if hit < 0:
        return None
    need = hit + len(marker)
    for i, p in enumerate(pieces):
        total += len(p)
        if total >= need:
            return i + 1
    return None


def positions(n_prompt, n_out, k_lean):
    pos = pf.hidden_positions(n_prompt, n_out)
    if k_lean is not None and 0 < k_lean <= n_out:
        pos.append(('lean_start', n_prompt + k_lean - 1))
    return pos


def prefill(model, prompt_ids, output_ids, labelled, chunk=2048):
    """pf.prefill with an explicit list of labelled positions."""
    saved = pf.hidden_positions
    pf.hidden_positions = lambda n_prompt, n_out: labelled
    try:
        return pf.prefill(model, prompt_ids, output_ids, chunk)
    finally:
        pf.hidden_positions = saved


def extract(args):
    import numpy as np
    import torch
    from transformers import AutoTokenizer
    theorems = {t['name']: t for t in json.loads((args.run / 'bank.json').read_text())['theorems']
                if t['split'] == args.split}
    gen_dir = args.run / 'gen' / args.split
    out_dir = args.out / args.split
    out_dir.mkdir(parents=True, exist_ok=True)
    features = features_for(json.loads((Path(args.model) / 'config.json').read_text())['num_hidden_layers'])
    spec = args.out / 'features.json'
    if spec.exists():
        if json.loads(spec.read_text())['hash'] != feature_hash(features):
            raise SystemExit('Output directory holds a different feature version')
    else:
        write_new(spec, dict(hash=feature_hash(features), features=features))
    index_path = out_dir / 'index.jsonl'
    done = {(r['name'], r['sample']) for r in read_jsonl(index_path)}
    work = [(p.stem, g) for p in sorted(gen_dir.glob('*.jsonl')) if p.stem in theorems
            for g in read_jsonl(p) if (p.stem, g['sample']) not in done]
    print('To extract: %d samples (%d already done)' % (len(work), len(done)), flush=True)
    if not work:
        return
    tokenizer = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)
    decoder = pieces_fn(args.model)
    model = pf.load_model(args.model, args.device, args.attn)
    prompt_cache, started, tokens, cpu0, i = {}, time.monotonic(), 0, time.process_time(), 0
    with open(index_path, 'a') as index:
        for i, (name, g) in enumerate(work, 1):
            if name not in prompt_cache:
                prompt_cache[name] = list(pf.chat_prompt_ids(tokenizer, theorems[name]['prompt']))
            p_ids = prompt_cache[name]
            if len(p_ids) != g['prompt_tokens']:
                raise SystemExit('Prompt length mismatch for %s/%d' % (name, g['sample']))
            k = lean_start(decoder(g['token_ids']))
            labelled = positions(len(p_ids), len(g['token_ids']), k)
            t0 = time.monotonic()
            arrays, labels, hidden = prefill(model, p_ids, g['token_ids'], labelled, args.chunk)
            torch.cuda.synchronize()
            path = out_dir / ('%s.%d.npz' % (name, g['sample']))
            pf.save_npz(path, hidden=hidden, positions=np.asarray(labels), **arrays)
            index.write(json.dumps(dict(
                name=name, sample=g['sample'], prompt_tokens=len(p_ids), output_tokens=len(g['token_ids']),
                token_ids_sha256=sha(json.dumps(g['token_ids'])), positions=labels, lean_start=k,
                seconds=time.monotonic() - t0, file=path.name, bytes=path.stat().st_size,
                features=FEATURES['version'])) + '\n')
            index.flush()
            tokens += len(p_ids) + len(g['token_ids'])
            if i % 100 == 0:
                el = time.monotonic() - started
                print('done %d/%d  %.0f tok/s  %.0fs' % (i, len(work), tokens / el, el), flush=True)
            if time.monotonic() > started + args.max_seconds:
                print('Stopping before walltime; remaining samples resume next job', flush=True)
                break
    import importlib.metadata
    import os
    write_new(args.out / ('extract-%s-%d.json' % (args.split, time.time_ns())), dict(
        split=args.split, samples=i, tokens=tokens, wall_seconds=time.monotonic() - started,
        process_cpu_seconds=time.process_time() - cpu0, gpu=torch.cuda.get_device_name(0),
        peak_gpu_bytes=torch.cuda.max_memory_allocated(), job=os.environ.get('PBS_JOBID'),
        host=os.uname().nodename, features=FEATURES['version'],
        versions={p: importlib.metadata.version(p) for p in ('torch', 'transformers')}))


def pieces_fn(model_dir):
    """Token ids -> raw bytes per token, special tokens empty: early_abort's Detokenizer, as its lean_at uses."""
    from leansignal.analysis import early_abort as ea
    detok = ea.Detokenizer(Path(model_dir) / 'tokenizer.json')
    return lambda ids: [b'' if i in detok.special else detok.pieces[i] for i in ids]


def self_test():
    import numpy as np
    import torch
    assert lean_start([b'ab', b'```', b'lean', b'4\n', b'x']) == 4
    assert lean_start([b'```lean4']) == 1 and lean_start([b'no']) is None
    assert lean_start([b'```lean', b'4', b'```lean4']) == 2
    torch.manual_seed(1)
    model = pf.tiny_model()
    V = model.config.vocab_size
    saved = pf.FEATURES['prefixes']
    pf.FEATURES['prefixes'] = [3, 8, 30, 1000]
    try:
        prompt = torch.randint(0, V, (7,)).tolist()
        out = torch.randint(0, V, (41,)).tolist()
        a0, l0, h0 = pf.prefill(model, prompt, out)
        lab = positions(len(prompt), len(out), 12)
        a1, l1, h1 = prefill(model, prompt, out, lab)
        assert l1 == l0 + ['lean_start'] and np.allclose(h1[:-1], h0, atol=1e-5)
        for k in a0:
            assert np.allclose(a0[k], a1[k], atol=1e-5)
        _, l2, h2 = pf.prefill(model, prompt, out[:12])
        assert np.allclose(h1[-1], h2[l2.index('end')], atol=1e-4)
        assert pf.hidden_positions(7, 41) == lab[:-1]
    finally:
        pf.FEATURES['prefixes'] = saved
    assert positions(7, 41, None) == pf.hidden_positions(7, 41)
    assert features_for(36)['layers'] == pf.FEATURES['layers'] and features_for(36)['version'] != pf.FEATURES['version']
    print('prefill_lean_start self-test passed (feature hash %s)' % feature_hash(features_for(36))[:12])


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['extract', 'self-test'])
    p.add_argument('--run', type=Path)
    p.add_argument('--split', choices=['valid', 'test'])
    p.add_argument('--out', type=Path)
    p.add_argument('--model', type=Path)
    p.add_argument('--device', default='cuda')
    p.add_argument('--attn', default='sdpa')
    p.add_argument('--chunk', type=int, default=2048)
    p.add_argument('--max-seconds', type=float, default=1e9)
    a = p.parse_args()
    self_test() if a.phase == 'self-test' else extract(a)
