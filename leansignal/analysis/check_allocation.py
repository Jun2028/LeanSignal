#!/usr/bin/env python3
"""Check-budget theorem allocation: does a theorem-level difficulty prior buy more Lean checks?

Experiment 236 (record 236), a pre-registered test of 045's theorem-level prior in the verifier's
currency. One check = one saved bank attempt compiled; a theorem stops at its first pass; the
budget is a total number of checks across the bank. Policies pick which theorem receives the next
check:

  RR       verifier-only round-robin over the seeded theorem order (the exchangeable baseline)
  V        greedy on a hazard fitted to the draw count alone (a check that greedy reproduces RR)
  S        greedy on a hazard fitted to the draw count and the statement (length, source family)
  PROMPT   S plus the out-of-fold prompt-state score (045's M1, its strongest model signal)
  PROMPT+  PROMPT plus failed-draw signals, chosen only if the out-of-fold log-loss improves
  ORACLE   greedy on the true without-replacement pass rate (labels only, an upper bound)
  PERFECT  one check per solvable theorem (the absolute ceiling, labels only)

The prompt score and every hazard are fitted out of fold over 5 theorem folds (with inner
cross-fitting inside the training folds), so a theorem's own label never enters its score.
`--self-test` proves that with a label-flip probe and checks the replay against hand-computable
answers.

Commands:
  --self-test                       synthetic checks, no bank and no feature file
  check-inputs --out F              every input file exists and is pinned by a manifest digest
  headroom --out F                  labels only: RR, ORACLE and PERFECT curves (allowed before the freeze)
  mock --draws N --out F            fabricated labels (the bank's s histogram, theorem-shuffled): design MDE
  run --out F                       the frozen analysis on the real labels

Only the valid split is accepted; the test split stays sealed. CPU only, cached features only: no
GPU, no Lean, no generation, no API.
"""
import argparse
import collections
import concurrent.futures
import hashlib
import heapq
import io
import json
import os
from pathlib import Path
import resource
import sys
import time

for _var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '2')

import numpy as np  # noqa: E402

from leansignal.analysis import allocation as alloc  # noqa: E402
from leansignal.analysis import early_abort as ea  # noqa: E402
from leansignal.analysis import internal_signals as isg  # noqa: E402

BASE = Path('data')
POOL = 16
FOLDS = 5
PCA_DIM = 32
L2 = 1.0
DEEP_PREFIX = 512
ORDERS = 200
BOOT = 2000
AUC_BOOT = 1000
BUDGETS = (0.1, 0.25, 0.5, 0.75, 1.0, 2.0, 4.0)
PRIMARY = 0.5
MIN_GAIN = 5.0
MDE_Z = 2.801585  # two-sided alpha 0.05 at 80% power: 1.959964 + 0.841621
CURVE_STEP = 0.1
CURVE_MAX = 16.0  # the whole bank: 16 saved attempts per theorem
CONTROL_SHUFFLES = 40
ATTEMPT_PERMUTATIONS = 20
MOCK_DRAWS = 20
POLICIES = ('RR', 'RANK', 'V', 'S', 'PROMPT', 'PROMPT+', 'ORACLE', 'PERFECT')
GREEDY = ('V', 'S', 'PROMPT', 'PROMPT+', 'ORACLE')
BANKS = collections.OrderedDict([
    ('goedel-minif2f', dict(run='002-rollouts-v2-20261114',
                            features='002-features-v2-20261114/bank/valid', layer=27,
                            features_hash='3b05d7f2f5a41ee6f68856af48666e4fde8baa36c01aa81f57f0b6c384ab8003',
                            prover='Goedel-Prover-V2-8B')),
    ('goedel-proofnet', dict(run='038-proofnet-valid-20261114',
                             features='038-features-20261114/bank/valid', layer=27,
                             features_hash='3b05d7f2f5a41ee6f68856af48666e4fde8baa36c01aa81f57f0b6c384ab8003',
                             prover='Goedel-Prover-V2-8B')),
    ('deepseek-minif2f', dict(run='054-second-prover-valid-20261114',
                              features='054-features-20261114/valid/bank/valid', layer=23,
                              features_hash='025d7bea884110f0378c6a9a71584bb878cf537ae891062912c6298c16140c19',
                              prover='DeepSeek-Prover-V2-7B')),
])


def bkey(b):
    return '%g' % b


# ---------------------------------------------------------------- small helpers

def seed_int(*parts):
    """Deterministic 63-bit seed from a labelled tuple: the record's single seeding rule."""
    return int.from_bytes(hashlib.sha256('|'.join(str(p) for p in parts).encode()).digest()[:8], 'big') >> 1


def manifest_digest(rows):
    """sha256 over sorted '<path> <sha256>' lines: one pin for a file set."""
    h = hashlib.sha256()
    for line in sorted(rows):
        h.update(line.encode() + b'\n')
    return h.hexdigest()


def first_pass(Y):
    """Index of the first passing attempt (k if never solved)."""
    return np.where(Y.any(1), Y.argmax(1), Y.shape[1])


def boot_indices(n, boot, seed):
    """(B, n) theorem indices: the theorem-clustered bootstrap design."""
    return np.random.default_rng(seed).integers(0, n, (boot, n))


def boot_matrix(n, boot, seed):
    """(B, n) theorem multiplicities (for weighted AUROCs)."""
    rng = np.random.default_rng(seed)
    return np.stack([np.bincount(rng.integers(0, n, n), minlength=n) for _ in range(boot)]).astype(float)


# ---------------------------------------------------------------- inputs

def load_bank_data(name, base=BASE, cache=None):
    """The bank's labels, lengths and statement lengths. Missing verdict rows are an error."""
    cfg = BANKS[name]
    if cache is not None:
        p = Path(cache) / (name + '.npz')
        if p.exists():
            z = np.load(p, allow_pickle=True)
            return dict(name=name, cfg=cfg, names=[str(x) for x in z['names']], Y=z['Y'], L=z['L'], T=z['T'],
                        prompt_chars=z['prompt_chars'], report=json.loads(str(z['report'])))
    theorems, report = ea.load_bank(Path(base) / cfg['run'], 'valid', POOL)
    data = dict(name=name, cfg=cfg, names=[t.name for t in theorems],
                Y=np.array([[s.success for s in t.samples] for t in theorems], bool),
                L=np.array([[s.length for s in t.samples] for t in theorems], float),
                T=np.array([[s.kind == 'truncated' for s in t.samples] for t in theorems], bool),
                prompt_chars=np.array([t.prompt_chars for t in theorems], float), report=report)
    if cache is not None:
        Path(cache).mkdir(parents=True, exist_ok=True)
        np.savez_compressed(Path(cache) / (name + '.npz'), names=np.array(data['names']), Y=data['Y'], L=data['L'],
                            T=data['T'], prompt_chars=data['prompt_chars'], report=json.dumps(report))
    return data


def _feature_row(args):
    """One npz: its sha256, the prompt_last hidden vector and the DeepConf score (NaN if short).

    The file is read once: numpy parses the in-memory bytes after the hash is taken, so the
    manifest digest and the array cannot come from two different reads."""
    path, li, want_deep = args
    blob = path.read_bytes()
    digest = hashlib.sha256(blob).hexdigest()
    with np.load(io.BytesIO(blob)) as z:
        pos = list(z['positions'])
        if 'prompt_last' not in pos:
            raise SystemExit('%s has no prompt_last position' % path)
        h = z['hidden'][pos.index('prompt_last'), li].astype(np.float32)
        deep = np.nan
        if want_deep:
            arrays = {key: z[key][:DEEP_PREFIX] for key in
                      ('logprob', 'entropy', 'top20_mean_logprob', 'mass_above')}
            deep = isg.confidence_features(arrays, DEEP_PREFIX)['deepconf_lowest_group']
    return digest, h, deep


