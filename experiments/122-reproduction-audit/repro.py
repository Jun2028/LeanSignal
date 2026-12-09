"""122: independent recomputation of the 051 (Goedel) and 107 (DeepSeek)
sealed-test headline numbers from the raw-artifact caches written by load.py.
Written from the frozen PLAN texts only, before reading the analysis code.

usage: python3 repro.py CACHE_DIR QWEN_DIR ENCODER_DIR PUBLIC_JSON OUT.json
"""
import hashlib
import json
import os
import re
import sys
import time

import numpy as np

# Post-audit switch: REPRO_RNG=frozen draws resamples and replay orders the way
# the frozen code does (theorems in sorted-name order, the same generator calls),
# so that bootstrap bounds and replay orders can be compared exactly.
FROZEN_RNG = os.environ.get('REPRO_RNG') == 'frozen'

FAMILIES = ['aime', 'algebra', 'amc12', 'imo', 'induction', 'mathd_algebra',
            'mathd_numbertheory', 'numbertheory']


def family(name):
    for f in ['mathd_algebra', 'mathd_numbertheory', 'numbertheory', 'algebra',
              'amc12', 'aime', 'imo', 'induction']:
        if name.startswith(f):
            return f
    raise ValueError(name)


def fold_of(name, k=5):
    # The plans say "sha256 of the name mod 5"; the code takes the first 8 hex
    # digits (early_abort.fold_of, the one definition looked up in the code).
    return int(hashlib.sha256(name.encode()).hexdigest()[:8], 16) % k


# ---------------------------------------------------------------- models

def logistic(X, y, w=None, lam=1.0, iters=100):
    """L2-penalised logistic regression, (lam/2)||beta||^2 on non-intercept
    coefficients, fractional targets y in [0, 1] with row weights w; Newton."""
    n, d = X.shape
    Xa = np.hstack([np.ones((n, 1)), X])
    w = np.ones(n) if w is None else w
    b = np.zeros(d + 1)
    P = lam * np.eye(d + 1)
    P[0, 0] = 0.0
    for _ in range(iters):
        z = Xa @ b
        p = 1 / (1 + np.exp(-z))
        g = Xa.T @ (w * (p - y)) + P @ b
        H = (Xa * (w * p * (1 - p))[:, None]).T @ Xa + P
        step = np.linalg.solve(H, g)
        b -= step
        if np.abs(step).max() < 1e-10:
            break
    return b


def predict_logit(b, X):
    return b[0] + X @ b[1:]


class PCA32:
    def fit(self, X, k=32):
        self.mu = X.mean(0)
        U, S, Vt = np.linalg.svd(X - self.mu, full_matrices=False)
        self.V = Vt[:k].T
        Z = (X - self.mu) @ self.V
        self.zm, self.zs = Z.mean(0), Z.std(0)
        return self

    def transform(self, X):
        return ((X - self.mu) @ self.V - self.zm) / self.zs


def stage1(Xtr, ytr, Xev, lam=1.0, pca=True):
    if pca:
        p = PCA32().fit(Xtr)
        Ztr, Zev = p.transform(Xtr), p.transform(Xev)
    else:
        m, s = Xtr.mean(0), Xtr.std(0)
        s[s == 0] = 1
        Ztr, Zev = (Xtr - m) / s, (Xev - m) / s
    b = logistic(Ztr, ytr, lam=lam)
    return predict_logit(b, Ztr), predict_logit(b, Zev)


# ---------------------------------------------------------------- statistics

def auc_matrix(pos, neg):
    return (pos[:, None] > neg[None, :]) + 0.5 * (pos[:, None] == neg[None, :])


def between_auc(score, never, mask=None):
    """AUROC of `score` (higher = more likely never solved) for never vs rest."""
    m = np.ones(len(score), bool) if mask is None else mask
    return auc_matrix(score[never & m], score[~never & m]).mean()


