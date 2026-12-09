#!/usr/bin/env python3
"""064: never-vs-solvable discrimination within miniF2F source strata (valid only).

  strata  --run R --statement 053/statement.json --out strata.json
      053's out-of-fold scores; within-stratum AUROC, paired H minus baselines with a
      within-stratum theorem bootstrap, van Elteren weights, per-stratum AUROC, within-stratum
      Spearman; fine and coarse strata; bootstrap-seed stability.
  refit   --run R --features F --encoder E --statement 053/statement.json --out refit.json
      H:pca and STE:cv refit with 053's code under alternative theorem-fold assignments
      (prefix '' reproduces 053 exactly and is checked).
"""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time

for _var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '1')

import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import early_abort as ea  # noqa: E402

COARSE = dict(mathd_algebra='mathd', mathd_numbertheory='mathd', amc12='competition', aime='competition',
              imo='competition', algebra='custom', numbertheory='custom', induction='custom')
SCORES = ('H:pca', 'H:cv', 'STE:cv', 'S:cv', 'T:cv', 'E:pca')
REF = 'H:pca'
BOOT = 2000
MIN_CLASS = 5
MIN_SPEARMAN_N = 8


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


def measures(score, s, groups, k=16):
    """Pooled / within / between AUROC, van Elteren-weighted AUROC, within-stratum Spearman."""
    y = s > 0
    sp = ea.auroc_split(score, y, groups)
    num = den = 0.0
    snum = sden = 0.0
    for g in np.unique(groups):
        m = groups == g
        n1, n0 = int(y[m].sum()), int((~y[m]).sum())
        a = ea.auroc(score[m], y[m])
        if a is not None:
            w = n1 * n0 / (m.sum() + 1)
            num, den = num + w * a, den + w
        if m.sum() >= MIN_SPEARMAN_N:
            r = spearman(score[m], s[m] / k)
            if r is not None:
                snum, sden = snum + (m.sum() - 3) * r, sden + (m.sum() - 3)
    return dict(pooled=sp['pooled'], within=sp['within'], between=sp['between'],
                van_elteren=num / den if den else None, spearman_within=snum / sden if sden else None,
                spearman_pooled=spearman(score, s / k))


def stratified_index(groups, rng):
    out = []
    for g in np.unique(groups):
        idx = np.flatnonzero(groups == g)
        out.append(rng.choice(idx, len(idx), replace=True))
    return np.concatenate(out)


def boot(scores, s, groups, seed=0, n=BOOT):
    rng = np.random.default_rng(seed)
    pts = {name: measures(v, s, groups) for name, v in scores.items()}
    reps = {name: [] for name in scores}
    for _ in range(n):
        i = stratified_index(groups, rng)
        for name, v in scores.items():
            reps[name].append(measures(v[i], s[i], groups[i]))
    out = {}
    for name in scores:
        cell = {}
        for m, val in pts[name].items():
            vals = np.array([r[m] for r in reps[name] if r[m] is not None])
            cell[m] = dict(point=val, low95=float(np.percentile(vals, 2.5)), high95=float(np.percentile(vals, 97.5)))
            if name != REF:
                d = np.array([a[m] - b[m] for a, b in zip(reps[REF], reps[name])
                              if a[m] is not None and b[m] is not None])
                cell[m]['ref_minus'] = dict(point=pts[REF][m] - val, low95=float(np.percentile(d, 2.5)),
                                            high95=float(np.percentile(d, 97.5)))
        out[name] = cell
    return out


def per_stratum(scores, s, groups):
    y = s > 0
    out = {}
    for g in np.unique(groups):
        m = groups == g
        n1, n0 = int(y[m].sum()), int((~y[m]).sum())
        row = dict(theorems=int(m.sum()), never=n0, solvable=n1, mixed=int(((s[m] > 0) & (s[m] < 16)).sum()))
        if n1 >= MIN_CLASS and n0 >= MIN_CLASS:
            row['auroc'] = {name: ea.auroc(v[m], y[m]) for name, v in scores.items()}
        out[str(g)] = row
    return out


def load_labels(run, statement, keep_tokens=False):
    theorems, rep = ea.load_bank(run, 'valid', 16, keep_tokens=keep_tokens)
    want = statement['bank']['input_sha256']
    if rep['input_sha256'] != want:
        raise SystemExit('Bank input hashes differ from 053')
    names = [t.name for t in theorems]
    return names, np.array([sum(x.success for x in t.samples) for t in theorems]), theorems


