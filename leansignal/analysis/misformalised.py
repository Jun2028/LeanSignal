#!/usr/bin/env python3
"""197: does a failed check reveal that the statement is false? Frozen signature extraction and reading.

The design is frozen in experiments/197-misformalisation/PLAN.md before any sample of the
audit-unprovable bank was generated, and this module is frozen with it: it defines the feature
family, the model, the baselines and the reading, and it was written before the outcomes existed.

Population. ProofNet# theorems the audit labels provability-false (`q3=false`, 60 mis-formalised:
31 valid + 29 test) against audited-true theorems the same prover failed at 16 samples (248:
123 valid + 125 test). Every theorem in both classes fails all 16 samples, so difficulty at 16
samples is held fixed; only the shape of the failures can differ.

Signature (no fitting before the reading). From a theorem's 16 verdict rows:
  kind fractions      lean_error, truncated, timeout, cpu_limit, silence, other
  class fractions     the frozen 9-class taxonomy of the FIRST captured error line in each
                      lean_error row's 4,000-character diagnostic tail, plus `other` (a captured
                      error line that classifies as nothing) and `none` (no captured error line)
  mean_errors         mean number of captured `error:` lines per lean_error row (capped at 20)
The taxonomy extends leansignal/studies/e_revision.py's frozen ERROR_CLASSES (a study module, not
importable from analysis) to full-proof diagnostics: `heartbeat_timeout`, `unsolved_goals`,
`unknown_identifier`, `type_mismatch`, `invalid_access`, `tactic_failure`, `parse_error`,
`elaboration`, `no_goals` (the AMENDMENT in freeze.json records that the extension was measured on
the hard-true comparator rows only, before any audit-false sample existed).

Model. L2 logistic regression on standardised features, C chosen by inner 5-fold theorem CV on the
training split only; trained on valid, read once on test. Baselines on the same split: statement
length, TF-IDF, length+TF-IDF, and the textbook prior.

Reading (frozen in PLAN.md): HELPS if the transfer AUROC point is >= 0.70 and its lower 95% bound
> 0.50; NO DETECTABLE SEPARATION if the upper bound < 0.70; INCONCLUSIVE otherwise.

Commands:
  analyse --bank-run R --labels F --valid-run D --test-run D --out F
  self-test
"""
import argparse
import collections
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import time

import numpy as np

from leansignal.analysis import early_abort as ea
from leansignal.analysis import dissociation as ds

KINDS = ('lean_error', 'truncated', 'timeout', 'cpu_limit', 'silence', 'other')
ERROR_CLASSES = (  # extends leansignal/studies/e_revision.py's frozen table to full-proof output
    ('heartbeat_timeout', r'maximum number of heartbeats|timeout at `'),
    ('unsolved_goals', r'unsolved goals'),
    ('unknown_identifier', r'unknown (?:identifier|constant|tactic|namespace|field|declaration)'),
    ('type_mismatch', r'type mismatch|application type mismatch|failed to synthesize|'
                      r'expected .* but|does not match|mod_cast has type|function expected at'),
    ('invalid_access', r'invalid field|invalid projection|invalid constructor|invalid structure|'
                       r'is not a field of structure'),
    ('tactic_failure', r"tactic '[^']*' failed|linarith failed|omega could not|simp failed|"
                       r'norm_num failed|`ring` failed|ring failed|failed to prove|'
                       r'`nlinarith` failed|`polyrith` failed|rfl tactic failed|'
                       r'simp made no progress|simp_all made no progress'),
    ('parse_error', r'unexpected (?:token|end)|syntax error|parser|unexpected syntax|'
                    r'expected token|expected `?\{`? or indented'),
    ('elaboration', r'typeclass instance problem is stuck|ambiguous,? possible interpretations|'
                    r'type class instance expected'),
    ('no_goals', r'no goals to be solved'),
)
CLASSES = tuple(name for name, _ in ERROR_CLASSES) + ('other', 'none')
FEATURES = tuple('kind:' + k for k in KINDS) + tuple('class:' + c for c in CLASSES) + ('mean_errors',)
SAMPLES = 16
ERROR_LINE = re.compile(r'(?m)^(?:/tmp/[^\s:]*/)?Candidate\.lean:\d+:\d+: error: (.*)')
C_GRID = (0.003, 0.01, 0.03, 0.1, 0.3, 1.0)
BOOT = 2000
SEED = 0
BAR = 0.70