def boot_between(scores, never, B=2000, seed=1, mask=None):
    """Theorem bootstrap of never-vs-solvable AUROCs for several scores;
    returns per-score resample arrays (paired: same resamples)."""
    n = len(never)
    m = np.ones(n, bool) if mask is None else mask
    idx = np.where(m)[0]
    rng = np.random.default_rng(seed)
    Ms = {k: auc_matrix(s[never], s[~never]) for k, s in scores.items()}
    pos_i = np.where(never)[0]
    neg_i = np.where(~never)[0]
    out = {k: np.empty(B) for k in scores}
    for b in range(B):
        draw = rng.choice(idx, size=len(idx), replace=True)
        cnt = np.bincount(draw, minlength=n).astype(float)
        wp, wn = cnt[pos_i], cnt[neg_i]
        den = wp.sum() * wn.sum()
        for k, M in Ms.items():
            out[k][b] = wp @ M @ wn / den
    return out


def within_family_boot(scores, never, fam, B=2000, seed=2, mask=None):
    n = len(never)
    m = np.ones(n, bool) if mask is None else mask
    pos_i = np.where(never & m)[0]
    neg_i = np.where(~never & m)[0]
    same = fam[pos_i][:, None] == fam[neg_i][None, :]
    Ms = {k: auc_matrix(s[pos_i], s[neg_i]) * same for k, s in scores.items()}
    point = {k: M.sum() / same.sum() for k, M in Ms.items()}
    rng = np.random.default_rng(seed)
    out = {k: np.empty(B) for k in scores}
    groups = [np.where(m & (fam == f))[0] for f in np.unique(fam[m])]
    if FROZEN_RNG:
        CNT = np.zeros((B, n))
        for g in groups:
            draws = rng.integers(0, len(g), (B, len(g)))
            for b in range(B):
                CNT[b, g] = np.bincount(draws[b], minlength=len(g))
    for b in range(B):
        if FROZEN_RNG:
            cnt = CNT[b]
        else:
            cnt = np.zeros(n)
            for g in groups:
                cnt += np.bincount(rng.choice(g, len(g)), minlength=n)
        wp, wn = cnt[pos_i], cnt[neg_i]
        den = wp @ same @ wn
        for k, M in Ms.items():
            out[k][b] = wp @ M @ wn / den
    return point, out, float(same.sum())


def ci(a, lo, hi):
    return [float(np.quantile(a, lo)), float(np.quantile(a, hi))]


def within_stats(score, passed, at_risk, B=2000, seed=0):
    """Pooled within-theorem Mann-Whitney AUROC over mixed-at-risk theorems,
    theorem-clustered percentile bootstrap (mixed theorems resampled)."""
    U, P = [], []
    for i in range(passed.shape[0]):
        r = at_risk[i]
        s, y = score[i][r], passed[i][r]
        if y.any() and (~y).any():
            M = auc_matrix(s[y], s[~y])
            U.append(M.sum())
            P.append(M.size)
        elif FROZEN_RNG and r.any():   # frozen: every theorem with an at-risk sample is a cluster
            U.append(0.0)
            P.append(0)
    U, P = np.array(U), np.array(P)
    rng = np.random.default_rng(seed)
    bs = np.empty(B)
    if FROZEN_RNG:
        Wm = rng.multinomial(len(U), np.full(len(U), 1.0 / len(U)), size=B)
        bs = (Wm @ U) / (Wm @ P)
    else:
        for b in range(B):
            d = rng.integers(0, len(U), len(U))
            bs[b] = U[d].sum() / P[d].sum()
    return {'within': float(U.sum() / P.sum()), 'mixed_theorems': int((P > 0).sum()),
            'pairs': int(P.sum()), 'samples': int(at_risk.sum()),
            'successes': int((passed & at_risk).sum()),
            'ci90': ci(bs, .05, .95), 'ci95': ci(bs, .025, .975),
            'bonferroni': ci(bs, .0125, .9875)}


# ---------------------------------------------------------------- statement text

