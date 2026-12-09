#!/usr/bin/env python3
"""Post-hoc comparison diagnostics (written after reading scripts/within_reader.py; not part of the repro).

1. Inner CV at p4096 under preprocessing variants, to locate the gap to the frozen inner CV.
2. The p4096 reader forced to the frozen choice (256, 1e-2) on the sealed part: overall and by public proof,
   for several seed triples, under my preprocessing and the frozen one.

    diag.py --run R --features D --tokenizer T --out F
"""
import argparse
import json
import time
import warnings
from pathlib import Path

import numpy as np
from sklearn.decomposition import PCA
from sklearn.exceptions import ConvergenceWarning
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler

import repro as R

VARIANTS = {
    'mine': dict(zstd=False, cap1=False, clip=False),
    '+component_std': dict(zstd=True, cap1=False, clip=False),
    '+cap_n-1_randomized': dict(zstd=False, cap1=True, clip=False),
    '+clipped_proba_logit': dict(zstd=False, cap1=False, clip=True),
    'frozen_like': dict(zstd=True, cap1=True, clip=True),
}


def fit(x, y, dim, alpha, v, seeds=R.SEEDS):
    sc = StandardScaler().fit(x)
    xs = sc.transform(x)
    if v['cap1']:
        pca = PCA(n_components=min(dim, xs.shape[0] - 1, xs.shape[1]), svd_solver='randomized', random_state=0)
    else:
        pca = PCA(n_components=min(dim, *xs.shape), svd_solver='full')
    z = pca.fit(xs).transform(xs)
    zsd = np.where(z.std(0) > 0, z.std(0), 1.0) if v['zstd'] else np.ones(z.shape[1])
    nets = []
    for s in seeds:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', ConvergenceWarning)
            warnings.filterwarnings('ignore', message='Got .batch_size.')
            nets.append(MLPClassifier(alpha=alpha, random_state=s, **R.MLP).fit(z / zsd, y.astype(int)))
    return sc, pca, zsd, nets, v


def score(m, x):
    sc, pca, zsd, nets, v = m
    z = pca.transform(sc.transform(x)) / zsd
    out = []
    for n in nets:
        if v['clip']:
            p = np.clip(n.predict_proba(z)[:, 1], 1e-7, 1 - 1e-7)
            out.append(np.log(p / (1 - p)))
        else:
            out.append(R.mlp_logit(n, z))
    return np.mean(out, 0)


def main():
    ap = argparse.ArgumentParser()
    for a in ('--run', '--features', '--tokenizer', '--out'):
        ap.add_argument(a, required=True, type=Path)
    a = ap.parse_args()
    t0, c0 = time.time(), time.process_time()
    log = lambda m: print('[%6.0fs] %s' % (time.time() - t0, m), flush=True)  # noqa: E731
    detok = R.Detok(a.tokenizer)
    train, _ = R.load_split(a.run, a.features, 'valid', None, detok, log)
    evalt, _ = R.load_split(a.run, a.features, 'test', None, detok, log)
    cond = 'p4096'
    tm = R.rows_of(train, cond, mixed_only=True)
    trn = [n for n, _ in tm]
    y = np.array([s['success'] for _, s in tm], bool)
    x = R.centre(R.mat(tm, cond, 'hid'), trn)
    folds = np.array([R.fold_of(n) for n in trn])
    out = dict(inner_cv={}, forced={}, fold_sizes=[int((folds == f).sum()) for f in range(5)],
               fold_theorems=[len({n for n, f2 in zip(trn, folds) if f2 == f}) for f in range(5)])
    for vn, v in VARIANTS.items():
        tab = []
        for dim, alpha in R.GRID:
            oof = np.full(len(y), np.nan)
            for f in range(5):
                te = folds == f
                oof[te] = score(fit(x[~te], y[~te], dim, alpha, v), x[te])
            tab.append([dim, alpha, R.pooled_within(oof, y, trn)])
        out['inner_cv'][vn] = tab
        log('inner %s: %s' % (vn, [round(t[2], 4) for t in tab]))
    ev = R.rows_of(evalt, cond)
    en = [n for n, _ in ev]
    ey = np.array([s['success'] for _, s in ev], bool)
    xe = R.centre(R.mat(ev, cond, 'hid'), en)
    pub = np.array([{t['name']: t['public_proof'] for t in evalt}[n] for n in en])
    for vn in ('mine', 'frozen_like'):
        for seeds in ((0, 1, 2), (3, 4, 5), (6, 7, 8), (9, 10, 11), (12, 13, 14)):
            sc = score(fit(x, y, 256, 1e-2, VARIANTS[vn], seeds), xe)
            row = dict(overall=R.pooled_within(sc, ey, en),
                       public_true=R.pooled_within(sc[pub], ey[pub], list(np.array(en)[pub])),
                       public_false=R.pooled_within(sc[~pub], ey[~pub], list(np.array(en)[~pub])))
            out['forced']['%s seeds %s' % (vn, seeds)] = row
            log('forced %s %s: %s' % (vn, seeds, {k: round(v, 3) for k, v in row.items()}))
    out['compute'] = dict(wall_seconds=time.time() - t0, cpu_seconds=time.process_time() - c0)
    a.out.write_text(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
