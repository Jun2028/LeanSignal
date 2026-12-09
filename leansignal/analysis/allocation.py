#!/usr/bin/env python3
"""Theorem-level allocation replay: spread a sampling budget across theorems.

Per theorem, saved samples are drawn in random orders (the same orders for
every policy) and drawing stops at the first verified proof. Before each draw
a policy predicts the hazard q(t, j) = P(draw j+1 succeeds | j failed draws);
for a threshold lambda a theorem keeps drawing while the running minimum of q
stays >= lambda. Sweeping lambda gives a monotone budget-versus-solved curve.
Policies differ only in what q may use: the draw count (verifier only), the
statement, failed-draw lengths, or a model signal (prompt hidden state, or
confidence / hidden state of failed draws' prefixes). An oracle knows each
theorem's pass rate.

Commands:
  --self-test                                  synthetic checks with hand-computed answers
  run --run R --features D --out F --phase base   verifier, statement, trace-length and oracle policies
  run ... --phase full                         adds the model-signal policies and the decision rule
  run ... --phase full --rule replication --mde M
                                               also replays the signal-only variants and applies the
                                               replication rule (a test only where headroom > MDE)
  simulate --run R --out F                     planted theorem-level signal: power and MDE of the
                                               replication rule at budgets 0.2/0.3 (labels and lengths only)
  --family NAME                                keep only bank rows of that family (e.g. proofnet)

Only the valid split is accepted; the test split stays sealed.
Requires Python 3.9+ and numpy.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys
import time

for _var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '2')

import numpy as np  # noqa: E402

from leansignal.analysis import early_abort as ea
from leansignal.analysis import internal_signals as isg

POOL = 16
ORDERS = 500
TRAIN_ORDERS = 50
AUC_ORDERS = 50
GRID = 400
FOLDS = 5
PCA_DIM = 32
L2 = 1.0
LAYER = 27
PREFIXES = (512, 4096)
STEP1_J = (0, 1, 2, 4)
TARGETS = (0.95, 1.00)
BUDGET_FRACS = tuple(round(0.1 * k, 1) for k in range(1, 11))
BOOT = 2000
AUC_BOOT = 1000
FAMILY_SIZE = 10
MIN_SAVING = 0.05
MIN_HEADROOM = 0.15
# amendment 1 (dev log, before any model signal was computed)
MIN_COST = 100.0
BUDGETS_PRIMARY = (0.2, 0.3)
MIN_GAIN = 3.0
FAMILY_SIZE_AMENDED = 20
MODEL_POLICIES = ('M1_prompt_l27', 'M2_conf_512', 'M3_conf_4096', 'M4_probe_512', 'M5_probe_4096')
REPLICATION_POLICIES = MODEL_POLICIES + tuple(m + ':alone' for m in MODEL_POLICIES)
REPLICATION_BASES = ('U', 'S+L')
SIM_STRENGTHS = (0.2, 0.4, 0.6, 0.8, 0.9, 1.0)
SIM_DRAWS = 200
SIM_ORDERS = 100
SIM_BOOT = 200
SIM_POWER = 0.80


def z_quantile(p):
    """Inverse standard normal CDF (Acklam's rational approximation, |error| < 1.2e-9)."""
    a = (-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02,
         -3.066479806614716e+01, 2.506628277459239e+00)
    b = (-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01,
         -1.328068155288572e+01)
    c = (-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00,
         4.374664141464968e+00, 2.938163982698783e+00)
    d = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00)
    if p < 0.02425:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
            ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    if p > 1 - 0.02425:
        return -z_quantile(1 - p)
    q = p - 0.5
    r = q * q
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
        (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)


class Bank:
    """Arrays over theorems x samples, and replay orders."""

    def __init__(self, names, lengths, success, truncated, prompt_chars, orders=ORDERS, seed=0):
        self.names = list(names)
        self.L = np.asarray(lengths, float)
        self.Y = np.asarray(success, bool)
        self.T = np.asarray(truncated, bool)
        self.prompt_chars = np.asarray(prompt_chars, float)
        n, k = self.L.shape
        self.n, self.k = n, k
        self.s = self.Y.sum(1)
        rng = np.random.default_rng(seed)
        self.perm = np.argsort(rng.random((n, orders, k)), axis=2)
        self.Lo = np.take_along_axis(np.broadcast_to(self.L[:, None, :], self.perm.shape), self.perm, 2)
        Yo = np.take_along_axis(np.broadcast_to(self.Y[:, None, :], self.perm.shape), self.perm, 2)
        self.first = np.where(Yo.any(2), Yo.argmax(2), k)
        self.cum = np.concatenate([np.zeros((n, orders, 1)), np.cumsum(self.Lo, 2)], 2)
        self.folds = np.array([ea.fold_of(x, FOLDS) for x in self.names])
        self.inner = np.array([ea.fold_of('inner:' + x, FOLDS) for x in self.names])

    @classmethod
    def from_theorems(cls, theorems, **kw):
        return cls([t.name for t in theorems], [[s.length for s in t.samples] for t in theorems],
                   [[s.success for s in t.samples] for t in theorems],
                   [[s.kind == 'truncated' for s in t.samples] for t in theorems],
                   [t.prompt_chars for t in theorems], **kw)

    def ordered(self, v):
        """Per-sample values (n x k) in each replay order (n x orders x k)."""
        return np.take_along_axis(np.broadcast_to(v[:, None, :], self.perm.shape), self.perm, 2)


def outcome_for_draws(bank, ndraw):
    """Per theorem and order: (cost, solved) when at most ndraw draws are allowed (stop after first proof)."""
    taken = np.minimum(ndraw, bank.first + 1)
    cost = np.take_along_axis(bank.cum, taken[..., None], 2)[..., 0]
    return cost, (bank.first < ndraw)


def thresholds(q, n=GRID):
    u = np.unique(q)
    g = u if len(u) <= n else np.unique(np.quantile(q, np.linspace(0, 1, n)))
    return np.concatenate([[np.inf], g[::-1], [0.0]]) if g[0] > 0 else np.concatenate([[np.inf], g[::-1]])


