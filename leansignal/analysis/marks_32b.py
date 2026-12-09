#!/usr/bin/env python3
"""401 (5D-CPU): 32B step marks, within-theorem ranking, prompt-state solvability.

Goedel-Prover-V2-32B on its two saved development banks (ProofNet# valid,
154 theorems; miniF2F valid shard 0, 61 theorems; 16 samples each). Reads the
saved generations, Lean verdicts (every `lean_error` row already carries
`messages`, so no Lean is re-run) and the `167-features-32b` prefill caches:
per-token signals for the first 4,096 output tokens, `hidden` at prompt_last /
prefixes / end-or-cut. Estimands are frozen in
`experiments/401-32b-marks/PLAN.md`: (I) refused-line token marks,
tactic-failed vs unsolved-goals, within-attempt and paired, per length
tercile; (II) within-theorem AUROC of single-feature ranking (395 Part A at
32B); (III) prompt-state theorem solvability. Descriptive only: there is no
sealed 32B bank, so nothing is fitted on a split and no verdict is drawn.

Commands (from the repository root):
  self-test
  describe                                  coverage and alignment yields
  analyse --cases cases.json --out analysis.json

CPU only; reads saved outputs. No GPU, Lean, generation or model call.
"""
import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from leansignal.analysis.body_confidence import add_text5, body_span, sha_file
from leansignal.analysis.failure_class_gap import class_of_printed
from leansignal.analysis.failure_map import align, line_records
from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes
from leansignal.harness.rollouts import full_code, read_jsonl

ROOT = 'data'
BANKS = {
    'goedel32-proofnet': dict(
        run=ROOT + '/167-proofnet-32b',
        feat=ROOT + '/167-features-32b/proofnet/valid',
        bank=ROOT + '/009-hard-bank/bank-20261113/bank.json',
        bank_sha='9354f3528da3bf73c4dfb9804648d41aa1a6af38cdf7933be3c432c6c0316885',
        theorems=154, gen=2464, passed=255),
    'goedel32-minif2f': dict(
        run=ROOT + '/167-minif2f-32b',
        feat=ROOT + '/167-features-32b/minif2f/valid',
        bank=ROOT + '/002-rollouts-v2-20261114/bank.json',
        bank_sha='43d07030d3aeb5d244b76bb401d7e0e7fcf79cd300bc51e9712b2d2c0a6ec759',
        theorems=61, gen=976, passed=745),
}
CAP = 4096
BOOT, SEED = 2000, 401
RANK_FEATS = ('length', 'confidence_body', 'worst_min', 'worst_p10', 'end_norm', 'text5')
DEFINITION = (
    '32B step/ranking/prompt descriptives on saved prefill-v1 caches (first 4,096 '
    'output tokens). Within-attempt gap = refused-line mean minus 20 tokens before '
    'it; paired delta = refused-line mean minus passing siblings at the same line '
    'index; length terciles over failure line token counts; AUROC = within-theorem '
    'pass/fail pairs, theorem-clustered bootstrap 95% (2,000, seed 401).')


def _tid_sha(ids):
    return hashlib.sha256(json.dumps(ids).encode()).hexdigest()


def _line_means(arr, grid):
    """Per-line mean over grid lines fully inside the saved array."""
    out = []
    for rec in grid or []:
        if rec[3] <= len(arr):
            out.append(float(np.mean(arr[rec[2]:rec[3]])))
    return out


