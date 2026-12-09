#!/usr/bin/env python3
"""Between- versus within-theorem signals: statement baselines and probe robustness.

Commands:
  --self-test                                   synthetic checks with known answers
  statement --run R --features D --encoder E --out F
      never-vs-solvable AUROC and pass-rate Spearman from the statement alone
      (length and source, TF-IDF, a small text encoder) against the prompt-only
      hidden state, out of fold on theorem folds, theorem-paired intervals
  null --run R --features D --out F [--perms N --workers W]
      within-theorem AUROC of theorem-centred linear and MLP probes over cached
      layers at 512 and 4,096 tokens, with a permutation max-test over the grid
  figure --null-source F --allocation F --out PNG
      pooled vs within-theorem AUROC by prefix; never-vs-solvable AUROC after j failures

Only the valid split is accepted; the test split stays sealed.
Needs numpy and scikit-learn; `statement` needs torch and transformers; `figure` needs matplotlib.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import sys
import time
import warnings

for _var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '1')

import numpy as np  # noqa: E402

from leansignal.analysis import early_abort as ea
from leansignal.analysis import internal_signals as isg

FOLDS = 5
PCA_DIM = 32
L2 = 1.0
HIDDEN_LAYER = 27
C_GRID = (0.001, 0.01, 0.1, 1.0, 10.0)
BOOT = 2000
ENCODER_MAX_TOKENS = 256
NULL_LAYERS = (9, 18, 27, 36)
NULL_PREFIXES = (512, 4096)
PERMS = 200
MLP = dict(hidden_layer_sizes=(64,), alpha=1e-2, solver='adam', max_iter=300, early_stopping=False, random_state=0)


_TOKEN = re.compile(r"[A-Za-z0-9_₀-₉.']+|[^\sA-Za-z0-9_]")


def statement_text(prompt):
    """The prompt's Lean block without the import / set_option / open boilerplate and the instruction text."""
    m = re.search(r'```lean4\n(.*?)```', prompt, re.S)
    if not m:
        raise ValueError('no Lean block in prompt')
    lines = m.group(1).split('\n')
    keep = [x for x in lines if not re.match(r'\s*(import|set_option|open)\b', x)]
    return '\n'.join(keep).strip()


def lean_tokens(text):
    """Identifier-like runs (subscript digits and dots kept) and single non-space symbols."""
    return _TOKEN.findall(text)


def tfidf_fit(docs, min_df=2):
    """Unigram + bigram TF-IDF (sublinear tf, smooth idf, L2 rows) fit on docs; returns (vocab, idf)."""
    df = {}
    for d in docs:
        for t in set(_grams(d)):
            df[t] = df.get(t, 0) + 1
    vocab = sorted(t for t, c in df.items() if c >= min_df)
    n = len(docs)
    idf = np.array([math.log((1 + n) / (1 + df[t])) + 1 for t in vocab])
    return {t: i for i, t in enumerate(vocab)}, idf


def tfidf_apply(model, docs):
    vocab, idf = model
    x = np.zeros((len(docs), len(vocab)))
    for r, d in enumerate(docs):
        for t in _grams(d):
            if t in vocab:
                x[r, vocab[t]] += 1
    x = np.where(x > 0, 1 + np.log(np.maximum(x, 1)), 0) * idf
    norm = np.linalg.norm(x, axis=1, keepdims=True)
    return x / np.where(norm > 0, norm, 1)


def _grams(tokens):
    return list(tokens) + [a + ' ' + b for a, b in zip(tokens, tokens[1:])]


def encode(texts, encoder_dir, batch=16):
    """Mean-pooled, L2-normalised last-layer states of a sentence encoder on CPU; returns (emb, truncated count)."""
    import torch
    from transformers import AutoModel, AutoTokenizer
    torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', '1')))
    tok = AutoTokenizer.from_pretrained(encoder_dir)
    model = AutoModel.from_pretrained(encoder_dir).eval()
    out, truncated = [], 0
    with torch.no_grad():
        for i in range(0, len(texts), batch):
            chunk = texts[i:i + batch]
            truncated += sum(len(tok(t)['input_ids']) > ENCODER_MAX_TOKENS for t in chunk)
            enc = tok(chunk, padding=True, truncation=True, max_length=ENCODER_MAX_TOKENS, return_tensors='pt')
            h = model(**enc).last_hidden_state
            m = enc['attention_mask'].unsqueeze(-1).float()
            e = (h * m).sum(1) / m.sum(1)
            out.append(torch.nn.functional.normalize(e, dim=1).numpy())
    return np.concatenate(out).astype(float), truncated


