#!/usr/bin/env python3
"""386: one causal prefill per saved attempt for the hidden-state map around Lean's failure.

The map's fifth signal is the hidden-state shift. For an attempt whose target line is `T` in the
raw Lean block, the shift at line index `k` is `||h(b_{T+k}) - h(b_{T+k-1})||_2` at four
quarter-depth layers, where `b_j` is the last generated token before line `j` (the state in which
the model chooses it). The first generated token and the union of the boundaries needed for
`T-3 .. T+2` are captured in **one** causal pass per unique attempt; a passing attempt that plants
at several positions stores the union of its targets. The secondary `hs_from_first` is the same
state minus the first generated token's state.

The population and geometry come from `pairs.json` written by
`leansignal.analysis.failure_map`; the token arrays are not read here. The pass is resumable:
one index row per attempt, and an attempt is skipped only when every required position is already
stored. No generation, no Lean call, no attention (item 2 owns attention).

Commands:
  extract  --data D --features F --model M --deepseek-model M --device cuda --max-seconds S
  coverage --data D --features F
  self-test
"""
import argparse
import collections
import json
import os
from pathlib import Path
import time

import numpy as np

from leansignal.analysis.failure_map import (BANKS, LAYERS, family_of, key,
                                             required_positions, state_index)
from leansignal.harness.rollouts import read_jsonl, write_new

LINE_BEFORE, LINE_AFTER = 3, 2   # extra boundary before T for the shift at T-2


