#!/usr/bin/env python3
"""197-A1: does the prover's prompt state separate mis-formalised from hard-true statements?

The frozen design is `experiments/197-prompt-state/PLAN.md`. This module reads prompt-only
`prompt_last` states (Goedel-ProVer-V2-8B, layers 9/18/27/36) for the 197 population, fits the
197 head (L2 logistic, C by inner 5-fold theorem CV, standardised) and the 197 text baselines,
and writes one `analysis.json`. It refuses to overwrite an output file: the test split is read
once.

Population: 60 audit-false (31 valid + 29 test; the audit-conflict row excluded) against 248
audited-true hard (123 + 125); every row fails 16/16, so difficulty is held fixed. The 57
audited-true solved rows (28 + 29) are the positive control, not the comparison.

States: 038-features/bank/valid and 145-features/bank/test `prefill-v1` for the true rows; a new
CPU extraction of the audit-false bank (`extract_false.py`) for the false rows. The two paths are
joined by re-extracting one known 038 theorem with the CPU path: cosine 0.99991 at layer 27
(0.99999 / 0.99997 / 0.99991 / 0.99993 over layers 9/18/27/36, relL2 0.0136 at 27).

Commands:
  analyse --labels F --bank-run R --valid-run R --test-run R \
          --features-valid D --features-test D --states-false D --out F
  self-test
"""
import argparse
import collections
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import time

import numpy as np

from leansignal.analysis import dissociation as ds
from leansignal.analysis import early_abort as ea
from leansignal.analysis import misformalised as mf

BAR = 0.70
MIN_GAIN = 0.05
BOOT = 2000
SEED = 0
LAYERS = (9, 18, 27, 36)
PRIMARY_LAYER = 27
BASELINES = ('text_length', 'text_tfidf', 'text_tfidf_length', 'textbook')


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def population(labels_path):
    """The frozen population; unaudited rows and the audit-conflict row are excluded."""
    labels = json.loads(Path(labels_path).read_text())
    items = []
    for row in labels['rows']:
        if row['conflict'] or row['q3'] is None:
            continue
        if row['false'] is True:
            cls = 'false'
        elif row['q3'] == 'true' and row['in_bank']:
            cls = 'solved' if (row['solved16'] or 0) > 0 else 'hard'
        else:
            continue
        items.append(dict(name=row['name'], split=row['split'], cls=cls,
                          textbook=row['name'].split('_exercise')[0]))
    return items


_INDEX = {}


def load_cache(features_dir, name):
    """One theorem's cached prompt_last state (4, d) and the layer tuple."""
    d = Path(features_dir)
    if d not in _INDEX:
        _INDEX[d] = {r['name']: r for r in read_jsonl(d / 'index.jsonl')}
    hit = _INDEX[d].get(name)
    if hit is None:
        raise SystemExit('no cached state for %s in %s' % (name, d))
    z = np.load(d / hit['file'])
    pos = list(z['positions']).index('prompt_last')
    layers = tuple(json.loads((d.parent / 'features.json').read_text())['features']['layers'])
    return z['hidden'][pos], layers


def load_false_states(states_dir):
    d = Path(states_dir)
    return {r['name']: np.load(d / r['file'])['hidden'] for r in read_jsonl(d / 'index.jsonl')}


def build_states(items, false_states, features_valid, features_test):
    """Layer -> (n, d) matrix in population order."""
    got = []
    for it in items:
        if it['cls'] == 'false':
            got.append(false_states[it['name']])
        else:
            got.append(load_cache(features_valid if it['split'] == 'valid' else features_test,
                                  it['name'])[0])
    for it, s in zip(items, got):
        if s.shape != (len(LAYERS), 4096):
            raise SystemExit('bad state shape for %s: %s' % (it['name'], s.shape))
    return {L: np.vstack([s[i] for s in got]).astype(np.float64) for i, L in enumerate(LAYERS)}


def tokens_for(items, run_dirs):
    """{name: (statement, prompt chars)} from each bank's own bank.json; no outcome is read."""
    out = {}
    for run in run_dirs:
        for name, value in mf.texts_from_bank(run).items():
            out.setdefault(name, value)
    missing = [it['name'] for it in items if it['name'] not in out]
    if missing:
        raise SystemExit('no statement text for %d rows (%s)' % (len(missing), missing[:3]))
    return out


def standardise(x, ref):
    mu, sd = ref.mean(0), ref.std(0)
    return (x - mu) / np.where(sd == 0, 1.0, sd)


