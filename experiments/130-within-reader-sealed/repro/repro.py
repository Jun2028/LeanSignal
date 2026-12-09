#!/usr/bin/env python3
"""Independent reproduction of the 129/130 within-theorem reader analysis (record 130).

Written from experiments/129-lean-workbook-bank/PLAN.md (Part 2) and freeze.json only,
plus the code lookups listed in LOOKUPS.md. It does not import any study script.

    repro.py --run R --features D --tokenizer T --train-split valid --eval-split test --sealed --out F
    repro.py --run R --features D --tokenizer T --dev --out F      # valid split into two halves

Readings of the plan and every ambiguity are in README.md.
"""
import argparse
import hashlib
import json
import math
import os
import re
import resource
import sys
import time
import warnings
import zlib
from pathlib import Path

import numpy as np
from sklearn.decomposition import PCA
from sklearn.exceptions import ConvergenceWarning
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler

# ---------------------------------------------------------------- constants (freeze.json)
GRID = [(64, 1.0), (64, 1e-2), (64, 1e-4), (256, 1.0), (256, 1e-2), (256, 1e-4)]  # simplest first
MLP = dict(hidden_layer_sizes=(256,), activation='relu', solver='adam', learning_rate_init=0.001,
           batch_size=256, max_iter=200, early_stopping=False, tol=1e-6, n_iter_no_change=1000)
SEEDS = (0, 1, 2)
INNER_FOLDS = 5
BOOT = 2000
MARGIN = 0.1
LAYERS = (9, 18, 27, 36)
CONDITIONS = ('p4096', 'p1024', 'lean', 'end')
POOL = 8
# probe (025/051, dissociation_test.probe_fit): layer 27 at 4,096, PCA 32 standardised, IRLS L2 = 1
PROBE_LAYER, PROBE_DIM, PROBE_L2 = 27, 32, 1.0
TEXT_L2 = 1.0
WINDOW = 2048  # DeepConf group size (025)
# 006 headroom
CAPS = tuple(range(1024, 40961, 1024))
TARGET = 0.95
HESITATION = ('Wait', 'Hmm', 'Alternatively', 'But')
TACTICS = ('sorry', 'have', 'nlinarith', 'linarith', 'norm_num', 'simp', 'omega')
TEXT_NAMES = ('compress_ratio', 'distinct_line_ratio', 'max_line_repeat', 'chars_per_token', 'prompt_chars') + \
    tuple('per1k_' + w for w in HESITATION) + \
    ('lean_started', 'code_blocks', 'tokens_since_lean', 'max_lean_line_repeat') + \
    tuple('count_' + w for w in TACTICS)
assert len(TEXT_NAMES) == 20
MARKER = b'```lean4'


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def fold_of(name, k=5):
    """early_abort.fold_of (looked up): first 8 hex digits of sha256(name) mod k."""
    return int(hashlib.sha256(name.encode()).hexdigest()[:8], 16) % k


def dev_half(name):
    """--dev only: my own rule, sha256('repro130-dev/' + name)[:8] mod 2; 0 = train half, 1 = eval half."""
    return int(hashlib.sha256(('repro130-dev/' + name).encode()).hexdigest()[:8], 16) % 2


# ---------------------------------------------------------------- tokenizer and text features
class Detok:
    def __init__(self, path):
        t = json.loads(Path(path).read_text())
        assert t['model']['type'] == 'BPE' and t['decoder']['type'] == 'ByteLevel'
        bs = list(range(ord('!'), ord('~') + 1)) + list(range(ord('¡'), ord('¬') + 1)) + list(range(ord('®'), 256))
        cs, n = bs[:], 0
        for b in range(256):
            if b not in bs:
                bs.append(b)
                cs.append(256 + n)
                n += 1
        dec = {chr(c): b for b, c in zip(bs, cs)}
        self.pieces = {i: bytes(dec[ch] for ch in tok) for tok, i in t['model']['vocab'].items()}
        self.special = set()
        for a in t.get('added_tokens', []):
            self.pieces[a['id']] = a['content'].encode()
            if a.get('special'):
                self.special.add(a['id'])

    def pieces_of(self, ids):
        return [b'' if i in self.special else self.pieces[i] for i in ids]


def max_repeat(lines):
    c = {}
    for x in lines:
        if x:
            c[x] = c.get(x, 0) + 1
    return max(c.values()) if c else 0


