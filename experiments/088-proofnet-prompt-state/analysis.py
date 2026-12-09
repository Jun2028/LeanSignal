#!/usr/bin/env python3
"""088 (exploratory): why the prompt state separates never-solved theorems less well on ProofNet# valid.

  python3 analysis.py --mf-run R1 --mf-features F1 --mf-statement 053/statement.json \
      --pn-run R2 --pn-features F2 --encoder E --out result.json

Q1  053's statement comparison refit on ProofNet# valid (dissociation.run_statement unchanged), the
    H:pca minus STE:cv margin under 6 fold assignments, and a textbook-source sensitivity.
Q2  053's out-of-fold miniF2F-valid scores on subsets at ProofNet#'s class balance and difficulty.
Q3  prompt-state and STE:cv fits transferred between banks (dissociation_test's fit-on-train forms),
    paired against the in-bank out-of-fold scores.
Valid splits only. Needs numpy, scikit-learn, torch and transformers.
"""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time

for _var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '4')

import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import early_abort as ea  # noqa: E402
import dissociation as ds  # noqa: E402
import dissociation_test as dt  # noqa: E402

K = 16
BOOT = 2000
DRAWS = 2000
SEED = 0
FOLD_PREFIXES = ('',) + tuple('foldseed%d:' % j for j in range(1, 6))


# ------------------------------------------------------------------ helpers
def auc(score, never):
    return ea.auroc(score, ~never)


def boot(scores, never, diffs, boot=BOOT, seed=SEED):
    """Point and 95% theorem bootstrap of never-vs-solvable AUROC per score and for each (a, b) difference."""
    rng = np.random.default_rng(seed)
    n = len(never)
    idx = [rng.integers(0, n, n) for _ in range(boot)]
    pts = {k: auc(v, never) for k, v in scores.items()}
    reps = {k: np.array([auc(v[i], never[i]) if 0 < never[i].sum() < n else np.nan for i in idx], float)
            for k, v in scores.items()}

    def iv(point, r):
        return dict(point=point, low95=float(np.nanpercentile(r, 2.5)), high95=float(np.nanpercentile(r, 97.5)))
    out = {k: iv(pts[k], reps[k]) for k in scores}
    for a, b in diffs:
        out['%s - %s' % (a, b)] = iv(pts[a] - pts[b], reps[a] - reps[b])
    return out


def book(name):
    return name.split('_')[1] if name.startswith('proofnet_') else 'other'


def load(run, feats, encoder, family=None):
    theorems, rep = ea.load_bank(run, 'valid', K, keep_tokens=True, family=family)
    bank = json.loads((run / 'bank.json').read_text())
    prompts = {t['name']: t['prompt'] for t in bank['theorems'] if t['split'] == 'valid'}
    names = [t.name for t in theorems]
    texts = [ds.statement_text(prompts[n]) for n in names]
    hidden, frep = ds.load_prompt_hidden(theorems, feats)
    emb, truncated = ds.encode(texts, encoder)
    s = np.array([t.solved_samples for t in theorems])
    return dict(theorems=theorems, names=names, texts=texts, toks=[ds.lean_tokens(x) for x in texts], hidden=hidden,
                emb=emb, s=s, chars=np.array([t.prompt_chars for t in theorems], float),
                report=dict(bank_input_sha256=rep['input_sha256'], theorems=len(names), features=frep,
                            encoder_truncated=int(truncated)))


def oof(b, prefix, S=None):
    """H:pca and STE:cv out of fold under the fold assignment named by prefix ('' = 053's)."""
    names, toks = b['names'], b['toks']
    rate, never = b['s'] / K, b['s'] == 0
    S = ds.statement_features(names, b['chars']) if S is None else S
    folds = np.array([ea.fold_of(prefix + n, ds.FOLDS) for n in names])
    inner = np.array([ea.fold_of(prefix + 'inner:' + n, ds.FOLDS) for n in names])

    def tfidf_block(tr):
        return ('tfidf', ds.tfidf_apply(ds.tfidf_fit([toks[i] for i in np.flatnonzero(tr)]), toks))
    h, _ = ds.oof_scores(lambda tr: [('dense', b['hidden'])], rate, never, folds, inner, 'pca')
    ste, cs = ds.oof_scores(lambda tr: [('dense', S), tfidf_block(tr), ('dense', b['emb'])], rate, never, folds,
                            inner, 'cv')
    return h, ste, cs