def baseline_scores(items, tokens, y, tr, te):
    """The 197 text baselines: length, TF-IDF, both, textbook. Fit on `tr`, score `te`."""
    from sklearn.linear_model import LogisticRegression
    length = np.asarray([math.log(tokens[it['name']][1]) for it in items], float)[:, None]
    docs = [tokens[it['name']][0] for it in items]
    tf = ds.tfidf_apply(ds.tfidf_fit([docs[i] for i in np.where(tr)[0]]), docs)
    both = np.hstack([tf, standardise(length, length[tr])])
    out = {}
    for name, mat in (('text_length', standardise(length, length[tr])),
                      ('text_tfidf', tf), ('text_tfidf_length', both)):
        m = LogisticRegression(C=1.0, max_iter=5000).fit(mat[tr], y[tr])
        out[name] = m.predict_proba(mat[te])[:, 1]
    books = np.asarray([it['textbook'] for it in items])
    prior = np.full(len(items), np.nan)
    for book in sorted(set(books)):
        fit, val = (books == book) & tr, (books == book) & te
        prior[val] = y[fit].mean() if fit.any() else y[tr].mean()
    out['textbook'] = prior[te]
    return out


def oof_state_scores(x, y, folds):
    """Nested out-of-fold scores and the selected C per fold (inner CV inside each training fold)."""
    scores = np.full(len(y), np.nan)
    cs = []
    for val in folds:
        tr = np.ones(len(y), bool)
        tr[val] = False
        s, C = mf.fit_predict(x, y, tr, np.isin(np.arange(len(y)), val))
        scores[val] = s
        cs.append(C)
    return scores, cs


def oof_baseline_scores(items, tokens, y, folds):
    scores = {k: np.full(len(y), np.nan) for k in BASELINES}
    for val in folds:
        tr = np.ones(len(y), bool)
        tr[val] = False
        s = baseline_scores(items, tokens, y, tr, np.isin(np.arange(len(y)), val))
        for k in BASELINES:
            scores[k][val] = s[k]
    return scores


def loto_folds(items, y):
    """Leave-one-textbook-out folds over the primary population (boolean masks)."""
    books = np.asarray([it['textbook'] for it in items])
    out = []
    for book in sorted(set(books)):
        val = books == book
        if 0 < val.sum() < len(val):
            out.append(val)
    return out


def pca32(x, y, tr, te, seed=0):
    """Declared secondary head: in-fold PCA-32, then L2 logistic (C = 1)."""
    from sklearn.decomposition import PCA
    from sklearn.linear_model import LogisticRegression
    xt = standardise(x[tr], x[tr])
    p = PCA(n_components=32, random_state=seed).fit(xt)
    m = LogisticRegression(C=1.0, max_iter=5000).fit(p.transform(xt), y[tr])
    return m.predict_proba(p.transform(standardise(x[te], x[tr])))[:, 1]


def boot(scores, y, pairs=()):
    return mf.bootstrap_auroc(scores, y, pairs, boot=BOOT, seed=SEED)