def cmd_strata(a):
    st = json.loads(a.statement.read_text())
    names, s, _ = load_labels(a.run, st)
    scores = {n: np.array([st['oof_scores'][n][x] for x in names]) for n in SCORES}
    fine = np.array([ea.family(n) for n in names])
    coarse = np.array([COARSE[f] for f in fine])
    res = dict(script='experiments/064-source-strata/strata.py', command='strata', split='valid',
               statement_sha256=ea.sha_file(a.statement), bank_input_sha256=st['bank']['input_sha256'],
               counts=dict(theorems=len(s), never=int((s == 0).sum())),
               fine=dict(measures=boot(scores, s, fine), strata=per_stratum(scores, s, fine)),
               coarse=dict(measures=boot(scores, s, coarse), strata=per_stratum(scores, s, coarse)))
    pair = {n: scores[n] for n in (REF, 'STE:cv')}
    res['boot_seed_stability'] = {str(seed): boot(pair, s, fine, seed=seed)['STE:cv']
                                  for seed in range(1, 6)}
    return res


def cmd_refit(a):
    import dissociation as dz
    st = json.loads(a.statement.read_text())
    names, s, theorems = load_labels(a.run, st, keep_tokens=True)
    run_bank = json.loads((a.run / 'bank.json').read_text())
    prompts = {t['name']: t['prompt'] for t in run_bank['theorems'] if t['split'] == 'valid'}
    enc_files = {f.name: ea.sha_file(f) for f in sorted(a.encoder.iterdir()) if f.is_file()}
    if enc_files != st['encoder']['files_sha256']:
        raise SystemExit('Encoder files differ from 053')
    texts = [dz.statement_text(prompts[n]) for n in names]
    toks = [dz.lean_tokens(t) for t in texts]
    hidden, _ = dz.load_prompt_hidden(theorems, a.features)
    emb, _ = dz.encode(texts, a.encoder)
    S = dz.statement_features(names, np.array([t.prompt_chars for t in theorems], float))
    rate, never = s / 16, s == 0
    fine = np.array([ea.family(n) for n in names])

    def tfidf_block(tr):
        return ('tfidf', dz.tfidf_apply(dz.tfidf_fit([toks[i] for i in np.flatnonzero(tr)]), toks))

    reps = {'H:pca': (lambda tr: [('dense', hidden)], 'pca'),
            'STE:cv': (lambda tr: [('dense', S), tfidf_block(tr), ('dense', emb)], 'cv')}
    out = {}
    for j in range(0, 6):
        pre = '' if j == 0 else 'foldseed%d:' % j
        folds = np.array([ea.fold_of(pre + n, dz.FOLDS) for n in names])
        inner = np.array([ea.fold_of(pre + 'inner:' + n, dz.FOLDS) for n in names])
        sc = {r: dz.oof_scores(fn, rate, never, folds, inner, head)[0] for r, (fn, head) in reps.items()}
        if j == 0:
            for r, v in sc.items():
                ref = np.array([st['oof_scores'][r][x] for x in names])
                if np.max(np.abs(v - ref)) > 1e-6:
                    raise SystemExit('Fold prefix "" does not reproduce 053 for %s' % r)
        m = {r: measures(v, s, fine) for r, v in sc.items()}
        out[str(j)] = dict(prefix=pre, measures=m,
                           margin={k: m['H:pca'][k] - m['STE:cv'][k] for k in ('pooled', 'within', 'between')})
    return dict(script='experiments/064-source-strata/strata.py', command='refit', split='valid',
                statement_sha256=ea.sha_file(a.statement), encoder_files_sha256=enc_files,
                fold_assignments=out, reproduces_053=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=('strata', 'refit'))
    ap.add_argument('--run', type=Path, required=True)
    ap.add_argument('--statement', type=Path, required=True)
    ap.add_argument('--features', type=Path)
    ap.add_argument('--encoder', type=Path)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    started, cpu0 = time.monotonic(), time.process_time()
    res = cmd_strata(a) if a.command == 'strata' else cmd_refit(a)
    res['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                          cpu_seconds=time.process_time() - cpu0,
                          peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                          gpu_seconds=0, api_calls=0, lean_processes=0, tokens_generated=0)
    a.out.write_text(json.dumps(res, indent=1, default=float) + '\n')
    print(json.dumps(res['compute']))


if __name__ == '__main__':
    sys.exit(main())