def text_features(text, n_tokens, prompt_chars, tokens_at_lean):
    """early_abort.prefix_features (looked up), re-typed."""
    raw = text.encode()
    nonempty = [x for x in (y.strip() for y in text.split('\n')) if x]
    f = dict(compress_ratio=len(zlib.compress(raw, 6)) / max(1, len(raw)),
             distinct_line_ratio=len(set(nonempty)) / max(1, len(nonempty)),
             max_line_repeat=max_repeat(nonempty), chars_per_token=len(text) / max(1, n_tokens),
             prompt_chars=prompt_chars)
    for w in HESITATION:
        f['per1k_' + w] = 1000 * len(re.findall(r'\b%s\b' % w, text)) / max(1, n_tokens)
    start = text.find('```lean4')
    code = text[start:] if start >= 0 else ''
    f['lean_started'] = float(start >= 0)
    f['code_blocks'] = text.count('```lean4')
    f['tokens_since_lean'] = n_tokens - tokens_at_lean if tokens_at_lean is not None else 0
    f['max_lean_line_repeat'] = max_repeat([x.strip() for x in code.split('\n')])
    for w in TACTICS:
        f['count_' + w] = len(re.findall(r'\b%s\b' % w, code))
    return [float(f[k]) for k in TEXT_NAMES]


# ---------------------------------------------------------------- loading
def cond_position(cond, s):
    """Feature position of a sample under a condition, or None if the sample is not a condition row."""
    if cond == 'p4096':
        return 'prefix_4096' if s['length'] > 4096 else None
    if cond == 'p1024':
        return 'prefix_1024' if s['length'] > 1024 else None
    if cond == 'lean':
        return 'lean_start' if s['lean_start'] is not None else None
    if cond == 'end':
        return 'end' if s['stopped'] else None
    raise ValueError(cond)


def load_split(run, feats, split, names_keep, detok, log):
    bank = json.loads((run / 'bank.json').read_text())
    meta = {t['name']: t for t in bank['theorems'] if t['split'] == split}
    index = {}
    for line in open(feats / split / 'index.jsonl'):
        r = json.loads(line)
        index[(r['name'], r['sample'])] = r
    theorems, excluded, checks = [], [], dict(token_hash_mismatch=0, length_mismatch=0, stop_vs_kind=0)
    hashes = {}
    for name in sorted(meta):
        if names_keep is not None and name not in names_keep:
            continue
        gp, vp = run / 'gen' / split / (name + '.jsonl'), run / 'verify' / split / (name + '.jsonl')
        gens = [json.loads(x) for x in open(gp)] if gp.exists() else []
        gens = {g['sample']: g for g in gens if g['sample'] < POOL}
        if len(gens) < POOL:
            excluded.append(name)
            continue
        if not vp.exists():
            raise SystemExit('no verify file for %s' % name)
        ver = {}
        for x in open(vp):
            v = json.loads(x)
            ver[v['sample']] = v  # last row per sample wins
        hashes['gen/%s/%s' % (split, name)] = sha256_file(gp)
        hashes['verify/%s/%s' % (split, name)] = sha256_file(vp)
        pc = len(meta[name]['prompt'])
        samples = []
        for i in range(POOL):
            g = gens[i]
            if i not in ver:
                raise SystemExit('missing verdict %s/%d' % (name, i))
            v = ver[i]
            ir = index[(name, i)]
            ids = g['token_ids']
            if hashlib.sha256(json.dumps(ids).encode()).hexdigest() != ir['token_ids_sha256']:
                checks['token_hash_mismatch'] += 1
                raise SystemExit('token hash mismatch %s/%d' % (name, i))
            if ir['output_tokens'] != g['output_tokens'] or len(ids) != g['output_tokens']:
                checks['length_mismatch'] += 1
                raise SystemExit('length mismatch %s/%d' % (name, i))
            stopped = g['finish_reason'] == 'stop'
            if stopped == (v.get('kind') == 'truncated'):
                checks['stop_vs_kind'] += 1
            s = dict(index=i, length=g['output_tokens'], success=v.get('passed') is True, kind=v.get('kind'),
                     stopped=stopped, lean_start=ir.get('lean_start'), hid={}, text={})
            z = np.load(feats / split / ir['file'])
            pos = list(z['positions'])
            assert pos == ir['positions'], (name, i)
            hid = z['hidden']
            assert hid.shape[:2] == (len(pos), len(LAYERS)), hid.shape
            pieces = detok.pieces_of(ids)
            ends = np.cumsum([len(x) for x in pieces])
            raw = b''.join(pieces)
            hit = raw.find(MARKER)
            lean_at = int(np.searchsorted(ends, hit + len(MARKER)) + 1) if hit >= 0 else None
            if lean_at != s['lean_start']:
                raise SystemExit('lean_start differs from marker count %s/%d: %r vs %r'
                                 % (name, i, lean_at, s['lean_start']))
            for cond in CONDITIONS:
                p = cond_position(cond, s)
                if p is None:
                    continue
                if p not in pos:
                    raise SystemExit('position %s missing for %s/%d' % (p, name, i))
                s['hid'][cond] = np.asarray(hid[pos.index(p)], np.float32).copy()  # (4, 4096)
                n_tok = {'prefix_4096': 4096, 'prefix_1024': 1024, 'lean_start': s['lean_start'],
                         'end': s['length']}[p]
                text = raw[:ends[n_tok - 1]].decode('utf-8', errors='replace')
                la = lean_at if lean_at is not None and lean_at <= n_tok else None
                s['text'][cond] = text_features(text, n_tok, pc, la)
            if s['length'] > 4096:
                c = -np.asarray(z['top20_mean_logprob'][:4096], float)
                assert len(c) == 4096
                cs = np.concatenate([[0.0], np.cumsum(c)])
                s['deepconf'] = float(((cs[WINDOW:] - cs[:-WINDOW]) / WINDOW).min())
            samples.append(s)
        theorems.append(dict(name=name, public_proof=bool(meta[name].get('public_proof')), samples=samples))
    log('loaded %s: %d theorems, %d excluded (incomplete)' % (split, len(theorems), len(excluded)))
    return theorems, dict(theorems=len(theorems), incomplete_excluded=excluded, checks=checks,
                          input_sha256_digest=hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest(),
                          files_hashed=len(hashes))