def json_default(o):
    """numpy scalars (AUROC points, sums) are not JSON serializable."""
    if hasattr(o, 'item'):
        return o.item()
    raise TypeError('not JSON serializable: %r' % (o,))


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def error_class(text):
    """Frozen class of the first captured error line; `none` when the tail holds no error line."""
    m = ERROR_LINE.search(text or '')
    if m is None:
        return 'none'
    for name, pat in ERROR_CLASSES:
        if re.search(pat, m.group(1)):
            return name
    return 'other'


def error_lines(text):
    return min(len(ERROR_LINE.findall(text or '')), 20)


def signature(rows):
    """The frozen feature vector of one theorem, from its 16 verdict rows."""
    n = len(rows)
    kinds = collections.Counter(r.get('kind', 'other') for r in rows)
    classes = collections.Counter(error_class(r.get('messages', ''))
                                  for r in rows if r.get('kind') == 'lean_error')
    failed = [r for r in rows if r.get('kind') == 'lean_error']
    mean_errors = float(np.mean([error_lines(r.get('messages', '')) for r in failed])) if failed else 0.0
    vec = [kinds.get(k, 0) / n for k in KINDS]
    vec += [classes.get(c, 0) / n for c in CLASSES]
    vec.append(mean_errors)
    return np.asarray(vec, float)