def statement_text(prompt):
    block = prompt.split('```lean4\n', 1)[1].split('```', 1)[0]
    lines = [l for l in block.split('\n')
             if not l.startswith(('import ', 'set_option ', 'open '))]
    t = '\n'.join(lines).strip()
    if t.endswith('by sorry'):
        t = t[: -len('by sorry')].rstrip()
    return t


TOKEN = re.compile(r"[^\s\(\)\[\]\{\}⟨⟩,;:.]+|[\(\)\[\]\{\}⟨⟩,;:.]")


def lean_tokens(text):
    return TOKEN.findall(text)  # TOKEN is looked up at call time (aligned variant swaps it)


def s_features(names, prompts):
    X = np.zeros((len(names), 9))
    for i, (n, p) in enumerate(zip(names, prompts)):
        X[i, 0] = np.log(len(p))
        X[i, 1 + FAMILIES.index(family(n))] = 1
    return X


_ENC = {}


def embed(texts, enc_dir):
    import torch
    from transformers import AutoModel, AutoTokenizer
    if 'm' not in _ENC:
        _ENC['t'] = AutoTokenizer.from_pretrained(enc_dir)
        _ENC['m'] = AutoModel.from_pretrained(enc_dir).eval()
    tok, model = _ENC['t'], _ENC['m']
    out, trunc = [], 0
    with torch.no_grad():
        for t in texts:
            full = tok(t)['input_ids']
            trunc += len(full) > 256
            e = tok(t, truncation=True, max_length=256, return_tensors='pt')
            h = model(**e).last_hidden_state[0]
            m = e['attention_mask'][0].unsqueeze(-1).float()
            v = (h * m).sum(0) / m.sum()
            out.append((v / v.norm()).numpy())
    return np.array(out, np.float64), trunc


def ste_blocks(tr_names, tr_prompts, ev_names, ev_prompts, enc_dir, E_cache):
    from sklearn.feature_extraction.text import TfidfVectorizer
    tr_txt = [statement_text(p) for p in tr_prompts]
    ev_txt = [statement_text(p) for p in ev_prompts]
    vec = TfidfVectorizer(tokenizer=lean_tokens, lowercase=False, token_pattern=None,
                          ngram_range=(1, 2), min_df=2, sublinear_tf=True, norm='l2')
    Ttr = vec.fit_transform(tr_txt).toarray()
    Tev = vec.transform(ev_txt).toarray()
    Str, Sev = s_features(tr_names, tr_prompts), s_features(ev_names, ev_prompts)
    Etr, Eev = E_cache(tr_txt), E_cache(ev_txt)
    blocks_tr, blocks_ev = [], []
    for A, Bm, dense in [(Str, Sev, True), (Ttr, Tev, False), (Etr, Eev, True)]:
        if dense:
            m, s = A.mean(0), A.std(0)
            s[s == 0] = 1
            A, Bm = (A - m) / s, (Bm - m) / s
        tv = A.var(0).sum()
        A, Bm = A / np.sqrt(tv), Bm / np.sqrt(tv)
        blocks_tr.append(A)
        blocks_ev.append(Bm)
    return np.hstack(blocks_tr), np.hstack(blocks_ev), len(vec.vocabulary_)


def fit_frac_sklearn(X, y, C):
    from sklearn.linear_model import LogisticRegression
    n = len(y)
    XX = np.vstack([X, X])
    yy = np.r_[np.ones(n), np.zeros(n)]
    ww = np.r_[y, 1 - y]
    keep = ww > 0
    m = LogisticRegression(C=C, max_iter=5000)
    m.fit(XX[keep], yy[keep], sample_weight=ww[keep])
    return m


TOKEN_FROZEN = re.compile(r"[A-Za-z0-9_₀-₉.']+|[^\sA-Za-z0-9_]")


def statement_text_frozen(prompt):
    block = re.search(r'```lean4\n(.*?)```', prompt, re.S).group(1)
    keep = [x for x in block.split('\n') if not re.match(r'\s*(import|set_option|open)\b', x)]
    return '\n'.join(keep).strip()