# ------------------------------------------------------------------ Q1
def q1(pn):
    never = pn['s'] == 0
    res, scores = ds.run_statement(pn['names'], pn['texts'], pn['s'], K, pn['hidden'], pn['emb'], pn['chars'], BOOT)
    folds = {}
    for pre in FOLD_PREFIXES:
        h, ste, cs = (scores['H:pca'], scores['STE:cv'], None) if pre == '' else oof(pn, pre)
        folds[pre or '053'] = dict(chosen_C=cs, **boot({'H:pca': h, 'STE:cv': ste}, never, [('H:pca', 'STE:cv')]))
    books = sorted({book(n) for n in pn['names']})
    S2 = np.column_stack([np.log(np.maximum(pn['chars'], 1))] +
                         [np.array([float(book(n) == x) for n in pn['names']]) for x in books])
    _, ste_b, cs_b = oof(pn, '', S=S2)
    srcS, _ = ds.oof_scores(lambda tr: [('dense', S2)], pn['s'] / K, never,
                            np.array([ea.fold_of(n, ds.FOLDS) for n in pn['names']]),
                            np.array([ea.fold_of('inner:' + n, ds.FOLDS) for n in pn['names']]), 'cv')
    sens = boot({'H:pca': scores['H:pca'], "S'TE:cv": ste_b, "S':cv": srcS}, never,
                [('H:pca', "S'TE:cv"), ('H:pca', "S':cv")])
    rule = [v['H:pca - STE:cv']['low95'] > 0 for v in folds.values()]
    decision = dict(lower_above_zero_053=bool(rule[0]), lower_above_zero_count=int(sum(rule)),
                    recommend_proofnet_test=bool(rule[0] and sum(rule) >= 5),
                    rule='95% lower bound of H:pca - STE:cv > 0 under 053 folds and under >= 5 of 6 assignments')
    books_tab = {x: dict(n=int(sum(book(n) == x for n in pn['names'])),
                         solvable=int(sum((book(n) == x) and si > 0 for n, si in zip(pn['names'], pn['s']))))
                 for x in books}
    return dict(statement=res, fold_assignments=folds, textbook_sensitivity=dict(metrics=sens, chosen_C=cs_b),
                books=books_tab, decision=decision), scores


# ------------------------------------------------------------------ Q2
def q2(mf, st, pn_s):
    names = mf['names']
    h = np.array([st['oof_scores']['H:pca'][n] for n in names])
    ste = np.array([st['oof_scores']['STE:cv'][n] for n in names])
    s = mf['s']
    never_i, solv_i = np.flatnonzero(s == 0), np.flatnonzero(s > 0)
    target = pn_s[pn_s > 0]
    n_bal = int(round(len(never_i) * (pn_s > 0).sum() / (pn_s == 0).sum()))
    rng = np.random.default_rng(SEED)
    by_count = {c: solv_i[s[solv_i] == c] for c in range(1, K + 1)}

    def matched(m):
        out = []
        for c in rng.choice(target, m, replace=True):
            avail = [x for x in range(1, K + 1) if len(by_count[x])]
            near = min(avail, key=lambda x: (abs(x - c), x))
            out.append(rng.choice(by_count[near]))
        return np.array(out)
    designs = {'a_balance': lambda: rng.choice(solv_i, n_bal, replace=False),
               'b_balance_difficulty': lambda: matched(n_bal),
               'c_difficulty': lambda: matched(len(never_i))}
    out = dict(n_never=int(len(never_i)), n_solvable_balanced=n_bal,
               full=dict(H=auc(h, s == 0), STE=auc(ste, s == 0)),
               proofnet_solvable_pass_counts=sorted(map(int, target)),
               minif2f_solvable_pass_counts={str(c): int(len(v)) for c, v in by_count.items()})
    for k, draw in designs.items():
        rows = []
        for _ in range(DRAWS):
            idx = np.r_[never_i, draw()]
            nv = s[idx] == 0
            a, b = auc(h[idx], nv), auc(ste[idx], nv)
            rows.append((a, b, a - b))
        r = np.array(rows)
        out[k] = {m: dict(mean=float(r[:, j].mean()), p2_5=float(np.percentile(r[:, j], 2.5)),
                          p97_5=float(np.percentile(r[:, j], 97.5)))
                  for j, m in enumerate(('H:pca', 'STE:cv', 'H:pca - STE:cv'))}
    hb = out['b_balance_difficulty']['H:pca']['mean']
    out['reading'] = ('H2 accounts for most of the drop' if hb <= 0.80 else
                      'H2 does not account for the drop' if hb >= 0.90 else 'H2 accounts for part of the drop')
    return out


