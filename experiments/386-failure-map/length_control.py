#!/usr/bin/env python3
"""386 length control: is the hidden-state shift at the rejected line a line-length artefact?

Secondary control for `experiments/386-failure-map`, written **after** the primary read. The
primary read reports the failed attempt's shift across the rejected line as 4-15% above the
matched plant's across its line (8-15% at the deepest layer). Failing lines are shorter than
plant lines, and within the failed attempts a shorter line carries a larger shift, so length
could produce part of that gap. This script prices it on the frozen pairs and the joined table:
it recomputes the failed-versus-sibling ratio on pairs whose lines agree within 2 tokens and
within 10%, and reports the within-role length-shift rank correlation. It adds no primary
estimate, reads no new outcome and changes no verdict.

Commands:
  analyse --data D --record R [--table T] --out O
  self-test

`--data` holds the frozen `pairs.json`; `--record` holds `freeze-printed.json` and `map.json`
(whose provenance names the joined table, used when `--table` is omitted). CPU only; no GPU,
Lean or model call.
"""
import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from leansignal.analysis import paired_estimand as PE  # noqa: E402

SIGNALS = ('hs_shift_l1', 'hs_shift_l2', 'hs_shift_l3', 'hs_shift_l4')
BOOT = 2000
SEED = 386
TOL_ABS = 2
TOL_PCT = 0.10