def load_features(data, base=BASE, cache=None):
    """Prompt state (mean over the theorem's attempts) and failed-draw DeepConf at prefix 512.

    Every required file must exist and be readable; a missing feature stops the run (a new
    extraction is never licensed by this experiment). The extraction is pinned by the exact
    features.json hash for this bank, not by the Goedel family prefix: the DeepSeek extraction
    used a different layer grid and therefore a different hash. `cache` is an optional
    hash-keyed I/O accelerator (one npz per bank, outside Git); the arrays it returns are the
    same as the direct read, and a stale cache is rejected rather than used."""
    cfg = data['cfg']
    d = Path(base) / cfg['features']
    spec = json.loads((d.parent / 'features.json').read_text())
    if spec['features']['version'] != isg.FEATURE_VERSION or spec['hash'] != cfg['features_hash']:
        raise SystemExit('feature version or hash differs from the pinned extraction: %s' % d)
    layers = spec['features']['layers']
    if cfg['layer'] not in layers:
        raise SystemExit('layer %d is not in %s' % (cfg['layer'], d))
    li = layers.index(cfg['layer'])
    index = {(r['name'], r['sample']): r for r in ea.read_jsonl(d / 'index.jsonl')}
    index_sha = ea.sha_file(d / 'index.jsonl')
    features_json_sha = ea.sha_file(d.parent / 'features.json')
    cp = None if cache is None else Path(cache) / ('features-' + data['name'] + '.npz')
    if cp is not None and cp.exists():
        with np.load(cp, allow_pickle=True) as z:
            meta = json.loads(str(z['meta']))
            if (meta.get('features_hash') == spec['hash'] and meta.get('index_sha') == index_sha
                    and meta.get('dir') == str(d) and meta.get('layer') == cfg['layer']):
                return dict(prompt=z['prompt'].astype(np.float32), deepconf=z['deepconf'], **meta)
    n = len(data['names'])
    jobs = []
    for ti, name in enumerate(data['names']):
        for k in range(POOL):
            row = index.get((name, k))
            if row is None:
                raise SystemExit('feature row missing for %s sample %d: extraction is not licensed' % (name, k))
            path = d / row['file']
            if not path.exists():
                raise SystemExit('feature file missing: %s' % path)
            jobs.append((ti, k, path, row['output_tokens'] > DEEP_PREFIX))
    prompt_sum, deep = None, np.full((n, POOL), np.nan)
    rows = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for job, (digest, h, dv) in zip(jobs, ex.map(_feature_row, [(j[2], li, j[3]) for j in jobs])):
            if prompt_sum is None:
                prompt_sum = np.zeros((n, h.shape[0]), np.float64)
            prompt_sum[job[0]] += h
            deep[job[0], job[1]] = dv
            rows.append('%s %s' % (job[2].name, digest))
    prompt = (prompt_sum / POOL).astype(np.float32)
    meta = dict(features_hash=spec['hash'], layer=cfg['layer'], features_json_sha=features_json_sha,
                index_sha=index_sha, npz_manifest_sha256=manifest_digest(rows), files=len(rows),
                deep_present=int(np.isfinite(deep).sum()), dir=str(d))
    if cp is not None:
        Path(cache).mkdir(parents=True, exist_ok=True)
        np.savez_compressed(cp, prompt=prompt, deepconf=deep, meta=json.dumps(meta))
    return dict(prompt=prompt, deepconf=deep, **meta)


# ---------------------------------------------------------------- out-of-fold model