def index_curve(bank, q, grid=None):
    """Per-theorem expected cost and solved (n x G) for thresholds sorted from strict (no draw) to loose (all)."""
    m = np.minimum.accumulate(q, axis=2)
    grid = thresholds(q) if grid is None else grid
    cost = np.empty((bank.n, len(grid)))
    solved = np.empty((bank.n, len(grid)))
    for g, lam in enumerate(grid):
        ndraw = (m >= lam).sum(2)
        c, s = outcome_for_draws(bank, ndraw)
        cost[:, g], solved[:, g] = c.mean(1), s.mean(1)
    return dict(cost=cost, solved=solved, grid=grid)


def cap_curve(bank):
    cost = np.empty((bank.n, bank.k + 1))
    solved = np.empty((bank.n, bank.k + 1))
    for c in range(bank.k + 1):
        cc, ss = outcome_for_draws(bank, np.full(bank.first.shape, c))
        cost[:, c], solved[:, c] = cc.mean(1), ss.mean(1)
    return dict(cost=cost, solved=solved, grid=np.arange(bank.k + 1, dtype=float))


def oracle_q(bank):
    j = np.arange(bank.k)
    q = bank.s[:, None] / (bank.k - j[None, :])
    return np.broadcast_to(q[:, None, :], (bank.n, bank.first.shape[1], bank.k)).copy()


def tokens_at(cost, solved, target):
    """Cheapest cost on the linearly interpolated curve (points in threshold order) with solved >= target."""
    order = np.argsort(cost, kind='stable')
    c, s = cost[order], np.maximum.accumulate(solved[order])
    ok = np.nonzero(s >= target - 1e-9)[0]
    if not len(ok):
        return math.inf
    g = ok[0]
    if g == 0 or s[g] == s[g - 1]:
        return float(c[g])
    return float(c[g - 1] + (target - s[g - 1]) / (s[g] - s[g - 1]) * (c[g] - c[g - 1]))


def solved_at(cost, solved, budget):
    order = np.argsort(cost, kind='stable')
    return float(np.interp(budget, cost[order], np.maximum.accumulate(solved[order])))


def curve_summary(bank, cur, w=None):
    """Totals, tokens at targets and given-up counts for one weighting of theorems (w = multiplicities)."""
    w = np.ones(bank.n) if w is None else w
    cost, solved = w @ cur['cost'], w @ cur['solved']
    s_max = float(w @ (bank.s > 0))
    out = {}
    for f in TARGETS:
        out[f] = tokens_at(cost, solved, f * s_max)
    return out, cost, solved, s_max


def given_up(bank, cur, target_tokens):
    """At the matched point: solvable theorems lost, never-solved given up before 16 draws, draws on never-solved."""
    cost, solved = cur['cost'].sum(0), cur['solved'].sum(0)
    order = np.argsort(cost, kind='stable')
    g = order[np.searchsorted(cost[order], target_tokens - 1e-6)] if np.isfinite(target_tokens) else order[-1]
    never = bank.s == 0
    lost = float((bank.s > 0).sum() - solved[g])
    draws_never = float(cur['cost'][never, g].sum())
    full_never = float(bank.L[never].sum())
    return dict(point_cost=float(cost[g]), solvable_lost=lost, never_tokens=draws_never,
                never_tokens_share_of_all16=draws_never / full_never if full_never else None)


def pca_fit(x, dim=PCA_DIM):
    mu = x.mean(0)
    xc = x - mu
    gram = xc @ xc.T
    vals, vecs = np.linalg.eigh(gram)
    top = np.argsort(vals)[::-1][:min(dim, len(vals))]
    keep = top[vals[top] > 1e-9 * max(vals.max(), 1e-30)]
    comps = (xc.T @ vecs[:, keep]) / np.sqrt(vals[keep])
    z = xc @ comps
    sd = z.std(0)
    sd[sd == 0] = 1
    return mu, comps, sd


def pca_apply(model, x):
    mu, comps, sd = model
    return ((x - mu) @ comps) / sd


def stage1(x_rows, rate_rows, row_theorem, train_mask, predict_rows):
    """PCA + logistic on fractional pass-rate targets; log-odds for predict_rows."""
    tr = train_mask[row_theorem]
    pca = pca_fit(x_rows[tr])
    w = ea.fit_logistic(pca_apply(pca, x_rows[tr]), rate_rows[tr], L2)
    p = ea.predict_logistic(w, pca_apply(pca, x_rows[predict_rows]))
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def stage1_crossfit(bank, x_rows, row_theorem):
    """Per row: outer out-of-fold log-odds, and, per outer fold, inner out-of-fold log-odds for training rows.

    Returns oof (rows,) and inner (FOLDS x rows) where inner[f] is valid on rows of theorems outside fold f."""
    rate = bank.s[row_theorem] / bank.k
    oof = np.full(len(row_theorem), np.nan)
    inner = np.full((FOLDS, len(row_theorem)), np.nan)
    rf = bank.folds[row_theorem]
    ri = bank.inner[row_theorem]
    for f in range(FOLDS):
        train_t = bank.folds != f
        oof[rf == f] = stage1(x_rows, rate, row_theorem, train_t, rf == f)
        for g in range(FOLDS):
            tr_t = train_t & (bank.inner != g)
            pred = (rf != f) & (ri == g)
            if pred.any():
                inner[f, pred] = stage1(x_rows, rate, row_theorem, tr_t, pred)
    return oof, inner


def prefix_mean(bank, v):
    """Mean of per-sample values over the failed draws so far (draws 0..j-1), and whether any exists.

    v: n x k with NaN where undefined. Returns (mean, present), each n x orders x k (decision before draw j)."""
    vo = bank.ordered(v)
    ok = ~np.isnan(vo)
    s = np.concatenate([np.zeros(vo.shape[:2] + (1,)), np.cumsum(np.where(ok, vo, 0.0), 2)[..., :-1]], 2)
    c = np.concatenate([np.zeros(vo.shape[:2] + (1,)), np.cumsum(ok, 2)[..., :-1]], 2)
    mean = np.where(c > 0, s / np.maximum(c, 1), 0.0)
    return mean, c > 0


def design(scalars, j_shape):
    """Hazard features: one-hot j, and per scalar (value, present-or-None): z, z*log(1+j), missing indicator."""
    k = j_shape[-1]
    j = np.broadcast_to(np.arange(k), j_shape)
    cols = [(j == i).astype(float) for i in range(1, k)]
    for val, present in scalars:
        val = np.broadcast_to(val, j_shape)
        cols += [val, val * np.log1p(j)]
        if present is not None:
            cols.append(1.0 - np.broadcast_to(present, j_shape))
    return np.stack(cols, -1) if cols else np.zeros(j_shape + (0,))