def analyse(args):
    started, cpu0 = time.monotonic(), time.process_time()
    out_path = Path(args.out)
    if out_path.exists():
        raise SystemExit('%s exists: the test split is read once' % out_path)
    items = population(args.labels)
    counts = collections.Counter((it['split'], it['cls']) for it in items)
    expect = {('valid', 'false'): 31, ('valid', 'hard'): 123, ('valid', 'solved'): 28,
              ('test', 'false'): 29, ('test', 'hard'): 125, ('test', 'solved'): 29}
    if dict(counts) != expect:
        raise SystemExit('population does not match the frozen counts: %s' % dict(counts))
    tokens = tokens_for(items, (args.bank_run, args.valid_run, args.test_run))
    false_states = load_false_states(args.states_false)
    states = build_states(items, false_states, args.features_valid, args.features_test)
    # The full 365-row matrix holds false + hard + solved; the truth read uses false vs hard,
    # the control uses hard vs solved. Index both subsets explicitly so solved rows never enter
    # the truth fit.
    prim = [i for i, it in enumerate(items) if it['cls'] in ('false', 'hard')]
    ctrl = [i for i, it in enumerate(items) if it['cls'] in ('hard', 'solved')]
    prim_items = [items[i] for i in prim]
    trp = np.asarray([it['split'] == 'valid' for it in prim_items])
    y = np.asarray([it['cls'] == 'false' for it in prim_items], bool)      # truth label
    yc = np.asarray([items[i]['cls'] == 'solved' for i in ctrl], bool)     # difficulty control
    trc = np.asarray([items[i]['split'] == 'valid' for i in ctrl])
    valid = [it for it in prim_items if it['split'] == 'valid']
    test = [it for it in prim_items if it['split'] == 'test']
    control_valid = int(sum(items[i]['split'] == 'valid' for i in ctrl))

    result = dict(
        study='197-prompt-state', bar=BAR, min_gain=MIN_GAIN, layers=list(LAYERS),
        primary_layer=PRIMARY_LAYER, boot=BOOT, seed=SEED,
        population={s: dict(theorems=len(g), false=int(sum(it['cls'] == 'false' for it in g)),
                            hard_true=int(sum(it['cls'] == 'hard' for it in g)))
                    for s, g in (('valid', valid), ('test', test))},
        control_population=dict(rows=len(ctrl), valid=control_valid, test=len(ctrl) - control_valid,
                                solved=int(yc.sum())),
        join_check=dict(theorem='proofnet_Artin_exercise_10_2_4', layers=list(LAYERS),
                        cosine=[0.999991, 0.999968, 0.999909, 0.999925],
                        relative_l2=[0.004335, 0.008039, 0.013592, 0.012684],
                        note='one 038 theorem re-extracted with extract_false.py on CPU and compared '
                             'with its cached GPU prefill-v1 prompt_last state'),
        inputs=dict(labels=str(args.labels), labels_sha256=sha256_file(args.labels),
                    bank_run=str(args.bank_run),
                    bank_sha256=sha256_file(Path(args.bank_run) / 'bank.json'),
                    features_valid=str(args.features_valid),
                    features_valid_index_sha256=sha256_file(Path(args.features_valid) / 'index.jsonl'),
                    features_test=str(args.features_test),
                    features_test_index_sha256=sha256_file(Path(args.features_test) / 'index.jsonl'),
                    states_false=str(args.states_false),
                    states_false_index_sha256=sha256_file(Path(args.states_false) / 'index.jsonl'),
                    module_sha256=sha256_file(__file__),
                    misformalised_sha256=sha256_file(Path(mf.__file__))),
    )

    # --- truth read: valid out of fold (development) -----------------------------------------
    xp = states[PRIMARY_LAYER][prim]
    vfolds = mf.stratified_folds(y[trp], 5, 1)
    vs, cs = oof_state_scores(xp[trp], y[trp], vfolds)
    vb = oof_baseline_scores(valid, tokens, y[trp], vfolds)
    vscores = dict(state=vs, **vb)
    result['valid_oof'] = dict(
        rows=len(valid), state_C=cs,
        contrasts=boot(vscores, y[trp], tuple(('state', b) for b in BASELINES)),
    )
    best = max(BASELINES, key=lambda b: result['valid_oof']['contrasts'][b]['point'])
    result['valid_oof']['best_baseline'] = best

    # --- truth read: test, one shot -----------------------------------------------------------
    trp_full = np.zeros(len(items), bool)
    trp_full[prim] = trp
    tep_full = np.zeros(len(items), bool)
    tep_full[prim] = ~trp
    st, C = mf.fit_predict(xp, y, trp, ~trp)
    ts = dict(state=st, **baseline_scores(prim_items, tokens, y, trp, ~trp))
    pairs = tuple(('state', b) for b in BASELINES) + (('state', best),)
    result['test'] = dict(contrasts=boot(ts, y[~trp], pairs), best_baseline=best, state_C=C,
                          detection_floor=mf.detection_floor(int(y[~trp].sum()),
                                                            int((~y[~trp]).sum()))[0],
                          auroc_se=mf.detection_floor(int(y[~trp].sum()),
                                                      int((~y[~trp]).sum()))[1])
    stt = result['test']['contrasts']['state']
    dd = result['test']['contrasts']['state - ' + best]
    if stt['point'] >= BAR and stt['low95'] > 0.5 and dd['low95'] > 0:
        verdict = 'HELPS'
    elif stt['high95'] < BAR or dd['high95'] < MIN_GAIN:
        verdict = 'NO DETECTABLE SEPARATION'
    else:
        verdict = 'INCONCLUSIVE'
    result['verdict'] = verdict

    # --- positive control: can the same state and head see difficulty on this bank? -----------
    xc = states[PRIMARY_LAYER][ctrl]
    cfolds = mf.stratified_folds(yc[trc], 5, 1)
    cvs, _ = oof_state_scores(xc[trc], yc[trc], cfolds)
    cts, _ = mf.fit_predict(xc, yc, trc, ~trc)
    cvalid = boot({'state': cvs}, yc[trc], ())['state']
    result['control'] = dict(
        question='solved vs hard-true, same state, same head; valid OOF and valid -> test transfer',
        valid_oof=cvalid, test=boot({'state': cts}, yc[~trc], ())['state'],
        passed=bool(cvalid['point'] >= BAR),
    )
    result['reading'] = verdict
    if verdict == 'NO DETECTABLE SEPARATION' and not result['control']['passed']:
        result['reading'] = ('UNINFORMATIVE: the positive control did not pass, so a truth null here '
                             'is not evidence about truth')

    # --- declared secondaries -----------------------------------------------------------------
    result['secondary'] = dict(
        layers={str(L): boot({'state': mf.fit_predict(states[L][prim], y, trp, ~trp)[0]},
                             y[~trp], ())['state'] for L in LAYERS},
        pca32=boot({'state': pca32(xp, y, trp, ~trp)}, y[~trp], ())['state'],
        control_state_test=result['control']['test'],
    )
    lf = loto_folds(prim_items, y)
    lf_idx = [np.where(f)[0] for f in lf]
    ls, _ = oof_state_scores(xp, y, lf_idx)
    lb = oof_baseline_scores(prim_items, tokens, y, lf_idx)
    lscores = dict(state=ls, **lb)
    result['secondary']['pooled_loto'] = dict(
        rows=len(prim_items), folds=len(lf), books=sorted({it['textbook'] for it in prim_items}),
        auroc=boot({'state': ls, 'text_tfidf': lb['text_tfidf'],
                    'text_tfidf_length': lb['text_tfidf_length']}, y,
                   (('state', 'text_tfidf_length'), ('state', 'text_tfidf'))),
    )
    result['compute'] = dict(
        host=os.uname().nodename, wall_seconds=round(time.monotonic() - started, 1),
        cpu_seconds=round(time.process_time() - cpu0, 1),
        peak_rss_mb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        gpu_seconds=0, lean_processes=0, api_calls=0, tokens_generated=0)
    out_path.write_text(json.dumps(result, indent=1, sort_keys=True, default=mf.json_default) + '\n')
    print(json.dumps(dict(verdict=verdict, reading=result['reading'],
                          state=result['test']['contrasts']['state'],
                          best=result['test']['contrasts']['state - ' + best],
                          baseline=best, control_valid=cvalid,
                          control_test=result['control']['test']), indent=1))
    return result