def ste_cv_aligned(tr_names, tr_prompts, ytr, ev_names, ev_prompts, enc_dir, E_cache):
    """Post-audit variant: the three choices of the frozen code (keep `by sorry`,
    its token regex, blocks prepared once on all training theorems before the
    inner CV), to test whether they explain the gap to the frozen STE:cv."""
    global statement_text, TOKEN
    saved = statement_text, TOKEN
    statement_text, TOKEN = statement_text_frozen, TOKEN_FROZEN
    try:
        Xa, Xb, vocab = ste_blocks(list(tr_names), tr_prompts, list(ev_names), ev_prompts, enc_dir, E_cache)
    finally:
        statement_text, TOKEN = saved
    inner = np.array([fold_of('inner:' + n) for n in tr_names])
    never_tr = ytr == 0
    best = None
    for C in [0.001, 0.01, 0.1, 1, 10]:
        oof = np.zeros(len(ytr))
        for f in range(5):
            m = fit_frac_sklearn(Xa[inner != f], ytr[inner != f], C)
            oof[inner == f] = m.predict_proba(Xa[inner == f])[:, 1]
        a = between_auc(-oof, never_tr)
        if best is None or a > best[1] + 1e-12:
            best = (C, a)
    m = fit_frac_sklearn(Xa, ytr, best[0])
    return -m.predict_proba(Xb)[:, 1], best[0], vocab


def ste_cv(tr_names, tr_prompts, ytr, ev_names, ev_prompts, enc_dir, E_cache):
    grid = [0.001, 0.01, 0.1, 1, 10]
    tr_names = list(tr_names)
    inner = np.array([fold_of('inner:' + n) for n in tr_names])
    never_tr = ytr == 0
    best = None
    for C in grid:
        oof = np.zeros(len(tr_names))
        for f in range(5):
            tri, tei = inner != f, inner == f
            Xa, Xb, _ = ste_blocks([n for n, k in zip(tr_names, tri) if k], tr_prompts[tri],
                                   [n for n, k in zip(tr_names, tei) if k], tr_prompts[tei],
                                   enc_dir, E_cache)
            m = fit_frac_sklearn(Xa, ytr[tri], C)
            oof[tei] = m.predict_proba(Xb)[:, 1]
        a = between_auc(-oof, never_tr)
        if best is None or a > best[1]:
            best = (C, a)
    Xa, Xb, vocab = ste_blocks(tr_names, tr_prompts, list(ev_names), ev_prompts, enc_dir, E_cache)
    m = fit_frac_sklearn(Xa, ytr, best[0])
    return -m.predict_proba(Xb)[:, 1], best[0], vocab


# ---------------------------------------------------------------- loaders

def load(cache, tag):
    z = np.load(f'{cache}/{tag}.npz', allow_pickle=False)
    d = {k: z[k] for k in z.files}
    d['meta'] = json.load(open(f'{cache}/{tag}.npz.json'))
    if FROZEN_RNG:
        o = np.argsort(d['names'])
        rank = np.empty_like(o)
        rank[o] = np.arange(len(o))
        for k in ('names', 'prompts', 'passed', 'kind', 'out_tok', 'finish', 'conf', 'prompt_state'):
            d[k] = d[k][o]
        d['prefix_keys'] = np.c_[rank[d['prefix_keys'][:, 0]], d['prefix_keys'][:, 1]]
    n = len(d['names'])
    ps = np.full((n, 16, d['prefix_state'].shape[1]), np.nan, np.float32)
    for (i, s), v in zip(d['prefix_keys'], d['prefix_state']):
        ps[i, s] = v
    d['p4096'] = ps
    return d


def qwen(qdir, split, names):
    z = np.load(f'{qdir}/qwen3-8b-minif2f-{split}.npz')
    li = list(z['layers']).index(27)
    pos = {n: i for i, n in enumerate(z['names'])}
    return z['hidden'][[pos[n] for n in names], li].astype(np.float64)


def reorder(d, names):
    pos = {n: i for i, n in enumerate(d['names'])}
    return np.array([pos[n] for n in names])