def fit_hazard(bank, scalar_fn):
    """Out-of-fold hazard q (n x orders x k). scalar_fn(fold) -> list of (value, present-or-None) arrays,
    broadcastable to n x orders x k, where training theorems' values are fit without fold `fold` and held-out
    values are out of fold. Stage 2 is fit on the first TRAIN_ORDERS orders of the training theorems."""
    R, k = bank.first.shape[1], bank.k
    full = (bank.n, R, k)
    q = np.empty(full)
    c = np.empty(full)
    j = np.arange(k)
    for f in range(FOLDS):
        sc = scalar_fn(f)
        tr, te = np.nonzero(bank.folds != f)[0], np.nonzero(bank.folds == f)[0]

        def take(a, idx, r):
            return np.broadcast_to(a, full)[idx][:, :r] if a is not None else None
        risk = j[None, None, :] <= bank.first[tr, :TRAIN_ORDERS, None]
        tr_sc, te_sc = [], []
        for val, present in sc:
            v_tr, p_tr = take(val, tr, TRAIN_ORDERS), take(present, tr, TRAIN_ORDERS)
            sel = risk if p_tr is None else risk & p_tr
            mu, sd = v_tr[sel].mean(), v_tr[sel].std()
            sd = sd if sd > 0 else 1.0
            for idx, r, out in ((tr, TRAIN_ORDERS, tr_sc), (te, R, te_sc)):
                v, pr = (take(val, idx, r) - mu) / sd, take(present, idx, r)
                out.append((np.where(pr, v, 0.0) if pr is not None else v, pr))
        X = design(tr_sc, risk.shape)
        y = (j[None, None, :] == bank.first[tr, :TRAIN_ORDERS, None])
        w = ea.fit_logistic(X[risk], y[risk].astype(float), L2)
        Xte = design(te_sc, (len(te), R, k)).reshape(-1, X.shape[-1])
        q[te] = ea.predict_logistic(w, Xte).reshape(len(te), R, k)
        xa = np.hstack([np.ones((int(risk.sum()), 1)), X[risk]])
        pen = np.full(xa.shape[1], L2)
        pen[0] = 0.0
        beta = np.linalg.solve(xa.T @ xa + np.diag(pen), xa.T @ bank.Lo[tr, :TRAIN_ORDERS][risk])
        c[te] = np.maximum(np.hstack([np.ones((len(Xte), 1)), Xte]) @ beta, MIN_COST).reshape(len(te), R, k)
    return q, c


def statement_scalars(bank):
    fam = [ea.family(x) for x in bank.names]
    cols = [np.log(np.maximum(bank.prompt_chars, 1))] + [np.array([float(a == f) for a in fam]) for f in ea.FAMILIES]
    return [(c[:, None, None], None) for c in cols]


def trace_scalars(bank):
    logl = np.log(bank.L)
    m1, p1 = prefix_mean(bank, logl)
    m2, _ = prefix_mean(bank, bank.T.astype(float))
    return [(m1, p1), (m2, None)]


def theorem_signal_scalar(bank, oof, inner_by_fold):
    """For a theorem-level stage-1 signal: per fold, held-out theorems get oof, training theorems inner values."""
    def get(f):
        v = np.where(bank.folds == f, oof, inner_by_fold[f])
        return (v[:, None, None], None)
    return get


def sample_signal_scalar(bank, oof_s, inner_s):
    """Sample-level stage-1 (or raw) values n x k (NaN = undefined), per fold, as mean over failed draws."""
    def get(f):
        v = np.where((bank.folds == f)[:, None], oof_s, inner_s[f] if inner_s is not None else oof_s)
        return prefix_mean(bank, v)
    return get


def weighted_auroc(score, pos, w):
    """AUROC of score for pos versus not-pos with row weights (ties count one half)."""
    order = np.argsort(score, kind='mergesort')
    s, p, ww = score[order], pos[order], w[order]
    wp, wn = np.where(p, ww, 0.0), np.where(p, 0.0, ww)
    Wp, Wn = wp.sum(), wn.sum()
    if Wp <= 0 or Wn <= 0:
        return None
    _, start = np.unique(s, return_index=True)
    gp = np.add.reduceat(wp, start)
    gn = np.add.reduceat(wn, start)
    below = np.concatenate([[0.0], np.cumsum(gn)[:-1]])
    return float((gp * (below + 0.5 * gn)).sum() / (Wp * Wn))


def step1_auroc(bank, score, j, boot_w, mixed_only=False):
    """AUROC of score (n x orders, higher = more likely never solved) for never versus solvable, over the
    first AUC_ORDERS orders, rows still unsolved after j failed draws. boot_w: list of theorem weight vectors."""
    R = AUC_ORDERS
    at = bank.first[:, :R] >= j
    keep_t = (bank.s < bank.k) if mixed_only else np.ones(bank.n, bool)
    at &= keep_t[:, None]
    sc = np.broadcast_to(score[:, :R], at.shape)
    ok = at & ~np.isnan(sc)
    ti = np.nonzero(ok)[0]
    vals = sc[ok]
    pos = bank.s[ti] == 0
    res = [weighted_auroc(vals, pos, w[ti]) for w in boot_w]
    point = res[0]
    rest = np.array([r for r in res[1:] if r is not None])
    return dict(auroc=point, rows=int(ok.sum()) / R, never=int(len(set(ti[pos]))),
                solvable=int(len(set(ti[~pos]))),
                low95=float(np.percentile(rest, 2.5)) if len(rest) else None,
                high95=float(np.percentile(rest, 97.5)) if len(rest) else None)


def spearman(a, b):
    ra = np.argsort(np.argsort(a)).astype(float)
    vals, inv = np.unique(b, return_inverse=True)
    order = np.argsort(b, kind='mergesort')
    ranks = np.empty(len(b))
    ranks[order] = np.arange(len(b))
    rb = np.array([ranks[inv == i].mean() for i in range(len(vals))])[inv]
    return float(np.corrcoef(ra, rb)[0, 1])