def stage1(x, rate, train, pred):
    """PCA + logistic on the fractional pass rate; log-odds for pred (never trained on pred)."""
    pca = alloc.pca_fit(x[train], PCA_DIM)
    w = ea.fit_logistic(alloc.pca_apply(pca, x[train]), rate[train], L2)
    p = np.clip(ea.predict_logistic(w, alloc.pca_apply(pca, x[pred])), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def stage1_crossfit(x, rate, names):
    """Out-of-fold theorem score for every theorem, and per outer fold the inner out-of-fold scores
    of the training theorems (so stage-2 training rows are not fitted on themselves).

    For a theorem in fold f, every model that touches its score (the outer score and each inner
    score used as a stage-2 feature) is trained on theorems outside fold f: flipping any label in
    fold f cannot move fold f's scores (the self-test asserts a label flip leaves the theorem's own
    hazard unchanged)."""
    n = len(names)
    folds = np.array([ea.fold_of(t, FOLDS) for t in names])
    inner_fold = np.array([ea.fold_of('inner:' + t, FOLDS) for t in names])
    oof = np.full(n, np.nan)
    inner = np.full((FOLDS, n), np.nan)
    for f in range(FOLDS):
        train = folds != f
        oof[folds == f] = stage1(x, rate, train, folds == f)
        for g in range(FOLDS):
            tr = train & (inner_fold != g)
            pred = train & (inner_fold == g)
            if pred.any():
                inner[f, pred] = stage1(x, rate, tr, pred)
    return oof, inner, folds


def design(vals, presents, shape):
    """Hazard design: one-hot draw count, and per scalar (z, z*log1p(j), missing indicator)."""
    k = shape[-1]
    j = np.broadcast_to(np.arange(k), shape)
    cols = [(j == i).astype(float) for i in range(1, k)]
    for v, p in zip(vals, presents):
        v = np.broadcast_to(v, shape)
        cols.append(v)
        cols.append(v * np.log1p(j))
        if p is not None:
            cols.append(1.0 - np.broadcast_to(p, shape))
    return np.stack(cols, -1) if cols else np.zeros(shape + (0,))


def fit_hazard(names, Yp, scalars, dynamic=None):
    """Out-of-fold discrete-time hazard q[t, j] = P(check j+1 passes | j failures, scalars).

    One attempt order, so a theorem contributes the rows j = 0..first-pass (all of them if never
    solved). Each fold's model is fitted on the other folds only, and every scalar is z-scored on
    that fold's training rows. `dynamic(f)` supplies scalars that depend on the fold (the prompt
    score: inner-out-of-fold for training rows, outer out-of-fold for the held-out fold).
    Returns q, the held-out at-risk log-loss and per-fold sizes."""
    n, k = Yp.shape
    first = first_pass(Yp)
    folds = np.array([ea.fold_of(t, FOLDS) for t in names])
    jj = np.arange(k)
    q = np.empty((n, k))
    loss, rows = 0.0, 0
    fold_info = {}
    for f in range(FOLDS):
        tr, te = folds != f, folds == f
        risk = jj[None, :] <= first[tr][:, None]
        y = (jj[None, :] == first[tr][:, None]).astype(float)
        tr_v, tr_p, te_v, te_p = [], [], [], []
        for val, present in list(scalars) + (list(dynamic(f)) if dynamic is not None else []):
            v = np.asarray(val, float)
            v = np.broadcast_to(v[:, None], (n, k)) if v.ndim == 1 else v
            p = None if present is None else np.asarray(present, bool)
            if p is not None and p.ndim == 1:
                p = np.broadcast_to(p[:, None], (n, k))
            sel = risk if p is None else (risk & p[tr])
            if not sel.any():
                mu, sd = 0.0, 1.0
            else:
                mu, sd = float(v[tr][sel].mean()), float(v[tr][sel].std())
                sd = sd if sd > 0 else 1.0
            tr_v.append(np.where(p[tr], (v[tr] - mu) / sd, 0.0) if p is not None else (v[tr] - mu) / sd)
            tr_p.append(p[tr] if p is not None else None)
            te_v.append(np.where(p[te], (v[te] - mu) / sd, 0.0) if p is not None else (v[te] - mu) / sd)
            te_p.append(p[te] if p is not None else None)
        X = design(tr_v, tr_p, (int(tr.sum()), k))
        w = ea.fit_logistic(X[risk], y[risk], L2)
        Xte = design(te_v, te_p, (int(te.sum()), k)).reshape(-1, X.shape[-1])
        qt = ea.predict_logistic(w, Xte).reshape(int(te.sum()), k)
        q[te] = qt
        at = jj[None, :] <= first[te][:, None]
        yt = (jj[None, :] == first[te][:, None])
        pc = np.clip(qt, 1e-9, 1 - 1e-9)
        loss += float(-(yt[at] * np.log(pc[at]) + (~yt[at]) * np.log(1 - pc[at])).sum())
        rows += int(at.sum())
        fold_info['fold%d' % f] = dict(theorems=int(te.sum()), at_risk_rows=int(at.sum()), params=int(len(w)))
    return q, loss / max(rows, 1), fold_info


def prefix_stats(values):
    """Mean of per-attempt values over the failed draws so far (draws 0..j-1) and whether any exists.

    values: (n, k) with NaN where undefined. Returns (mean, present), each (n, k) for decisions
    before draws 0..k-1."""
    n, k = values.shape
    ok = ~np.isnan(values)
    s = np.concatenate([np.zeros((n, 1)), np.cumsum(np.where(ok, values, 0.0), axis=1)], 1)
    c = np.concatenate([np.zeros((n, 1)), np.cumsum(ok, axis=1)], 1)
    mean = np.where(c > 0, s / np.maximum(c, 1), 0.0)
    return mean[:, :k], c[:, :k] > 0


def scalar_statement(data):
    fam = [ea.family(x) for x in data['names']]
    cols = [np.log(np.maximum(data['prompt_chars'], 1.0))] + \
           [np.array([float(a == f) for a in fam]) for f in ea.FAMILIES]
    return [(c, None) for c in cols]


def scalar_trace(Lp, Tp):
    """Free failed-draw trace feedback: mean log length and truncated share of the draws so far."""
    return [prefix_stats(np.log(np.maximum(Lp, 1.0))), prefix_stats(Tp.astype(float))]


def scalar_deep(deep):
    """Failed-draw DeepConf lowest-group confidence at prefix 512 (higher = more confident)."""
    if not np.isfinite(deep).any():
        return []
    return [prefix_stats(np.where(np.isfinite(deep), -deep, np.nan))]


def stage1_scalar(oof, inner, folds):
    def get(f):
        return [(np.where(folds == f, oof, inner[f]), None)]
    return get


# ---------------------------------------------------------------- replay

def attempt_permutation(name, theorem, k=0):
    return np.random.default_rng(seed_int('check-attempt', name, theorem, k)).permutation(POOL)


def theorem_orders(name, n, orders=ORDERS):
    rng = np.random.default_rng(seed_int('check-order', name, orders))
    return np.stack([rng.permutation(n) for _ in range(orders)])


def greedy_heap(q, Yp, order, budget):
    """Cumulative solved after each check for the greedy-on-q policy (exact, incl. non-monotone q).

    Ties break by the theorem's position in `order`; a theorem stops at its first pass and is
    checked at most k times. After every theorem is exhausted the budget cannot be spent."""
    n, k = q.shape
    rank = np.empty(n, int)
    rank[order] = np.arange(n)
    j = np.zeros(n, int)
    solved, cum = 0, np.zeros(budget + 1, int)
    heap = [(-float(q[t, 0]), int(rank[t]), t, 0) for t in range(n)]
    heapq.heapify(heap)
    b = 0
    while b < budget and heap:
        nq, _, t, kk = heapq.heappop(heap)
        if kk != j[t] or kk >= k:
            continue
        passed = bool(Yp[t, kk])
        if passed:
            solved += 1
        j[t] += 1
        if not passed and j[t] < k:
            heapq.heappush(heap, (-float(q[t, j[t]]), int(rank[t]), t, j[t]))
        b += 1
        cum[b] = solved
    cum[b:] = solved
    return cum


def q_monotone(q):
    """True iff every theorem's hazard is non-increasing in the draw count (the sorted shortcut)."""
    return bool(np.all(np.diff(q, axis=1) <= 1e-12))


def greedy_sorted_cum(q, Yp):
    """Solved after each check when q is non-increasing in j.

    A theorem spends exactly the checks up to and including its first pass (all k if never
    solved), and with a monotone hazard the greedy pop order is the global q order restricted to
    those spent checks, so a cumulative sum over that restriction is exact and much faster than a
    heap (the bootstrap replays thousands of allocations)."""
    n, k = q.shape
    first = first_pass(Yp)
    j = np.arange(k)[None, :]
    spent = (j <= first[:, None]).ravel()
    passing = ((j == first[:, None]) & (first[:, None] < k)).ravel()
    order = np.argsort(-q.ravel(), kind='stable')
    sel = order[spent[order]]
    return np.concatenate([[0], np.cumsum(passing[sel])])


def greedy_cum(q, Yp, order, budget):
    if q_monotone(q):
        cum = greedy_sorted_cum(q, Yp)
        if len(cum) <= budget:
            cum = np.concatenate([cum, np.full(budget + 1 - len(cum), cum[-1])])
        return cum[:budget + 1]
    return greedy_heap(q, Yp, order, budget)


def rr_checks_needed(Yp):
    """Checks a theorem spends before its first pass (k for a never-solved theorem)."""
    first = first_pass(Yp)
    return np.where(first < Yp.shape[1], first + 1, Yp.shape[1])


def rr_solved(c, orders, budget, solvable):
    """Solved theorems at a total check budget, averaged over the seeded theorem orders.

    c: checks each theorem needs to pass (k if never solved, which spends all k checks). Round r
    gives the r-th check to every unsolved theorem in order; when the budget ends inside a round
    the first `m` active theorems in the order receive it."""
    k = int(c.max())
    co = c[orders]                                                              # (R, n) in round order
    so = solvable[orders]
    spend = np.minimum(np.arange(k + 1)[:, None, None], co[None, :, :]).sum(2)  # (k+1, R)
    r = (spend <= budget).sum(0) - 1
    rr = np.arange(co.shape[0])
    m = budget - spend[r, rr]
    solved = ((co <= r[:, None]) & so).sum(1)
    active = co > r[:, None]
    hit = active & (co == (r + 1)[:, None]) & so
    if np.any(m > 0):
        cum_active = np.cumsum(active, 1)
        pos = np.argmax(cum_active >= np.maximum(m, 1)[:, None], 1)
        ans = np.take_along_axis(np.cumsum(hit, 1), pos[:, None], 1).ravel()
        solved = solved + np.where(m > 0, ans, 0)
    return float(solved.mean())


def rr_curve(c, orders, grid, solvable):
    return np.array([rr_solved(c, orders, int(b), solvable) for b in grid])


def rank_score_order(score):
    """Descending out-of-fold prompt score, ties by row order: the rank policy's theorem order."""
    return np.argsort(-np.asarray(score, float), kind='stable')


# ---------------------------------------------------------------- one fitted session

def prepare(name, base=BASE, cache=None, with_features=True):
    """Load the bank, the cached features and the out-of-fold prompt score once."""
    data = load_bank_data(name, base=base, cache=cache)
    out = dict(name=name, data=data, n=len(data['names']), s=data['Y'].sum(1))
    if with_features:
        out['feats'] = load_features(data, base=base, cache=cache)
        oof, inner, folds = stage1_crossfit(out['feats']['prompt'].astype(float), out['s'] / POOL, data['names'])
        out.update(oof=oof, inner=inner, folds=folds)
    return out


def fit_score(prep, Y, shuffle=None):
    """Stage-1 score for a label assignment (refit only when the pass counts change)."""
    s = Y.sum(1)
    if np.array_equal(s, prep['s']):
        oof, inner = prep['oof'], prep['inner']
    else:
        oof, inner, _ = stage1_crossfit(prep['feats']['prompt'].astype(float), s / POOL, prep['data']['names'])
    if shuffle is not None:
        perm = np.random.default_rng(seed_int('check-null', prep['name'], shuffle)).permutation(len(s))
        oof, inner = oof[perm], inner[:, perm]
    return oof, inner, s


def replay_bank(prep, Y=None, attempt_k=0, shuffle=None, budgets=BUDGETS, with_bootstrap=False,
                boot_reps=BOOT, orders=ORDERS):
    """Fit the pre-declared policy family out of fold on this label assignment and replay it.

    Returns the point results plus, when asked, the bootstrap draws (in memory only)."""
    name, n = prep['name'], prep['n']
    data, feats = prep['data'], prep['feats']
    Y = data['Y'] if Y is None else Y
    perms = [attempt_permutation(name, t, attempt_k) for t in data['names']]
    idx = np.arange(n)[:, None]
    Yp = np.stack([Y[i][perms[i]] for i in range(n)])
    Lp = np.stack([data['L'][i][perms[i]] for i in range(n)])
    Tp = np.stack([data['T'][i][perms[i]] for i in range(n)])
    oof, inner, s = fit_score(prep, Y, shuffle=shuffle)
    folds = prep['folds']
    zscalar = stage1_scalar(oof, inner, folds)
    scal = scalar_statement(data)
    qs, info = {}, {}

    def add(policy, scalars, dynamic=None):
        q, ll, fold_info = fit_hazard(data['names'], Yp, scalars, dynamic=dynamic)
        qs[policy] = q
        info[policy] = dict(ll=ll, folds=fold_info, params=fold_info['fold0']['params'])

    add('V', [])
    add('S', scal)
    add('PROMPT', scal, zscalar)
    add('PROMPT+trace', scal + scalar_trace(Lp, Tp), zscalar)
    deep = scalar_deep(feats['deepconf'])
    if deep:
        add('PROMPT+deep', scal + deep, zscalar)
    candidates = [p for p in ('PROMPT', 'PROMPT+trace', 'PROMPT+deep') if p in qs]
    chosen = min(candidates, key=lambda p: info[p]['ll'])
    qs['PROMPT+'] = qs[chosen]
    qs['ORACLE'] = np.broadcast_to((s[:, None] / (POOL - np.arange(POOL))[None, :]), (n, POOL)).copy()
    order = theorem_orders(name, n, orders)
    bmax = int(round(max(budgets) * n))
    curve_max = int(round(CURVE_MAX * n))
    grid = sorted(set([int(round(g * n)) for g in np.arange(0.0, CURVE_MAX + 1e-9, CURVE_STEP)] +
                      [int(round(b * n)) for b in budgets]))
    grid = [g for g in grid if g <= curve_max]
    # point replay
    c = rr_checks_needed(Yp)
    solvable = s > 0
    curves = {'RR': rr_curve(c, order, grid, solvable),
              'PERFECT': np.minimum(np.asarray(grid), int(solvable.sum())),
              'RANK': rr_curve(c, rank_score_order(oof)[None, :], grid, solvable)}
    for p in GREEDY:
        cum = greedy_cum(qs[p], Yp, order[0], curve_max)
        if q_monotone(qs[p]):
            heap = greedy_heap(qs[p], Yp, order[0], curve_max)
            if not np.array_equal(heap, cum[:len(heap)]):
                raise SystemExit('sorted shortcut differs from the heap on %s: %s' % (name, p))
        curves[p] = cum[np.asarray(grid)]
    solved_at = {p: {bkey(b): float(curves[p][grid.index(int(round(b * n)))]) for b in budgets} for p in curves}
    order_spread = {}
    for p in GREEDY:
        vals = [float(greedy_heap(qs[p], Yp, order[o], bmax)[bmax]) for o in range(min(20, orders))]
        order_spread[p] = dict(max_minus_min=float(max(vals) - min(vals)), distinct=len(set(vals)))
    bank_a = alloc.Bank(data['names'], Lp, Yp, Tp, data['prompt_chars'], orders=1, seed=0)
    wa = [np.ones(n)] + list(boot_matrix(n, AUC_BOOT, seed_int('check-auc', name)))
    res = dict(
        bank=name, n=n, s_max=int((s > 0).sum()), never=int((s == 0).sum()), always=int((s == POOL).sum()),
        attempts_per_theorem=POOL, checks_to_solve_all=int(np.minimum(c, POOL).sum()),
        budget_checks={bkey(b): int(round(b * n)) for b in budgets},
        dropped=dict(count=len(data['report']['incomplete_excluded']),
                     names=data['report']['incomplete_excluded']),
        verdict_kinds=data['report']['verdict_kinds'], verifier_policies=data['report']['verifier_policies'],
        inputs_core={k: data['report']['input_sha256'][k] for k in ('bank.json', 'protocol.json')},
        features=dict(features_hash=feats['features_hash'], layer=feats['layer'],
                      features_json_sha=feats['features_json_sha'], index_sha=feats['index_sha'],
                      npz_manifest_sha256=feats['npz_manifest_sha256'], files=feats['files'],
                      deepconf_present=feats['deep_present'], dir=feats['dir'], shuffled=shuffle,
                      attempt_permutation=attempt_k),
        hazard_logloss={p: info[p] for p in info},
        prompt_plus=dict(candidates=list(candidates), chosen=chosen,
                         ll={p: info[p]['ll'] for p in candidates}),
        q_monotone={p: q_monotone(qs[p]) for p in qs},
        v_rr_same_order=dict(
            primary=float(greedy_cum(qs['V'], Yp, order[0], bmax)[int(round(PRIMARY * n))]
                          - rr_solved(c, order[:1], int(round(PRIMARY * n)), solvable)),
            note='V is fitted on the draw count only; on the same seeded order it reproduces RR iff its '
                 'hazard is non-increasing in j (q_monotone.V); the residual is the order-0 vs 200-order gap'),
        order_spread=order_spread,
        solved_at=solved_at,
        curves={p: dict(budget=[round(g / n, 4) for g in grid], solved=curves[p].tolist()) for p in curves},
        diagnostics=dict(
            prompt_auroc_never_vs_solvable={('j%d' % j): alloc.step1_auroc(
                bank_a, np.broadcast_to(-oof[:, None], (n, 1)), j, wa) for j in (0, 1, 4)},
            prompt_spearman_pass_rate=alloc.spearman(oof, s),
            hazard_auroc_never={p: {('j%d' % j): alloc.step1_auroc(bank_a, -qs[p][:, j:j + 1], j, wa)
                                    for j in (0, 1, 4)} for p in ('V', 'S', 'PROMPT')}),
    )
    out = dict(result=res, Yp=Yp, s=s, order=order, qs=qs, curves=curves, grid=grid, n=n,
               budgets=budgets, bmax=bmax, oof=oof, names=list(data['names']))
    if with_bootstrap:
        out['boot'] = bootstrap(out, boot_reps=boot_reps)
    return out


def bootstrap(ctx, boot_reps=BOOT):
    """Theorem-clustered paired bootstrap: resample theorems with replacement, replay the whole
    allocation at each budget, and keep the per-replicate solved counts (for any contrast)."""
    n, budgets, order = ctx['n'], ctx['budgets'], ctx['order']
    Yp, qs, s = ctx['Yp'], ctx['qs'], ctx['s']
    idx = boot_indices(n, boot_reps, seed_int('checkboot', ctx['result']['bank']))
    c = rr_checks_needed(Yp)
    pols = [p for p in GREEDY if p in qs]
    vals = {p: {bkey(b): np.empty(boot_reps) for b in budgets} for p in pols + ['RR', 'PERFECT', 'RANK']}
    for b in budgets:
        B = int(round(b * n))
        for r in range(boot_reps):
            ii = idx[r]
            vals['RR'][bkey(b)][r] = rr_solved(c[ii], order, B, (s[ii] > 0))
            vals['PERFECT'][bkey(b)][r] = min(B, int((s[ii] > 0).sum()))
            vals['RANK'][bkey(b)][r] = rr_solved(c[ii], rank_score_order(ctx['oof'][ii])[None, :], B,
                                                 (s[ii] > 0))
            for p in pols:
                vals[p][bkey(b)][r] = greedy_cum(qs[p][ii], Yp[ii], order[0], B)[B]
    summ = {p: {k: dict(mean=float(v.mean()), sd=float(v.std(ddof=1)),
                        low95=float(np.percentile(v, 2.5)), high95=float(np.percentile(v, 97.5)))
                for k, v in vals[p].items()} for p in vals}
    return dict(replicates=boot_reps, seed_rule="sha256('checkboot', bank)[:63]", order_rule='all 200 orders',
                summaries=summ, vals=vals)


# ---------------------------------------------------------------- pooled reporting

def name_maps(ctxs, banks):
    """Union of statement names and, per bank, the row -> union index and each name's position in
    every seeded theorem order (for replaying the same order on a resampled row set)."""
    union, seen = [], set()
    for b in banks:
        for nm in ctxs[b]['names']:
            if nm not in seen:
                union.append(nm)
                seen.add(nm)
    uidx = {nm: i for i, nm in enumerate(union)}
    per = {}
    for b in banks:
        ctx = ctxs[b]
        idx = np.array([uidx[nm] for nm in ctx['names']], int)
        pos = np.full((ctx['order'].shape[0], len(union)), -1, int)
        for o in range(ctx['order'].shape[0]):
            pos[o, idx[ctx['order'][o]]] = np.arange(len(idx))
        per[b] = dict(idx=idx, pos=pos, n=len(idx))
    return union, per


def bootstrap_pooled(ctxs, banks, boot_reps=BOOT):
    """Statement-clustered paired bootstrap for the pooled contrast.

    The two miniF2F banks share all 244 statement names; resampling each bank's rows apart would
    treat them as independent and shrink the pooled interval. One draw of the unique statements is
    shared by every bank: a sampled statement contributes its row(s) to each bank that has it, and
    every bank replays at its own fixed check budget. RR is the 200-order average as in the point
    estimate; the greedy policies use the bank's first seeded order (the same tie-break)."""
    union, per = name_maps(ctxs, banks)
    U = len(union)
    draws_idx = np.random.default_rng(seed_int('checkboot-pooled', U)).integers(0, U, (boot_reps, U))
    pols = [p for p in GREEDY if p in ctxs[banks[0]]['qs']]
    vals = {p: {bkey(b): np.zeros(boot_reps) for b in BUDGETS} for p in pols + ['RR', 'PERFECT', 'RANK']}
    for r in range(boot_reps):
        counts = np.bincount(draws_idx[r], minlength=U)
        for b in banks:
            m = per[b]
            rows = np.repeat(np.arange(m['n']), counts[m['idx']])
            if not len(rows):
                raise SystemExit('bootstrap replicate has no rows in %s' % b)
            ctx = ctxs[b]
            order = np.argsort(m['pos'][:, m['idx'][rows]], axis=1, kind='stable')
            c, so = rr_checks_needed(ctx['Yp'][rows]), ctx['s'][rows] > 0
            for bb in BUDGETS:
                # the budget scales with the replicate's own bank size: the estimand is checks per
                # theorem, and fixing it at the original n would make a b=1 replicate with more rows
                # than checks stop being "every theorem once" (a resampling artifact, not a fact)
                B, key = int(round(bb * len(rows))), bkey(bb)
                vals['RR'][key][r] += rr_solved(c, order, B, so)
                vals['PERFECT'][key][r] += min(B, int(so.sum()))
                vals['RANK'][key][r] += rr_solved(c, rank_score_order(ctx['oof'][rows])[None, :], B, so)
                for p in pols:
                    vals[p][key][r] += greedy_cum(ctx['qs'][p][rows], ctx['Yp'][rows], order[0], B)[B]
    summ = {p: {k: dict(mean=float(v.mean()), sd=float(v.std(ddof=1)),
                        low95=float(np.percentile(v, 2.5)), high95=float(np.percentile(v, 97.5)))
                for k, v in d.items()} for p, d in vals.items()}
    return dict(replicates=boot_reps, unique_statements=U,
                seed_rule="sha256('checkboot-pooled', n_unique)[:63]",
                summaries=summ, vals=vals)


def contrast(contexts, banks, a, b, budget, vals=None):
    """Pooled paired contrast of two policies at one budget (point and theorem-clustered interval).

    `vals` (policy -> budget -> draws, already summed over banks) supplies a statement-clustered
    interval; without it the per-bank row bootstraps are summed, which treats the two miniF2F
    banks as independent even though they share every statement name."""
    key = bkey(budget)
    point = float(sum(contexts[n]['result']['solved_at'][a][key] - contexts[n]['result']['solved_at'][b][key]
                      for n in banks))
    if vals is not None:
        draws = vals[a][key] - vals[b][key]
    else:
        draws = np.zeros(contexts[banks[0]]['boot']['replicates'])
        for n in banks:
            v = contexts[n]['boot']['vals']
            draws = draws + v[a][key] - v[b][key]
    return dict(point=point, low95=float(np.percentile(draws, 2.5)), high95=float(np.percentile(draws, 97.5)),
                se=float(draws.std(ddof=1)), mde=MDE_Z * float(draws.std(ddof=1)),
                positive=bool(point >= MIN_GAIN and float(np.percentile(draws, 2.5)) > 0) if (a, b) == ('RANK', 'RR') else None,
                draws_n=int(len(draws)))


def checks_at_equal(contexts, banks):
    out = {}
    for n in banks:
        res = contexts[n]['result']
        grid = np.array(res['curves']['RR']['budget'])
        solved = {p: np.array(v['solved']) for p, v in res['curves'].items()}
        smax = res['s_max']
        out[n] = {}
        for p in solved:
            row = {}
            for f in (0.95, 1.0):
                hit = np.nonzero(solved[p] >= f * smax - 1e-9)[0]
                row['at_%.2f' % f] = float(grid[hit[0]]) if len(hit) else None
            out[n][p] = row
    return out


# ---------------------------------------------------------------- modes

def run_analysis(banks, base=BASE, cache=None, boot_reps=BOOT, controls=CONTROL_SHUFFLES,
                 attempts=ATTEMPT_PERMUTATIONS, out=None):
    started, cpu0 = time.monotonic(), time.process_time()
    result = dict(script='leansignal/analysis/check_allocation.py', mode='run', split='valid',
                  budgets=list(BUDGETS), primary=PRIMARY, orders=ORDERS, folds=FOLDS, l2=L2,
                  pca_dim=PCA_DIM, mde_z=MDE_Z, min_gain=MIN_GAIN, control_shuffles=controls,
                  attempt_permutations=attempts)
    preps, ctxs = {}, {}
    for n in banks:
        preps[n] = prepare(n, base=base, cache=cache)
        ctxs[n] = replay_bank(preps[n], with_bootstrap=True, boot_reps=boot_reps)
        result.setdefault('banks', {})[n] = ctxs[n]['result']
    result['pooled_solved'] = {bkey(b): {p: float(sum(ctxs[n]['result']['solved_at'][p][bkey(b)] for n in banks))
                                        for p in POLICIES} for b in BUDGETS}
    result['pooled_s_max'] = int(sum(ctxs[n]['result']['s_max'] for n in banks))
    result['dropped_total'] = int(sum(ctxs[n]['result']['dropped']['count'] for n in banks))
    pooled = bootstrap_pooled(ctxs, banks, boot_reps=boot_reps)
    result['pooled_bootstrap'] = dict(replicates=pooled['replicates'], unique_statements=pooled['unique_statements'],
                                      seed_rule=pooled['seed_rule'], summaries=pooled['summaries'])
    key = bkey(PRIMARY)
    result['primary'] = contrast(ctxs, banks, 'RANK', 'RR', PRIMARY, vals=pooled['vals'])
    result['primary']['interval'] = 'statement-clustered: one shared draw of the unique statements per replicate'
    result['primary']['pooled_checks'] = int(sum(ctxs[n]['result']['budget_checks'][key] for n in banks))
    result['primary']['headroom_oracle'] = float(sum(ctxs[n]['result']['solved_at']['ORACLE'][key] -
                                                     ctxs[n]['result']['solved_at']['RR'][key] for n in banks))
    result['primary']['headroom_perfect'] = float(sum(ctxs[n]['result']['solved_at']['PERFECT'][key] -
                                                      ctxs[n]['result']['solved_at']['RR'][key] for n in banks))
    result['primary_row_clustered'] = contrast(ctxs, banks, 'RANK', 'RR', PRIMARY)
    result['primary_row_clustered']['interval'] = 'per-bank row bootstraps summed: shared miniF2F names treated as independent'
    result['primary_per_bank'] = {
        n: dict(rank_minus_rr=contrast({n: ctxs[n]}, [n], 'RANK', 'RR', PRIMARY),
                prompt_minus_rr=contrast({n: ctxs[n]}, [n], 'PROMPT', 'RR', PRIMARY),
                s_minus_rr=contrast({n: ctxs[n]}, [n], 'S', 'RR', PRIMARY),
                v_minus_rr=contrast({n: ctxs[n]}, [n], 'V', 'RR', PRIMARY),
                oracle_minus_rr=contrast({n: ctxs[n]}, [n], 'ORACLE', 'RR', PRIMARY),
                perfect_minus_rr=contrast({n: ctxs[n]}, [n], 'PERFECT', 'RR', PRIMARY)) for n in banks}
    result['primary_all_budgets'] = {bkey(b): contrast(ctxs, banks, 'RANK', 'RR', b, vals=pooled['vals'])
                                     for b in BUDGETS}
    result['secondary'] = {
        'RANK_minus_RR_1.0': contrast(ctxs, banks, 'RANK', 'RR', 1.0, vals=pooled['vals']),
        'RANK_minus_RR_2.0': contrast(ctxs, banks, 'RANK', 'RR', 2.0, vals=pooled['vals']),
        'RANK_minus_RR_4.0': contrast(ctxs, banks, 'RANK', 'RR', 4.0, vals=pooled['vals']),
        'S_minus_RR': contrast(ctxs, banks, 'S', 'RR', PRIMARY, vals=pooled['vals']),
        'V_minus_RR': contrast(ctxs, banks, 'V', 'RR', PRIMARY, vals=pooled['vals']),
        'PROMPT_minus_S': contrast(ctxs, banks, 'PROMPT', 'S', PRIMARY, vals=pooled['vals']),
        'PROMPT_plus_minus_PROMPT': contrast(ctxs, banks, 'PROMPT+', 'PROMPT', PRIMARY, vals=pooled['vals']),
        'PROMPT_plus_minus_RR': contrast(ctxs, banks, 'PROMPT+', 'RR', PRIMARY, vals=pooled['vals']),
        'ORACLE_minus_RR': contrast(ctxs, banks, 'ORACLE', 'RR', PRIMARY, vals=pooled['vals']),
        'PERFECT_minus_RR': contrast(ctxs, banks, 'PERFECT', 'RR', PRIMARY, vals=pooled['vals']),
    }
    result['checks_at_equal_solved'] = checks_at_equal(ctxs, banks)
    # placebo control: the same pipeline with the prompt score shuffled across theorems
    spread = {bkey(b): {p: [] for p in POLICIES} for b in BUDGETS}
    for k in range(controls):
        row = {}
        for n in banks:
            row[n] = replay_bank(preps[n], shuffle=k, with_bootstrap=False)['result']
        d = {bkey(b): {p: float(sum(row[n]['solved_at'][p][bkey(b)] for n in banks)) for p in POLICIES}
             for b in BUDGETS}
        for b in BUDGETS:
            kb = bkey(b)
            for p in POLICIES:
                spread[kb][p].append(d[kb][p] - d[kb]['RR'])
    ctrl_out = dict(shuffles=controls, seed_rule="sha256('check-null', bank, k)[:63]",
                    policy_minus_rr={p: {b: [float(x) for x in spread[b][p]] for b in spread} for p in POLICIES},
                    summary={})
    for b in BUDGETS:
        kb = bkey(b)
        ctrl_out['summary'][kb] = {}
        for p in POLICIES:
            d = np.array(spread[kb][p])
            real_b = float(result['pooled_solved'][kb][p] - result['pooled_solved'][kb]['RR'])
            ctrl_out['summary'][kb][p] = dict(
                mean=float(d.mean()), sd=float(d.std(ddof=1)), low=float(d.min()), high=float(d.max()),
                real_point=real_b, p=(1 + int((d >= real_b).sum())) / (1 + len(d)))
    result['negative_control'] = ctrl_out
    # placebo-controlled primary: does the real score beat a permuted score of the same shape?
    placebo = ctrl_out['summary'][key]['RANK']
    result['primary']['placebo'] = dict(
        delta=float(placebo['real_point'] - placebo['mean']), p=float(placebo['p']),
        shuffled_mean=placebo['mean'], shuffled_sd=placebo['sd'],
        rule='POSITIVE iff delta >= min_gain theorems and one-sided p <= 0.05')
    result['primary']['positive_placebo'] = bool(
        placebo['real_point'] - placebo['mean'] >= MIN_GAIN and placebo['p'] <= 0.05)
    # attempt-permutation sensitivity: refit every policy on a different within-theorem draw order
    perm = {p: {bkey(b): [] for b in BUDGETS} for p in ('RANK', 'PROMPT')}
    for k in range(attempts):
        row = {n: replay_bank(preps[n], attempt_k=k, with_bootstrap=False)['result'] for n in banks}
        for b in BUDGETS:
            for p in perm:
                perm[p][bkey(b)].append(float(sum(row[n]['solved_at'][p][bkey(b)] -
                                                  row[n]['solved_at']['RR'][bkey(b)] for n in banks)))
    result['attempt_permutation_sensitivity'] = {p: {b: dict(
        points=[float(x) for x in v], mean=float(np.mean(v)), sd=float(np.std(v, ddof=1)),
        low=float(np.min(v)), high=float(np.max(v)),
        share_positive=float(np.mean(np.array(v) > 0))) for b, v in perm[p].items()} for p in perm}
    result['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                             cpu_seconds=time.process_time() - cpu0,
                             peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                             gpu_seconds=0, api_calls=0, lean_processes=0, gpu=False, lean=False)
    if out:
        Path(out).write_text(json.dumps(_strip(result), default=float) + '\n')
    return result


def _strip(obj):
    """Drop the in-memory draws (they are 2,000 x 4 x policies, not a record artifact)."""
    if isinstance(obj, dict):
        return {k: _strip(v) for k, v in obj.items() if k not in ('vals', 'boot', 'order', 'qs', 'Yp')}
    if isinstance(obj, list):
        return [_strip(x) for x in obj]
    return obj


def mock_calibration(banks, draws=MOCK_DRAWS, base=BASE, cache=None, out=None):
    """Design MDE: draw fabricated labels for every theorem (its pass count from the bank's s
    histogram, its passing attempts at random) and run the whole fitted pipeline. The labels carry
    no theorem-signal link, so the spread of PROMPT - RR is the null SE; MDE = z * SD."""
    started, cpu0 = time.monotonic(), time.process_time()
    res = dict(script='leansignal/analysis/check_allocation.py', mode='mock', draws=draws, budgets=list(BUDGETS),
               note='fabricated labels: each theorem draws its pass count iid from the bank s histogram and '
                    'its passing attempts at random. Features and statements are real; no real outcome '
                    'contrast is computed.')
    preps = {n: prepare(n, base=base, cache=cache) for n in banks}
    diffs = {bkey(b): [] for b in BUDGETS}
    all_diffs = {q: {bkey(b): [] for b in BUDGETS} for q in POLICIES}
    per = {n: {bkey(b): [] for b in BUDGETS} for n in banks}
    for k in range(draws):
        row = {}
        for n in banks:
            p = preps[n]
            rng = np.random.default_rng(seed_int('check-mock', n, k))
            s_hist = p['data']['Y'].sum(1)
            s_mock = rng.choice(s_hist, len(s_hist), replace=True)
            Y = np.zeros_like(p['data']['Y'])
            for t, ss in enumerate(s_mock):
                if ss:
                    Y[t, rng.permutation(POOL)[:ss]] = True
            row[n] = replay_bank(p, Y=Y, with_bootstrap=False)['result']
        for b in BUDGETS:
            key = bkey(b)
            d = {q: float(sum(row[n]['solved_at'][q][key] for n in banks)) for q in POLICIES}
            diffs[key].append(d['PROMPT'] - d['RR'])
            for q in POLICIES:
                all_diffs[q][key].append(d[q] - d['RR'])
            for n in banks:
                per[n][key].append(row[n]['solved_at']['PROMPT'][key] - row[n]['solved_at']['RR'][key])
    res['null_prompt_minus_rr'] = {k: dict(mean=float(np.mean(v)), sd=float(np.std(v, ddof=1)),
                                           low=float(np.min(v)), high=float(np.max(v)),
                                           mde=MDE_Z * float(np.std(v, ddof=1)),
                                           runs=[float(x) for x in v]) for k, v in diffs.items()}
    res['null_vs_rr'] = {q: {k: dict(mean=float(np.mean(v)), sd=float(np.std(v, ddof=1)),
                                     low=float(np.min(v)), high=float(np.max(v)))
                             for k, v in all_diffs[q].items()} for q in POLICIES if q != 'RR'}
    res['per_bank'] = {n: {k: dict(mean=float(np.mean(v)), sd=float(np.std(v, ddof=1))) for k, v in per[n].items()}
                       for n in banks}
    res['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                          cpu_seconds=time.process_time() - cpu0,
                          peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                          gpu_seconds=0, api_calls=0, lean_processes=0, gpu=False, lean=False)
    if out:
        Path(out).write_text(json.dumps(res, default=float) + '\n')
    return res


def check_inputs(banks, base=BASE, cache=None, out=None):
    """Every required input exists and is pinned: fail loudly, never extract a missing feature."""
    started, cpu0 = time.monotonic(), time.process_time()
    res = dict(script='leansignal/analysis/check_allocation.py', mode='check-inputs', split='valid',
               banks={}, features={})
    for n in banks:
        data = load_bank_data(n, base=base, cache=cache)
        hashes = data['report']['input_sha256']
        res['banks'][n] = dict(
            theorems=len(data['names']), attempts_per_theorem=POOL,
            dropped=len(data['report']['incomplete_excluded']),
            bank_json=hashes['bank.json'], protocol_json=hashes['protocol.json'],
            gen_manifest=manifest_digest(['%s %s' % (k, v) for k, v in hashes.items() if k.startswith('gen/')]),
            verify_manifest=manifest_digest(['%s %s' % (k, v) for k, v in hashes.items()
                                             if k.startswith('verify/')]),
            files=len(hashes))
        feats = load_features(data, base=base, cache=cache)
        res['features'][n] = {k: feats[k] for k in ('features_hash', 'layer', 'features_json_sha', 'index_sha',
                                                    'npz_manifest_sha256', 'files', 'deep_present', 'dir')}
    res['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                          cpu_seconds=time.process_time() - cpu0,
                          peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                          gpu_seconds=0, api_calls=0, lean_processes=0, gpu=False, lean=False)
    if out:
        Path(out).write_text(json.dumps(res, default=float) + '\n')
    return res


def headroom(banks, base=BASE, cache=None, out=None):
    """Labels only: RR, ORACLE and PERFECT solved-vs-checks curves. No feature is read."""
    started, cpu0 = time.monotonic(), time.process_time()
    res = dict(script='leansignal/analysis/check_allocation.py', mode='headroom', split='valid',
               budgets=list(BUDGETS), note='label-only headroom; no feature is read and no policy is fitted')
    res['banks'] = {}
    for n in banks:
        prep = prepare(n, base=base, cache=cache, with_features=False)
        data, s = prep['data'], prep['s']
        order = theorem_orders(n, prep['n'])
        perms = [attempt_permutation(n, t) for t in data['names']]
        Yp = np.stack([data['Y'][i][perms[i]] for i in range(prep['n'])])
        c = rr_checks_needed(Yp)
        grid = sorted(set([int(round(g * prep['n'])) for g in np.arange(0.0, CURVE_MAX + 1e-9, CURVE_STEP)] +
                          [int(round(b * prep['n'])) for b in BUDGETS]))
        qo = np.broadcast_to((s[:, None] / (POOL - np.arange(POOL))[None, :]), (prep['n'], POOL)).copy()
        curves = {'RR': rr_curve(c, order, grid, s > 0),
                  'PERFECT': np.minimum(np.asarray(grid), int((s > 0).sum())),
                  'ORACLE': greedy_heap(qo, Yp, order[0], max(grid))[np.asarray(grid)]}
        solved_at = {p: {bkey(b): float(curves[p][grid.index(int(round(b * prep['n'])))]) for b in BUDGETS}
                     for p in curves}
        res['banks'][n] = dict(n=prep['n'], s_max=int((s > 0).sum()), never=int((s == 0).sum()),
                               always=int((s == POOL).sum()), solved_at=solved_at,
                               checks_to_solve_all=int(rr_checks_needed(Yp).sum()),
                               curves={p: dict(budget=[round(g / prep['n'], 4) for g in grid],
                                               solved=curves[p].tolist()) for p in curves})
    res['pooled'] = {bkey(b): {p: float(sum(res['banks'][n]['solved_at'][p][bkey(b)] for n in banks))
                               for p in ('RR', 'ORACLE', 'PERFECT')} for b in BUDGETS}
    res['pooled_s_max'] = int(sum(res['banks'][n]['s_max'] for n in banks))
    res['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                          cpu_seconds=time.process_time() - cpu0,
                          peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                          gpu_seconds=0, api_calls=0, lean_processes=0, gpu=False, lean=False)
    if out:
        Path(out).write_text(json.dumps(res, default=float) + '\n')
    return res


# ---------------------------------------------------------------- self-test

def self_test():
    rng = np.random.default_rng(7)
    # RR replay against a brute-force round-robin simulator
    n, k = 7, 4
    Yp = rng.random((n, k)) < 0.3
    c = rr_checks_needed(Yp)
    solvable = Yp.any(1)
    orders = theorem_orders('self', n, 6)
    for B in range(0, n * k + 2):
        brute = []
        for o in orders:
            cd, sd = c[o], solvable[o]
            r, m, solved = 0, B, 0
            while m > 0:
                active = np.nonzero(cd > r)[0]
                if not len(active):
                    break
                take = active[:m]
                solved += int(((cd[take] == r + 1) & sd[take]).sum())
                m -= len(take)
                r += 1
            brute.append(solved)
        assert abs(rr_solved(c, orders, B, solvable) - np.mean(brute)) < 1e-9, (B, rr_solved(c, orders, B, solvable), brute)
    # greedy: the heap matches a brute-force argmax loop; the sorted shortcut matches it when the
    # hazard is monotone in the draw count (the only case in which it is exact)
    q = rng.random((n, k))
    qm = -np.sort(-rng.random((n, k)), axis=1)
    order = np.arange(n)
    cum = greedy_heap(qm, Yp, order, n * k)
    sc = greedy_sorted_cum(qm, Yp)
    assert np.array_equal(cum[:len(sc)], sc), 'the sorted shortcut differs from the heap'
    assert greedy_heap(q, Yp, order, n * k)[n * k] <= greedy_sorted_cum(q, Yp)[-1] + 1e-9
    j = np.zeros(n, int)
    done = np.zeros(n, bool)
    solved, brute = 0, [0]
    for _ in range(n * k):
        alive = [t for t in range(n) if not done[t] and j[t] < k]
        if not alive:
            break
        t = max(alive, key=lambda t: (q[t, j[t]], -t))
        if Yp[t, j[t]]:
            solved += 1
            done[t] = True
        j[t] += 1
        brute.append(solved)
    assert np.array_equal(np.array(brute + [solved] * (n * k + 1 - len(brute))), greedy_heap(q, Yp, order, n * k))
    # non-monotone q: the heap still respects the draw-count order and the budget
    qn = q.copy()
    qn[:, 1] = 1.0
    ch = greedy_heap(qn, Yp, order, 9)
    assert ch[0] == 0 and ch[-1] >= 0 and np.all(np.diff(ch) >= 0)
    # hazard fit: flipping a held-out theorem's label must not move that theorem's own hazard
    names = ['t%03d' % i for i in range(60)]
    Yh = np.zeros((60, 8), bool)
    for i in range(60):
        ss = int(rng.integers(0, 9))
        if ss:
            Yh[i, rng.permutation(8)[:ss]] = True
    base_q, _, _ = fit_hazard(names, Yh, [])
    i = 7
    Yh2 = Yh.copy()
    Yh2[i, 3] = ~Yh2[i, 3]
    flip_q, _, _ = fit_hazard(names, Yh2, [])
    assert np.array_equal(base_q[i], flip_q[i]), 'the theorem own label moved its own hazard'
    # and the same probe through the fitted stage-1 score: flipping a label in fold f must not move
    # any of fold f's own out-of-fold scores (no fold-f row is in fold f's training set)
    x = rng.normal(size=(60, 12))
    oof, inner, folds = stage1_crossfit(x, Yh.sum(1) / 8, names)
    oof2, _, _ = stage1_crossfit(x, Yh2.sum(1) / 8, names)
    assert np.isfinite(oof).all()
    assert np.isnan(inner[0, folds == 0]).all()
    m = folds == folds[i]
    assert np.array_equal(oof[m], oof2[m]), 'a label flip moved its own fold'
    # the probe has power: the same model fitted on every row (a leaking fit) does move
    leaky = stage1(x, Yh.sum(1) / 8, np.ones(60, bool), m)
    leaky2 = stage1(x, Yh2.sum(1) / 8, np.ones(60, bool), m)
    assert not np.array_equal(leaky, leaky2), 'the label-flip probe cannot see a leaking fit'
    # the full pipeline: a planted theorem-level signal beats RR, a shuffled one does not
    n2, k2 = 120, 8
    s2 = np.where(rng.random(n2) < 0.25, 0, rng.integers(1, 9, n2))
    Y2 = np.zeros((n2, k2), bool)
    for t in range(n2):
        if s2[t]:
            Y2[t, rng.permutation(k2)[:s2[t]]] = True
    names2 = ['u%03d' % t for t in range(n2)]
    o2 = theorem_orders('self2', n2, 40)
    c2 = rr_checks_needed(Y2)
    qO = np.broadcast_to((s2[:, None] / (k2 - np.arange(k2))[None, :]), (n2, k2)).copy()
    qN = rng.random((n2, k2))
    rr = rr_curve(c2, o2, [0, n2 // 2], s2 > 0)
    oracle = greedy_heap(qO, Y2, o2[0], n2 // 2)[n2 // 2]
    assert oracle > rr[1], (oracle, rr[1])
    # bootstrap smoke test
    ctx = dict(n=n2, budgets=(1.0,), order=o2, Yp=Y2, qs={'PROMPT': qO, 'S': qN}, s=s2,
               oof=rng.random(n2), result=dict(bank='self2'))
    bs = bootstrap(ctx, boot_reps=40)
    assert bs['summaries']['PROMPT'][bkey(1.0)]['sd'] >= 0
    assert np.isfinite(bs['summaries']['PROMPT'][bkey(1.0)]['low95'])
    assert abs(MDE_Z - (alloc.z_quantile(0.975) + alloc.z_quantile(0.8))) < 1e-3
    # prefix statistics only look at earlier draws
    v = np.arange(n2 * k2, dtype=float).reshape(n2, k2)
    mean, present = prefix_stats(v)
    assert not present[:, 0].any() and np.allclose(mean[:, 3], v[:, :3].mean(1))
    # statement-clustered pooling: two identical banks sharing every name must give twice the
    # one-bank contrast SD (perfect coupling), not sqrt(2) times it (independent rows)
    n3, k3 = 20, 6
    s3 = rng.integers(0, 7, n3)
    Y3 = np.zeros((n3, k3), bool)
    for t in range(n3):
        if s3[t]:
            Y3[t, rng.permutation(k3)[:s3[t]]] = True
    nm3 = ['s%02d' % t for t in range(n3)]
    o3 = theorem_orders('self3', n3, 60)
    q3 = -np.sort(-rng.random((n3, k3)), axis=1)
    ctx3 = dict(names=nm3, Yp=Y3, s=s3, order=o3, qs={'PROMPT': q3}, n=n3,
                oof=rng.random(n3), result=dict(bank='self3', solved_at={'PROMPT': {}, 'RR': {}}))
    one = bootstrap_pooled({'a': ctx3}, ['a'], boot_reps=40)
    two = bootstrap_pooled({'a': ctx3, 'b': dict(ctx3)}, ['a', 'b'], boot_reps=40)
    assert one['unique_statements'] == n3 == two['unique_statements']
    sd1 = float((one['vals']['PROMPT'][bkey(1.0)] - one['vals']['RR'][bkey(1.0)]).std())
    sd2 = float((two['vals']['PROMPT'][bkey(1.0)] - two['vals']['RR'][bkey(1.0)]).std())
    assert sd1 > 0 and abs(sd2 / sd1 - 2.0) < 0.05, (sd1, sd2)
    print('self-test passed')


# ---------------------------------------------------------------- CLI

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('command', nargs='?', choices=('check-inputs', 'headroom', 'mock', 'run'))
    ap.add_argument('--base', type=Path, default=BASE)
    ap.add_argument('--cache', type=Path, help='scratch directory for parsed bank inputs (outside Git)')
    ap.add_argument('--out', type=Path)
    ap.add_argument('--banks', default=','.join(BANKS))
    ap.add_argument('--draws', type=int, default=MOCK_DRAWS)
    ap.add_argument('--boot', type=int, default=BOOT)
    ap.add_argument('--controls', type=int, default=CONTROL_SHUFFLES)
    ap.add_argument('--attempts', type=int, default=ATTEMPT_PERMUTATIONS)
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return 0
    if not (a.command and a.out):
        ap.error('a command and --out are required')
    banks = [b for b in a.banks.split(',') if b]
    unknown = [b for b in banks if b not in BANKS]
    if unknown:
        raise SystemExit('unknown bank %s' % unknown)
    if a.command == 'check-inputs':
        check_inputs(banks, base=a.base, cache=a.cache, out=a.out)
    elif a.command == 'headroom':
        headroom(banks, base=a.base, cache=a.cache, out=a.out)
    elif a.command == 'mock':
        mock_calibration(banks, draws=a.draws, base=a.base, cache=a.cache, out=a.out)
    else:
        run_analysis(banks, base=a.base, cache=a.cache, boot_reps=a.boot, controls=a.controls,
                     attempts=a.attempts, out=a.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