def pca_fit(x, dim=PCA_DIM):
    mu = x.mean(0)
    xc = x - mu
    vals, vecs = np.linalg.eigh(xc @ xc.T)
    top = np.argsort(vals)[::-1][:min(dim, len(vals))]
    keep = top[vals[top] > 1e-9 * max(vals.max(), 1e-30)]
    comps = (xc.T @ vecs[:, keep]) / np.sqrt(vals[keep])
    sd = (xc @ comps).std(0)
    sd[sd == 0] = 1
    return mu, comps, sd


def pca_apply(model, x):
    mu, comps, sd = model
    return ((x - mu) @ comps) / sd


def prep(blocks, tr, colscale):
    """Concatenate feature blocks with train-fold statistics: centre; optionally scale columns (not for
    'tfidf' blocks); then scale each block to unit total variance so no block dominates by size."""
    parts = []
    for kind, x in blocks:
        mu = x[tr].mean(0)
        xc = x - mu
        if colscale and kind != 'tfidf':
            sd = xc[tr].std(0)
            xc = xc / np.where(sd > 0, sd, 1)
        tv = float((xc[tr] ** 2).sum(0).sum() / tr.sum())
        parts.append(xc / math.sqrt(tv) if tv > 0 else xc)
    return np.hstack(parts)


def weighted_rows(x, rate):
    """Fractional targets as two weighted 0/1 rows per theorem (for scikit-learn)."""
    return np.vstack([x, x]), np.r_[np.ones(len(x)), np.zeros(len(x))], np.r_[rate, 1 - rate]


def fit_pca_head(x, rate, tr, te):
    """045 stage 1: PCA to 32 standardised components (if wider), L2 = 1 logistic on fractional targets."""
    if x.shape[1] > PCA_DIM:
        model = pca_fit(x[tr])
        ztr, zte = pca_apply(model, x[tr]), pca_apply(model, x[te])
    else:
        mu, sd = x[tr].mean(0), x[tr].std(0)
        sd[sd == 0] = 1
        ztr, zte = (x[tr] - mu) / sd, (x[te] - mu) / sd
    w = ea.fit_logistic(ztr, rate[tr], L2)
    return ea.predict_logistic(w, zte)


def fit_lr(x, rate, tr, te, C):
    from sklearn.linear_model import LogisticRegression
    xx, yy, ww = weighted_rows(x[tr], rate[tr])
    m = LogisticRegression(C=C, max_iter=5000).fit(xx, yy, sample_weight=ww)
    return m.predict_proba(x[te])[:, 1]


def fit_cv_head(x, rate, never, tr, te, inner):
    """L2 logistic with C chosen by inner theorem CV (training folds only) on never-vs-solvable AUROC."""
    best, best_auc = C_GRID[0], -1.0
    for C in C_GRID:
        pred = np.full(len(rate), np.nan)
        for g in range(FOLDS):
            itr, ite = tr & (inner != g), tr & (inner == g)
            if ite.any() and itr.any():
                pred[ite] = fit_lr(x, rate, itr, ite, C)
        a = ea.auroc(pred[tr], ~never[tr])
        if a is not None and a > best_auc + 1e-12:
            best, best_auc = C, a
    return fit_lr(x, rate, tr, te, best), best


def oof_scores(blocks_fn, rate, never, folds, inner, head):
    """Out-of-fold predicted pass rate for each theorem. blocks_fn(tr) -> list of (kind, matrix)."""
    pred, chosen = np.full(len(rate), np.nan), []
    for f in range(FOLDS):
        tr, te = folds != f, folds == f
        x = prep(blocks_fn(tr), tr, colscale=(head == 'cv'))
        if head == 'pca':
            pred[te] = fit_pca_head(x, rate, tr, te)
        else:
            pred[te], C = fit_cv_head(x, rate, never, tr, te, inner)
            chosen.append(C)
    return pred, chosen