# ---------------------------------------------------------------- analysis

def within_probe(tr, ev, lam=1.0):
    def centred(d):
        risk = d['out_tok'] > 4096
        rows, ys, ids = [], [], []
        for i in range(len(d['names'])):
            r = np.where(risk[i])[0]
            if len(r) == 0:
                continue
            H = d['p4096'][i, r].astype(np.float64)
            H = H - H.mean(0)
            rows.append(H)
            ys.append(d['passed'][i, r])
            ids += [(i, s) for s in r]
        return np.vstack(rows), np.concatenate(ys).astype(float), ids
    Xtr, ytr, _ = centred(tr)
    Xev, _, ids = centred(ev)
    p = PCA32().fit(Xtr)
    b = logistic(p.transform(Xtr), ytr, lam=lam)
    sc = predict_logit(b, p.transform(Xev))
    out = np.full(ev['passed'].shape, np.nan)
    for (i, s), v in zip(ids, sc):
        out[i, s] = v
    return out, len(ytr)


def counts(passed):
    s = passed.sum(1)
    return {'never': int((s == 0).sum()), 'mixed': int(((s > 0) & (s < 16)).sum()),
            'always': int((s == 16).sum()), 'pass@16': float((s > 0).mean()),
            'pass@1': float(passed.mean())}


def summarise(name, a, lo=.025, hi=.975):
    return {'point': float(name), 'ci95': ci(a, lo, hi)}


def between_block(ev, scores, never, fam, mask=None, pairs=()):
    res = {}
    bs = boot_between(scores, never, mask=mask)
    for k, s in scores.items():
        res[k] = {'point': float(between_auc(s, never, mask)), 'ci95': ci(bs[k], .025, .975)}
    for a, b in pairs:
        pt = res[a]['point'] - res[b]['point']
        res[f'{a}-{b}'] = {'point': pt, 'ci95': ci(bs[a] - bs[b], .025, .975)}
    # never vs mixed
    s16 = ev['passed'].sum(1)
    nm = (s16 < 16) if mask is None else (s16 < 16) & mask
    res['never_vs_mixed'] = {k: float(between_auc(s, never, nm)) for k, s in scores.items()}
    pt, wb, npairs = within_family_boot(scores, never, fam, mask=mask)
    wf = {'pairs': npairs}
    for k in scores:
        wf[k] = {'point': float(pt[k]), 'ci95': ci(wb[k], .025, .975)}
    for a, b in pairs:
        wf[f'{a}-{b}'] = {'point': float(pt[a] - pt[b]), 'ci95': ci(wb[a] - wb[b], .025, .975)}
    res['within_family'] = wf
    return res


def analyse_prover(tr, ev, qdir, enc_dir, public, E_cache, extra_scores=None, lam=1.0):
    out = {}
    out['counts_train'] = counts(tr['passed'])
    out['counts_eval'] = counts(ev['passed'])
    risk = ev['out_tok'] > 4096
    out['within'] = {'confidence': within_stats(ev['conf'], ev['passed'], risk)}
    probe, ntr = within_probe(tr, ev, lam)
    out['within']['probe'] = within_stats(probe, ev['passed'], risk)
    out['within']['probe_train_rows'] = ntr
    ytr = tr['passed'].sum(1) / 16
    never = ev['passed'].sum(1) == 0
    fam = np.array([family(n) for n in ev['names']])
    _, prompt = stage1(tr['prompt_state'].astype(np.float64), ytr, ev['prompt_state'].astype(np.float64), lam)
    _, stmt = stage1(s_features(tr['names'], tr['prompts']), ytr,
                     s_features(ev['names'], ev['prompts']), lam, pca=False)
    ste, C, vocab = ste_cv(tr['names'], tr['prompts'], ytr, ev['names'], ev['prompts'], enc_dir, E_cache)
    ste_a, C_a, vocab_a = ste_cv_aligned(tr['names'], tr['prompts'], ytr, ev['names'], ev['prompts'], enc_dir, E_cache)
    scores = {'prompt': -prompt, 'statement': -stmt, 'statement_text': ste, 'statement_text_aligned': ste_a}
    out['ste'] = {'C': C, 'vocab': vocab, 'aligned_C': C_a, 'aligned_vocab': vocab_a}
    if qdir is not None:
        _, base = stage1(qwen(qdir, 'valid', tr['names']), ytr, qwen(qdir, 'test', ev['names']), lam)
        scores['base'] = -base
    if extra_scores:
        scores.update(extra_scores)
    pairs = [('prompt', k) for k in scores if k != 'prompt']
    if 'base' in scores:
        pairs.append(('base', 'statement_text'))
    out['between'] = between_block(ev, scores, never, fam, pairs=pairs)
    out['between']['n'] = {'never': int(never.sum()), 'solvable': int((~never).sum())}
    keep = np.array([n not in public for n in ev['names']])
    out['public'] = {'kept': int(keep.sum())}
    rk = risk & keep[:, None]
    out['public']['within'] = {'confidence': within_stats(ev['conf'], ev['passed'], rk),
                               'probe': within_stats(probe, ev['passed'], rk)}
    out['public']['between'] = between_block(ev, scores, never, fam, mask=keep, pairs=pairs)
    return out, scores


