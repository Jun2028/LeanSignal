"""388: per-head attention read over 386b's saved per-frame/per-head arrays.

CPU-only. Reuses the frozen 386b module for pairs, classification and pair
assembly; the only change from `failure_attention.attempt_values` is that the
head axis is kept. Reconciliation to 386b's published head-averaged cells is
the read's gate: a mismatch stops it, never an exception-free pass.
"""
import collections
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

from leansignal.features import failure_attention as FA

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).parent
DATA = Path('work/leansignal-386b-attention/data-printed')
FEATURES = Path('work/leansignal-386b-attention/features-printed')
FREEZE = HERE / 'freeze.json'
OUT = HERE / 'observations_heads.json'
PUBLISHED = ROOT / 'experiments' / '386b-failure-attention' / 'observations.json'
PLAN = HERE / 'PLAN.md'
EPS = 1e-9
METRICS = list(FA.METRICS) + ['lookback_log_ratio']

def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()

def check_freeze():
    f = json.loads(FREEZE.read_text())
    art = {k: v for k, v in f.items() if k != 'freeze_sha256'}
    assert f.get('freeze_sha256') == sha(json.dumps(art, sort_keys=True)), 'freeze self-hash'
    assert f.get('module') == sha(Path(FA.__file__).read_bytes()), 'module mismatch'
    assert f.get('plan') == sha(PLAN.read_bytes()), 'plan mismatch'
    assert f.get('classifier') == FA.classifier_sha(), 'classifier mismatch'
    assert f.get('min_class') == FA.MIN_CLASS, 'min_class mismatch'
    for fam in ('goedel', 'deepseek'):
        assert f.get('tokenizers', {}).get(fam) == sha(Path(FA.TOKENIZERS[fam]).read_bytes()), 'tokenizer mismatch'
    spec = json.loads((DATA / 'pairs.json').read_text())
    pairs = sha(json.dumps({'banks': spec['banks'], 'statements': spec['statements']}, sort_keys=True))
    assert f.get('pairs') == pairs and spec.get('pairs_sha256') == pairs, 'pairs mismatch'
    return f, spec

def per_head_values(z, qlines):
    """{label: [L, H, 11]} -- 386b's ten values per head, plus log context/own ratio."""
    index = {(p, L): i for i, (p, L) in enumerate(zip(z['frames'], z['lines']))}
    out = {}
    for label, d in qlines.items():
        frames = [index.get((p, d['line'])) for p in range(d['q'][0], d['q'][1])]
        if not frames or any(f is None for f in frames):
            raise SystemExit('query frame not found for %s' % label)
        mass = z['mass'][frames].mean(0)            # [L, H, 6]
        sub = z['sub'][frames].mean(0)              # [L, H, 2]
        ent = z['entropy'][frames].mean(0)[:, :, None]
        top = z['top1'][frames].mean(0)[:, :, None]
        ctx = mass[:, :, :3].sum(-1)
        own = mass[:, :, 3:].sum(-1)
        lr = np.log((ctx + EPS) / (own + EPS))[:, :, None]
        out[label] = np.concatenate([mass, sub, ent, top, lr], axis=2)
    return out

def cluster_boot4(names, diffs, boot=FA.BOOT, seed=FA.SEED):
    """Theorem-clustered bootstrap over diffs [P, L, H, M]."""
    by = collections.defaultdict(list)
    for i, name in enumerate(names):
        by[name].append(i)
    keys = sorted(by)
    sums = np.stack([diffs[by[k]].sum(0) for k in keys])
    counts = np.asarray([len(by[k]) for k in keys], float)
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(keys), size=(boot, len(keys)))
    reps = np.empty((boot,) + diffs.shape[1:])
    for i in range(0, boot, 100):
        chunk = pick[i:i + 100]
        reps[i:i + 100] = sums[chunk].sum(1) / counts[chunk].sum(1)[:, None, None, None]
    lo, hi = np.percentile(reps, [2.5, 97.5], axis=0)
    return diffs.mean(0), lo, hi

def round3(arr):
    return [[[round(float(x), 4) for x in row] for row in layer] for layer in arr]

def main():
    f, spec = check_freeze()
    published = json.loads(PUBLISHED.read_text())
    banks_out = {}
    max_reconcile = 0.0
    for bank, v in spec['banks'].items():
        fam = FA.family_of(bank)
        fails, sibs, fails_len, sibs_len = [], [], [], []
        for r in v['pairs']:
            zf = FA.load_features(str(FEATURES), fam, bank, r['name'], r['sample'])
            vs = [per_head_values(FA.load_features(str(FEATURES), fam, bank, r['name'], s['sample']),
                                  s['qlines']) for s in r['sibs']]
            fails.append((r['name'], None, per_head_values(zf, r['qlines'])))
            sibs.append((r['name'], vs))
            fails_len.append({label: FA.own_length(d) for label, d in r['qlines'].items()})
            sibs_len.append([{label: FA.own_length(d) for label, d in s['qlines'].items()} for s in r['sibs']])
        entry = {}
        for label in FA.QUERY_LABELS:
            rows = FA.paired_rows(fails, sibs, label, fails_len, sibs_len)
            if not rows:
                continue
            names = [r[0] for r in rows]
            failed = np.stack([r[1] for r in rows])
            sibling = np.stack([r[2] for r in rows])
            mean, lo, hi = cluster_boot4(names, failed - sibling)
            # reconciliation: head-mean now must equal 386b's published cells
            pub = published['banks'][bank]['query_sets'][label]
            cand = {'failed': failed.mean(2).mean(0), 'sibling': sibling.mean(2).mean(0),
                    'diff': mean.mean(1)}
            for key in ('failed', 'sibling', 'diff'):
                arr = np.asarray(cand[key])[:, :10]
                refr = np.asarray(pub[key]['mean'])[:, :10]
                assert arr.shape == refr.shape, (bank, label, key, arr.shape, refr.shape)
                max_reconcile = max(max_reconcile, float(np.abs(arr - refr).max()))
            full = (label in ('0', 'dec'))
            sl = slice(None) if full else slice(10, 11)
            entry[label] = dict(n=len(rows),
                                mean=round3(mean[:, :, sl]), lo=round3(lo[:, :, sl]),
                                hi=round3(hi[:, :, sl]))
            if label in ('0', 'dec'):
                kept = FA.length_matched(rows, 0.10)
                if kept:
                    knames = [r[0] for r in kept]
                    kfailed = np.stack([r[1] for r in kept])
                    ksibling = np.stack([r[2] for r in kept])
                    kmean, klo, khi = cluster_boot4(knames, kfailed - ksibling)
                    entry.setdefault('matched10', {})[label] = dict(
                        n=len(kept), mean=round3(kmean), lo=round3(klo), hi=round3(khi))
        banks_out[bank] = entry
        print('%s: %d pairs checked' % (bank, entry['0']['n']), flush=True)
    assert max_reconcile < 5e-3, 'reconciliation failed: max abs diff %g' % max_reconcile
    result = dict(definition='per-head failure-minus-plant attention cells (same TAMPARED pairs as 386b; heads not averaged)',
                  pairs_sha256=f['pairs'], freeze_sha256=f['freeze_sha256'],
                  metrics=METRICS, reconciliation_max_abs_diff=round(max_reconcile, 6),
                  runs_feature_shape='per head; dims [layer][head][metric][mean|lo|hi]',
                  banks=banks_out)
    OUT.write_text(json.dumps(result))
    print('reconciliation max abs diff %.2e; wrote %s' % (max_reconcile, OUT))

if __name__ == '__main__':
    main()