def spearman(a, b):
    def rank(v):
        v = np.asarray(v, float)
        order = np.argsort(v, kind='mergesort')
        r = np.empty(len(v))
        r[order] = np.arange(len(v), dtype=float)
        _, inv = np.unique(v, return_inverse=True)
        return (np.bincount(inv, r) / np.bincount(inv))[inv]
    ra, rb = rank(a), rank(b)
    if ra.std() == 0 or rb.std() == 0:
        return None
    return float(np.corrcoef(ra, rb)[0, 1])


def theorem_metrics(score, s, k):
    never = s == 0
    mixed = (s > 0) & (s < k)
    sub = never | mixed
    return dict(never_vs_solvable=ea.auroc(score, ~never), never_vs_mixed=ea.auroc(score[sub], ~never[sub]),
                spearman_pass_rate=spearman(score, s / k))


def boot_metrics(scores, s, k, ref, boot=BOOT, seed=0):
    """Point, 95% theorem bootstrap per score and paired differences ref minus each other score."""
    rng = np.random.default_rng(seed)
    idx = [rng.integers(0, len(s), len(s)) for _ in range(boot)]
    out = {}
    pts = {n: theorem_metrics(v, s, k) for n, v in scores.items()}
    reps = {n: [theorem_metrics(v[i], s[i], k) for i in idx] for n, v in scores.items()}
    for n in scores:
        cell = {}
        for m, val in pts[n].items():
            vals = np.array([r[m] for r in reps[n] if r[m] is not None])
            cell[m] = dict(point=val, low95=float(np.percentile(vals, 2.5)), high95=float(np.percentile(vals, 97.5)))
            if n != ref:
                d = np.array([a[m] - b[m] for a, b in zip(reps[ref], reps[n]) if a[m] is not None and b[m] is not None])
                cell[m]['ref_minus'] = dict(point=pts[ref][m] - val, low95=float(np.percentile(d, 2.5)),
                                            high95=float(np.percentile(d, 97.5)))
        out[n] = cell
    return out


def load_prompt_hidden(theorems, feat_dir, layer=HIDDEN_LAYER):
    """prompt_last state at `layer`, averaged over the theorem's samples (identical across them), token ids checked."""
    spec = json.loads((feat_dir.parent / 'features.json').read_text())
    if spec['features']['version'] != isg.FEATURE_VERSION or not spec['hash'].startswith(isg.FEATURE_HASH_PREFIX):
        raise SystemExit('Feature version or hash differs from prefill-v1')
    li = spec['features']['layers'].index(layer)
    index = {(r['name'], r['sample']): r for r in ea.read_jsonl(feat_dir / 'index.jsonl')}
    out, bad = [], 0
    for t in theorems:
        acc = None
        for smp in t.samples:
            row = index[(t.name, smp.index)]
            if row['token_ids_sha256'] != hashlib.sha256(json.dumps(smp.token_ids).encode()).hexdigest():
                bad += 1
            z = np.load(feat_dir / row['file'])
            h = z['hidden'][list(z['positions']).index('prompt_last'), li].astype(np.float32)
            acc = h / len(t.samples) if acc is None else acc + h / len(t.samples)
        out.append(acc)
    if bad:
        raise SystemExit('%d feature files do not match the saved token ids' % bad)
    return np.stack(out).astype(float), dict(index_sha256=ea.sha_file(feat_dir / 'index.jsonl'),
                                             features_hash=spec['hash'])


def statement_features(names, prompt_chars):
    fam = [ea.family(n) for n in names]
    return np.column_stack([np.log(np.maximum(prompt_chars, 1))] +
                           [np.array([float(a == f) for a in fam]) for f in ea.FAMILIES])