def compare(bank, curves, a, b, W, lo_q=2.5):
    """Saving of a over b at each target: point, bootstrap SE and quantiles (W: B x n multiplicities)."""
    out = {}
    pa, pb = curves[a], curves[b]
    ca, sa, cb, sb = W @ pa['cost'], W @ pa['solved'], W @ pb['cost'], W @ pb['solved']
    smax = W @ (bank.s > 0)
    base_a, _, _, s0 = curve_summary(bank, pa)
    base_b = curve_summary(bank, pb)[0]
    for f in TARGETS:
        d0 = (base_b[f] - base_a[f]) / base_b[f]
        ds = []
        for i in range(W.shape[0]):
            ta = tokens_at(ca[i], sa[i], f * smax[i])
            tb = tokens_at(cb[i], sb[i], f * smax[i])
            ds.append((tb - ta) / tb if np.isfinite(ta) and np.isfinite(tb) and tb > 0 else np.nan)
        ds = np.array(ds)
        out['%.2f' % f] = dict(saving=d0, tokens_a=base_a[f], tokens_b=base_b[f], se=float(np.nanstd(ds)),
                               low95=float(np.nanpercentile(ds, 2.5)), high95=float(np.nanpercentile(ds, 97.5)),
                               low_bonferroni=float(np.nanpercentile(ds, 100 * 0.05 / FAMILY_SIZE / 2)),
                               high_bonferroni=float(np.nanpercentile(ds, 100 - 100 * 0.05 / FAMILY_SIZE / 2)),
                               boot_failed=int(np.isnan(ds).sum()))
    full = W @ pa['cost'][:, -1:]
    full0 = pa['cost'][:, -1].sum()
    for bf in BUDGETS_PRIMARY:
        g0 = solved_at(pa['cost'].sum(0), pa['solved'].sum(0), bf * full0) - \
            solved_at(pb['cost'].sum(0), pb['solved'].sum(0), bf * full0)
        gs = np.array([solved_at(ca[i], sa[i], bf * full[i, 0]) - solved_at(cb[i], sb[i], bf * full[i, 0])
                       for i in range(W.shape[0])])
        out['budget%.1f' % bf] = dict(gain=float(g0), se=float(gs.std()), low95=float(np.percentile(gs, 2.5)),
                                      high95=float(np.percentile(gs, 97.5)),
                                      low_bonferroni=float(np.percentile(gs, 100 * 0.05 / FAMILY_SIZE_AMENDED / 2)))
    return out


def describe_curve(bank, cur):
    tok, cost, solved, smax = curve_summary(bank, cur)
    all16 = float(bank.L.sum(1).sum())
    full_cost = float(cur['cost'][:, -1].sum()) if cur['cost'].shape[1] else None
    cap16 = float(cap_curve_total(bank))
    out = dict(s_max=smax, tokens_at={'%.2f' % f: tok[f] for f in TARGETS},
               given_up={'%.2f' % f: given_up(bank, cur, tok[f]) for f in TARGETS},
               solved_at_budget={'%.1f' % b: solved_at(cost, solved, b * cap16) for b in BUDGET_FRACS},
               curve=dict(cost=cost.tolist(), solved=solved.tolist()), all16_cost_stop_first=cap16,
               all16_cost_no_stop=all16, max_cost=full_cost)
    return out


def cap_curve_total(bank):
    c, _ = outcome_for_draws(bank, np.full(bank.first.shape, bank.k))
    return c.mean(1).sum()


def load_signals(theorems, feat_dir):
    """prompt_last (n x d), DeepConf lowest group and pooled hidden state at each prefix (NaN / None if short)."""
    spec = json.loads((feat_dir.parent / 'features.json').read_text())
    if spec['features']['version'] != isg.FEATURE_VERSION or not spec['hash'].startswith(isg.FEATURE_HASH_PREFIX):
        raise SystemExit('Feature version or hash differs from prefill-v1')
    li = spec['features']['layers'].index(LAYER)
    index = {(r['name'], r['sample']): r for r in ea.read_jsonl(feat_dir / 'index.jsonl')}
    n, k = len(theorems), POOL
    prompt = None
    conf = {p: np.full((n, k), np.nan) for p in PREFIXES}
    hid = {p: {} for p in PREFIXES}
    bad = 0
    for ti, t in enumerate(theorems):
        for s in t.samples:
            row = index.get((t.name, s.index))
            if row is None:
                raise SystemExit('Features missing for %s %d' % (t.name, s.index))
            if row['token_ids_sha256'] != hashlib.sha256(json.dumps(s.token_ids).encode()).hexdigest():
                bad += 1
            z = np.load(feat_dir / row['file'])
            pos = list(z['positions'])
            h = z['hidden'][:, li].astype(np.float32)
            if prompt is None:
                prompt = np.zeros((n, h.shape[1]), np.float32)
            prompt[ti] += h[pos.index('prompt_last')] / len(t.samples)
            arrays = {key: z[key][:max(PREFIXES)] for key in ('top20_mean_logprob', 'logprob', 'entropy',
                                                              'mass_above')}
            for p in PREFIXES:
                if s.length > p:
                    conf[p][ti, s.index] = isg.confidence_features(arrays, p)['deepconf_lowest_group']
                    hid[p][(ti, s.index)] = h[pos.index('prefix_%d' % p)]
    if bad:
        raise SystemExit('%d feature files do not match the saved token ids' % bad)
    return prompt, conf, hid, dict(index_sha256=ea.sha_file(feat_dir / 'index.jsonl'), features_hash=spec['hash'])


def sample_stage1(bank, hid_p):
    """Pooled probe on failed samples longer than p: stage-1 log-odds of the theorem's pass rate for every sample
    longer than p (outer out-of-fold; inner out-of-fold per outer fold). Returns (oof n x k, inner F x n x k)."""
    keys = sorted(hid_p)
    ti = np.array([a for a, _ in keys])
    si = np.array([b for _, b in keys])
    x = np.stack([hid_p[kk] for kk in keys]).astype(float)
    failed = ~bank.Y[ti, si]
    rate = bank.s / bank.k
    oof = np.full((bank.n, bank.k), np.nan)
    inner = np.full((FOLDS, bank.n, bank.k), np.nan)
    for f in range(FOLDS):
        trf = (bank.folds[ti] != f) & failed
        te = bank.folds[ti] == f
        oof[ti[te], si[te]] = _fit_predict(x, rate[ti], trf, te)
        for g in range(FOLDS):
            tr = trf & (bank.inner[ti] != g)
            pr = (bank.folds[ti] != f) & (bank.inner[ti] == g)
            if pr.any():
                inner[f, ti[pr], si[pr]] = _fit_predict(x, rate[ti], tr, pr)
    return oof, inner