# ---------------------------------------------------------------- within-theorem AUROC
def group_u(score, y, groups):
    """Per group: Mann-Whitney U of success-over-failure pairs (ties 0.5) and pair counts."""
    keys = sorted(set(groups))
    U, P = [], []
    groups = np.asarray(groups)
    for k in keys:
        m = groups == k
        s, t = score[m], y[m]
        a, b = s[t], s[~t]
        if len(a) == 0 or len(b) == 0:
            continue
        d = a[:, None] - b[None, :]
        U.append(float((d > 0).sum() + 0.5 * (d == 0).sum()))
        P.append(float(len(a) * len(b)))
    return np.array(U), np.array(P)


def boot_w(G, seed=0, boot=BOOT):
    rng = np.random.default_rng(seed)
    return rng.multinomial(G, np.full(G, 1.0 / G), size=boot).astype(float)


def interval(v, level):
    a = (1 - level) / 2 * 100
    return [float(np.percentile(v, a)), float(np.percentile(v, 100 - a))]


def within(scores, y, groups, seed=0):
    """Within AUROC per score, paired bootstrap over mixed theorems; returns stats and draws."""
    out, draws, W = {}, {}, None
    for k, sc in scores.items():
        U, P = group_u(np.asarray(sc, float), y, groups)
        if len(U) == 0:
            out[k] = dict(auroc=None, mixed_theorems=0, pairs=0)
            continue
        if W is None:
            W = boot_w(len(U), seed)
        d = (W @ U) / (W @ P)
        draws[k] = d
        out[k] = dict(auroc=float(U.sum() / P.sum()), ci90=interval(d, 0.90), ci95=interval(d, 0.95),
                      mixed_theorems=len(U), pairs=int(P.sum()))
    return out, draws


def verdict(st):
    lo95, hi95 = st['ci95']
    lo90, hi90 = st['ci90']
    useful = lo95 > 0.5 + MARGIN
    no_useful = lo90 > 0.5 - MARGIN and hi90 < 0.5 + MARGIN
    detected = lo95 > 0.5 or hi95 < 0.5
    v = 'useful signal' if useful else ('no useful signal' if no_useful else
                                        ('detected' if detected else 'inconclusive'))
    return dict(verdict=v, useful=bool(useful), no_useful=bool(no_useful), detected=bool(detected))


# ---------------------------------------------------------------- fits
def centre(x, names):
    names = np.asarray(names)
    out = np.empty_like(x)
    for n in np.unique(names):
        m = names == n
        out[m] = x[m] - x[m].mean(0)
    return out


def mlp_logit(m, x):
    h = np.maximum(x @ m.coefs_[0] + m.intercepts_[0], 0)
    return (h @ m.coefs_[1] + m.intercepts_[1]).ravel()