def run_statement(names, texts, s, k, hidden, emb, prompt_chars, boot=BOOT):
    s = np.asarray(s)
    rate, never = s / k, s == 0
    folds = np.array([ea.fold_of(n, FOLDS) for n in names])
    inner = np.array([ea.fold_of('inner:' + n, FOLDS) for n in names])
    toks = [lean_tokens(t) for t in texts]
    S = statement_features(names, prompt_chars)

    def tfidf_block(tr):
        model = tfidf_fit([toks[i] for i in np.flatnonzero(tr)])
        return ('tfidf', tfidf_apply(model, toks))

    reps = {'H': lambda tr: [('dense', hidden)],
            'S': lambda tr: [('dense', S)],
            'T': lambda tr: [tfidf_block(tr)],
            'E': lambda tr: [('dense', emb)],
            'SE': lambda tr: [('dense', S), ('dense', emb)],
            'STE': lambda tr: [('dense', S), tfidf_block(tr), ('dense', emb)],
            'H+S': lambda tr: [('dense', hidden), ('dense', S)]}
    scores, chosen = {}, {}
    for r, fn in reps.items():
        for head in ('pca', 'cv'):
            pred, cs = oof_scores(fn, rate, never, folds, inner, head)
            scores['%s:%s' % (r, head)] = pred
            if cs:
                chosen['%s:%s' % (r, head)] = cs
    res = boot_metrics(scores, s, k, 'H:pca', boot=boot)
    statement_only = [n for n in scores if not n.startswith('H')]
    best = max(statement_only, key=lambda n: res[n]['never_vs_solvable']['point'])
    vocab = len(tfidf_fit(toks)[0])
    return dict(metrics=res, chosen_C=chosen, best_statement_baseline=best,
                hidden_minus_best=res[best]['never_vs_solvable']['ref_minus'],
                counts=dict(theorems=len(s), never=int(never.sum()), solvable=int((~never).sum()),
                            mixed=int(((s > 0) & (s < k)).sum())),
                tfidf_vocab_all_theorems=vocab), scores


def load_positions(theorems, feat_dir, layers=NULL_LAYERS, prefixes=NULL_PREFIXES):
    """Hidden states at prefix_p (length > p) and at the end, per layer. Token ids checked by hash."""
    spec = json.loads((feat_dir.parent / 'features.json').read_text())
    if spec['features']['version'] != isg.FEATURE_VERSION or not spec['hash'].startswith(isg.FEATURE_HASH_PREFIX):
        raise SystemExit('Feature version or hash differs from prefill-v1')
    li = [spec['features']['layers'].index(L) for L in layers]
    index = {(r['name'], r['sample']): r for r in ea.read_jsonl(feat_dir / 'index.jsonl')}
    states, bad = {}, 0
    for t in theorems:
        for smp in t.samples:
            row = index[(t.name, smp.index)]
            if row['token_ids_sha256'] != hashlib.sha256(json.dumps(smp.token_ids).encode()).hexdigest():
                bad += 1
            z = np.load(feat_dir / row['file'])
            pos = list(z['positions'])
            h = z['hidden']
            for p in prefixes:
                if smp.length > p:
                    states[(t.name, smp.index, p)] = h[pos.index('prefix_%d' % p)][li].astype(np.float32)
            states[(t.name, smp.index, 'end')] = h[pos.index('end')][li].astype(np.float32)
    if bad:
        raise SystemExit('%d feature files do not match the saved token ids' % bad)
    return states, dict(index_sha256=ea.sha_file(feat_dir / 'index.jsonl'), features_hash=spec['hash'])


def mlp_logits(cached, y):
    """Out-of-fold log-odds of success from the fixed MLP on cached in-fold PCA scores."""
    from sklearn.neural_network import MLPClassifier
    y = np.asarray(y, bool)
    pred = np.full(len(y), np.nan)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        for tr, te, ztr, zte in cached:
            if y[tr].min() == y[tr].max():
                m = min(max(y[tr].mean(), 1e-6), 1 - 1e-6)
                pred[te] = math.log(m / (1 - m))
                continue
            p = MLPClassifier(**MLP).fit(ztr, y[tr]).predict_proba(zte)[:, 1]
            p = np.clip(p, 1e-9, 1 - 1e-9)
            pred[te] = np.log(p / (1 - p))
    return pred


PROBES = {'linear': isg.probe_logits, 'mlp': mlp_logits}

_G = {}


def _perm_one(seed):
    """One permutation: max |within - 0.5| over the grid with labels permuted within strata."""
    g = _G
    yp = isg.permute_within(g['y_all'], g['strata'], np.random.default_rng(seed))
    m = 0.0
    for key, (idx, rows_names, cache) in g['cells'].items():
        yy = yp[idx]
        w = isg.within_stats(PROBES[key[0]](cache, yy), yy, rows_names, boot=1)['within']
        if w is not None:
            m = max(m, abs(w - 0.5))
    return m