def prefill_at(model, prompt_ids, output_ids, positions):
    """Hidden states [len(positions), L, H] at absolute sequence positions, one causal pass.

    Copied from the post-fix `leansignal/features/error_states.py` on `exp/361-length-control`
    (the corrected 361 extractor), which stores every target per sample; this module keeps its
    own freeze and stores the whole line grid around a target.
    """
    import torch
    device = next(model.parameters()).device
    ids = torch.tensor([list(prompt_ids) + list(output_ids)], device=device)
    positions = [int(p) for p in positions]
    if min(positions) < 0 or max(positions) >= ids.shape[1]:
        raise ValueError('position out of range')
    index = torch.tensor(positions, device=device)
    blocks = model.model.layers
    n_layers = len(blocks)
    layers = [((n_layers * q + 2) // 4) for q in (1, 2, 3, 4)]
    captured, hooks = {}, []
    for layer in layers:
        def hook(_module, _inputs, output, layer=layer):
            h = output[0] if isinstance(output, tuple) else output
            captured[layer] = h[0].index_select(0, index).float().cpu()
        hooks.append(blocks[layer - 1].register_forward_hook(hook))
    try:
        with torch.inference_mode():
            model.model(input_ids=ids, use_cache=False)
    finally:
        for h in hooks:
            h.remove()
    return torch.stack([captured[layer] for layer in layers], dim=1).numpy(), layers


def plan_work(spec):
    """{(family, bank, name, sample): sorted output-relative boundary positions}."""
    need = collections.defaultdict(set)
    for bank, v in spec['banks'].items():
        for f in v['failures']:
            for name, sample, line in (
                    [(f['name'], f['sample'], f['line'])] +
                    [(f['name'], s['sample'], s['line']) for s in f['sibs']]):
                grid = v['lines'][key(name, sample)]
                for j in range(max(0, line - LINE_BEFORE), min(len(grid), line + LINE_AFTER + 1)):
                    need[(family_of(bank), bank, name, str(sample))].add(int(grid[j][0]))
    return {k: sorted(v) for k, v in need.items()}


def load_done(features):
    done = {}
    for fam in ('goedel', 'deepseek'):
        for r in read_jsonl(Path(features) / fam / 'index.jsonl'):
            done[(r['bank'], r['name'], str(r['sample']))] = set(int(x) for x in r['pos'])
    return done


def phase_coverage(args):
    spec = json.loads((Path(args.data) / 'pairs.json').read_text())
    need = required_positions(spec)
    have = state_index(args.features)
    missing_samples, missing_positions = [], 0
    for (bank, name, sample), pos in sorted(need.items()):
        r = have.get((bank, name, sample))
        if r is None:
            missing_samples.append('%s/%s/%s' % (bank, name, sample))
            missing_positions += len(pos)
            continue
        gap = pos - set(int(x) for x in r.get('pos', []))
        if gap:
            missing_samples.append('%s/%s/%s' % (bank, name, sample))
            missing_positions += len(gap)
    print(json.dumps(dict(need_samples=len(need), missing_samples=len(missing_samples),
                          missing_positions=missing_positions,
                          first_missing=missing_samples[:5]), indent=1))


def phase_extract(args):
    import torch
    from transformers import AutoTokenizer
    from leansignal.features.prefill_features import chat_prompt_ids, load_model

    spec = json.loads((Path(args.data) / 'pairs.json').read_text())
    out = Path(args.features)
    work = plan_work(spec)
    done = load_done(out)
    items = [k for k in sorted(work)
             if not set(work[k]).issubset(done.get((k[1], k[2], k[3]), set()))]
    print('To extract: %d attempts (%d already done)' % (len(items), len(work) - len(items)),
          flush=True)
    if not items:
        return
    for fam in ('goedel', 'deepseek'):
        fam_items = [k for k in items if k[0] == fam]
        if not fam_items:
            continue
        model_dir = Path(args.model if fam == 'goedel' else args.deepseek_model)
        tokenizer = AutoTokenizer.from_pretrained(str(model_dir), local_files_only=True)
        model = load_model(model_dir, args.device, args.attn)
        prompt_cache, gen_cache = {}, {}
        started, samples, tokens = time.monotonic(), 0, 0
        (out / fam).mkdir(parents=True, exist_ok=True)
        index_path = out / fam / 'index.jsonl'
        with open(index_path, 'a') as index:
            for i, (_fam, bank, name, sample) in enumerate(fam_items, 1):
                cfg = BANKS[bank]
                run, split = Path(cfg['run']), cfg['split']
                pk = (bank, name)
                if pk not in prompt_cache:
                    names = {t['name']: t for t in
                             json.loads((run / 'bank.json').read_text())['theorems']}
                    prompt_cache[pk] = list(chat_prompt_ids(tokenizer, names[name]['prompt']))
                if pk not in gen_cache:
                    gen_cache[pk] = {str(r['sample']): r for r in
                                     read_jsonl(run / 'gen' / split / (name + '.jsonl'))}
                g = gen_cache[pk].get(sample)
                if g is None:
                    raise SystemExit('no generation row for %s/%s/%s' % (bank, name, sample))
                p_ids = prompt_cache[pk]
                pt, n = spec['banks'][bank]['sizes'][key(name, sample)]
                if len(p_ids) != int(pt):
                    raise SystemExit('prompt length mismatch for %s/%s: %d vs %d' % (
                        name, sample, len(p_ids), pt))
                if len(g['token_ids']) != int(n):
                    raise SystemExit('output length mismatch for %s/%s' % (name, sample))
                targets = work[(_fam, bank, name, sample)]
                positions = [len(p_ids)] + [len(p_ids) + b for b in targets]
                h, layers = prefill_at(model, p_ids, g['token_ids'], positions)
                if [int(x) for x in layers] != list(LAYERS[fam]):
                    raise SystemExit('layer set %s differs from the declared %s' % (
                        layers, LAYERS[fam]))
                path = out / fam / ('%s.%s.%s.npz' % (bank, name, sample))
                tmp = path.with_name(path.name + '.tmp.npz')
                np.savez(tmp, h=h.astype(np.float32), pos=np.asarray(positions[1:]),
                         bounds=np.asarray([x[0] for x in spec['banks'][bank]['lines'][
                             key(name, sample)]], dtype=np.int64),
                         layers=np.asarray(layers), prompt_tokens=len(p_ids),
                         output_tokens=int(n))
                os.replace(tmp, path)
                row = dict(bank=bank, name=name, sample=sample, pos=positions[1:],
                           file=path.name, bytes=path.stat().st_size, prompt_tokens=len(p_ids),
                           output_tokens=int(n), layers=[int(x) for x in layers])
                index.write(json.dumps(row) + '\n')
                index.flush()
                samples += 1
                tokens += len(p_ids) + int(n)
                if i % 50 == 0:
                    print('%s %d/%d  %.0fs  %.0f tok/s' % (
                        fam, i, len(fam_items), time.monotonic() - started,
                        tokens / max(1e-9, time.monotonic() - started)), flush=True)
                if time.monotonic() - started > args.max_seconds:
                    print('wall limit reached; the pass resumes next job', flush=True)
                    break
        del model
        if args.device != 'cpu':
            torch.cuda.empty_cache()
        record = dict(samples=samples, tokens=tokens, wall_seconds=time.monotonic() - started,
                      device=args.device, attn=args.attn, job=os.environ.get('PBS_JOBID'),
                      host=os.uname().nodename)
        if args.device != 'cpu':
            record['gpu'] = torch.cuda.get_device_name(0)
        write_new(out / ('extract-%d.json' % time.time_ns()), record)
        print(json.dumps(record), flush=True)


def self_test(args=None):
    import torch
    from leansignal.features.prefill_features import FEATURES, prefill, tiny_model
    torch.manual_seed(1)
    model = tiny_model()
    V = model.config.vocab_size
    prompt = torch.randint(0, V, (7,)).tolist()
    out = torch.randint(0, V, (41,)).tolist()
    h, layers = prefill_at(model, prompt, out, [len(prompt), len(prompt) + 10, len(prompt) + 40])
    assert h.shape == (3, 4, 32) and len(layers) == 4, h.shape
    saved = FEATURES['prefixes']
    FEATURES['prefixes'] = [1, 11, 41]
    try:
        _, _, ref = prefill(model, prompt, out, chunk=10 ** 6)
    finally:
        FEATURES['prefixes'] = saved
    assert np.allclose(h, ref[1:4], atol=1e-4), np.abs(h - ref[1:4]).max()
    # planning: a target line's grid takes T-3..T+2, clipped to the proof
    spec = dict(banks={'b': dict(
        failures=[dict(name='t', sample='0', line=2,
                       sibs=[dict(sample='1', line=0)])],
        lines={'t#0': [[i, i + 1, i + 2] for i in range(10)],
               't#1': [[i, i + 1, i + 2] for i in range(10)]})})
    work = plan_work(spec)
    assert work[('goedel', 'b', 't', '0')] == [0, 1, 2, 3, 4], work
    assert work[('goedel', 'b', 't', '1')] == [0, 1, 2], work
    # one sample playing both roles stores the union
    spec['banks']['b']['failures'][0]['sibs'][0]['line'] = 9
    work = plan_work(spec)
    assert work[('goedel', 'b', 't', '0')] == [0, 1, 2, 3, 4]
    assert work[('goedel', 'b', 't', '1')] == [6, 7, 8, 9]
    print('failure_state_shift self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='phase', required=True)
    q = sub.add_parser('extract')
    q.add_argument('--data', type=Path, required=True)
    q.add_argument('--features', type=Path, required=True)
    q.add_argument('--model', type=Path, required=True)
    q.add_argument('--deepseek-model', type=Path, required=True)
    q.add_argument('--device', default='cuda')
    q.add_argument('--attn', default='sdpa')
    q.add_argument('--max-seconds', type=float, default=6600.0)
    q.set_defaults(fn=phase_extract)
    q = sub.add_parser('coverage')
    q.add_argument('--data', type=Path, required=True)
    q.add_argument('--features', type=Path, required=True)
    q.set_defaults(fn=phase_coverage)
    sub.add_parser('self-test').set_defaults(fn=self_test)
    a = p.parse_args()
    a.fn(a)


if __name__ == '__main__':
    main()
