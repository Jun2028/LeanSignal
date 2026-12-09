"""122: independent replay of 051 part 3 / 045 allocation at 10/20/30% of
the all-16 cost, from the PLAN texts only (no analysis code read).

usage: python3 alloc.py CACHE_DIR PROVER(goedel|deepseek) OUT.json [ORDER_SEED]
"""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, '.')
from repro import fold_of, load, logistic, predict_logit, s_features, stage1  # noqa: E402

R, R_TRAIN, B = 500, 50, 2000
FRACS = (0.1, 0.2, 0.3)


def orders(n_theorems, seed=0):
    rng = np.random.default_rng(seed)
    if os.environ.get('REPRO_RNG') == 'frozen':
        return np.argsort(rng.random((n_theorems, R, 16)), axis=2)
    return np.array([[rng.permutation(16) for _ in range(R)] for _ in range(n_theorems)])


def dynamic_feats(d, t, order, j, cap):
    """Failed-draw lengths before draw j+1: mean log length, share at the cap;
    zeros plus a missing indicator when j = 0."""
    if j == 0:
        return [0.0, 0.0, 1.0]
    idx = order[:j]
    L = d['out_tok'][t, idx]
    hit = d['finish'][t, idx] == 'length'
    return [float(np.log(L).mean()), float(hit.mean()), 0.0]


class Hazard:
    def __init__(self, n_static, use_dyn):
        self.n_static, self.use_dyn = n_static, use_dyn

    def rows(self, d, statics, ords, n_orders, cap):
        X, y, c, meta = [], [], [], []
        for t in range(len(d['names'])):
            for r in range(n_orders):
                o = ords[t, r]
                for j in range(16):
                    dyn = dynamic_feats(d, t, o, j, cap) if self.use_dyn else []
                    X.append((list(statics[t]) + dyn[:2], dyn[2:], j))
                    s = d['passed'][t, o[j]]
                    y.append(float(s))
                    c.append(float(d['out_tok'][t, o[j]]))
                    meta.append((t, r, j))
                    if s:
                        break
        return X, np.array(y), np.array(c), meta

    def mat(self, X):
        Z = np.array([x[0] for x in X], float)
        miss = np.array([x[1] for x in X], float).reshape(len(X), -1)
        aligned = self.use_dyn and os.environ.get('ALLOC_ALIGNED') == '1'
        if not hasattr(self, 'mu'):
            self.mu, self.sd = Z.mean(0), Z.std(0)
            if aligned:  # post-audit variant: the frozen code standardises the mean log
                # length on rows where it exists and sets it to 0 where it is missing
                pres = miss[:, 0] == 0
                c = self.n_static
                self.mu[c], self.sd[c] = Z[pres, c].mean(), Z[pres, c].std()
            self.sd[self.sd == 0] = 1
        Z = (Z - self.mu) / self.sd
        if aligned:
            Z[miss[:, 0] == 1, self.n_static] = 0.0
        j = np.array([x[2] for x in X])
        oh = np.zeros((len(X), 16))
        oh[np.arange(len(X)), j] = 1
        lj = np.log1p(j)[:, None]
        return np.hstack([oh[:, 1:], Z, Z * lj, miss])

    def fit(self, X, y, c):
        M = self.mat(X)
        self.bq = logistic(M, y, lam=1.0)
        Ma = np.hstack([np.ones((len(M), 1)), M])
        P = np.eye(Ma.shape[1])
        P[0, 0] = 0
        self.bc = np.linalg.solve(Ma.T @ Ma + P, Ma.T @ c)
        return self

    def index(self, X):
        M = self.mat(X)
        q = 1 / (1 + np.exp(-predict_logit(self.bq, M)))
        c = np.maximum(100.0, self.bc[0] + M @ self.bc[1:])
        return q / c


def per_theorem_curves(d, ords, idx_fn):
    """idx_fn(t, r, j) -> index before draw j+1. Returns per-theorem expected
    (cost, solved) at each threshold, thresholds = 0 plus 400 quantiles of the
    pooled index values."""
    n = len(d['names'])
    first = np.full((n, R), 16)
    cc = np.zeros((n, R, 17))
    m = np.full((n, R, 16), -np.inf)
    for t in range(n):
        for r in range(R):
            o = ords[t, r]
            p = d['passed'][t, o]
            f = int(np.argmax(p)) if p.any() else 16
            first[t, r] = f
            cost = d['out_tok'][t, o].astype(float)
            k = min(f + 1, 16)
            cc[t, r, 1:] = np.cumsum(np.r_[cost[:k], np.zeros(16 - k)])
            vals = idx_fn(t, r, k)
            m[t, r, :k] = np.minimum.accumulate(vals)
    pooled = m[np.isfinite(m)]
    th = np.r_[0.0, np.quantile(pooled, np.linspace(0, 1, 400))]
    return curves_from(m, first, cc, th), th