def _fit_predict(x, y, tr, pr):
    pca = pca_fit(x[tr])
    w = ea.fit_logistic(pca_apply(pca, x[tr]), y[tr], L2)
    p = np.clip(ea.predict_logistic(w, pca_apply(pca, x[pr])), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def build_policies(bank, phase, signals=None, signal_only_curves=False):
    """Return dict name -> curve, dict name -> q (for step 1), and stage-1 raw scores.

    signal_only_curves also replays the ':alone' variants (hazard on j and the signal, no statement terms)."""
    curves, qs, raw = {}, {}, {}
    curves['U'] = cap_curve(bank)
    st = statement_scalars(bank)
    tr_sc = trace_scalars(bank)
    qs['V'] = fit_hazard(bank, lambda f: [])
    qs['S'] = fit_hazard(bank, lambda f: st)
    qs['S+L'] = fit_hazard(bank, lambda f: st + tr_sc)
    qs['O'] = (oracle_q(bank), None)
    if phase == 'full':
        prompt, conf, hid = signals
        oof, inner = stage1_crossfit(bank, prompt.astype(float), np.arange(bank.n))
        m1 = theorem_signal_scalar(bank, oof, inner)
        raw['M1_prompt_l27'] = ('theorem', -oof)
        qs['M1_prompt_l27'] = fit_hazard(bank, lambda f: st + [m1(f)])
        qs['M1_prompt_l27:alone'] = fit_hazard(bank, lambda f: [m1(f)])
        for p, name in ((512, 'M2_conf_512'), (4096, 'M3_conf_4096')):
            g = sample_signal_scalar(bank, conf[p], None)
            raw[name] = ('sample', -conf[p])
            qs[name] = fit_hazard(bank, lambda f, g=g: st + [g(f)])
            qs[name + ':alone'] = fit_hazard(bank, lambda f, g=g: [g(f)])
        for p, name in ((512, 'M4_probe_512'), (4096, 'M5_probe_4096')):
            oof_s, inner_s = sample_stage1(bank, hid[p])
            g = sample_signal_scalar(bank, oof_s, inner_s)
            raw[name] = ('sample', -oof_s)
            qs[name] = fit_hazard(bank, lambda f, g=g: st + [g(f)])
            qs[name + ':alone'] = fit_hazard(bank, lambda f, g=g: [g(f)])
    for name, (q, c) in qs.items():
        if ':alone' in name and not signal_only_curves:
            continue
        if c is None:
            curves[name] = index_curve(bank, q)
        else:
            curves[name] = index_curve(bank, q / c)
            curves[name + '|hazard'] = index_curve(bank, q)
    return curves, qs, raw


def boot_matrix(n, boot, seed):
    rng = np.random.default_rng(seed)
    return np.stack([np.bincount(rng.integers(0, n, n), minlength=n) for _ in range(boot)]).astype(float)


def analyse(bank, phase, signals=None, boot=BOOT, auc_boot=AUC_BOOT, seed=0, rule='045', mde=None):
    replication = rule == 'replication'
    curves, qs, raw = build_policies(bank, phase, signals, signal_only_curves=replication)
    W = boot_matrix(bank.n, boot, seed)
    Wa = [np.ones(bank.n)] + list(boot_matrix(bank.n, auc_boot, seed + 1))
    res = dict(bank=dict(theorems=bank.n, s_max=int((bank.s > 0).sum()), never=int((bank.s == 0).sum()),
                         always=int((bank.s == bank.k).sum()), orders=bank.first.shape[1]))
    res['policies'] = {k: describe_curve(bank, c) for k, c in curves.items()}
    s1 = {}
    for name, (q, _) in qs.items():
        if name == 'O':
            continue
        s1[name] = {}
        for j in STEP1_J:
            s1[name]['j%d' % j] = step1_auroc(bank, -q[:, :, j], j, Wa)
        s1[name]['j0_never_vs_mixed'] = step1_auroc(bank, -q[:, :, 0], 0, Wa, mixed_only=True)
    for name, (kind, v) in raw.items():
        key = name + ':raw'
        s1[key] = {}
        for j in STEP1_J:
            if kind == 'theorem':
                sc = np.broadcast_to(v[:, None], bank.first.shape)
            else:
                if j == 0:
                    continue
                mean, present = prefix_mean(bank, v)
                sc = np.where(present[:, :, j], mean[:, :, j], np.nan)
            s1[key]['j%d' % j] = step1_auroc(bank, sc, j, Wa)
    res['step1'] = s1
    # addition
    sp = {}
    for name, (q, _) in qs.items():
        if name != 'O':
            sp[name] = dict(j0=spearman(q[:, :, 0].mean(1), bank.s), j1=spearman(
                q[bank.s < bank.k, :, 1].mean(1), bank.s[bank.s < bank.k]))
    res['spearman_pass_rate'] = sp
    cmp = {}
    for a, b in (('S', 'U'), ('V', 'U'), ('S+L', 'U'), ('S+L', 'S'), ('O', 'U'), ('O', 'S'),
                 ('S|hazard', 'U'), ('S+L|hazard', 'S|hazard')):
        cmp['%s_over_%s' % (a, b)] = compare(bank, curves, a, b, W)
    z = z_quantile(1 - 0.05 / FAMILY_SIZE / 2) + z_quantile(0.80)
    res['mde'] = {t: dict(se_S_over_U=cmp['S_over_U'][t]['se'], mde=z * cmp['S_over_U'][t]['se'], z=z)
                  for t in cmp['S_over_U'] if not t.startswith('budget')}
    za = z_quantile(1 - 0.05 / FAMILY_SIZE_AMENDED / 2) + z_quantile(0.80)
    res['mde_amended'] = {t: {('se_%s_over_U' % a): cmp['%s_over_U' % a][t]['se'] for a in ('S', 'V', 'S+L')}
                          for t in cmp['S_over_U']}
    for t, d in res['mde_amended'].items():
        d['mde'] = za * max(v for v in d.values())
        d['z'] = za
    res['headroom_budget'] = {}
    for bf in BUDGETS_PRIMARY:
        pol = res['policies']
        res['headroom_budget']['budget%.1f' % bf] = dict(
            oracle_minus_U=pol['O']['solved_at_budget']['%.1f' % bf] - pol['U']['solved_at_budget']['%.1f' % bf])
    res['headroom'] = {}
    for t in [x for x in cmp['O_over_U'] if not x.startswith('budget')]:
        tu, ts = res['policies']['U']['tokens_at'][t], res['policies']['S']['tokens_at'][t]
        to = res['policies']['O']['tokens_at'][t]
        res['headroom'][t] = dict(verifier_only=(tu - to) / tu, after_statement=(ts - to) / ts)
    if phase == 'full':
        for m in MODEL_POLICIES:
            for base in ('U', 'S', 'S+L'):
                cmp['%s_over_%s' % (m, base)] = compare(bank, curves, m, base, W)
            cmp['%s|hazard_over_S|hazard' % m] = compare(bank, curves, m + '|hazard', 'S|hazard', W)
        res['decision_frozen'] = decide_frozen(cmp, res['headroom'])
        res['decision'] = decide(cmp, res['headroom'], res['headroom_budget'])
        if replication:
            for m in REPLICATION_POLICIES:
                if ':alone' in m:
                    for base in REPLICATION_BASES:
                        cmp['%s_over_%s' % (m, base)] = compare(bank, curves, m, base, W)
            res['decision_replication'] = decide_replication(cmp, res['headroom_budget'], mde)
    res['comparisons'] = cmp
    return res


def decide_frozen(cmp, headroom):
    """The plan's rule as frozen: hazard index, saving over S at matched solved sets, 10 comparisons."""
    passing = []
    for m in MODEL_POLICIES:
        for t, d in cmp['%s|hazard_over_S|hazard' % m].items():
            if t.startswith('budget'):
                continue
            ok = d['low_bonferroni'] > 0 and d['saving'] >= MIN_SAVING and headroom[t]['verifier_only'] >= MIN_HEADROOM
            if ok:
                passing.append(dict(policy=m, target=t, saving=d['saving'], low_bonferroni=d['low_bonferroni'],
                                    beats_trace_length=cmp['%s_over_S+L' % m][t]['saving'] > 0))
    return dict(verdict='GO' if passing else 'KILL', passing=passing,
                rule='Bonferroni lower bound > 0 and saving >= %.2f over S, verifier-only headroom >= %.2f'
                % (MIN_SAVING, MIN_HEADROOM))


def decide(cmp, headroom, headroom_budget):
    """Amendment 1: cost-aware index; M must beat both U and S on one of 4 statistics, 20 comparisons."""
    q = 100 * 0.05 / FAMILY_SIZE_AMENDED / 2
    passing = []
    for m in MODEL_POLICIES:
        for t in cmp['%s_over_U' % m]:
            ok, rows = True, {}
            for base in ('U', 'S'):
                d = cmp['%s_over_%s' % (m, base)][t]
                if t.startswith('budget'):
                    good = d['low_bonferroni'] > 0 and d['gain'] >= MIN_GAIN
                    room = headroom_budget[t]['oracle_minus_U'] >= 2 * MIN_GAIN
                else:
                    good = d['saving'] >= MIN_SAVING and d['low_bonferroni'] > 0
                    room = headroom[t]['verifier_only'] >= MIN_HEADROOM
                ok &= good and room
                rows[base] = d
            if ok:
                sl = cmp['%s_over_S+L' % m][t]
                passing.append(dict(policy=m, statistic=t, over=rows,
                                    beats_trace_length=(sl.get('gain', sl.get('saving')) or 0) > 0))
    return dict(verdict='GO' if passing else 'KILL', passing=passing, bonferroni_quantile=q,
                rule='over both U and S: Bonferroni (20) lower bound > 0 and saving >= %.2f at a matched solved set '
                '(verifier-only headroom >= %.2f) or gain >= %.0f solved at budget 0.2/0.3 of all-16 cost '
                '(oracle minus U >= %.0f)' % (MIN_SAVING, MIN_HEADROOM, MIN_GAIN, 2 * MIN_GAIN))


def decide_replication(cmp, headroom_budget, mde):
    """Descriptive unless the oracle's headroom over U at a budget exceeds that budget's planted-simulation MDE;
    where claimed, GO if a replication policy beats both U and S+L there (Bonferroni-20 lower bound > 0, gain >= 3)."""
    out = dict(rule='per budget 0.2/0.3 of the all-16 cost: a test only if oracle minus U > MDE (planted simulation, '
               'same bank); then GO if some policy in %d over both %s has Bonferroni (20) lower bound > 0 and gain '
               '>= %.0f solved theorems' % (len(REPLICATION_POLICIES), ' and '.join(REPLICATION_BASES), MIN_GAIN),
               budgets={})
    passing = []
    for bf in BUDGETS_PRIMARY:
        key = 'budget%.1f' % bf
        room = headroom_budget[key]['oracle_minus_U']
        m = (mde or {}).get(key)
        claimed = m is not None and room > m
        out['budgets'][key] = dict(oracle_minus_U=room, mde=m, claimed_as_test=claimed)
        for pol in REPLICATION_POLICIES:
            rows = {b: cmp['%s_over_%s' % (pol, b)][key] for b in REPLICATION_BASES}
            ok = all(r['low_bonferroni'] > 0 and r['gain'] >= MIN_GAIN for r in rows.values())
            if ok:
                passing.append(dict(policy=pol, statistic=key, claimed_as_test=claimed, over=rows))
    if not any(b['claimed_as_test'] for b in out['budgets'].values()):
        out['verdict'] = 'DESCRIPTIVE'
    else:
        out['verdict'] = 'GO' if any(p['claimed_as_test'] for p in passing) else 'KILL'
    out['passing'] = passing
    return out


def planted_signal(s, k, strength, noise):
    """Theorem-level score with correlation `strength` to the standardised empirical logit of the pass rate."""
    x = np.log((s + 0.5) / (k - s + 0.5))
    x = (x - x.mean()) / (x.std() or 1.0)
    return strength * x + math.sqrt(max(0.0, 1 - strength ** 2)) * noise


def budget_gains(cur_a, cur_b, W):
    """Gain in solved theorems of a over b at each primary budget: point and per bootstrap weighting (B x n)."""
    out = {}
    full0 = cur_a['cost'][:, -1].sum()
    full = W @ cur_a['cost'][:, -1]
    ca, sa, cb, sb = W @ cur_a['cost'], W @ cur_a['solved'], W @ cur_b['cost'], W @ cur_b['solved']
    for bf in BUDGETS_PRIMARY:
        g0 = solved_at(cur_a['cost'].sum(0), cur_a['solved'].sum(0), bf * full0) - \
            solved_at(cur_b['cost'].sum(0), cur_b['solved'].sum(0), bf * full0)
        gs = np.array([solved_at(ca[i], sa[i], bf * full[i]) - solved_at(cb[i], sb[i], bf * full[i])
                       for i in range(W.shape[0])])
        out['budget%.1f' % bf] = (float(g0), gs)
    return out


def simulate(theorems, n=None, draws=SIM_DRAWS, strengths=SIM_STRENGTHS, orders=SIM_ORDERS, boot=SIM_BOOT, seed=0):
    """Power of the replication rule for a planted theorem-level signal, at n theorems resampled from the bank.

    Per draw: resample n theorems with replacement, plant a score per strength (same noise for every strength),
    fit the signal-only hazard and cost model (out of fold, as M1:alone), replay with the cost-aware index, and
    take the gain over U at each budget. Detected = gain >= MIN_GAIN and normal-approximation Bonferroni-20 lower
    bound (bootstrap SE over theorems, fit held fixed) > 0. MDE at a budget = the mean gain at the weakest strength
    with power >= SIM_POWER (None if none). The oracle's headroom is reported per draw."""
    rng = np.random.default_rng(seed)
    full = Bank.from_theorems(theorems, orders=1)
    n = full.n if n is None else n
    z = z_quantile(1 - 0.05 / FAMILY_SIZE_AMENDED / 2)
    rec = {r: {('budget%.1f' % b): dict(gain=[], detected=[]) for b in BUDGETS_PRIMARY} for r in strengths}
    oracle = {('budget%.1f' % b): [] for b in BUDGETS_PRIMARY}
    for d in range(draws):
        idx = rng.integers(0, full.n, n)
        names = ['%s#%d' % (full.names[i], c) for c, i in enumerate(idx)]
        bank = Bank(names, full.L[idx], full.Y[idx], full.T[idx], full.prompt_chars[idx], orders=orders,
                    seed=int(rng.integers(1 << 31)))
        bank.folds = full.folds[idx]
        bank.inner = full.inner[idx]
        W = boot_matrix(n, boot, int(rng.integers(1 << 31)))
        u = cap_curve(bank)
        o = index_curve(bank, oracle_q(bank))
        for key, (g0, _) in budget_gains(o, u, W[:1]).items():
            oracle[key].append(g0)
        noise = rng.normal(size=n)
        for r in strengths:
            sc = planted_signal(bank.s, bank.k, r, noise)
            q, c = fit_hazard(bank, lambda f: [(sc[:, None, None], None)])
            cur = index_curve(bank, q / c)
            for key, (g0, gs) in budget_gains(cur, u, W).items():
                rec[r][key]['gain'].append(g0)
                rec[r][key]['detected'].append(bool(g0 >= MIN_GAIN and g0 - z * gs.std() > 0))
    out = dict(theorems_in_bank=full.n, n=n, draws=draws, orders=orders, boot=boot, seed=seed, z_bonferroni=z,
               min_gain=MIN_GAIN, power_required=SIM_POWER, strengths={}, oracle_minus_U={}, mde={})
    for key, v in oracle.items():
        out['oracle_minus_U'][key] = dict(mean=float(np.mean(v)), low=float(np.percentile(v, 2.5)),
                                          high=float(np.percentile(v, 97.5)))
    for r in strengths:
        out['strengths']['%.2f' % r] = {key: dict(mean_gain=float(np.mean(v['gain'])), sd_gain=float(np.std(v['gain'])),
                                                  power=float(np.mean(v['detected'])))
                                        for key, v in rec[r].items()}
    for b in BUDGETS_PRIMARY:
        key = 'budget%.1f' % b
        hit = [r for r in strengths if out['strengths']['%.2f' % r][key]['power'] >= SIM_POWER]
        out['mde'][key] = out['strengths']['%.2f' % hit[0]][key]['mean_gain'] if hit else None
        out.setdefault('mde_strength', {})[key] = hit[0] if hit else None
    return out


def self_test():
    rng = np.random.default_rng(1)
    b = Bank(['a', 'b'], [[10, 20, 30], [5, 5, 5]], [[False, True, False], [False, False, False]],
             np.zeros((2, 3), bool), [100, 100], orders=4000, seed=3)
    cap = cap_curve(b)
    assert abs(cap['cost'][0, 1] - 20) < 0.6 and abs(cap['solved'][0, 1] - 1 / 3) < 0.03
    assert abs(cap['cost'][0, 3] - 40) < 1.0 and cap['solved'][0, 3] == 1.0
    assert cap['cost'][1, 3] == 15 and cap['solved'][1, 3] == 0
    cur = index_curve(b, oracle_q(b))
    tok = curve_summary(b, cur)[0]
    assert abs(tok[1.0] - 40) < 1.0, tok
    assert tokens_at(np.array([0, 10, 20.]), np.array([0, 1, 3.]), 2) == 15
    assert tokens_at(np.array([0, 10.]), np.array([0, 1.]), 2) == math.inf
    sc, y = rng.normal(size=60).round(1), rng.random(60) < 0.4
    assert abs(weighted_auroc(sc, y, np.ones(60)) - ea.auroc(sc, y)) < 1e-12
    w = rng.integers(0, 3, 60).astype(float)
    rep = np.repeat(np.arange(60), w.astype(int))
    assert abs(weighted_auroc(sc, y, w) - ea.auroc(sc[rep], y[rep])) < 1e-12
    assert abs(z_quantile(0.975) - 1.959964) < 1e-5 and abs(z_quantile(0.8) - 0.841621) < 1e-5
    n, k = 200, POOL
    rate = np.where(rng.random(n) < 0.2, 0.0, rng.beta(1, 1, n))
    Y = rng.random((n, k)) < rate[:, None]
    L = np.where(Y, rng.integers(500, 3000, (n, k)), rng.integers(2000, 20000, (n, k))).astype(float)
    sb = Bank(['t%03d' % i for i in range(n)], L, Y, np.zeros((n, k), bool), rng.integers(100, 400, n), orders=60)
    good = (sb.s == 0) + 0.3 * rng.normal(size=n)
    null = rng.normal(size=n)
    qv, cv = fit_hazard(sb, lambda f: [])
    qg, _ = fit_hazard(sb, lambda f: [(good[:, None, None], None)])
    qn, _ = fit_hazard(sb, lambda f: [(null[:, None, None], None)])
    assert abs(cv[:, :, 0].mean() - sb.L.mean()) < 0.05 * sb.L.mean()
    curves = dict(U=cap_curve(sb), V=index_curve(sb, qv), G=index_curve(sb, qg), N=index_curve(sb, qn),
                  O=index_curve(sb, oracle_q(sb)))
    t = {k_: curve_summary(sb, c)[0][0.95] for k_, c in curves.items()}
    assert t['O'] <= t['G'] < 0.9 * t['V'], t
    assert abs(t['V'] - t['U']) / t['U'] < 0.05, t
    assert abs(t['N'] - t['V']) / t['V'] < 0.08, t
    Wb = boot_matrix(sb.n, 50, 0)
    c = compare(sb, curves, 'G', 'V', Wb)['0.95']
    assert c['low95'] > 0 and c['saving'] > 0.1, c
    a = step1_auroc(sb, -qg[:, :, 1], 1, [np.ones(n)] + list(boot_matrix(n, 30, 1)))
    a0 = step1_auroc(sb, -qn[:, :, 1], 1, [np.ones(n)])
    assert a['auroc'] > 0.85 and abs(a0['auroc'] - 0.5) < 0.12, (a, a0)
    v = np.arange(sb.n * k, dtype=float).reshape(sb.n, k)
    mean, present = prefix_mean(sb, v)
    vo = sb.ordered(v)
    assert not present[:, :, 0].any() and np.allclose(mean[:, :, 3], vo[:, :, :3].mean(2))
    x = rng.normal(size=(n, 50)) + (sb.s / k)[:, None] * 6 * (np.arange(50) == 0)
    oof, inner = stage1_crossfit(sb, x, np.arange(n))
    assert ea.auroc(oof, sb.s > k / 2) > 0.8 and np.isnan(inner[0, sb.folds == 0]).all()
    assert not np.isnan(inner[0, sb.folds != 0]).any()
    ths = [ea.Theorem('t%03d' % i, [ea.Sample(j, float(L[i, j]), bool(Y[i, j])) for j in range(k)], 200)
           for i in range(80)]
    sim = simulate(ths, n=80, draws=2, strengths=(0.0, 1.0), orders=20, boot=20)
    g = {r: sim['strengths'][r]['budget0.2']['mean_gain'] for r in ('0.00', '1.00')}
    assert g['1.00'] > g['0.00'] + 2, g
    assert all(v is None or v >= MIN_GAIN for v in sim['mde'].values()), sim['mde']
    assert sim['oracle_minus_U']['budget0.2']['mean'] >= g['1.00'] - 1e-6, (sim['oracle_minus_U'], g)
    row = dict(low_bonferroni=1.0, gain=5.0)
    cmp9 = {'%s_over_%s' % (m, b): {'budget0.2': row, 'budget0.3': dict(low_bonferroni=-1.0, gain=5.0)}
            for m in REPLICATION_POLICIES for b in REPLICATION_BASES}
    hb = {'budget0.2': dict(oracle_minus_U=10.0), 'budget0.3': dict(oracle_minus_U=10.0)}
    assert decide_replication(cmp9, hb, None)['verdict'] == 'DESCRIPTIVE'
    assert decide_replication(cmp9, hb, {'budget0.2': 12.0, 'budget0.3': None})['verdict'] == 'DESCRIPTIVE'
    assert decide_replication(cmp9, hb, {'budget0.2': 8.0, 'budget0.3': None})['verdict'] == 'GO'
    assert decide_replication(cmp9, hb, {'budget0.2': None, 'budget0.3': 8.0})['verdict'] == 'KILL'
    print('self-test passed')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('command', nargs='?', choices=('run', 'simulate'))
    ap.add_argument('--run', type=Path)
    ap.add_argument('--split', default='valid')
    ap.add_argument('--features', type=Path, help='feature split directory, e.g. <features>/bank/valid')
    ap.add_argument('--phase', choices=('base', 'full'), default='base')
    ap.add_argument('--out', type=Path)
    ap.add_argument('--boot', type=int, default=BOOT)
    ap.add_argument('--family', help='keep only bank rows of this family (e.g. proofnet)')
    ap.add_argument('--rule', choices=('045', 'replication'), default='045',
                    help='replication: also replay signal-only variants and apply the replication rule')
    ap.add_argument('--mde', type=Path, help='simulate output on the same bank (replication rule)')
    ap.add_argument('--n', type=int, help='simulate: theorems per resample (default: the bank size)')
    ap.add_argument('--draws', type=int, default=SIM_DRAWS)
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return
    if a.split != 'valid':
        raise SystemExit('Only the valid split is accepted; the test split is sealed')
    if not (a.command and a.run and a.out):
        ap.error('run, --run and --out are required')
    started, cpu0 = time.monotonic(), time.process_time()
    full_phase = a.command == 'run' and a.phase == 'full'
    theorems, bank_rep = ea.load_bank(a.run, a.split, POOL, keep_tokens=full_phase, family=a.family)
    if a.command == 'simulate':
        result = dict(script='leansignal/analysis/allocation.py', command='simulate', split=a.split, bank_report=bank_rep,
                      simulation=simulate(theorems, n=a.n, draws=a.draws))
    else:
        bank = Bank.from_theorems(theorems)
        result = dict(script='leansignal/analysis/allocation.py', phase=a.phase, rule=a.rule, split=a.split, bank_report=bank_rep)
        signals, mde = None, None
        if a.mde:
            sim_doc = json.loads(a.mde.read_text())
            if sim_doc['bank_report']['input_sha256'] != bank_rep['input_sha256']:
                raise SystemExit('the MDE simulation was run on different inputs')
            mde = sim_doc['simulation']['mde']
            result['mde_input'] = dict(path=str(a.mde), sha256=ea.sha_file(a.mde), mde=mde)
        if full_phase:
            prompt, conf, hid, frep = load_signals(theorems, a.features)
            result['features'] = dict(frep, dir=str(a.features))
            signals = (prompt, conf, hid)
        result.update(analyse(bank, a.phase, signals, boot=a.boot, rule=a.rule, mde=mde))
    result['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                             cpu_seconds=time.process_time() - cpu0,
                             peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                             gpu_seconds=0, api_calls=0, lean_processes=0)
    a.out.write_text(json.dumps(result, default=float) + '\n')
    print(json.dumps(dict(phase=a.phase, compute=result['compute']), indent=1))


if __name__ == '__main__':
    sys.exit(main())
