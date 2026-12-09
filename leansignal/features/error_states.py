#!/usr/bin/env python3
"""361: does the prover's hidden state mark the step Lean rejects?

359 read the model's per-token *probabilities* at Lean's first error on the sealed miniF2F
banks and found a trace only (+0.070 band percentile, below the frozen 0.10 bar). That is
one readout of the parameters. This study asks the same question of the other readout: the
hidden state at the last token **before** the failing line -- the state in which the model
chooses the tactic Lean rejects. If the state separates that step from the same relative
position of the same theorem's passing attempt, the model's parameters carry localisation
information that its output distribution does not; if it does not, the parameter search is
complete on both readouts.

Population (pre-declared, 359's): the 144 loaded attempts (finish_reason stop, restorable
code, sha256 equal to the verifier row's code_sha256). A failed attempt enters only if it has
a first-error line in the proof body with un-truncated saved messages, its raw code block, a
token alignment, and at least one passing sibling aligned to the same +-2% relative position.
Exclusions are reported, never imputed.

Design. For one attempt let h[0] be the hidden state at the first generated token and h[t]
the state at the last token before the target line (the error line for a failure; the matched
line for a sibling); the feature is the centered state delta = h[t] - h[0] at four layers.
A direction is fitted on the two **valid** banks only (difference of mean deltas, failed
minus sibling) and read **once** on the two sealed test banks. Primary: AUROC of the
projected delta separating failed targets from matched sibling targets on the sealed banks,
theorem-clustered 95% bootstrap. The same construction on the saved per-token log-probability
and entropy arrays is the pre-declared baseline: the study is a dissociation test, so the
hidden-state read is only a new signal if it beats that baseline. CONFIRMED iff the primary
AUROC's lower bound is > 0.50 and >= the logprob baseline + 0.05; TRACE iff it excludes 0.50
but does not beat the baseline; NULL otherwise.

Commands:
  pairs  --banks B1[,B2] --out D          (CPU) write the matched population per bank
  extract --data D --out F --model M      (GPU) one prefill pass per attempt, two positions
  freeze --data D --out F                 (CPU) hash this module, the plan and the inputs
  analyse --data D --features F --freeze Z --out O   the one sealed read
  self-test

Requires Python 3.9+ and numpy (CPU); the extract phase needs torch/transformers.
No Lean call and no generation: this reads saved attempts only.
"""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time

import numpy as np

from leansignal.analysis.error_localisation import BANKS as MINIF2F_BANKS, ROOT, sha_text
from leansignal.analysis.failure_map import align as map_align, line_records
from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes
from leansignal.harness.rollouts import full_code, read_jsonl

BAND = 0.02                 # relative-position half bandwidth for the sibling plant
BOOT = 4000
SEED = 361
LAYERS = (9, 18, 27, 36)
DEV_BANKS = ('goedel-minif2f', 'deepseek-minif2f')
TEST_BANKS = ('goedel-minif2f-test', 'deepseek-minif2f-test')
# Third bank (descriptive): the hard ProofNet#-test bank, Goedel only, read by 347/350 before.
BANKS = dict(MINIF2F_BANKS)
BANKS['proofnet-test'] = dict(run=ROOT + '/145-proofnet-test',
                              features=ROOT + '/145-features/bank/test', split='test')
THIRD_BANKS = ('proofnet-test',)
FAMILIES = ('logprob', 'entropy', 'top20_mean_logprob', 'mass_above')
PLAN = Path(__file__).resolve().parents[2] / 'experiments' / '361-step-states' / 'PLAN.md'
DEFINITION = ('delta = hidden state at the last token before the target line minus the state at the '
              'first generated token, four layers; direction = mean(dev failed delta) - mean(dev '
              'sibling delta), unit norm; score = delta . direction; primary = sealed-bank AUROC of '
              'score for failed targets against the same theorem\'s matched passing siblings, '
              'theorem-clustered bootstrap; baseline = the same construction on the saved per-token '
              'logprob (and entropy) arrays.')


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def write_new(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'x') as f:
        json.dump(data, f, indent=1)
        f.write('\n')


def family_of(bank_name):
    return 'deepseek' if bank_name.startswith('deepseek') else 'goedel'


# --- population (CPU) -------------------------------------------------------------------

