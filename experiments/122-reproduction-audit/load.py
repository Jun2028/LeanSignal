"""Independent loader for the 122 reproduction (written without reading the
analysis code). Reads raw gen/verify/feature files and writes one compact
cache per (run, split) outside Git.

usage: python3 load.py RUN SPLIT FEATURE_DIR LAYER OUT.npz
"""
import hashlib
import json
import os
import sys

import numpy as np


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def read_jsonl(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def deepconf_lowest(top20_mean_logprob, prefix=4096, window=2048):
    """Minimum over all overlapping `window`-token windows of the first
    `prefix` tokens of the mean token confidence C_i = -top20_mean_logprob."""
    c = -np.asarray(top20_mean_logprob[:prefix], dtype=np.float64)
    if len(c) < window:
        return float(c.mean())
    cs = np.concatenate([[0.0], np.cumsum(c)])
    means = (cs[window:] - cs[:-window]) / window
    return float(means.min())


def main(run, split, feat_dir, layer, out):
    bank = json.load(open(os.path.join(run, 'bank.json')))
    entries = [t for t in bank['theorems'] if t['split'] == split]
    names = [t['name'] for t in entries]
    feat_spec = json.load(open(os.path.join(os.path.dirname(feat_dir.rstrip('/')), 'features.json')))
    layers = feat_spec['features']['layers']
    li = layers.index(layer)
    index = {}
    for r in read_jsonl(os.path.join(feat_dir, 'index.jsonl')):
        index[(r['name'], r['sample'])] = r
    n = len(names)
    passed = np.zeros((n, 16), bool)
    kind = np.empty((n, 16), object)
    out_tok = np.zeros((n, 16), np.int64)
    finish = np.empty((n, 16), object)
    conf = np.full((n, 16), np.nan)
    prompt_states = []
    prefix_states = {}
    hashes = {}
    problems = []
    for i, name in enumerate(names):
        gpath = os.path.join(run, 'gen', split, name + '.jsonl')
        vpath = os.path.join(run, 'verify', split, name + '.jsonl')
        hashes['gen/' + name] = sha256_file(gpath)
        hashes['verify/' + name] = sha256_file(vpath)
        gen = {r['sample']: r for r in read_jsonl(gpath)}
        ver = {r['sample']: r for r in read_jsonl(vpath)}
        ps = []
        for s in range(16):
            g, v = gen[s], ver[s]
            passed[i, s] = v['passed'] is True
            kind[i, s] = v['kind']
            if (v['kind'] == 'verified') != passed[i, s]:
                problems.append(('kind/passed', name, s))
            out_tok[i, s] = g['output_tokens']
            finish[i, s] = g['finish_reason']
            ir = index[(name, s)]
            if ir['output_tokens'] != g['output_tokens'] or ir['prompt_tokens'] != g['prompt_tokens']:
                problems.append(('feature length mismatch', name, s))
            tid = hashlib.sha256(json.dumps(g['token_ids']).encode()).hexdigest()
            tid2 = hashlib.sha256(np.asarray(g['token_ids'], np.int64).tobytes()).hexdigest()
            tid3 = hashlib.sha256(np.asarray(g['token_ids'], np.int32).tobytes()).hexdigest()
            if ir['token_ids_sha256'] not in (tid, tid2, tid3):
                problems.append(('token hash not matched by my three guesses', name, s))
            z = np.load(os.path.join(feat_dir, ir['file']))
            pos = list(z['positions'])
            hid = z['hidden']
            ps.append(hid[pos.index('prompt_last'), li].astype(np.float64))
            if len(z['top20_mean_logprob']) != g['output_tokens']:
                problems.append(('token array length', name, s))
            conf[i, s] = deepconf_lowest(z['top20_mean_logprob'])
            if 'prefix_4096' in pos:
                prefix_states[(i, s)] = hid[pos.index('prefix_4096'), li].astype(np.float32)
            if (g['output_tokens'] > 4096) != ('prefix_4096' in pos):
                problems.append(('prefix_4096 presence vs length', name, s))
        prompt_states.append(np.mean(ps, axis=0))
    keys = sorted(prefix_states)
    np.savez_compressed(
        out, names=np.array(names), prompts=np.array([t['prompt'] for t in entries]),
        passed=passed, kind=kind.astype(str), out_tok=out_tok, finish=finish.astype(str),
        conf=conf, prompt_state=np.array(prompt_states, np.float32),
        prefix_keys=np.array(keys, np.int64).reshape(-1, 2),
        prefix_state=np.array([prefix_states[k] for k in keys], np.float32),
    )
    meta = {'run': run, 'split': split, 'features': feat_dir, 'layer': layer,
            'features_hash': feat_spec['hash'], 'bank_sha256': sha256_file(os.path.join(run, 'bank.json')),
            'index_sha256': sha256_file(os.path.join(feat_dir, 'index.jsonl')),
            'problems': problems[:50], 'n_problems': len(problems),
            'inputs_sha256_of_hashes': hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()}
    json.dump(meta, open(out + '.json', 'w'), indent=1)
    print(json.dumps({k: v for k, v in meta.items() if k != 'problems'}), meta['problems'][:5])


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5])