def reader_fit(x, y, dim, alpha):
    sc = StandardScaler().fit(x)
    xs = sc.transform(x)
    pca = PCA(n_components=min(dim, xs.shape[0], xs.shape[1]), svd_solver='full').fit(xs)
    z = pca.transform(xs)
    nets = []
    for seed in SEEDS:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', ConvergenceWarning)
            warnings.filterwarnings('ignore', message='Got .batch_size.')  # fewer rows than 256: sklearn clips
            nets.append(MLPClassifier(alpha=alpha, random_state=seed, **MLP).fit(z, y.astype(int)))
    return sc, pca, nets


def reader_score(model, x):
    sc, pca, nets = model
    z = pca.transform(sc.transform(x))
    return np.mean([mlp_logit(m, z) for m in nets], 0)


def irls(x, y, l2, iters=50):
    n, d = x.shape
    xa = np.hstack([np.ones((n, 1)), x])
    w = np.zeros(d + 1)
    pen = np.full(d + 1, l2)
    pen[0] = 0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-np.clip(xa @ w, -30, 30)))
        g = xa.T @ (p - y) + pen * w
        H = (xa * (p * (1 - p))[:, None]).T @ xa + np.diag(pen) + 1e-9 * np.eye(d + 1)
        step = np.linalg.solve(H, g)
        w -= step
        if np.abs(step).max() < 1e-8:
            break
    return w


def logit_fit(x, y, l2, dim=None):
    """Standardise (or PCA to dim standardised components), then L2 IRLS logistic."""
    if dim is None:
        mu, sd = x.mean(0), x.std(0)
        sd[sd == 0] = 1
        tf = lambda a: (a - mu) / sd  # noqa: E731
    else:
        mu = x.mean(0)
        pca = PCA(n_components=min(dim, *x.shape), svd_solver='full').fit(x)
        zt = pca.transform(x)
        sd = zt.std(0)
        sd[sd == 0] = 1
        tf = lambda a: pca.transform(a) / sd  # noqa: E731
    w = irls(tf(x), y.astype(float), l2)
    return lambda a: np.hstack([np.ones((len(a), 1)), tf(a)]) @ w


# ---------------------------------------------------------------- rows
def rows_of(theorems, cond, mixed_only=False):
    out = []
    for t in theorems:
        rs = [s for s in t['samples'] if cond in s['hid']]
        if mixed_only:
            ys = {s['success'] for s in rs}
            if len(ys) < 2:
                continue
        out += [(t['name'], s) for s in rs]
    return out


def mat(rows, cond, kind):
    if kind == 'hid':
        return np.stack([s['hid'][cond].reshape(-1) for _, s in rows]).astype(np.float64)
    if kind == 'probe':
        return np.stack([s['hid']['p4096'][LAYERS.index(PROBE_LAYER)] for _, s in rows]).astype(np.float64)
    if kind == 'text':
        return np.array([s['text'][cond] for _, s in rows], float)
    raise ValueError(kind)


def pooled_within(score, y, names):
    U, P = group_u(score, y, names)
    return float(U.sum() / P.sum()) if len(U) else float('nan')


def inner_cv(x, y, names, log):
    folds = np.array([fold_of(n, INNER_FOLDS) for n in names])
    table = []
    for dim, alpha in GRID:
        oof = np.full(len(y), np.nan)
        for f in range(INNER_FOLDS):
            te = folds == f
            if not te.any():
                continue
            m = reader_fit(x[~te], y[~te], dim, alpha)
            oof[te] = reader_score(m, x[te])
        a = pooled_within(oof, y, names)
        table.append(dict(dim=dim, alpha=alpha, inner_within_auroc=a))
        log('    inner CV dim %d alpha %g: %.4f' % (dim, alpha, a))
    best = max(range(len(GRID)), key=lambda i: (round(table[i]['inner_within_auroc'], 12), -i))
    return table, GRID[best]


# ---------------------------------------------------------------- headroom (006, re-typed)
def trajectory(samples, abort):
    spent = 0
    for s in samples:
        a = abort(s)
        if a is not None:
            spent += a
            continue
        spent += s['length']
        if s['success']:
            return spent, spent
    return spent, math.inf


def replay(theorems, abort):
    tr = [trajectory(t['samples'], abort) for t in theorems]
    return np.array([a for a, _ in tr], float), np.array([b for _, b in tr], float)


def tokens_at(total, succ, s):
    f = np.sort(succ[np.isfinite(succ)])
    if s <= 0:
        return 0.0
    if s > len(f):
        return math.inf
    return float(np.minimum(total, f[s - 1]).sum())