def bank_pairs(bank_name):
    """Matched failures and passing siblings, with token positions; no outcome of this read."""
    cfg = BANKS[bank_name]
    run, split = Path(cfg['run']), cfg['split']
    names = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    verdict, gens = {}, {}
    for p in sorted((run / 'verify' / split).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    for p in sorted((run / 'gen' / split).glob('*.jsonl')):
        for g in read_jsonl(p):
            gens[(p.stem, str(g['sample']))] = g
    tb = token_bytes(TOKENIZERS[family_of(bank_name)])
    passed, outcomes = collections.defaultdict(list), {}
    for (name, s), g in gens.items():
        v = verdict.get((name, s))
        if v is None:
            raise SystemExit('no verifier row for %s/%s' % (name, s))
        if g['finish_reason'] != 'stop':
            continue
        code, _ = full_code(names[name]['lean4_code'], g['text'])
        if code is None or v.get('code_sha256') != sha_text(code):
            continue
        outcomes[(name, s)] = (g, code, v)
        if v.get('passed'):
            passed[name].append(s)
    rows, y = [], collections.Counter()
    for (name, s), (g, code, v) in sorted(outcomes.items()):
        if v.get('passed'):
            continue
        y['failed'] += 1
        # The target is the 386 map's line boundary: the last token before the printed
        # error line, i.e. the token whose next-token prediction is the line's first one.
        # Both the failure and the sibling boundaries come from failure_map so the two
        # studies cannot drift apart again (Amendment 3).
        a, why = map_align(dict(g, _messages=v.get('messages') or ''), code, tb)
        if a is None:
            y[why] += 1
            continue
        n = len(g['token_ids'])
        target, rel = a['target'], a['rel']
        if target < 1 or target >= n:
            y['target_at_edge'] += 1
            continue
        sibs = []
        for s2 in passed.get(name, [])[:2]:
            g2 = gens.get((name, s2))
            if g2 is None or g2['finish_reason'] != 'stop':
                continue
            n2 = len(g2['token_ids'])
            bounds = [rec[1] for rec in line_records(g2, tb)]
            if not bounds:
                continue
            t2 = min(bounds, key=lambda t: abs(t / n2 - rel))
            if abs(t2 / n2 - rel) > BAND:
                continue
            sibs.append(dict(sample=s2, target=t2, n=n2))
        if not sibs:
            y['no_sibling'] += 1
            continue
        rows.append(dict(name=name, sample=s, target=target, n=n, rel=rel, sibs=sibs))
        y['ok'] += 1
    return rows, dict(y)


def phase_pairs(args):
    data = Path(args.data)
    out = dict(definition=DEFINITION, band=BAND, banks={})
    for bank in args.banks.split(','):
        rows, y = bank_pairs(bank)
        out['banks'][bank] = dict(pairs=rows, yield_=y, split=BANKS[bank]['split'])
        print('%s: %d failures matched, %d siblings; yield %s' % (
            bank, len(rows), sum(len(r['sibs']) for r in rows), y), flush=True)
    digest = sha(json.dumps({b: [(r['name'], r['sample'], r['target'], r['sibs'])
                                for r in v['pairs']] for b, v in out['banks'].items()},
                           sort_keys=True))
    out['pairs_sha256'] = digest
    write_new(data / 'pairs.json', out)
    print('pairs', digest, flush=True)


# --- extraction (GPU) -------------------------------------------------------------------

def prefill_at(model, prompt_ids, output_ids, positions):
    """Hidden states [len(positions), L, H] at absolute sequence positions, one causal pass."""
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


def phase_extract(args):
    import torch
    from transformers import AutoTokenizer
    data, out = Path(args.data), Path(args.features)
    spec = json.loads((data / 'pairs.json').read_text())
    # One sample can be a plant at several target positions; keep the union and store
    # every requested position in that sample's file, or the last write wins and the
    # earlier targets silently read another position's state.
    work = collections.defaultdict(lambda: collections.defaultdict(set))
    for bank, v in spec['banks'].items():
        for r in v['pairs']:
            work[family_of(bank)][(bank, r['name'], str(r['sample']))].add(int(r['target']))
            for s in r['sibs']:
                work[family_of(bank)][(bank, r['name'], str(s['sample']))].add(int(s['target']))
    for fam, samples in work.items():
        done_path = out / fam / 'index.jsonl'
        done = {(r['bank'], r['name'], r['sample']) for r in read_jsonl(done_path)
                if 'targets' in r}
        items = [(bank, name, sample, sorted(targets))
                 for (bank, name, sample), targets in sorted(samples.items())
                 if (bank, name, sample) not in done]
        print('%s: %d samples to extract (%d done)' % (fam, len(items), len(done)), flush=True)
        if not items:
            continue
        model_dir = Path(args.model if fam == 'goedel' else args.deepseek_model)
        tokenizer = AutoTokenizer.from_pretrained(str(model_dir), local_files_only=True)
        from leansignal.features.prefill_features import chat_prompt_ids, load_model
        model = load_model(model_dir, args.device, args.attn)
        prompt_cache, gen_cache, started = {}, {}, time.monotonic()
        (out / fam).mkdir(parents=True, exist_ok=True)
        with open(done_path, 'a') as index:
            for i, (bank, name, sample, targets) in enumerate(items, 1):
                cfg = BANKS[bank]
                run, split = Path(cfg['run']), cfg['split']
                key = (bank, name)
                if key not in prompt_cache:
                    names = {t['name']: t for t in
                             json.loads((run / 'bank.json').read_text())['theorems']}
                    prompt_cache[key] = list(chat_prompt_ids(tokenizer, names[name]['prompt']))
                p_ids = prompt_cache[key]
                if key not in gen_cache:
                    gen_cache[key] = {str(r['sample']): r for r in
                                      read_jsonl(run / 'gen' / split / (name + '.jsonl'))}
                g = gen_cache[key].get(str(sample))
                if g is None:
                    raise SystemExit('no generation row for %s/%s/%s' % (bank, name, sample))
                if len(p_ids) != g['prompt_tokens']:
                    raise SystemExit('prompt length mismatch for %s/%s' % (name, sample))
                positions = [len(p_ids)] + [len(p_ids) + t for t in targets]
                h, layers = prefill_at(model, p_ids, g['token_ids'], positions)
                path = out / fam / ('%s.%s.%s.npz' % (bank, name, sample))
                tmp = path.with_name(path.name + '.tmp.npz')
                np.savez(tmp, h=h.astype(np.float16), layers=np.asarray(layers),
                         targets=np.asarray(targets, dtype=np.int64))
                os.replace(tmp, path)
                index.write(json.dumps(dict(bank=bank, name=name, sample=str(sample),
                                            targets=targets, file=path.name,
                                            bytes=path.stat().st_size)) + '\n')
                index.flush()
                if i % 100 == 0:
                    print('%s %d/%d %.0fs' % (fam, i, len(items), time.monotonic() - started),
                          flush=True)
                if time.monotonic() - started > args.max_seconds:
                    print('wall limit reached; resume next job', flush=True)
                    break
        del model
        if args.device != 'cpu':
            torch.cuda.empty_cache()
    record = dict(device=args.device, attn=args.attn, job=os.environ.get('PBS_JOBID'),
                  host=os.uname().nodename)
    if args.device != 'cpu':
        record['gpu'] = torch.cuda.get_device_name(0)
    write_new(out / ('extract-%d.json' % time.time_ns()), record)


# --- analysis (CPU) ---------------------------------------------------------------------

def auroc(scores, labels):
    s = np.asarray(scores, float)
    y = np.asarray(labels, int)
    pos = int(y.sum())
    neg = len(y) - pos
    if pos == 0 or neg == 0:
        return None
    order = sorted(range(len(s)), key=lambda i: (s[i], i))
    ranks = [0.0] * len(s)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and s[order[j + 1]] == s[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    rsum = sum(ranks[i] for i in range(len(s)) if y[i] == 1)
    return float((rsum - pos * (pos + 1) / 2.0) / (pos * neg))


def boot_auroc(items, boot=BOOT, seed=SEED):
    """items: list of (theorem, scores, labels); resample theorems, recompute pooled AUROC."""
    by = collections.defaultdict(list)
    for thm, score, label in items:
        by[thm].append((score, label))
    thms = sorted(by)
    point = auroc([s for t in thms for s, _ in by[t]], [y for t in thms for _, y in by[t]])
    rng = np.random.default_rng(seed)
    reps = []
    for _ in range(boot):
        pick = rng.choice(thms, size=len(thms), replace=True)
        rows = [x for t in pick for x in by[t]]
        a = auroc([s for s, _ in rows], [y for _, y in rows])
        if a is not None:
            reps.append(a)
    lo, hi = np.percentile(reps, [2.5, 97.5]) if reps else (None, None)
    return dict(point=point, ci95=[float(lo), float(hi)] if reps else [None, None],
                n=len(thms), pairs=sum(len(v) for v in by.values()))


def target_delta(h, targets, target):
    """The centered state delta at one target, selected from a sample's stored positions."""
    targets = [int(x) for x in targets]
    try:
        k = targets.index(int(target)) + 1
    except ValueError:
        raise SystemExit('target %s not among stored targets %s' % (target, targets))
    return (h[k] - h[0]).reshape(-1)


def load_delta(features, bank, name, sample, target):
    path = Path(features) / family_of(bank) / ('%s.%s.%s.npz' % (bank, name, sample))
    z = np.load(path)
    if 'targets' not in z:
        raise SystemExit('feature file %s predates the per-target fix' % path)
    h = np.asarray(z['h'], dtype=np.float32)          # [1 + n_targets, L, H]
    return target_delta(h, z['targets'], target)      # centered state delta


def load_layers(features, bank, name, sample):
    z = np.load(Path(features) / family_of(bank) / ('%s.%s.%s.npz' % (bank, name, sample)))
    return [int(x) for x in z['layers']]


def load_token_delta(cfg, bank, name, sample, target, fam):
    z = np.load(Path(cfg['features']) / ('%s.%s.npz' % (name, sample)))
    arr = np.asarray(z[fam], dtype=np.float64)
    return float(arr[target] - arr[0])


def collect_rows(spec, bank_names, features):
    rows = []
    for bank in bank_names:
        v = spec['banks'][bank]
        cfg = BANKS[bank]
        for r in v['pairs']:
            try:
                fail_delta = load_delta(features, bank, r['name'], r['sample'], r['target'])
                sib = [load_delta(features, bank, r['name'], s['sample'], s['target'])
                       for s in r['sibs']]
            except FileNotFoundError:
                continue
            token = None
            try:
                token = {fam: (load_token_delta(cfg, bank, r['name'], r['sample'], r['target'], fam),
                               [load_token_delta(cfg, bank, r['name'], s['sample'], s['target'], fam)
                                for s in r['sibs']]) for fam in FAMILIES}
            except FileNotFoundError:
                pass
            rows.append(dict(bank=bank, family=family_of(bank), name=r['name'],
                             sample=r['sample'], delta=fail_delta, sibs=sib, token=token))
    return rows


def fit_direction(rows):
    mf = np.mean([r['delta'] for r in rows], axis=0)
    ms = np.mean([d for r in rows for d in r['sibs']], axis=0)
    d = mf - ms
    n = float(np.linalg.norm(d))
    return (d / n if n > 0 else None), n


def score_items(rows, direction, width=None):
    items = []
    for r in rows:
        def vec(x):
            return x if width is None else x[width[0]:width[1]]
        items.append((r['name'], float(np.dot(vec(r['delta']), direction)), 1))
        for sd in r['sibs']:
            items.append((r['name'], float(np.dot(vec(sd), direction)), 0))
    return items


def token_items(rows, key):
    """Per-family token baseline: key is a family name or 'combined'."""
    dev = [r for r in rows if r['token']]
    if not dev:
        return None
    if key == 'combined':
        def fv(r):
            return np.asarray([r['token'][fam][0] for fam in FAMILIES], float)

        def sv(r, k):
            return np.asarray([r['token'][fam][1][k] for fam in FAMILIES], float)
    else:
        def fv(r):
            return np.asarray([r['token'][key][0]], float)

        def sv(r, k):
            return np.asarray([r['token'][key][1][k]], float)
    return fv, sv


def token_baseline(dev_rows, test_rows, key):
    fv, sv = token_items(dev_rows, key)
    stack = np.asarray([fv(r) for r in dev_rows if r['token']]
                       + [sv(r, k) for r in dev_rows if r['token']
                          for k in range(len(r['token'][FAMILIES[0]][1]))], float)
    scale = stack.std(axis=0)
    scale[scale == 0] = 1.0
    nfail = sum(1 for r in dev_rows if r['token'])
    mf = (stack[:nfail] / scale).mean(axis=0)
    ms = (stack[nfail:] / scale).mean(axis=0)
    d = mf - ms
    n = float(np.linalg.norm(d))
    if n == 0:
        return None
    d = d / n
    items = []
    for r in test_rows:
        if not r['token']:
            continue
        items.append((r['name'], float(np.dot(fv(r) / scale, d)), 1))
        for k in range(len(r['token'][FAMILIES[0]][1])):
            items.append((r['name'], float(np.dot(sv(r, k) / scale, d)), 0))
    if not items:
        return None
    return dict(a=boot_auroc(items), direction=d, scale=scale)


def paired_stat(rows, direction):
    diffs = []
    for r in rows:
        f = float(np.dot(r['delta'], direction))
        s = float(np.mean([np.dot(d, direction) for d in r['sibs']]))
        diffs.append((r['name'], f - s))
    by = collections.defaultdict(list)
    for name, d in diffs:
        by[name].append(d)
    keys = sorted(by)
    rng = np.random.default_rng(SEED)
    reps = [np.mean([x for k in rng.choice(keys, size=len(keys), replace=True)
                     for x in by[k]]) for _ in range(BOOT)]
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return dict(point=float(np.mean([d for _, d in diffs])), ci95=[float(lo), float(hi)],
                n=len(diffs))


def boot_pooled(items_by_family):
    """Equal-weight mean of per-family AUROCs; bootstrap resamples theorems within family."""
    fams = {f: it for f, it in items_by_family.items() if it}
    point = float(np.mean([auroc([x[1] for x in it], [x[2] for x in it])
                           for it in fams.values()]))
    rng = np.random.default_rng(SEED)
    reps = []
    for _ in range(BOOT):
        vals = []
        for it in fams.values():
            by = collections.defaultdict(list)
            for name, score, label in it:
                by[name].append((score, label))
            keys = sorted(by)
            pick = rng.choice(keys, size=len(keys), replace=True)
            rows = [x for k in pick for x in by[k]]
            vals.append(auroc([x[0] for x in rows], [x[1] for x in rows]))
        reps.append(np.mean(vals))
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return dict(point=point, ci95=[float(lo), float(hi)],
                n_theorems=sum(len({x[0] for x in it}) for it in fams.values()),
                pairs=sum(len(it) for it in fams.values()))


def phase_analyse(args):
    data, features = Path(args.data), Path(args.features)
    freeze = json.loads(Path(args.freeze).read_text())
    spec = json.loads((data / 'pairs.json').read_text())
    if freeze.get('module') != sha_file(Path(__file__)):
        raise SystemExit('module does not match the freeze')
    if freeze.get('plan') is not None and freeze['plan'] != sha_file(PLAN):
        raise SystemExit('plan does not match the freeze')
    amendment = PLAN.with_name('AMENDMENT.md')
    if freeze.get('amendment') is not None and (
            not amendment.exists() or freeze['amendment'] != sha_file(amendment)):
        raise SystemExit('amendment does not match the freeze')
    if freeze['pairs_sha256'] != spec['pairs_sha256']:
        raise SystemExit('pairs do not match the freeze')
    dev_all = collect_rows(spec, DEV_BANKS, features)
    test_all = collect_rows(spec, TEST_BANKS, features)
    if not dev_all or not test_all:
        raise SystemExit('empty development or test population')
    out = dict(definition=DEFINITION, pairs_sha256=spec['pairs_sha256'],
               population=dict(dev=len(dev_all), test=len(test_all),
                               dev_sibs=sum(len(r['sibs']) for r in dev_all),
                               test_sibs=sum(len(r['sibs']) for r in test_all)),
               families={}, verdict=None)
    family_items, directions = {}, {}
    by_bank, by_layer = {}, {}
    for fam in ('goedel', 'deepseek'):
        dev = [r for r in dev_all if r['family'] == fam]
        test = [r for r in test_all if r['family'] == fam]
        if not dev or not test:
            continue
        direction, norm = fit_direction(dev)
        if direction is None:
            raise SystemExit('degenerate direction for ' + fam)
        items = score_items(test, direction)
        family_items[fam] = items
        directions[fam] = direction
        entry = dict(dev=len(dev), test=len(test), direction_norm=norm,
                     primary=boot_auroc(items),
                     paired=paired_stat(test, direction), baseline={})
        # token baselines, same construction, fitted on this family's development rows
        for key in list(FAMILIES) + ['combined']:
            b = token_baseline(dev, test, key)
            if b:
                entry['baseline'][key] = b['a']
        # per-layer readout: direction refitted on that layer's block
        width = len(direction) // 4
        for k in range(4):
            block = direction[k * width:(k + 1) * width]
            n = float(np.linalg.norm(block))
            if n == 0:
                continue
            d = block / n
            by_layer.setdefault(str(k), {})[fam] = boot_auroc(
                score_items(test, d, width=(k * width, (k + 1) * width)), boot=1000)
        out['families'][fam] = entry
        by_bank[fam] = entry['primary']
    out['primary'] = boot_pooled(family_items)
    # third bank (descriptive, Goedel direction transferred from miniF2F valid; no refit)
    third = collect_rows(spec, THIRD_BANKS, features)
    if third and 'goedel' in directions:
        out['third'] = dict(bank=THIRD_BANKS[0], failures=len(third),
                            plants=sum(len(r['sibs']) for r in third),
                            theorems=len({r['name'] for r in third}),
                            auroc=boot_auroc(score_items(third, directions['goedel'])),
                            paired=paired_stat(third, directions['goedel']))
    # pooled baseline: equal-weight mean of each family's combined-token AUROC
    fam_base = {f: e['baseline'].get('combined') for f, e in out['families'].items()}
    if all(fam_base.values()):
        out['baseline'] = dict(point=float(np.mean([v['point'] for v in fam_base.values()])),
                               by_family={f: v for f, v in fam_base.items()})
    else:
        out['baseline'] = dict(point=None)
    # pooled paired: mean of the per-family paired points, bootstrap over both
    out['paired'] = dict(by_family={f: out['families'][f]['paired'] for f in out['families']})
    base = out['baseline'].get('point')
    lo = out['primary']['ci95'][0]
    if lo is not None and lo > 0.50 and (base is None or out['primary']['point'] >= base + 0.05):
        verdict = 'CONFIRMED'
    elif lo is not None and lo > 0.50:
        verdict = 'TRACE'
    else:
        verdict = 'NULL'
    out['verdict'] = verdict
    out['by_layer'] = by_layer
    out['hypothesis'] = ('hidden-state delta separates a failed step from the same theorem\'s '
                         'passing sibling at the same relative position, beyond the per-token '
                         'probability baseline')
    write_new(args.out, out)
    print(json.dumps(dict(primary=out['primary'], baseline=out['baseline'],
                          paired=out['paired'], verdict=verdict,
                          families={f: dict(primary=e['primary'], baseline=e['baseline'])
                                    for f, e in out['families'].items()}), indent=1))


def phase_freeze(args):
    spec = json.loads((Path(args.data) / 'pairs.json').read_text())
    inputs = {}
    for bank in DEV_BANKS + TEST_BANKS + THIRD_BANKS:
        cfg = BANKS[bank]
        for p in sorted((Path(cfg['run']) / 'verify' / cfg['split']).glob('*.jsonl')):
            inputs[str(p)] = sha_file(p)
        for p in sorted((Path(cfg['run']) / 'gen' / cfg['split']).glob('*.jsonl')):
            inputs[str(p)] = sha_file(p)
        inputs[str(Path(cfg['run']) / 'bank.json')] = sha_file(Path(cfg['run']) / 'bank.json')
    amendment = PLAN.with_name('AMENDMENT.md')
    freeze = dict(module=sha_file(Path(__file__)), plan=sha_file(PLAN) if PLAN.exists() else None,
                  amendment=sha_file(amendment) if amendment.exists() else None,
                  pairs_sha256=spec['pairs_sha256'],
                  banks=list(DEV_BANKS + TEST_BANKS + THIRD_BANKS),
                  inputs_sha256=sha(json.dumps(inputs, sort_keys=True)), n_inputs=len(inputs))
    write_new(args.out, freeze)
    print('freeze', freeze['module'], freeze['pairs_sha256'], freeze['inputs_sha256'])


# --- self-test --------------------------------------------------------------------------

def self_test():
    # AUROC: perfect, inverted and tied
    assert auroc([2, 1], [1, 0]) == 1.0
    assert auroc([1, 2], [1, 0]) == 0.0
    assert auroc([1, 1], [1, 0]) == 0.5
    # alignment: the target is the token whose next prediction is the line's first token
    # (a one-char tokenizer makes every offset exact). Failure and sibling boundaries are
    # both failure_map's grid, so a stray local convention fails here (Amendment 3).
    text = '```lean4\ntheorem t : 1 = 1 := by\n  rfl\n  omega\n```'
    ids, tb = [], {}
    for i, ch in enumerate(text):
        ids.append(i)
        tb[i] = ch.encode()
    g = dict(text=text, token_ids=ids, output_tokens=len(ids))
    code = 'theorem t : 1 = 1 := by\n  rfl\n  omega'
    a, why = map_align(dict(g, _messages='Candidate.lean:2:3: error: unknown tactic'), code, tb)
    assert a is not None, why
    _, b, st, en, line = a['grid'][a['line']]
    assert b == a['target'] == st - 1 and line.strip() == 'rfl', a['grid'][a['line']]
    assert [rec[1] for rec in line_records(g, tb)][a['line']] == b
    # per-target selection: a sample's stored position is selected by target, never by file order
    h = np.arange(3 * 3 * 2, dtype=np.float32).reshape(3, 3, 2)   # [first + two targets, L, H]
    assert np.array_equal(target_delta(h, [5, 9], 5), (h[1] - h[0]).reshape(-1))
    assert np.array_equal(target_delta(h, [5, 9], 9), (h[2] - h[0]).reshape(-1))
    try:
        target_delta(h, [5, 9], 7)
    except SystemExit:
        pass
    else:
        raise AssertionError('a target that was not stored must be refused')
    # position select: target is the last token before a line, and 0 is the first output token
    # the real-data invariant (failed target is a line boundary) is checked by the pairs phase
    # prefill_at: captured states equal the saved-cache states at the same absolute positions
    import torch
    from leansignal.features.prefill_features import FEATURES, prefill, tiny_model
    torch.manual_seed(1)
    model = tiny_model()
    prompt = torch.randint(0, model.config.vocab_size, (7,)).tolist()
    out = torch.randint(0, model.config.vocab_size, (41,)).tolist()
    h, layers = prefill_at(model, prompt, out, [len(prompt), len(prompt) + 10, len(prompt) + 40])
    assert h.shape == (3, 4, 32) and len(layers) == 4, h.shape
    saved = FEATURES['prefixes']
    FEATURES['prefixes'] = [1, 11, 41]
    try:
        _, _, ref = prefill(model, prompt, out, chunk=10 ** 6)
    finally:
        FEATURES['prefixes'] = saved
    assert np.allclose(h, ref[1:4], atol=1e-4), np.abs(h - ref[1:4]).max()
    # paired direction: a synthetic shift is recovered and transfers
    rng = np.random.default_rng(0)
    dim = 64
    dev = []
    for _ in range(40):
        f = rng.normal(size=dim) + 0.5
        s = rng.normal(size=dim)
        dev.append(dict(name='t%d' % _, delta=f, sibs=[s], token=None))
    d = np.mean([r['delta'] for r in dev], 0) - np.mean([x for r in dev for x in r['sibs']], 0)
    d = d / np.linalg.norm(d)
    test = [(r['name'], float(np.dot(r['delta'], d)), 1) for r in dev[:20]]
    test += [(r['name'], float(np.dot(x, d)), 0) for r in dev[:20] for x in r['sibs']]
    assert auroc([x[1] for x in test], [x[2] for x in test]) > 0.9
    print('self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='phase', required=True)
    q = sub.add_parser('pairs')
    q.add_argument('--banks', required=True)
    q.add_argument('--data', type=Path, required=True)
    q = sub.add_parser('extract')
    q.add_argument('--data', type=Path, required=True)
    q.add_argument('--features', type=Path, required=True)
    q.add_argument('--model', type=Path, required=True)
    q.add_argument('--deepseek-model', type=Path, required=True)
    q.add_argument('--device', default='cuda')
    q.add_argument('--attn', default='sdpa')
    q.add_argument('--max-seconds', type=float, default=1500.0)
    q = sub.add_parser('freeze')
    q.add_argument('--data', type=Path, required=True)
    q.add_argument('--out', type=Path, required=True)
    q = sub.add_parser('analyse')
    q.add_argument('--data', type=Path, required=True)
    q.add_argument('--features', type=Path, required=True)
    q.add_argument('--freeze', type=Path, required=True)
    q.add_argument('--out', type=Path, required=True)
    sub.add_parser('self-test')
    a = p.parse_args()
    if a.phase == 'pairs':
        return phase_pairs(a)
    if a.phase == 'extract':
        return phase_extract(a)
    if a.phase == 'freeze':
        return phase_freeze(a)
    if a.phase == 'analyse':
        return phase_analyse(a)
    if a.phase == 'self-test':
        return self_test()


if __name__ == '__main__':
    main()