def main(cache, qdir, enc_dir, public_json, out_path):
    t0 = time.time()
    public = set(json.load(open(public_json))['test'])
    ecache = {}

    def E_cache(texts):
        miss = [t for t in texts if t not in ecache]
        if miss:
            E, _ = embed(miss, enc_dir)
            for t, e in zip(miss, E):
                ecache[t] = e
        return np.array([ecache[t] for t in texts])

    gv, gt = load(cache, 'goedel-valid'), load(cache, 'goedel-test')
    dv, dt = load(cache, 'deepseek-valid'), load(cache, 'deepseek-test')
    res = {'loader_meta': {k: {kk: vv for kk, vv in d['meta'].items() if kk != 'problems'}
                           for k, d in [('gv', gv), ('gt', gt), ('dv', dv), ('dt', dt)]}}
    hold = np.array([fold_of(n) for n in gv['names']])
    res['fold_check_valid_folds_0_2'] = int((hold <= 2).sum())
    res['goedel'], gsc = analyse_prover(gv, gt, qdir, enc_dir, public, E_cache)
    # DeepSeek: foreign states fitted with stage 1 on DeepSeek valid labels.
    ytr = dv['passed'].sum(1) / 16
    gvi, gti = reorder(gv, dv['names']), reorder(gt, dt['names'])
    _, gstate = stage1(gv['prompt_state'][gvi].astype(np.float64), ytr,
                       gt['prompt_state'][gti].astype(np.float64))
    _, qstate = stage1(qwen(qdir, 'valid', dv['names']), ytr, qwen(qdir, 'test', dt['names']))
    gpass = gt['passed'][gti].sum(1) / 16
    extra = {'goedel_state': -gstate, 'qwen_state': -qstate, 'goedel_pass_rate': -gpass}
    res['deepseek'], dsc = analyse_prover(dv, dt, None, enc_dir, public, E_cache, extra_scores=extra)
    gnever = gt['passed'][gti].sum(1) == 0
    dnever = dt['passed'].sum(1) == 0
    res['deepseek']['never_overlap'] = {'both': int((gnever & dnever).sum()),
                                        'goedel_only': int((gnever & ~dnever).sum()),
                                        'deepseek_only': int((~gnever & dnever).sum())}
    np.savez(out_path + '.scores.npz', **{'g_' + k: v for k, v in gsc.items()},
             **{'d_' + k: v for k, v in dsc.items()}, g_names=gt['names'], d_names=dt['names'])
    res['seconds'] = time.time() - t0
    json.dump(res, open(out_path, 'w'), indent=1)
    print(json.dumps(res, indent=1)[:4000])


if __name__ == '__main__':
    main(*sys.argv[1:6])