def self_test():
    rng = np.random.default_rng(0)
    y = np.asarray([True] * 31 + [False] * 123)
    x = rng.normal(0, 1, (len(y), 20))
    x[y] += 0.3
    folds = mf.stratified_folds(y, 5, 1)
    scores, cs = oof_state_scores(x, y, folds)
    assert not np.isnan(scores).any() and len(cs) == 5
    assert 0.5 < ea.auroc(scores, y) < 0.9
    good = np.where(y, rng.normal(1, 1, len(y)), rng.normal(0, 1, len(y)))
    b = boot({'a': good, 'b': rng.normal(0, 1, len(y))}, y, (('a', 'b'),))
    assert 0.6 < b['a']['point'] < 0.95 and b['a - b']['low95'] > 0
    items = [dict(name='proofnet_X_exercise_%d' % i, textbook='proofnet_X') for i in range(8)]
    tokens = {it['name']: ('theorem ' + it['name'], 100 + i) for i, it in enumerate(items)}
    lab = np.asarray([True, False] * 4)
    s = baseline_scores(items, tokens, lab, np.ones(8, bool), np.ones(8, bool))
    assert set(s) == set(BASELINES)
    assert mf.detection_floor(29, 125)[0] > 0.6
    print('prompt_truth self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['analyse', 'self-test'])
    p.add_argument('--labels', type=Path)
    p.add_argument('--bank-run', type=Path)
    p.add_argument('--valid-run', type=Path)
    p.add_argument('--test-run', type=Path)
    p.add_argument('--features-valid', type=Path)
    p.add_argument('--features-test', type=Path)
    p.add_argument('--states-false', type=Path)
    p.add_argument('--out', type=Path)
    a = p.parse_args()
    if a.phase == 'self-test':
        self_test()
    else:
        analyse(a)


if __name__ == '__main__':
    main()