# ------------------------------------------------------------------ Q3
def transfer(tr, ev, st_inputs):
    rate = tr['s'] / K
    hm = dt.rate_model(tr['hidden'], rate, pca=True)
    ste, info = dt.ste_fit_apply(tr['theorems'], ev['theorems'], st_inputs)
    return hm(ev['hidden']), np.asarray(ste), info


def q3(mf, pn, st, pn_scores):
    st_inputs = {n: (tk, e) for b in (mf, pn) for n, tk, e in zip(b['names'], b['toks'], b['emb'])}
    out = {}
    h_t, ste_t, info = transfer(mf, pn, st_inputs)
    never = pn['s'] == 0
    out['minif2f_to_proofnet'] = dict(ste_fit=info, **boot(
        {'H:transfer': h_t, 'STE:transfer': ste_t, 'H:in-bank': pn_scores['H:pca'], 'STE:in-bank': pn_scores['STE:cv']},
        never, [('H:transfer', 'H:in-bank'), ('STE:transfer', 'STE:in-bank'), ('H:transfer', 'STE:transfer'),
                ('H:transfer', 'STE:in-bank')]))
    h_r, ste_r, info_r = transfer(pn, mf, st_inputs)
    never = mf['s'] == 0
    hin = np.array([st['oof_scores']['H:pca'][n] for n in mf['names']])
    stin = np.array([st['oof_scores']['STE:cv'][n] for n in mf['names']])
    out['proofnet_to_minif2f'] = dict(ste_fit=info_r, **boot(
        {'H:transfer': h_r, 'STE:transfer': ste_r, 'H:in-bank': hin, 'STE:in-bank': stin},
        never, [('H:transfer', 'H:in-bank'), ('STE:transfer', 'STE:in-bank'), ('H:transfer', 'STE:transfer')]))
    sp = {k: ds.spearman(v, pn['s'] / K) for k, v in (('H:transfer', h_t), ('H:in-bank', pn_scores['H:pca']))}
    out['minif2f_to_proofnet']['spearman_pass_rate'] = sp
    return out, dict(H_transfer_proofnet=dict(zip(pn['names'], map(float, h_t))),
                     STE_transfer_proofnet=dict(zip(pn['names'], map(float, ste_t))))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for a in ('mf-run', 'mf-features', 'mf-statement', 'pn-run', 'pn-features', 'encoder', 'out'):
        ap.add_argument('--' + a, type=Path, required=True)
    a = ap.parse_args()
    started, cpu0 = time.monotonic(), time.process_time()
    enc = {f.name: ea.sha_file(f) for f in sorted(a.encoder.iterdir()) if f.is_file()}
    if enc != dt.ENCODER_SHA256:
        raise SystemExit('Encoder files differ from B3')
    st = json.loads(a.mf_statement.read_text())
    mf = load(a.mf_run, a.mf_features, a.encoder)
    if mf['report']['bank_input_sha256'] != st['bank']['input_sha256']:
        raise SystemExit('miniF2F-valid bank hashes differ from 053')
    pn = load(a.pn_run, a.pn_features, a.encoder, family='proofnet')
    r1, pn_scores = q1(pn)
    r3, tscores = q3(mf, pn, st, pn_scores)
    res = dict(script='experiments/088-proofnet-prompt-state/analysis.py', split='valid',
               minif2f=mf['report'], proofnet=pn['report'], mf_statement_sha256=ea.sha_file(a.mf_statement),
               encoder_files_sha256=enc, counts=dict(proofnet_never=int((pn['s'] == 0).sum()),
                                                     proofnet_solvable=int((pn['s'] > 0).sum())),
               q1=r1, q2=q2(mf, st, pn['s']), q3=r3,
               scores=dict(proofnet_oof={k: dict(zip(pn['names'], map(float, v))) for k, v in pn_scores.items()},
                           **tscores))
    import sklearn
    res['versions'] = dict(numpy=np.__version__, sklearn=sklearn.__version__)
    res['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                          cpu_seconds=time.process_time() - cpu0,
                          peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                          gpu_seconds=0, api_calls=0, lean_processes=0, tokens_generated=0)
    a.out.write_text(json.dumps(res, default=float) + '\n')
    print(json.dumps(res['compute']))


if __name__ == '__main__':
    sys.exit(main())