def load_bank(name):
    """One pass over a bank: loaded attempt rows, skip counts, theorem table."""
    cfg = BANKS[name]
    run, feat = Path(cfg['run']), Path(cfg['feat'])
    if sha_file(cfg['bank']) != cfg['bank_sha']:
        raise SystemExit('stop: bank statement hash moved on %s' % name)
    all_theorems = {t['name']: t for t in json.loads(Path(cfg['bank']).read_text())['theorems']}
    theorems = {p.stem: all_theorems[p.stem]
                for p in sorted((run / 'gen' / 'valid').glob('*.jsonl'))}
    verdict = {}
    for p in sorted((run / 'verify' / 'valid').glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    index = {r['file']: r for r in (json.loads(l) for l in
             (feat / 'index.jsonl').read_text().splitlines() if l.strip())}
    tb = token_bytes(TOKENIZERS['goedel'])
    rows, skip = [], collections.Counter()
    seen_prompt = {}
    for gen_path in sorted((run / 'gen' / 'valid').glob('*.jsonl')):
        thm = gen_path.stem
        for g in read_jsonl(gen_path):
            s = str(g['sample'])
            row = dict(bank=name, theorem=thm, sample=s)
            if g['finish_reason'] != 'stop':
                row['skip'] = 'not_stop'
                skip['not_stop'] += 1
            else:
                v = verdict.get((thm, s))
                code = full_code(theorems[thm]['lean4_code'], g['text'])[0]
                ids = list(g['token_ids'])
                fp = feat / ('%s.%s.npz' % (thm, s))
                if v is None:
                    row['skip'] = 'no_verdict'
                    skip['no_verdict'] += 1
                elif code is None:
                    row['skip'] = 'no_code'
                    skip['no_code'] += 1
                elif v.get('code_sha256') and v['code_sha256'] != hashlib.sha256(
                        code.encode()).hexdigest():
                    row['skip'] = 'hash'
                    skip['hash'] += 1
                elif not fp.exists():
                    row['skip'] = 'no_feat'
                    skip['no_feat'] += 1
                else:
                    idx = index.get(fp.name)
                    if idx is None or idx['token_ids_sha256'] != _tid_sha(ids):
                        row['skip'] = 'tid_mismatch'
                        skip['tid_mismatch'] += 1
                    else:
                        row['prompt_tokens'] = int(idx.get('prompt_tokens') or 0)
                        row.update(_features(name, thm, s, g, v, code, ids, tb, fp,
                                             seen_prompt))
                        if 'skip' in row:
                            skip[row['skip']] += 1
            rows.append(row)
    return rows, dict(skip), theorems


def _features(bank, thm, s, g, v, code, ids, tb, fp, seen_prompt):
    row = dict(passed=bool(v.get('passed')), code=code,
               output_tokens=int(g['output_tokens']))
    z = np.load(fp)
    lp = np.asarray(z['logprob'], dtype=float)
    if len(lp) != min(int(g['output_tokens']), CAP):
        row['skip'] = 'length_mismatch'
        return row
    span = body_span(g['text'], ids, tb)
    if span is not None:
        t0, t1 = span
        row['body_tokens'] = float(t1 - t0)
        avail = lp[t0:min(t1, len(lp))] if t0 < len(lp) else np.zeros(0)
        if len(avail) >= 20:
            row['confidence_body'] = float(np.mean(avail))
    grid = None
    if not row['passed']:
        got, _ = align(dict(g, _messages=v.get('messages') or ''), code, tb)
        if got is not None:
            grid = got['grid']
            row['fail'] = _failure_block(got, v, z)
    if grid is None:
        grid = line_records(g, tb)
    means = _line_means(lp, grid) if grid is not None else []
    row['line_means'] = means
    row['n_lines'] = len(means)
    if means:
        row['worst_min'] = float(np.min(means))
        row['worst_p10'] = float(np.percentile(means, 10))
    pos = [str(x) for x in z['positions']]
    hid = np.asarray(z['hidden'], dtype=np.float64)
    if 'end' in pos:
        row['end_norm'] = float(np.linalg.norm(hid[pos.index('end'), -1]))
    ppos = pos.index('prompt_last')
    row['prompt_norm'] = [float(np.linalg.norm(hid[ppos, k]))
                          for k in range(hid.shape[1])]
    prev = seen_prompt.get(thm)
    if prev is None:
        seen_prompt[thm] = row['prompt_norm']
    else:
        row['prompt_dev'] = float(np.max(np.abs(np.array(prev) - np.array(row['prompt_norm']))))
    row['prompt_vec'] = np.asarray(hid[ppos, -1], float)
    row['complete'] = bool(int(g['output_tokens']) <= CAP)
    return row


def _failure_block(got, v, z):
    """Refused-line marks for one failed attempt (within 4,096 only)."""
    grid = got['grid']
    i = got['line']
    _raw, target, start, end, _text = grid[i]
    blk = dict(cls=class_of_printed(v.get('messages') or ''),
               line_index=i, target_token=int(target),
               line_tokens=int(end - start), prefix_tokens=int(target) + 1)
    if end > CAP:
        blk['reason'] = 'beyond4096'
        return blk
    blk['reason'] = 'ok'
    lp = np.asarray(z['logprob'], dtype=float)
    ent = np.asarray(z['entropy'], dtype=float)
    top20 = np.asarray(z['top20_mean_logprob'], dtype=float)
    blk['line_mean'] = float(np.mean(lp[start:end]))
    blk['line_tokens'] = int(end - start)
    if start >= 20:
        blk['within_gap'] = float(np.mean(lp[start:end]) - np.mean(lp[start - 20:start]))
        blk['within_gap_ent'] = float(np.mean(ent[start:end]) - np.mean(ent[start - 20:start]))
        blk['within_gap_top20'] = float(np.mean(top20[start:end]) - np.mean(top20[start - 20:start]))
    return blk


def _weights(n, rng, boot):
    return rng.multinomial(n, np.full(n, 1.0 / n), size=boot).astype(float)


def _ci(reps):
    reps = np.asarray(reps, float)
    return [float(np.percentile(reps, 2.5)), float(np.percentile(reps, 97.5))]


def cluster_mean(items, boot=BOOT, seed=SEED):
    """Mean with theorem-clustered bootstrap CI over (theorem, value) items."""
    if not items:
        return None
    by = collections.defaultdict(list)
    for thm, val in items:
        by[thm].append(val)
    names = sorted(by)
    rng = np.random.default_rng(seed)
    w = _weights(len(names), rng, boot)
    vals = np.array([np.sum(by[n]) for n in names], float)
    cnt = np.array([len(by[n]) for n in names], float)
    reps = (w @ vals) / (w @ cnt)
    return dict(point=float(vals.sum() / cnt.sum()), ci95=_ci(reps), n=int(cnt.sum()),
                theorems=len(names))


def _resid(y, x):
    coef, *_ = np.linalg.lstsq(x, y, rcond=None)
    return y - x @ coef


def partial_corr(items, boot=BOOT, seed=SEED):
    """Partial Pearson of within-gap and paired delta given line/prefix length."""
    if len(items) < 5:
        return None
    a = np.array([it[1] for it in items], float)
    b = np.array([it[2] for it in items], float)
    x = np.column_stack([np.ones(len(items)),
                         np.array([it[3] for it in items], float),
                         np.array([it[4] for it in items], float)])
    ra, rb = _resid(a, x), _resid(b, x)
    if np.std(a) < 1e-12 or np.std(b) < 1e-12 or np.std(ra) < 1e-12 or np.std(rb) < 1e-12:
        return None
    out = dict(raw_r=float(np.corrcoef(a, b)[0, 1]),
               partial_r=float(np.corrcoef(ra, rb)[0, 1]))
    names = sorted({it[0] for it in items})
    idx = collections.defaultdict(list)
    for i, it in enumerate(items):
        idx[it[0]].append(i)
    reps_raw, reps_part = [], []
    rng = np.random.default_rng(seed)
    for _ in range(boot):
        pick = rng.choice(len(names), len(names), replace=True)
        ii = [i for j in pick for i in idx[names[j]]]
        reps_raw.append(float(np.corrcoef(a[ii], b[ii])[0, 1]))
        reps_part.append(float(np.corrcoef(ra[ii], rb[ii])[0, 1]))
    out['raw_r_ci'] = _ci([r for r in reps_raw if r == r])
    out['partial_r_ci'] = _ci([r for r in reps_part if r == r])
    out['n'] = len(items)
    return out


def attach_deltas(rows):
    """Paired delta: refused-line mean minus passing siblings at the same line index."""
    by_thm = collections.defaultdict(list)
    for r in rows:
        if 'skip' not in r:
            by_thm[r['theorem']].append(r)
    for thm, rs in by_thm.items():
        passing = [r for r in rs if r['passed'] and r.get('line_means')]
        for r in rs:
            if r.get('fail') and r['fail']['reason'] == 'ok':
                k = r['fail']['line_index']
                sibs = [p['line_means'][k] for p in passing if len(p['line_means']) > k]
                if sibs:
                    r['fail']['delta'] = float(r['fail']['line_mean'] - np.mean(sibs))
                    r['fail']['sibs'] = len(sibs)


def auroc(table, key, boot=BOOT, seed=SEED):
    conf, pairs = [], []
    for name, rs in sorted(table.items()):
        pos = [r[key] for r in rs if r['passed']]
        neg = [r[key] for r in rs if not r['passed']]
        conf.append(sum((1.0 if a > b else 0.5 if a == b else 0.0)
                        for a in pos for b in neg))
        pairs.append(float(len(pos) * len(neg)))
    conf, pairs = np.array(conf), np.array(pairs)
    rng = np.random.default_rng(seed)
    w = _weights(len(conf), rng, boot)
    return dict(point=float(conf.sum() / pairs.sum()),
                ci95=_ci((w @ conf) / (w @ pairs)),
                pairs=int(pairs.sum()), theorems=int(len(conf)))


def policy_gain(table, key, boot=BOOT, seed=SEED):
    names = sorted(table)
    diffs = []
    for n in names:
        rs = table[n]
        best = max(range(len(rs)), key=lambda i: rs[i][key])
        diffs.append((1.0 if rs[best]['passed'] else 0.0)
                     - sum(r['passed'] for r in rs) / len(rs))
    diffs = np.array(diffs, float)
    rng = np.random.default_rng(seed)
    reps = (_weights(len(names), rng, boot) @ diffs) / len(names)
    return dict(point=float(diffs.mean()), ci95=_ci(reps), theorems=len(names))


def spearman(x, y):
    def ranks(v):
        v = np.asarray(v, float)
        order = np.argsort(v, kind='stable')
        r = np.empty(len(v), float)
        i = 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
                j += 1
            r[order[i:j + 1]] = (i + j) / 2.0 + 1
            i = j + 1
        return r
    return float(np.corrcoef(ranks(x), ranks(y))[0, 1])


def logistic_scores(X, y, groups, lam=1.0, iters=400, folds=5, seed=SEED):
    """Out-of-fold scores of an L2 logistic probe (numpy, grouped folds)."""
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    groups = np.asarray(groups, int)
    uniq = sorted(set(groups.tolist()))
    rng = np.random.default_rng(seed)
    order = rng.permutation(len(uniq))
    fold = {uniq[o]: k % folds for k, o in enumerate(order)}
    fid = np.array([fold[g] for g in groups])
    score = np.zeros(len(y))
    for f in range(folds):
        tr, te = fid != f, fid == f
        if te.sum() == 0 or tr.sum() == 0 or len(set(y[tr].tolist())) < 2:
            continue
        mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-9
        Xtr = np.column_stack([np.ones(tr.sum()), (X[tr] - mu) / sd])
        w = np.zeros(Xtr.shape[1])
        reg = np.full(Xtr.shape[1], lam)
        reg[0] = 0.0
        for _ in range(iters):
            p = 1.0 / (1.0 + np.exp(-np.clip(Xtr @ w, -30, 30)))
            w -= (Xtr.T @ (p - y[tr]) / tr.sum() + reg * w / max(1, tr.sum())) * 2.0
        Xte = np.column_stack([np.ones(te.sum()), (X[te] - mu) / sd])
        score[te] = Xte @ w
    return score


def auroc_of(score, y):
    pos, neg = np.asarray(score)[np.asarray(y) == 1], np.asarray(score)[np.asarray(y) == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float('nan')
    return float(np.mean([1.0 if a > b else 0.5 if a == b else 0.0
                          for a in pos for b in neg]))


def logistic_oof(X, y, groups, lam=1.0, iters=400, folds=5, seed=SEED):
    """Out-of-fold AUROC of an L2 logistic probe (numpy, grouped folds)."""
    return auroc_of(logistic_scores(X, y, groups, lam=lam, iters=iters,
                                     folds=folds, seed=seed), y)


def bank_block(rows, theorems):
    loaded = [r for r in rows if 'skip' not in r]
    table = collections.defaultdict(list)
    for r in loaded:
        table[r['theorem']].append(r)
    mixed = {t: rs for t, rs in table.items()
             if 0 < sum(x['passed'] for x in rs) < len(rs)}
    out = dict(theorems=len(theorems), loaded=len(loaded),
               passed=sum(r['passed'] for r in loaded),
               solvable=sum(1 for rs in table.values() if any(x['passed'] for x in rs)),
               mixed=len(mixed))
    for feat in RANK_FEATS:
        sub = {}
        src = 'body_tokens' if feat == 'length' else feat
        for t, rs in mixed.items():
            keep = [dict(r, s=(-r[src] if feat == 'length' else r[src]))
                    for r in rs if r.get(src) is not None]
            if 0 < sum(x['passed'] for x in keep) < len(keep):
                sub[t] = keep
        if not sub:
            continue
        out[feat] = dict(n_attempts=sum(len(rs) for rs in sub.values()),
                         theorems=len(sub), auroc=auroc(sub, 's'),
                         policy=policy_gain(sub, 's'))
    return out


def _cell_stats(sel, field):
    items = [(r['theorem'], r['fail'][field]) for r in sel if r['fail'].get(field) is not None]
    return cluster_mean(items)


def _cls_group(cls):
    """Reported class: the two named classes, everything else pooled as `other`."""
    return cls if cls in ('tactic-failed', 'unsolved-goals') else 'other'

def _delta_shares(sel):
    vals = np.array([r['fail']['delta'] for r in sel if r['fail'].get('delta') is not None], float)
    if not len(vals):
        return None
    return dict(n=int(len(vals)), share_neg=float(np.mean(vals < 0)),
                median=float(np.median(vals)), q10=float(np.percentile(vals, 10)),
                q90=float(np.percentile(vals, 90)))

def _paired_class_gap(ok, field='within_gap', boot=BOOT, seed=SEED):
    """Headline paired difference: per-theorem mean gap, tactic minus unsolved."""
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in ok:
        v = r['fail'].get(field)
        if v is not None:
            by[r['theorem']][_cls_group(r['fail']['cls'])].append(v)
    diffs = [np.mean(d['tactic-failed']) - np.mean(d['unsolved-goals']) for d in by.values()
             if d.get('tactic-failed') and d.get('unsolved-goals')]
    if not diffs:
        return None
    diffs = np.array(diffs, float)
    rng = np.random.default_rng(seed)
    reps = (_weights(len(diffs), rng, boot) @ diffs) / len(diffs)
    return dict(point=float(diffs.mean()), ci95=_ci(reps), theorems=int(len(diffs)))

def failure_block(rows):
    loaded = [r for r in rows if 'skip' not in r]
    loaded_failed = [r for r in loaded if not r['passed']]
    fails = [r for r in loaded_failed if r.get('fail')]
    ok = [r for r in fails if r['fail']['reason'] == 'ok']
    out = dict(loaded_failed=len(loaded_failed), aligned=len(ok),
               beyond4096=sum(1 for r in fails if r['fail']['reason'] == 'beyond4096'),
               no_align=len(loaded_failed) - len(fails),
               classes=dict(collections.Counter(r['fail']['cls'] for r in ok)))
    lens = np.array([r['fail']['line_tokens'] for r in ok], float) if ok else np.array([])
    cuts = [float(np.percentile(lens, [100 / 3, 200 / 3])[0]),
            float(np.percentile(lens, [100 / 3, 200 / 3])[1])] if len(lens) else None
    out['length_terciles'] = cuts
    if cuts is None:
        return out
    out['paired_class_gap'] = _paired_class_gap(ok)
    for cls in ('tactic-failed', 'unsolved-goals', 'other'):
        sel = [r for r in ok if _cls_group(r['fail']['cls']) == cls]
        if not sel:
            continue
        blk = dict(n=len(sel), theorems=len({r['theorem'] for r in sel}),
                   within=_cell_stats(sel, 'within_gap'),
                   within_ent=_cell_stats(sel, 'within_gap_ent'),
                   within_top20=_cell_stats(sel, 'within_gap_top20'),
                   delta=_cell_stats(sel, 'delta'),
                   delta_shares=_delta_shares(sel))
        both = [(r['theorem'], r['fail']['within_gap'], r['fail']['delta'],
                 r['fail']['line_tokens'], r['fail']['prefix_tokens'])
                for r in sel if r['fail'].get('within_gap') is not None
                and r['fail'].get('delta') is not None]
        blk['partial'] = partial_corr(both) if both else None
        out[cls] = blk
        out[cls]['terciles'] = []
        for lo, hi in ((-np.inf, cuts[0]), (cuts[0], cuts[1]), (cuts[1], np.inf)):
            cell = [r for r in sel if lo <= r['fail']['line_tokens'] < hi]
            out[cls]['terciles'].append(
                dict(n=len(cell), within=_cell_stats(cell, 'within_gap'),
                     delta=_cell_stats(cell, 'delta')))
    return out


def prompt_block(rows, theorems):
    by_thm = collections.defaultdict(list)
    for r in rows:
        if 'skip' not in r:
            by_thm[r['theorem']].append(r)
    names = sorted(theorems)
    names = [n for n in names if n in by_thm]
    rate = np.array([np.mean([x['passed'] for x in by_thm[n]]) for n in names], float)
    solv = (rate > 0).astype(float)
    blk = dict(n=len(names), solvable=int(solv.sum()),
               prompt_dev_max=float(max((r.get('prompt_dev', 0.0) for rs in by_thm.values() for r in rs),
                                        default=0.0)),
               statement_chars=np.array([len(theorems[n].get('lean4_code', '')) for n in names], float),
               prompt_tokens=np.array([np.mean([x.get('prompt_tokens', 0.0) for x in by_thm[n]])
                                        for n in names], float))
    if not names:
        return blk
    for k in range(len(by_thm[names[0]][0]['prompt_norm'])):
        vals = np.array([np.mean([x['prompt_norm'][k] for x in by_thm[n]]) for n in names], float)
        auc = float(np.mean([1.0 if a > b else 0.5 if a == b else 0.0
                             for a in vals[solv == 1] for b in vals[solv == 0]]))
        rng = np.random.default_rng(SEED + k)
        reps = []
        for _ in range(BOOT):
            pick = rng.choice(len(names), len(names), replace=True)
            v, s = vals[pick], solv[pick]
            if s.sum() in (0, len(s)):
                continue
            reps.append(float(np.mean([1.0 if a > b else 0.5 if a == b else 0.0
                                       for a in v[s == 1] for b in v[s == 0]])))
        blk['layer%d' % k] = dict(auroc=auc, ci95=_ci(reps),
                                  spearman=spearman(vals, rate),
                                  spearman_statement=spearman(vals, blk['statement_chars']),
                                  spearman_prompt_tokens=spearman(vals, blk['prompt_tokens']))
    blk['statement_chars_spearman_rate'] = spearman(blk['statement_chars'], rate)
    blk['prompt_tokens_spearman_rate'] = spearman(blk['prompt_tokens'], rate)
    blk['statement_chars_spearman_prompt_tokens'] = spearman(blk['statement_chars'], blk['prompt_tokens'])
    del blk['statement_chars'], blk['prompt_tokens']
    vecs = []
    for n in names:
        vs = [x['prompt_vec'] for x in by_thm[n] if x.get('prompt_vec') is not None]
        vecs.append(np.mean(vs, axis=0) if vs else None)
    if all(v is not None for v in vecs):
        X = np.array(vecs, float)
        gidx = np.arange(len(names))
        oof = auroc_of(logistic_scores(X, solv, gidx), solv)
        rng = np.random.default_rng(SEED + 99)
        scores = logistic_scores(X, solv, gidx)
        reps = []
        for _ in range(BOOT):
            pick = rng.choice(len(names), len(names), replace=True)
            reps.append(auroc_of(np.asarray(scores)[pick], solv[pick]))
        reps = [r for r in reps if r == r]
        blk['probe_oof_auroc'] = dict(point=oof, ci95=_ci(reps), n=len(names))
    return blk


def full_run():
    result = {}
    for bank in BANKS:
        rows, skip, theorems = load_bank(bank)
        add_text5({t: [r for r in rows if r.get('theorem') == t and 'skip' not in r]
                   for t in theorems})
        attach_deltas(rows)
        result[bank] = dict(rows=rows, skip=skip, theorems=theorems,
                            block=bank_block(rows, theorems),
                            failures=failure_block(rows),
                            prompt=prompt_block(rows, theorems))
        print('%s: loaded %d, skip %s' % (
            bank, sum(1 for r in rows if 'skip' not in r), skip), flush=True, file=sys.stderr)
    return result


def describe():
    result = full_run()
    for bank, cfg in BANKS.items():
        blk = result[bank]['block']
        assert blk['theorems'] == cfg['theorems'], bank
        assert blk['loaded'] + sum(result[bank]['skip'].values()) == cfg['gen'], bank
        assert blk['passed'] == cfg['passed'], bank
    doc = {b: dict(block=result[b]['block'], failures=result[b]['failures'],
                   prompt=result[b]['prompt'], skip=result[b]['skip']) for b in BANKS}
    print(json.dumps(doc, indent=1, default=str))
    return 0


def _r(x):
    return None if x is None else round(float(x), 5)


def _cases_payload(result):
    rows = []
    for bank, d in result.items():
        for r in d['rows']:
            if 'skip' in r:
                continue
            f = r.get('fail')
            rows.append([bank, r['theorem'], r['sample'], int(r['passed']),
                         _r(r.get('body_tokens')), _r(r.get('confidence_body')),
                         _r(r.get('worst_min')), _r(r.get('worst_p10')),
                         _r(r.get('end_norm')), _r(r.get('text5')),
                         None if not f else [_r(f.get('within_gap')),
                                             _r(f.get('within_gap_ent')),
                                             _r(f.get('within_gap_top20')),
                                             _r(f.get('delta')), f.get('sibs'),
                                             f.get('reason'), f.get('cls'),
                                             f.get('line_index'), f.get('line_tokens'),
                                             f.get('prefix_tokens')]])
    return dict(
        keys=dict(row='[bank, theorem, sample, passed, body_tokens, confidence_body, '
                      'worst_min, worst_p10, end_norm, text5]',
                  fail='[within_gap, within_gap_ent, within_gap_top20, delta, sibs, '
                       'reason, cls, line_index, line_tokens, prefix_tokens]'),
        rows=rows)


def analyse(cases_path, out):
    result = full_run()
    for bank, cfg in BANKS.items():
        assert result[bank]['block']['theorems'] == cfg['theorems'], bank
        assert result[bank]['block']['loaded'] + sum(result[bank]['skip'].values()) == cfg['gen'], bank
    doc = dict(definition=DEFINITION,
               banks={b: dict(block=result[b]['block'], failures=result[b]['failures'],
                              prompt=result[b]['prompt'], skip=result[b]['skip'])
                      for b in BANKS})
    Path(cases_path).write_text(json.dumps(_cases_payload(result)) + '\n')
    Path(out).write_text(json.dumps(doc, indent=2) + '\n')
    print('wrote %s and %s' % (cases_path, out))
    return 0


def self_test():
    items = [('a', 1.0), ('a', 3.0), ('b', -1.0), ('b', -1.0)]
    m = cluster_mean(items, boot=10, seed=1)
    assert m['point'] == 0.5 and m['n'] == 4 and m['theorems'] == 2
    t = {'t1': [dict(passed=True, s=0.9), dict(passed=False, s=0.1)],
         't2': [dict(passed=True, s=0.1), dict(passed=False, s=0.9)]}
    assert auroc(t, 's', boot=10, seed=1)['point'] == 0.5
    assert policy_gain(t, 's', boot=10, seed=1)['point'] == 0.0
    assert abs(spearman([1, 2, 3], [1, 2, 3]) - 1.0) < 1e-12
    assert _tid_sha([1, 2]) == hashlib.sha256(json.dumps([1, 2]).encode()).hexdigest()
    assert _cls_group('tactic-failed') == 'tactic-failed'
    assert _cls_group('unknown-name') == 'other'
    fake = [dict(theorem='a', fail=dict(cls='tactic-failed', within_gap=-0.2, delta=-0.1)),
            dict(theorem='a', fail=dict(cls='parse', within_gap=0.0, delta=0.2)),
            dict(theorem='b', fail=dict(cls='zz', within_gap=0.1, delta=None))]
    assert _delta_shares(fake)['n'] == 2
    paired = _paired_class_gap(fake + [dict(theorem='a', fail=dict(cls='unsolved-goals',
                                        within_gap=0.5, delta=0.0))], boot=5, seed=1)
    assert paired['theorems'] == 1 and paired['point'] < 0
    # partial correlation is near zero when both marks share only a confounder
    rng = np.random.default_rng(0)
    c = rng.normal(size=60)
    items = [('t%d' % i, float(v), float(2 * c[i] + rng.normal() * 0.1), float(c[i]), float(rng.normal()))
             for i, v in enumerate(c + rng.normal(size=60) * 0.1)]
    pc = partial_corr(items, boot=5, seed=1)
    assert abs(pc['partial_r']) < 0.25, pc['partial_r']
    X = np.random.default_rng(0).normal(size=(40, 6))
    y = (X[:, 0] + X[:, 1] > 0).astype(float)
    assert logistic_oof(X, y, np.arange(40), iters=200) > 0.9
    print('marks_32b self-test passed')


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('self-test')
    sub.add_parser('describe')
    q = sub.add_parser('analyse')
    q.add_argument('--cases', required=True)
    q.add_argument('--out', required=True)
    args = p.parse_args()
    if args.cmd == 'self-test':
        self_test()
        return 0
    if args.cmd == 'describe':
        return describe()
    return analyse(args.cases, args.out)


if __name__ == '__main__':
    sys.exit(main())
