"""386o sensitivity: regress the shift gap on both confounds at once, no selection cliff.

Companion to `read.py`'s 2x2 partition. The both-matched cell keeps only
tens of pairs per bank and cannot resolve a <=15% excess; this script uses
ALL pairs. Per bank x class it regresses each pair's shift gap (and, as
positive controls, the entropy and mass_above gaps) on the mean line
log-probability gap and the line token count difference jointly (OLS,
theorem-clustered bootstrap, same convention as the controls). The
intercept is the predicted gap at equal token surprise and equal line
length; dividing by the mean plant shift gives the controlled ratio of
means. Linearity is an assumption, stated in the record, and this is a
descriptive sensitivity, not a verdict.

Commands:
  analyse [--pairs P] [--table T] [--out O]
  self-test
"""
import argparse
import collections
import json
import sys
from pathlib import Path

import numpy as np

RECORD = Path(__file__).resolve().parent
sys.path.insert(0, str(RECORD))
sys.path.insert(0, str(RECORD.parents[1]))
import read as R  # noqa: E402
from leansignal.analysis import failure_map as FM  # noqa: E402
from leansignal.analysis import failure_class_gap as CG  # noqa: E402

BOOT = 2000
SEED = 386


def design(pairs):
    X = np.array([[1.0, p['dlp'], p['dlen']] for p in pairs], float)
    out = {}
    for layer in (4,):
        out['hs_l%d' % layer] = np.array([p['dh'][layer] for p in pairs], float)
    for sig in ('entropy', 'mass_above'):
        out[sig] = np.array([p['d'][sig] for p in pairs], float)
    pshift = np.mean([p['ph'][4] for p in pairs])
    return X, out, float(pshift)


def fit(X, y):
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    return coef


def cluster_idx(pairs):
    by = collections.defaultdict(list)
    for i, p in enumerate(pairs):
        by[(p['bank'], p['name'])].append(i)
    return [np.asarray(by[k], int) for k in sorted(by)]


def run_cell(pairs):
    X, ys, pshift = design(pairs)
    by = cluster_idx(pairs)
    rng = np.random.default_rng(SEED)
    res = {'n_pairs': len(pairs), 'n_theorems': len(by),
           'mean_plant_shift_l4': pshift, 'fits': {}}
    for name, y in ys.items():
        coef = fit(X, y)
        idxs = [np.concatenate([by[k] for k in rng.integers(0, len(by), len(by))])
                for _ in range(BOOT)]
        reps = np.array([fit(X[i], y[i]) for i in idxs])
        res['fits'][name] = {
            'coef_intercept_dlp_dlen': [float(c) for c in coef],
            'intercept_ci': [float(np.percentile(reps[:, 0], 2.5)),
                             float(np.percentile(reps[:, 0], 97.5))],
            'mean_gap': float(y.mean()),
            'controlled_ratio': float(1.0 + coef[0] / pshift) if name.startswith('hs_') else None,
        }
    return res


def analyse(args):
    spec = json.loads(Path(args.pairs).read_text())
    if spec.get('pairs_sha256') != R.MAP_DIGEST or FM.pairs_digest(spec) != R.MAP_DIGEST:
        raise SystemExit('pairs do not match the frozen 386 map digest')
    meta = json.loads((R.MAP / 'map.json').read_text())
    if R.sha256(args.table) != meta['provenance']['table_sha256']:
        raise SystemExit('table sha256 mismatch')
    _, printed = CG.read_classes(spec)
    tok, length, shift, _ = R.read_table(args.table)
    pairs, missing = R.build_pairs(spec, tok, length, shift, printed)
    out = dict(status='post-hoc descriptive sensitivity to the 2x2 in read.py; linearity '
                      'assumed, no threshold, bar or verdict',
               provenance=dict(pairs_sha256=spec['pairs_sha256'],
                               table=dict(path=str(args.table), sha256=R.sha256(args.table)),
                               record_script_sha=R.sha256(RECORD / 'read.py'),
                               sensitivity_script_sha=R.sha256(Path(__file__)),
                               analysis_module_sha=FM.sha_file(Path(FM.__file__)),
                               record=RECORD.name),
               design='OLS on pair gaps: gap ~ 1 + dlp + dlen; intercept read at equal '
                      'surprise and equal line length; theorem-clustered bootstrap, '
                      '2000 reps, seed 386',
               coverage=dict(paired_rows=len(pairs), missing=missing),
               banks={})
    for bank in sorted(spec['banks']):
        sub = [p for p in pairs if p['bank'] == bank]
        cell = {}
        for cls in R.CLASSES:
            sel = sub if cls == 'all' else [p for p in sub if p['cls'] == cls]
            if sel:
                cell[cls] = run_cell(sel)
        out['banks'][bank] = cell
    Path(args.out).write_text(json.dumps(out, indent=1) + '\n')
    print('wrote %s (%d pairs)' % (args.out, len(pairs)))


def self_test():
    rng = np.random.default_rng(0)
    X = np.column_stack([np.ones(50), rng.normal(size=50), rng.normal(size=50)])
    y = 1.0 + 2.0 * X[:, 1] - 0.5 * X[:, 2]
    coef = fit(X, y)
    assert abs(coef[0] - 1.0) < 1e-9 and abs(coef[1] - 2.0) < 1e-9, coef
    pairs = [dict(dlp=0.0, dlen=0, dh={4: 0.3}, d={'entropy': 0.1, 'mass_above': 0.0},
                  ph={4: 1.0}, bank='b', name='t%d' % i, sample=str(i)) for i in range(5)]
    c = run_cell(pairs)
    assert c['n_pairs'] == 5 and abs(c['fits']['hs_l4']['controlled_ratio'] - 1.3) < 1e-9
    print('self-test ok')


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('analyse')
    a.add_argument('--pairs', type=Path, default=R.PAIRS)
    a.add_argument('--table', type=Path, default=R.TABLE)
    a.add_argument('--out', type=Path, default=RECORD / 'regression.json')
    sub.add_parser('self-test')
    args = ap.parse_args()
    if args.cmd == 'self-test':
        self_test()
    else:
        analyse(args)


if __name__ == '__main__':
    main()