def run_null(theorems, states, perms=PERMS, workers=1, boot=BOOT, seed=0, layers=NULL_LAYERS,
             prefixes=NULL_PREFIXES):
    all_rows = isg.at_risk_rows(theorems, 0, 'any_failure')
    key_pos = {(r[0], r[1]): i for i, r in enumerate(all_rows)}
    strata = isg.strata_of(theorems, all_rows)
    y_all = np.array([r[2] for r in all_rows], bool)
    cells, out = {}, {}
    for p in prefixes:
        rows = [r for r in isg.at_risk_rows(theorems, p, 'any_failure') if (r[0], r[1], p) in states]
        idx = np.array([key_pos[(r[0], r[1])] for r in rows])
        names = [r[0] for r in rows]
        y = y_all[idx]
        for li, L in enumerate(layers):
            x = np.stack([states[(r[0], r[1], p)][li] for r in rows]).astype(np.float64)
            cache = isg.pca_folds(isg.demean(x, names), names)
            for probe, fn in PROBES.items():
                sc = fn(cache, y)
                key = (probe, L, p)
                cells[key] = (idx, names, cache)
                out['%s_L%d_p%d' % key] = dict(within=isg.within_stats(sc, y, names, boot, seed),
                                               pooled=ea.auroc(sc, y), samples=len(rows))
    ceiling = {}
    rows = [r for r in all_rows if (r[0], r[1], 'end') in states]
    names = [r[0] for r in rows]
    y = np.array([r[2] for r in rows], bool)
    for li, L in enumerate(layers):
        x = np.stack([states[(r[0], r[1], 'end')][li] for r in rows]).astype(np.float64)
        sc = isg.probe_logits(isg.pca_folds(isg.demean(x, names), names), y)
        ceiling['linear_L%d_end' % L] = dict(within=isg.within_stats(sc, y, names, boot, seed),
                                             pooled=ea.auroc(sc, y), samples=len(rows))
    _G.update(y_all=y_all, strata=strata, cells=cells)
    seeds = list(np.random.SeedSequence(seed).generate_state(perms))
    if workers > 1:
        import multiprocessing as mp
        with mp.get_context('fork').Pool(workers) as pool:
            null = np.array(pool.map(_perm_one, seeds, chunksize=1))
    else:
        null = np.array([_perm_one(sd) for sd in seeds])
    for name, cell in out.items():
        w = cell['within']['within']
        cell['adjusted_p'] = float((1 + (null >= abs(w - 0.5) - 1e-12).sum()) / (1 + perms))
    return dict(grid=out, ceiling_end=ceiling, perms=perms, null_max_quantiles={
        str(q): float(np.percentile(null, q)) for q in (50, 90, 95, 99)},
        min_adjusted_p=min(c['adjusted_p'] for c in out.values()))