def headroom(theorems, p=4096, seed=0, boot=BOOT):
    base = replay(theorems, lambda s: None)
    caps = [replay(theorems, (lambda c: lambda s: c if s['length'] > c else None)(c)) for c in CAPS]
    orc = replay(theorems, lambda s: p if (not s['success'] and s['length'] > p) else None)

    def h(idx):
        smax = int(np.isfinite(base[1][idx]).sum())
        st = int(math.ceil(TARGET * smax - 1e-9))
        tcap = min(tokens_at(c[0][idx], c[1][idx], st) for c in caps)
        to = tokens_at(orc[0][idx], orc[1][idx], st)
        return (1 - to / tcap) if math.isfinite(tcap) and tcap > 0 else float('nan'), smax, st
    n = len(theorems)
    val, smax, st = h(np.arange(n))
    rng = np.random.default_rng(seed)
    d = np.array([h(rng.integers(0, n, n))[0] for _ in range(boot)])
    return dict(prefix=p, target=TARGET, theorems=n, s_max=smax, target_solved=st, headroom=val,
                ci95=[float(np.nanpercentile(d, 2.5)), float(np.nanpercentile(d, 97.5))])


def counts(theorems):
    k = np.array([sum(s['success'] for s in t['samples']) for t in theorems])
    return dict(theorems=len(theorems), never=int((k == 0).sum()), mixed=int(((k > 0) & (k < POOL)).sum()),
                always=int((k == POOL).sum()), pass_at_1=float(k.mean() / POOL), pass_at_8=float((k > 0).mean()),
                samples=int(len(k) * POOL), successes=int(k.sum()),
                stopped=int(sum(s['stopped'] for t in theorems for s in t['samples'])))