def curves_from(m, first, cc, th):
    n = m.shape[0]
    cost = np.zeros((n, len(th)))
    solved = np.zeros((n, len(th)))
    for i, lam in enumerate(th):
        allowed = (m >= lam).sum(-1)  # draws allowed (running min is nonincreasing)
        drawn = np.minimum(allowed, first + 1)
        drawn = np.minimum(drawn, 16)
        c = np.take_along_axis(cc, drawn[..., None], -1)[..., 0]
        cost[:, i] = c.mean(1)
        solved[:, i] = (first < allowed).mean(1)
    return cost, solved


def cap_curves(d, ords):
    n = len(d['names'])
    cost = np.zeros((n, 17))
    solved = np.zeros((n, 17))
    for t in range(n):
        for r in range(R):
            o = ords[t, r]
            p = d['passed'][t, o]
            f = int(np.argmax(p)) if p.any() else 16
            cs = np.r_[0, np.cumsum(d['out_tok'][t, o])]
            for cap in range(17):
                k = min(cap, f + 1)
                cost[t, cap] += cs[k]
                solved[t, cap] += f < cap
    return cost / R, solved / R


def solved_at(cost, solved, w, budget):
    C, S = w @ cost, w @ solved
    o = np.argsort(C, kind='stable')
    return float(np.interp(budget, C[o], S[o]))


def main(cache, prover, out, order_seed='0'):
    t0 = time.time()
    tr, ev = load(cache, f'{prover}-valid'), load(cache, f'{prover}-test')
    cap = int(tr['out_tok'].max())
    otr, oev = orders(len(tr['names']), int(order_seed)), orders(len(ev['names']), int(order_seed))
    S_tr = s_features(tr['names'], tr['prompts'])
    S_ev = s_features(ev['names'], ev['prompts'])
    ytr = tr['passed'].sum(1) / 16
    # stage-1 prompt values: valid out of fold, test from the full-valid fit
    folds = np.array([fold_of(n) for n in tr['names']])
    oof = np.zeros(len(ytr))
    H = tr['prompt_state'].astype(np.float64)
    for f in range(5):
        _, oof[folds == f] = stage1(H[folds != f], ytr[folds != f], H[folds == f])
    _, ev_l = stage1(H, ytr, ev['prompt_state'].astype(np.float64))
    pols = {
        'S+L': (np.c_[S_tr], np.c_[S_ev], True),
        'M1': (np.c_[S_tr, oof], np.c_[S_ev, ev_l], False),
        'S': (S_tr, S_ev, False),
    }
    curves = {}
    U = cap_curves(ev, oev)
    curves['U'] = U
    for name, (st_tr, st_ev, dyn) in pols.items():
        hz = Hazard(st_tr.shape[1], dyn)
        X, y, c, _ = hz.rows(tr, st_tr, otr, R_TRAIN, cap)
        hz.fit(X, y, c)

        def idx_fn(t, r, k, hz=hz, st_ev=st_ev, dyn=dyn):
            o = oev[t, r]
            Xs = []
            for j in range(k):
                dd = dynamic_feats(ev, t, o, j, cap) if dyn else []
                Xs.append((list(st_ev[t]) + dd[:2], dd[2:], j))
            return hz.index(Xs)
        (cst, slv), th = per_theorem_curves(ev, oev, idx_fn)
        curves[name] = (cst, slv)
    # oracle: exact hazard s/(16-j) over the theorem's mean draw cost
    s16 = ev['passed'].sum(1)
    mc = ev['out_tok'].mean(1)

    def oracle(t, r, k):
        j = np.arange(k)
        return s16[t] / (16 - j) / mc[t]
    curves['O'], _ = per_theorem_curves(ev, oev, oracle)
    n = len(ev['names'])
    w = np.ones(n)
    all16 = float(w @ U[0][:, 16])
    res = {'all16_cost': all16, 's_max': int((s16 > 0).sum()), 'solved': {}, 'comparisons': {}}
    for k, (cst, slv) in curves.items():
        res['solved'][k] = {str(f): solved_at(cst, slv, w, f * all16) for f in FRACS}
    rng = np.random.default_rng(0)
    bs = {k: {f: np.empty(B) for f in FRACS} for k in curves}
    for b in range(B):
        wb = np.bincount(rng.integers(0, n, n), minlength=n).astype(float)
        a16 = wb @ U[0][:, 16]
        for k, (cst, slv) in curves.items():
            for f in FRACS:
                bs[k][f][b] = solved_at(cst, slv, wb, f * a16)
    for a, bb in [('M1', 'U'), ('M1', 'S+L'), ('S+L', 'U'), ('O', 'U'), ('M1', 'S')]:
        for f in FRACS:
            dlt = bs[a][f] - bs[bb][f]
            res['comparisons'][f'{a}-{bb}@{f}'] = {
                'point': res['solved'][a][str(f)] - res['solved'][bb][str(f)],
                'ci95': [float(np.quantile(dlt, .025)), float(np.quantile(dlt, .975))]}
    res['cap_tokens'] = cap
    res['seconds'] = time.time() - t0
    json.dump(res, open(out, 'w'), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main(*sys.argv[1:5])