def rank(x):
    """Average ranks, ties shared (1-based)."""
    order = sorted(range(len(x)), key=lambda i: (x[i], i))
    out = [0.0] * len(x)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and x[order[j + 1]] == x[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2.0
        i = j + 1
    return out


def spearman(x, y):
    if len(x) < 3:
        return None
    rx, ry = rank(list(x)), rank(list(y))
    mx, my = np.mean(rx), np.mean(ry)
    sx = np.sqrt(np.sum((np.asarray(rx) - mx) ** 2))
    sy = np.sqrt(np.sum((np.asarray(ry) - my) ** 2))
    if sx == 0 or sy == 0:
        return None
    return float(np.sum((np.asarray(rx) - mx) * (np.asarray(ry) - my)) / (sx * sy))


def pairs_digest(spec):
    """Canonical sha256 over the pair map's content: failures, line grids and sizes only.

    Recomputed from the loaded content (mirror of `failure_map.pairs_digest`): a field
    copied from a stale digest must not let tampered pairs pass the freeze check.
    """
    payload = {b: {'failures': v['failures'], 'lines': v['lines'], 'sizes': v['sizes']}
               for b, v in spec['banks'].items()}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def read_state(table):
    """(bank, name, sample, role, target_line) -> (line length, [shift per layer]) at offset +1."""
    state = {}
    with open(table, newline='') as f:
        for row in csv.DictReader(f):
            if row['region'] != 'line_boundary' or int(row['line_index']) != 1:
                continue
            vals = [float(row[s]) if row[s] not in ('', 'nan') else None for s in SIGNALS]
            key = (row['bank'], row['theorem'], row['sample'], row['role'],
                   int(row['target_line']))
            state[key] = (int(row['line_tokens']), vals)
    return state


def build_pairs(spec, state):
    """One row per (failure, sibling) with both line lengths and both +1 shifts."""
    pairs = []
    for bank, b in spec['banks'].items():
        for f in b['failures']:
            name, sample, line = f['name'], f['sample'], f['line']
            grid = b['lines']['%s#%s' % (name, sample)]
            lf = grid[line][2] - grid[line][1]
            sf = state.get((bank, name, sample, 'failure', line))
            if sf is None:
                continue
            for sib in f['sibs']:
                g = b['lines']['%s#%s' % (name, sib['sample'])]
                lp = g[sib['line']][2] - g[sib['line']][1]
                sp = state.get((bank, name, sib['sample'], 'sibling', sib['line']))
                if sp is None:
                    continue
                pairs.append(dict(bank=bank, split=b['split'], theorem=name,
                                  sample=sample, sib_sample=sib['sample'],
                                  lf=lf, lp=lp, sf=sf[1], sp=sp[1]))
    return pairs


def select(pairs, tol, mode):
    if mode == 'all':
        return list(pairs)
    if mode == 'abs':
        return [p for p in pairs if abs(p['lf'] - p['lp']) <= tol]
    return [p for p in pairs if abs(p['lf'] - p['lp']) <= tol * max(p['lf'], p['lp'])]


def ratio_cell(pairs, layer):
    """Ratio of mean failed shift to mean sibling shift over the selected pairs.

    Each selected (failure, sibling) pair contributes one value to each side, so the
    estimand is paired; the interval resamples theorems (the primary read's cluster). Both
    summaries come from `leansignal.analysis.paired_estimand`, the one home for them: the
    mean of pair ratios has no null at 1 and is reported beside its own no-effect level there.
    """
    if not pairs:
        return None
    f = np.array([p['sf'][layer] for p in pairs], float)
    s = np.array([p['sp'][layer] for p in pairs], float)
    by_theorem = {}
    for i, p in enumerate(pairs):
        by_theorem.setdefault((p['bank'], p['theorem']), []).append(i)
    keys = sorted(by_theorem)
    rng = np.random.default_rng(SEED)
    reps = []
    for _ in range(BOOT):
        idx = []
        for k in rng.integers(0, len(keys), len(keys)):
            idx.extend(by_theorem[keys[k]])
        idx = np.asarray(idx, int)
        if f[idx].mean() == 0:
            continue
        reps.append((PE.ratio_of_means(f[idx], s[idx]), f[idx].mean() - s[idx].mean(),
                     PE.mean_pair_ratios(f[idx], s[idx])))
    out = dict(n_pairs=len(pairs), n_theorems=len(keys),
               failure_mean=float(f.mean()), sibling_mean=float(s.mean()),
               ratio=PE.ratio_of_means(f, s), diff=float(f.mean() - s.mean()),
               mean_pair_ratio=PE.mean_pair_ratios(f, s),
               median_failure_line=float(np.median([p['lf'] for p in pairs])),
               median_sibling_line=float(np.median([p['lp'] for p in pairs])))
    if reps:
        r = np.asarray(reps)
        out['ratio_ci'] = [float(np.percentile(r[:, 0], 2.5)),
                           float(np.percentile(r[:, 0], 97.5))]
        out['diff_ci'] = [float(np.percentile(r[:, 1], 2.5)),
                          float(np.percentile(r[:, 1], 97.5))]
        out['mean_pair_ratio_ci'] = [float(np.percentile(r[:, 2], 2.5)),
                                     float(np.percentile(r[:, 2], 97.5))]
    return out


def line_medians(bank_spec):
    """Median target-line length over all frozen failures and all sibling instances."""
    fail, sib = [], []
    for f in bank_spec['failures']:
        grid = bank_spec['lines']['%s#%s' % (f['name'], f['sample'])]
        fail.append(grid[f['line']][2] - grid[f['line']][1])
        for s in f['sibs']:
            g = bank_spec['lines']['%s#%s' % (f['name'], s['sample'])]
            sib.append(g[s['line']][2] - g[s['line']][1])
    return dict(failure=float(np.median(fail)), sibling=float(np.median(sib)),
                n_failures=len(fail), n_siblings=len(sib))


def analyse_cells(spec, state):
    pairs = build_pairs(spec, state)
    out = dict(pairs=len(pairs), banks={})
    for bank in sorted(spec['banks']):
        sub = [p for p in pairs if p['bank'] == bank]
        if not sub:
            continue
        cell = dict(pairs=len(sub), split=spec['banks'][bank]['split'],
                    median_line=line_medians(spec['banks'][bank]), layers={})
        for layer in range(4):
            cell['layers']['l%d' % (layer + 1)] = {
                'all': ratio_cell(select(sub, 0, 'all'), layer),
                'abs2': ratio_cell(select(sub, TOL_ABS, 'abs'), layer),
                'pct10': ratio_cell(select(sub, TOL_PCT, 'pct'), layer),
                'spearman_failure': spearman([p['lf'] for p in sub],
                                             [p['sf'][layer] for p in sub]),
                'spearman_sibling': spearman([p['lp'] for p in sub],
                                             [p['sp'][layer] for p in sub]),
            }
        out['banks'][bank] = cell
    return out


def analyse(args):
    data, record = Path(args.data), Path(args.record)
    spec = json.loads((data / 'pairs.json').read_text())
    freeze = json.loads((record / 'freeze-printed.json').read_text())
    if freeze['pairs_sha256'] != spec['pairs_sha256']:
        raise SystemExit('pairs.json does not match freeze-printed.json')
    if pairs_digest(spec) != spec['pairs_sha256']:
        raise SystemExit('pairs content does not match its own frozen digest')
    meta = json.loads((record / 'map.json').read_text())
    table = Path(args.table) if args.table else Path(meta['provenance']['table'])
    if not table.exists():
        raise SystemExit('joined table not found: %s' % table)
    digest = sha256(table)
    if digest != meta['provenance']['table_sha256']:
        raise SystemExit('joined table sha256 differs from map.json: %s' % digest)
    state = read_state(table)
    out = dict(pairs_sha256=spec['pairs_sha256'], table=dict(path=str(table), sha256=digest),
               tolerances=dict(abs_tokens=TOL_ABS, percent=TOL_PCT),
               convention='ratio of means (primary) and mean of pair ratios (alternative), '
                          '%d theorem-clustered replays, seed %d' % (BOOT, SEED),
               banks=analyse_cells(spec, state)['banks'])
    Path(args.out).write_text(json.dumps(out, indent=1) + '\n')
    print('pairs %d; wrote %s' % (sum(b['pairs'] for b in out['banks'].values()), args.out))


def self_test():
    """Pure statistics on hand-computed fixtures, then the pair/length join on a tiny spec."""
    # ratio_cell: two theorems, two pairs each; one side exactly twice the other.
    pairs = []
    for th in ('a', 'b'):
        for k in range(2):
            pairs.append(dict(bank='x', theorem=th, sf=[2.0, 4.0, 6.0, 8.0],
                              sp=[1.0, 2.0, 3.0, 4.0], lf=10, lp=10))
    cell = ratio_cell(pairs, 3)
    assert abs(cell['ratio'] - 2.0) < 1e-12, cell
    assert abs(cell['mean_pair_ratio'] - 2.0) < 1e-12, cell
    rows = select(pairs + [dict(bank='x', theorem='a', sf=[9.0], sp=[1.0], lf=20, lp=5)], TOL_ABS, 'abs')
    assert len(rows) == 4, len(rows)
    assert abs(spearman([1, 2, 3, 4], [4, 3, 2, 1]) + 1.0) < 1e-12
    assert abs(spearman([1, 2, 3], [2, 4, 6]) - 1.0) < 1e-12
    # A length confound: failed shift rises as its line shortens, sibling flat; the
    # matched subset must drop the short-line pairs and keep the level ones.
    spec = dict(banks={'b': dict(split='valid',
                                 lines={'t#0': [[0, 1, 6], [6, 7, 12]],
                                        't#1': [[0, 1, 6], [6, 7, 12]],
                                        't#2': [[0, 1, 6], [6, 7, 12]]},
                                 failures=[dict(name='t', sample='0', line=1,
                                                sibs=[dict(sample='1', line=1)]),
                                           dict(name='t', sample='2', line=1,
                                                sibs=[dict(sample='1', line=1)])] )})
    # lines: line 1 of every sample is 5 tokens; make sample 2's line short by editing its grid
    spec['banks']['b']['lines']['t#2'] = [[0, 1, 6], [6, 7, 9]]
    state = {}
    for sample, shift, length in (('0', 4.0, 5), ('1', 2.0, 5), ('2', 10.0, 2)):
        state[('b', 't', sample, 'failure', 1)] = (length, [shift] * 4)
        state[('b', 't', sample, 'sibling', 1)] = (5, [2.0] * 4)
    built = build_pairs(spec, state)
    assert len(built) == 2, built
    matched = select(built, TOL_ABS, 'abs')
    assert len(matched) == 1 and matched[0]['sample'] == '0', matched
    assert ratio_cell(matched, 0)['ratio'] == 2.0
    print('self-test passed')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('analyse')
    a.add_argument('--data', required=True, help='directory holding the frozen pairs.json')
    a.add_argument('--record', required=True, help='experiment folder with freeze-printed.json')
    a.add_argument('--table', help='joined table.csv (default: the path in map.json)')
    a.add_argument('--out', required=True)
    sub.add_parser('self-test')
    args = ap.parse_args(argv)
    if args.cmd == 'self-test':
        self_test()
    else:
        analyse(args)


if __name__ == '__main__':
    main()