# ---------------------------------------------------------------- main analysis
def analyse(train, evalt, log):
    res = dict(eval_counts=counts(evalt), train_counts=counts(train), conditions={})
    pub = {t['name']: t['public_proof'] for t in evalt}
    for cond in CONDITIONS:
        t0 = time.time()
        log('condition %s' % cond)
        tr_mixed = rows_of(train, cond, mixed_only=True)
        tr_all = rows_of(train, cond)
        ev = rows_of(evalt, cond)
        ev_names = [n for n, _ in ev]
        y_ev = np.array([s['success'] for _, s in ev], bool)
        c = dict(eval_rows=len(ev), eval_theorems_with_rows=len(set(ev_names)),
                 train_rows=len(tr_all), train_mixed_rows=len(tr_mixed),
                 train_mixed_theorems=len({n for n, _ in tr_mixed}))
        # reader
        trn = [n for n, _ in tr_mixed]
        y_tr = np.array([s['success'] for _, s in tr_mixed], bool)
        x_tr = centre(mat(tr_mixed, cond, 'hid'), trn)
        table, (dim, alpha) = inner_cv(x_tr, y_tr, trn, log)
        c['inner_cv'] = table
        c['chosen'] = dict(dim=dim, alpha=alpha)
        model = reader_fit(x_tr, y_tr, dim, alpha)
        x_ev = centre(mat(ev, cond, 'hid'), ev_names)
        scores = dict(reader=reader_score(model, x_ev))
        del x_ev
        # text: centred, L2 logistic (IRLS, l2 = 1) on all training condition rows; diagnostic on mixed rows
        tra = [n for n, _ in tr_all]
        y_tra = np.array([s['success'] for _, s in tr_all], float)
        t_ev = centre(mat(ev, cond, 'text'), ev_names)
        scores['text'] = logit_fit(centre(mat(tr_all, cond, 'text'), tra), y_tra, TEXT_L2)(t_ev)
        scores['text_mixed_rows_fit'] = logit_fit(centre(mat(tr_mixed, cond, 'text'), trn),
                                                  y_tr.astype(float), TEXT_L2)(t_ev)
        if cond == 'p4096':
            scores['deepconf'] = np.array([s['deepconf'] for _, s in ev])
            pf = logit_fit(centre(mat(tr_all, cond, 'probe'), tra), y_tra, PROBE_L2, dim=PROBE_DIM)
            scores['probe'] = pf(centre(mat(ev, cond, 'probe'), ev_names))
        st, draws = within(scores, y_ev, ev_names, seed=0)
        c['within'] = st
        c['eval_mixed_theorems'] = st['reader']['mixed_theorems']
        c['differences'] = {}
        for k in scores:
            if k == 'reader':
                continue
            dd = draws['reader'] - draws[k]
            c['differences']['reader_minus_' + k] = dict(
                diff=st['reader']['auroc'] - st[k]['auroc'], ci95=interval(dd, 0.95))
        c['verdict_rule'] = verdict(st['reader'])
        if cond == 'p4096':
            c['by_public_proof'] = {}
            for flag in (True, False):
                m = np.array([pub[n] for n in ev_names]) == flag
                s2, _ = within(dict(reader=scores['reader'][m]), y_ev[m], list(np.array(ev_names)[m]), seed=0)
                c['by_public_proof']['public' if flag else 'no_public'] = s2['reader']
        c['seconds'] = time.time() - t0
        res['conditions'][cond] = c
        log('  %s reader %.3f (95%% %.3f-%.3f), %s; chosen %s; %.0f s'
            % (cond, st['reader']['auroc'], *st['reader']['ci95'], c['verdict_rule']['verdict'], c['chosen'],
               c['seconds']))
    prim = res['conditions']['p4096']['verdict_rule']
    ctrl = res['conditions']['end']['within']['reader']
    passes = ctrl['ci95'][0] > 0.5
    if prim['useful']:
        reading = 'useful signal (Lean Workbook, possibly recall); compare with text baseline'
    elif prim['no_useful']:
        reading = ('no useful signal, control passes: null extends to a stronger reader; W1 capacity weakened'
                   if passes else 'no useful signal, control fails: pipeline not shown to read anything')
    elif prim['detected']:
        reading = 'detected (95% excludes 0.50), usefulness undetermined'
    else:
        reading = 'inconclusive'
    res['primary'] = dict(condition='p4096', verdict=prim['verdict'], control_passes=bool(passes),
                          control_low95=ctrl['ci95'][0], reading=reading)
    res['headroom'] = dict(eval=headroom(evalt), train=headroom(train))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', required=True, type=Path)
    ap.add_argument('--features', required=True, type=Path)
    ap.add_argument('--tokenizer', required=True, type=Path)
    ap.add_argument('--train-split', default='valid')
    ap.add_argument('--eval-split', default='test')
    ap.add_argument('--sealed', action='store_true', help='required to read the test split')
    ap.add_argument('--dev', action='store_true', help='split the training split in two halves by name hash')
    ap.add_argument('--out', required=True, type=Path)
    a = ap.parse_args()
    t0, c0 = time.time(), time.process_time()

    def log(m):
        print('[%7.1fs] %s' % (time.time() - t0, m), flush=True)
    if not a.dev and a.eval_split == 'test' and not a.sealed:
        raise SystemExit('the test split is sealed; pass --sealed only when authorised')
    detok = Detok(a.tokenizer)
    if a.dev:
        bank = json.loads((a.run / 'bank.json').read_text())
        names = [t['name'] for t in bank['theorems'] if t['split'] == a.train_split]
        tr_names = {n for n in names if dev_half(n) == 0}
        ev_names = {n for n in names if dev_half(n) == 1}
        train, rep_tr = load_split(a.run, a.features, a.train_split, tr_names, detok, log)
        evalt, rep_ev = load_split(a.run, a.features, a.train_split, ev_names, detok, log)
    else:
        train, rep_tr = load_split(a.run, a.features, a.train_split, None, detok, log)
        evalt, rep_ev = load_split(a.run, a.features, a.eval_split, None, detok, log)
    res = analyse(train, evalt, log)
    res['mode'] = 'dev (training split halves by sha256(repro130-dev/name)[:8] mod 2)' if a.dev else 'sealed'
    res['inputs'] = dict(run=str(a.run), features=str(a.features), tokenizer=str(a.tokenizer),
                         tokenizer_sha256=sha256_file(a.tokenizer),
                         bank_sha256=sha256_file(a.run / 'bank.json'),
                         features_json_sha256=sha256_file(a.features / 'features.json'),
                         train=rep_tr, eval=rep_ev, train_split=a.train_split,
                         eval_split=a.train_split if a.dev else a.eval_split,
                         script_sha256=sha256_file(__file__))
    import sklearn
    res['compute'] = dict(wall_seconds=time.time() - t0, cpu_seconds=time.process_time() - c0,
                          peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                          numpy=np.__version__, sklearn=sklearn.__version__, host=os.uname().nodename,
                          threads=os.environ.get('OMP_NUM_THREADS'))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(res, indent=1))
    log('wrote %s; primary: %s' % (a.out, res['primary']))


if __name__ == '__main__':
    sys.exit(main())