def figure(null_source, allocation, out):
    """Two panels: (a) pooled vs within AUROC by prefix (025 output); (b) never-vs-solvable AUROC after j failures."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    sig = json.loads(Path(null_source).read_text())['analysis']['signals']['any_failure']
    step1 = json.loads(Path(allocation).read_text())['step1']
    prefixes = [512, 1024, 2048, 4096]
    series_a = [('DeepConf lowest group', 'deepconf_lowest_group', '#2a78d6'),
                ('Hidden-state probe, L27', 'probe_pooled_L27', '#eb6834'),
                ('Text + Lean structure', 'text_lean_probe', '#1baf7a')]
    series_b = [('Prompt hidden state', 'M1_prompt_l27:raw', '#eda100'),
                ('Probe on failed draws, 4K', 'M5_probe_4096:raw', '#eb6834'),
                ('DeepConf on failed draws, 4K', 'M3_conf_4096:raw', '#2a78d6'),
                ('Statement (length, source)', 'S', '#8c8c8c')]
    plt.rcParams.update({'font.size': 8, 'axes.spines.top': False, 'axes.spines.right': False})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 2.6), constrained_layout=True)
    x = np.arange(len(prefixes))
    for label, key, color in series_a:
        pooled = [sig[str(p)][key]['pooled'] for p in prefixes]
        within = [sig[str(p)][key]['within'] for p in prefixes]
        ax1.plot(x, pooled, '-o', color=color, ms=3, lw=1.4, label=label)
        ax1.errorbar(x, [w['within'] for w in within], yerr=[[w['within'] - w['low95'] for w in within],
                     [w['high95'] - w['within'] for w in within]], fmt='--s', color=color, ms=3, lw=1.0,
                     capsize=1.5, mfc='white')
    ax1.axhline(0.5, color='#bbbbbb', lw=0.8, zorder=0)
    ax1.set_xticks(x, ['512', '1K', '2K', '4K'])
    ax1.set_xlabel('Prefix of the attempt (tokens)')
    ax1.set_ylabel('AUROC, attempt verifies')
    ax1.set_ylim(0.35, 1.0)
    ax1.set_title('(a) Pooled (solid) vs within-theorem (dashed)', loc='left', fontsize=8)
    ax1.legend(frameon=False, fontsize=6.5, loc='upper center', bbox_to_anchor=(0.42, 1.0))
    js = [0, 1, 2, 4]
    xb = np.arange(len(js))
    for i, (label, key, color) in enumerate(series_b):
        pts = [step1[key].get('j%d' % j) for j in js]
        xs = [xb[n] + (i - 1.5) * 0.06 for n, pnt in enumerate(pts) if pnt and pnt.get('auroc') is not None]
        ys = [pnt['auroc'] for pnt in pts if pnt and pnt.get('auroc') is not None]
        lo = [pnt['auroc'] - pnt['low95'] for pnt in pts if pnt and pnt.get('auroc') is not None]
        hi = [pnt['high95'] - pnt['auroc'] for pnt in pts if pnt and pnt.get('auroc') is not None]
        ax2.errorbar(xs, ys, yerr=[lo, hi], fmt='-o', color=color, ms=3, lw=1.4, capsize=1.5, label=label)
    ax2.axhline(0.5, color='#bbbbbb', lw=0.8, zorder=0)
    ax2.set_xticks(xb, [str(j) for j in js])
    ax2.set_xlabel('Failed draws so far (j)')
    ax2.set_ylabel('AUROC, never vs solvable')
    ax2.set_ylim(0.2, 1.0)
    ax2.set_title('(b) Theorem still unsolved after j failures', loc='left', fontsize=8)
    ax2.legend(frameon=False, fontsize=6.5, loc='lower left')
    fig.savefig(out, dpi=300)
    if str(out).endswith('.pdf'):
        return
    fig.savefig(str(Path(out).with_suffix('.pdf')))


def self_test():
    rng = np.random.default_rng(0)
    p = 'x\n```lean4\nimport Mathlib\nset_option maxHeartbeats 0\nopen Real\n\n/-- a -/\ntheorem t (x₀ : ℝ) : x₀ = 1 := by sorry```\nPlan'
    assert statement_text(p) == '/-- a -/\ntheorem t (x₀ : ℝ) : x₀ = 1 := by sorry'
    assert lean_tokens('f (x₀ : ℝ) ≤ 2.5') == ['f', '(', 'x₀', ':', 'ℝ', ')', '≤', '2.5']
    m = tfidf_fit([['a', 'b'], ['a']], min_df=1)
    x = tfidf_apply(m, [['a', 'b'], ['a']])
    assert set(m[0]) == {'a', 'b', 'a b'} and abs(x[1, m[0]['a']] - 1) < 1e-12
    assert abs(np.linalg.norm(x[0]) - 1) < 1e-12 and x[0, m[0]['b']] > x[0, m[0]['a']]
    assert abs(spearman([1, 2, 3, 4], [1, 1, 2, 3]) - 0.9486832980505138) < 1e-9
    tr = np.r_[np.ones(6, bool), np.zeros(2, bool)]
    xb = prep([('dense', rng.normal(size=(8, 3)) * 5)], tr, colscale=False)
    assert abs((xb[tr] ** 2).sum() / tr.sum() - 1) < 1e-9
    n, k = 300, 16
    names = ['thm%d' % i for i in range(n)]
    z = rng.normal(size=n)
    s = rng.binomial(k, 1 / (1 + np.exp(-(2.5 * z - 0.5))))
    sig = np.column_stack([z + 0.3 * rng.normal(size=n), rng.normal(size=(n, 40))])
    noise = rng.normal(size=(n, 41))
    rate, never = s / k, s == 0
    folds = np.array([ea.fold_of(x, FOLDS) for x in names])
    inner = np.array([ea.fold_of('inner:' + x, FOLDS) for x in names])
    for head in ('pca', 'cv'):
        ps, _ = oof_scores(lambda t: [('dense', sig)], rate, never, folds, inner, head)
        pn, _ = oof_scores(lambda t: [('dense', noise)], rate, never, folds, inner, head)
        assert ea.auroc(ps, ~never) > 0.85, (head, ea.auroc(ps, ~never))
        assert abs(ea.auroc(pn, ~never) - 0.5) < 0.12, (head, ea.auroc(pn, ~never))
    res = boot_metrics({'a': ps, 'b': pn}, s, k, 'a', boot=200)
    assert res['b']['never_vs_solvable']['ref_minus']['low95'] > 0
    G, m_per = 120, 16
    tn = ['t%d' % (i // m_per) for i in range(G * m_per)]
    base = np.repeat(rng.normal(size=(G, 8)) * 3, m_per, 0)
    u = rng.normal(size=(G * m_per, 8))
    y = (u[:, 0] * u[:, 1] > 0)
    x = base + u
    cache = isg.pca_folds(isg.demean(x, tn), tn, dim=8)
    w_lin = isg.within_stats(isg.probe_logits(cache, y), y, tn, boot=1)['within']
    w_mlp = isg.within_stats(mlp_logits(cache, y), y, tn, boot=1)['within']
    assert w_mlp > 0.75 and abs(w_lin - 0.5) < 0.06, (w_lin, w_mlp)
    print('self-test passed')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('command', nargs='?', choices=('statement', 'null', 'figure'))
    ap.add_argument('--run', type=Path)
    ap.add_argument('--split', default='valid')
    ap.add_argument('--features', type=Path, help='feature split directory, e.g. <features>/bank/valid')
    ap.add_argument('--encoder', type=Path, help='local sentence-encoder directory (config, weights, tokenizer)')
    ap.add_argument('--perms', type=int, default=PERMS)
    ap.add_argument('--workers', type=int, default=1)
    ap.add_argument('--boot', type=int, default=BOOT)
    ap.add_argument('--null-source', type=Path, help='025 analysis output (clean-valid.json)')
    ap.add_argument('--allocation', type=Path, help='045 result.json')
    ap.add_argument('--out', type=Path)
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return
    if a.split != 'valid':
        raise SystemExit('Only the valid split is accepted; the test split is sealed')
    if not (a.command and a.out):
        ap.error('a command and --out are required')
    if a.command == 'figure':
        figure(a.null_source, a.allocation, a.out)
        return
    started, cpu0 = time.monotonic(), time.process_time()
    theorems, bank_rep = ea.load_bank(a.run, a.split, 16, keep_tokens=True)
    result = dict(script='leansignal/analysis/dissociation.py', command=a.command, split=a.split,
                  bank=dict(theorems=bank_rep['theorems'], input_sha256=bank_rep['input_sha256']))
    if a.command == 'statement':
        bank = json.loads((a.run / 'bank.json').read_text())
        prompts = {t['name']: t['prompt'] for t in bank['theorems'] if t['split'] == a.split}
        names = [t.name for t in theorems]
        texts = [statement_text(prompts[n]) for n in names]
        hidden, frep = load_prompt_hidden(theorems, a.features)
        emb, truncated = encode(texts, a.encoder)
        enc_files = {f.name: ea.sha_file(f) for f in sorted(a.encoder.iterdir()) if f.is_file()}
        res, scores = run_statement(names, texts, np.array([sum(x.success for x in t.samples) for t in theorems]),
                                    16, hidden, emb, np.array([t.prompt_chars for t in theorems], float), a.boot)
        result.update(res, features=dict(frep, dir=str(a.features)),
                      encoder=dict(dir=str(a.encoder), files_sha256=enc_files, truncated_statements=truncated,
                                   max_tokens=ENCODER_MAX_TOKENS, dim=int(emb.shape[1])),
                      oof_scores={n: dict(zip(names, map(float, v))) for n, v in scores.items()})
    else:
        states, frep = load_positions(theorems, a.features)
        result.update(run_null(theorems, states, perms=a.perms, workers=a.workers, boot=a.boot),
                      features=dict(frep, dir=str(a.features)), mlp=MLP)
    import sklearn
    result['versions'] = dict(numpy=np.__version__, sklearn=sklearn.__version__)
    result['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                             cpu_seconds_main=time.process_time() - cpu0,
                             cpu_seconds_children=resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime,
                             peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                             workers=a.workers, gpu_seconds=0, api_calls=0, lean_processes=0, tokens_generated=0)
    a.out.write_text(json.dumps(result, default=float) + '\n')
    print(json.dumps(dict(command=a.command, compute=result['compute']), indent=1))


if __name__ == '__main__':
    sys.exit(main())