def read_rows(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def theorem_rows(run, split, name):
    return read_rows(Path(run) / 'verify' / split / (name + '.jsonl'))


def texts_from_bank(run):
    """{name: (statement text, prompt chars)} from a bank.json, statement extracted from the prompt."""
    return {t['name']: (ds.statement_text(t['prompt']), len(t['prompt']))
            for t in json.loads((Path(run) / 'bank.json').read_text())['theorems']}


def load_population(args):
    labels = json.loads(Path(args.labels).read_text())
    texts = {}
    for run in (args.bank_run, args.valid_run, args.test_run):
        for name, value in texts_from_bank(run).items():
            texts.setdefault(name, value)
    items = []
    for row in labels['rows']:
        if row['false']:
            if row['conflict']:
                continue                       # excluded from the primary class (PLAN.md)
            run = args.bank_run
        elif row['q3'] == 'true' and row['in_bank'] and row['solved16'] == 0:
            run = args.valid_run if row['split'] == 'valid' else args.test_run
        else:
            continue
        if row['name'] not in texts:
            raise SystemExit('no statement text for ' + row['name'])
        items.append(dict(name=row['name'], split=row['split'], false=bool(row['false']), run=str(run),
                          q4=row['q4'], statement=texts[row['name']][0], prompt_chars=texts[row['name']][1]))
    for it in items:
        rows = theorem_rows(it['run'], it['split'], it['name'])
        if len(rows) != SAMPLES:
            raise SystemExit('%s/%s has %d rows, expected %d' % (it['split'], it['name'], len(rows), SAMPLES))
        if len({r['sample'] for r in rows}) != SAMPLES:
            raise SystemExit('%s/%s has duplicate samples' % (it['split'], it['name']))
        it['x'] = signature(rows)
        it['verified'] = sum(1 for r in rows if r.get('passed') is True)
    return items


def standardise(x, ref):
    mu, sd = ref.mean(0), ref.std(0)
    sd = np.where(sd == 0, 1.0, sd)
    return (x - mu) / sd


def stratified_folds(y, k, seed):
    """(validation index array) per fold, stratified by class, deterministic."""
    rng = np.random.default_rng(seed)
    parts = [np.array_split(rng.permutation(np.where(y == c)[0]), k) for c in (False, True)]
    return [np.sort(np.concatenate([parts[0][i], parts[1][i]])) for i in range(k)]


def fit_predict(x, y, tr, te, seed=1):
    """L2 logistic; C by inner stratified CV AUROC on the training rows only. Returns (test scores, C)."""
    from sklearn.linear_model import LogisticRegression
    xt, yt = x[tr], y[tr]
    best, best_auc = C_GRID[0], -1.0
    for C in C_GRID:
        pred = np.full(len(yt), np.nan)
        for val in stratified_folds(yt, 5, seed):
            fit = np.ones(len(yt), bool)
            fit[val] = False
            m = LogisticRegression(C=C, max_iter=5000).fit(standardise(xt[fit], xt[fit]), yt[fit])
            pred[val] = m.predict_proba(standardise(xt[val], xt[fit]))[:, 1]
        auc = ea.auroc(pred, yt)
        if auc is not None and auc > best_auc:
            best, best_auc = C, auc
    m = LogisticRegression(C=best, max_iter=5000).fit(standardise(xt, xt), yt)
    return m.predict_proba(standardise(x[te], xt))[:, 1], best


def bootstrap_auroc(scores, y, pairs, boot=BOOT, seed=SEED):
    """Point and 95% percentile CI of each score's AUROC, resampling theorems; paired draws for pairs."""
    rng = np.random.default_rng(seed)
    n = len(y)
    draws = [rng.integers(0, n, n) for _ in range(boot)]
    reps = {}
    out = {}
    for name, s in scores.items():
        point = ea.auroc(s, y)
        reps[name] = np.array([ea.auroc(s[i], y[i]) if 0 < y[i].sum() < n else np.nan for i in draws], float)
        out[name] = dict(point=point, low95=float(np.nanpercentile(reps[name], 2.5)),
                         high95=float(np.nanpercentile(reps[name], 97.5)))
    for a, b in pairs:
        if a in reps and b in reps:
            d = reps[a] - reps[b]
            out['%s - %s' % (a, b)] = dict(point=out[a]['point'] - out[b]['point'],
                                           low95=float(np.nanpercentile(d, 2.5)),
                                           high95=float(np.nanpercentile(d, 97.5)))
    return out


def detection_floor(n_pos, n_neg):
    """One-sided 80%-power AUROC detection floor and the null SE (Hanley-McNeil)."""
    se = math.sqrt((n_pos + n_neg + 1) / (12.0 * n_pos * n_neg))
    return 0.5 + (1.645 + 0.842) * se, se


def analyse(args):
    started, cpu0 = time.monotonic(), time.process_time()
    items = load_population(args)
    x = np.vstack([it['x'] for it in items])
    y = np.asarray([it['false'] for it in items], bool)
    tr = np.asarray([it['split'] == 'valid' for it in items])
    te = ~tr
    result = dict(
        verdict=None, bar=BAR,
        population={s: dict(theorems=int((tr if s == 'valid' else te).sum()),
                            false=int(y[tr if s == 'valid' else te].sum()),
                            hard_true=int((~y[tr if s == 'valid' else te]).sum()))
                    for s in ('valid', 'test')},
        audit_contradictions=sorted('%s/%s' % (it['split'], it['name']) for it in items
                                    if it['false'] and it['verified'] > 0),
        n_features=len(FEATURES),
    )
    if result['population']['valid']['false'] < 20 or result['population']['test']['false'] < 20:
        raise SystemExit('population short of the frozen design: %s' % result['population'])
    # primary: train valid, read test
    scores = {}
    scores['signature'], best_c = fit_predict(x, y, tr, te)
    for name, cols in (('kind_only', [FEATURES.index('kind:' + k) for k in KINDS]),
                       ('class_only', [FEATURES.index('class:' + c) for c in CLASSES])):
        scores[name] = fit_predict(x[:, cols], y, tr, te)[0]
    from sklearn.linear_model import LogisticRegression
    length = np.asarray([it['prompt_chars'] for it in items], float)[:, None]
    m = LogisticRegression(max_iter=5000).fit(standardise(length[tr], length[tr]), y[tr])
    scores['text_length'] = m.predict_proba(standardise(length[te], length[tr]))[:, 1]
    docs = [it['statement'] for it in items]
    tf = ds.tfidf_apply(ds.tfidf_fit([docs[i] for i in np.where(tr)[0]]), docs)
    m = LogisticRegression(C=1.0, max_iter=5000).fit(tf[tr], y[tr])
    scores['text_tfidf'] = m.predict_proba(tf[te])[:, 1]
    both = np.hstack([tf, standardise(length, length[tr])])
    m2 = LogisticRegression(C=1.0, max_iter=5000).fit(both[tr], y[tr])
    scores['text_tfidf_length'] = m2.predict_proba(both[te])[:, 1]
    books = np.asarray([it['name'].split('_exercise')[0] for it in items])
    prior = np.full(len(items), np.nan)
    for book in sorted(set(books)):
        fit, val = (books == book) & tr, (books == book) & te
        prior[val] = y[fit].mean() if fit.any() else y[tr].mean()
    scores['textbook'] = prior[te]
    test_scores = {k: np.asarray(v, float) for k, v in scores.items()}
    yt = y[te]
    for k, v in test_scores.items():
        if np.isnan(v).any():                 # a textbook prior unseen in training falls back to the base rate
            v[np.isnan(v)] = y[tr].mean()
            test_scores[k] = v
    result['primary'] = dict(
        split='test', train='valid', rows=int(te.sum()),
        contrasts=bootstrap_auroc(test_scores, yt,
                                  (('signature', 'text_tfidf_length'), ('signature', 'text_length'),
                                   ('signature', 'textbook'), ('signature', 'kind_only'),
                                   ('signature', 'class_only'))),
        C=best_c)
    sig = result['primary']['contrasts']['signature']
    if sig['point'] >= BAR and sig['low95'] > 0.5:
        result['verdict'] = 'HELPS'
    elif sig['high95'] < BAR:
        result['verdict'] = 'NO DETECTABLE SEPARATION'
    else:
        result['verdict'] = 'INCONCLUSIVE'
    result['primary']['detection_floor'], result['primary']['auroc_se'] = detection_floor(
        int(yt.sum()), int((~yt).sum()))
    # secondary: reverse direction, and the honest out-of-fold score pooled and per split
    reverse = fit_predict(x, y, te, tr)[0]
    oof = np.full(len(items), np.nan)
    for val in stratified_folds(y, 5, 2):
        fit = np.ones(len(y), bool)
        fit[val] = False
        oof[val] = fit_predict(x, y, fit, np.isin(np.arange(len(y)), val))[0]
    result['secondary'] = dict(
        reverse=bootstrap_auroc({'signature': reverse}, y[tr], ())['signature'],
        pooled_oof=bootstrap_auroc({'signature': oof}, y, ())['signature'],
        per_split={s: bootstrap_auroc({'signature': oof[te if s == 'test' else tr]},
                                      y[te if s == 'test' else tr], ())['signature']
                   for s in ('valid', 'test')},
    )
    if result['verdict'] == 'HELPS':
        thr = float(np.quantile(scores['signature'][~yt], 0.90))
        result['deployment'] = dict(false_positive_rate=0.10,
                                    true_positive_rate=float((scores['signature'][yt] >= thr).mean()))
    # descriptive signature table per class and split
    groups = collections.defaultdict(list)
    for it in items:
        groups['%s/%s' % (it['split'], 'false' if it['false'] else 'hard_true')].append(it['x'])
    result['signature_table'] = {k: {f: round(float(np.mean([v[i] for v in vs])), 4)
                                     for i, f in enumerate(FEATURES)}
                                 for k, vs in sorted(groups.items())}
    result['inputs'] = dict(
        bank_run=str(args.bank_run), labels=str(args.labels), labels_sha256=sha256_file(args.labels),
        valid_run=str(args.valid_run), test_run=str(args.test_run), module_sha256=sha256_file(__file__),
        bank_sha256=sha256_file(Path(args.bank_run) / 'bank.json'))
    result['compute'] = dict(host=os.uname().nodename, wall_seconds=round(time.monotonic() - started, 1),
                             cpu_seconds_main=round(time.process_time() - cpu0, 1),
                             peak_rss_mb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
                             gpu_seconds=0, lean_processes=0, api_calls=0)
    Path(args.out).write_text(json.dumps(result, indent=1, sort_keys=True, default=json_default) + '\n')
    print(json.dumps(dict(verdict=result['verdict'],
                          signature=result['primary']['contrasts']['signature'],
                          tfidf_length=result['primary']['contrasts']['text_tfidf_length'],
                          floor=result['primary']['detection_floor']), indent=1))
    return result


def self_test():
    assert CLASSES == ('heartbeat_timeout', 'unsolved_goals', 'unknown_identifier', 'type_mismatch',
                       'invalid_access', 'tactic_failure', 'parse_error', 'elaboration', 'no_goals',
                       'other', 'none'), CLASSES
    t = ('/tmp/ls-verify-x/Candidate.lean:12:12: error: unsolved goals\nA : Prop\n'
         '/tmp/ls-verify-x/Candidate.lean:13:4: error: type mismatch')
    assert error_class(t) == 'unsolved_goals' and error_lines(t) == 2
    assert error_class('no Candidate.lean line here') == 'none'
    assert error_class('Candidate.lean:1:1: error: weird thing') == 'other'
    assert error_class("Candidate.lean:1:1: error: tactic 'introN' failed, insufficient binders") == 'tactic_failure'
    assert error_class("Candidate.lean:1:1: error: invalid field 'card'") == 'invalid_access'
    assert error_class('Candidate.lean:1:1: error: typeclass instance problem is stuck') == 'elaboration'
    assert error_class("Candidate.lean:1:1: error: expected token") == 'parse_error'
    rows = [dict(sample=i, kind='lean_error', passed=False, messages=t) for i in range(15)] + \
           [dict(sample=15, kind='truncated', passed=False)]
    vec = signature(rows)
    assert len(vec) == len(FEATURES)
    assert abs(vec[FEATURES.index('kind:lean_error')] - 15 / 16) < 1e-9
    assert abs(vec[FEATURES.index('class:unsolved_goals')] - 15 / 16) < 1e-9
    assert abs(vec[-1] - 2.0) < 1e-9
    floor, se = detection_floor(29, 125)
    assert 0.60 < floor < 0.70 and se > 0.04, (floor, se)
    rng = np.random.default_rng(0)
    yb = np.asarray([False] * 125 + [True] * 29)
    good = np.where(yb, rng.normal(1.0, 1.0, len(yb)), rng.normal(0.0, 1.0, len(yb)))
    boot = bootstrap_auroc({'a': good, 'b': rng.normal(0, 1, len(yb))}, yb, (('a', 'b'),))
    assert 0.6 < boot['a']['point'] < 0.9 and boot['a - b']['low95'] > 0, boot
    assert len(stratified_folds(yb, 5, 1)) == 5
    print('misformalised self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['analyse', 'self-test'])
    p.add_argument('--bank-run', type=Path)
    p.add_argument('--labels', type=Path)
    p.add_argument('--valid-run', type=Path)
    p.add_argument('--test-run', type=Path)
    p.add_argument('--out', type=Path)
    a = p.parse_args()
    if a.phase == 'self-test':
        self_test()
    else:
        analyse(a)


if __name__ == '__main__':
    main()
