#!/usr/bin/env python3
"""386n: is the rejected line a local spike in the attempt's own state movement?

Follow-up to the hidden-state channel of `experiments/386-failure-map`, written **after** the
primary read. The map compares the failed attempt's shift across the rejected line with a
*plant* attempt's shift across its aligned line. That comparison is between attempts, so it
inherits whatever line the plant's alignment happens to land on and, on DeepSeek, does not
survive a +-2-token line-length match (`experiments/386l-state-class`).

This read asks the same localisation question inside one attempt: is the movement across the
rejected line larger than the movement across the same attempt's own three preceding lines, and
does a passing attempt show the same at the line it is aligned to? Each attempt is its own
reference, so the attempt-level scale, theorem and prover cancel; the failure-versus-plant
difference is a difference-in-differences of that within-attempt contrast.

For an attempt whose target line is T, with b_j the last generated token before line j:

    S = log hs_shift(+1) - mean(log hs_shift(0), log hs_shift(-1), log hs_shift(-2))

where hs_shift(k) = ||h(b_{T+k}) - h(b_{T+k-1})||_2, so +1 spans the target line's own tokens
and 0, -1, -2 span the three lines above it. A positive S means the target line's movement is
above the attempt's own preceding lines; the plant's S at its aligned line is the control.

Commands:
  analyse [--pairs P] [--table T] [--out O]
  self-test

Post-hoc, descriptive; no threshold, bar or verdict. CPU only.
"""
import argparse
import collections
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from leansignal.analysis import failure_class_gap as CG  # noqa: E402
from leansignal.analysis import failure_map as FM  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
MAP = ROOT / 'experiments' / '386-failure-map'
PAIRS = Path('work/leansignal-386/data-printed/pairs.json')
TABLE = Path('work/leansignal-386-printed/table.csv')
MAP_DIGEST = '6f0b673ee1426500b5215ba4ed691a7e95e98f3679a2da649c2f7fc481b23b18'
# The printed-convention class counts 386c read on the same population, pinned so a
# silently different population or classifier fails here instead of in the cells.
CLASS_COUNTS = {'tactic-failed': 1234, 'unsolved-goals': 268, 'other': 249,
                'type-mismatch': 147, 'unknown-name': 61, 'parse': 10}

LAYERS = (1, 2, 3, 4)
BASE = (0, -1, -2)      # the attempt's own preceding lines
MATCH = 2               # +-2-token line-length match
BOOT = 2000
SEED = 386
CLASSES = ('tactic-failed', 'unsolved-goals', 'all')


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for block in iter(lambda: fh.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def read_shifts(path):
    """(bank, theorem, sample, role, target_line) -> {k: four shifts}, {k: line token count}.

    Only the line-boundary rows are read; a missing or nan shift stays None.
    """
    shifts = collections.defaultdict(dict)
    lens = collections.defaultdict(dict)
    cells = collections.defaultdict(lambda: collections.defaultdict(list))
    with open(path, newline='') as fh:
        for row in csv.DictReader(fh):
            if row['position_kind'] != 'line':
                continue
            key = (row['bank'], row['theorem'], row['sample'], row['role'],
                   int(row['target_line']))
            k = int(row['line_index'])
            vals = [None if row['hs_shift_l%d' % li] in ('', 'nan')
                    else float(row['hs_shift_l%d' % li]) for li in LAYERS]
            shifts[key][k] = vals
            lens[key][k] = int(row['line_tokens'] or 0)
            if k == 1:      # the map's at-line cell, for the reproduction check
                for li, v in zip(LAYERS, vals):
                    if v is not None:
                        cells[(row['bank'], row['role'], li)][row['theorem']].append(v)
    return shifts, lens, cells


def spike(shifts, lens, key, layer, base=BASE):
    """Within-attempt contrast S and the target line's length relative to its base lines."""
    v = shifts.get(key)
    if not v or 1 not in v or v[1][layer - 1] is None:
        return None
    b = [v[k][layer - 1] for k in base if k in v and v[k][layer - 1] is not None]
    if len(b) < 2:
        return None
    # the target line's own length is the k=0 boundary row's line_tokens; the shift at k spans
    # line T+k-1, so its line's length is stored at boundary row k-1 (the row below it). The
    # table stores rows -2..+2, so the k=-2 shift's line (T-3) has no row and is dropped: the
    # baseline is the two stored rows, as the record names it.
    line = lens[key][0]
    base_lens = [lens[key][k - 1] for k in base
                 if k in v and v[k][layer - 1] is not None and (k - 1) in lens[key]]
    if len(base_lens) < 2:
        return None
    return dict(
        s=float(np.log(v[1][layer - 1]) - np.mean(np.log(b))),
        shift=float(v[1][layer - 1]),
        rel_len=float(np.log(line + 1) - np.mean(np.log(np.asarray(base_lens, float) + 1))),
        n_base=len(b), len_line=line)


def why_missing(shifts, key, layer):
    """None when the attempt has an S, else the row-level reason it has none."""
    v = shifts.get(key)
    if not v or 1 not in v or v[1][layer - 1] is None:
        return 'no_plus1_row'
    b = [k for k in BASE if k in v and v[k][layer - 1] is not None]
    return None if len(b) >= 2 else 'fewer_than_two_bases'


def build_pairs(spec, shifts, lens, printed, layer):
    """One row per (failure, plant) with both sides' S; counts every dropped pair row."""
    pairs, missing, cells = [], collections.Counter(), collections.defaultdict(list)
    total = 0
    for bank, b in spec['banks'].items():
        for f in b['failures']:
            name, sample, line = f['name'], str(f['sample']), f['line']
            fk = (bank, name, sample, 'failure', line)
            wf = spike(shifts, lens, fk, layer)
            for sib in f['sibs']:
                total += 1
                pk = (bank, name, str(sib['sample']), 'sibling', sib['line'])
                if wf is None:
                    missing['failure_' + why_missing(shifts, fk, layer)] += 1
                    continue
                wp = spike(shifts, lens, pk, layer)
                if wp is None:
                    missing['plant_' + why_missing(shifts, pk, layer)] += 1
                    continue
                pairs.append(dict(bank=bank, name=name, sample=sample,
                                  cls=printed[(bank, name, sample)],
                                  wf=wf['s'], wp=wp['s'], hf=wf['shift'], hp=wp['shift'],
                                  rf=wf['rel_len'], rp=wp['rel_len'],
                                  lf=wf['len_line'], lp=wp['len_line']))
    return pairs, dict(missing), total


def clusters(pairs):
    by = collections.defaultdict(list)
    for i, p in enumerate(pairs):
        by[(p['bank'], p['name'])].append(i)
    return [np.asarray(by[k], int) for k in sorted(by)]


def boot_index(by, rng):
    return [np.concatenate([by[k] for k in rng.integers(0, len(by), len(by))])
            for _ in range(BOOT)]


def summary(reps):
    reps = np.asarray(reps, float)
    reps = reps[np.isfinite(reps)]
    return None if not len(reps) else [float(np.percentile(reps, 2.5)),
                                       float(np.percentile(reps, 97.5))]


def describe(pairs):
    """Failed and plant mean S, their paired difference, its interval and sign share."""
    f = np.asarray([p['wf'] for p in pairs])
    s = np.asarray([p['wp'] for p in pairs])
    d = f - s
    rng = np.random.default_rng(SEED)
    idxs = boot_index(clusters(pairs), rng)
    return dict(n_pairs=len(pairs), n_theorems=len(clusters(pairs)),
                failed=float(f.mean()), plant=float(s.mean()), diff=float(d.mean()),
                failed_ci=summary([f[i].mean() for i in idxs]),
                plant_ci=summary([s[i].mean() for i in idxs]),
                ci=summary([d[i].mean() for i in idxs]), frac_above=float((d > 0).mean()),
                rel_len_failed=float(np.mean([p['rf'] for p in pairs])),
                rel_len_plant=float(np.mean([p['rp'] for p in pairs])))


def regression(pairs):
    """D = S_failure - S_plant on the relative-length gap r_f - r_p; clustered intercept."""
    x = np.asarray([p['rf'] - p['rp'] for p in pairs])
    y = np.asarray([p['wf'] - p['wp'] for p in pairs])
    X = np.column_stack([np.ones(len(x)), x])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    rng = np.random.default_rng(SEED)
    reps = [np.linalg.lstsq(X[i], y[i], rcond=None)[0] for i in boot_index(clusters(pairs), rng)]
    reps = np.asarray(reps)
    return dict(intercept=float(beta[0]),
                intercept_ci=[float(np.percentile(reps[:, 0], 2.5)),
                              float(np.percentile(reps[:, 0], 97.5))],
                slope=float(beta[1]),
                slope_ci=[float(np.percentile(reps[:, 1], 2.5)),
                          float(np.percentile(reps[:, 1], 97.5))])


def length_slopes(pairs, layer):
    """Deepest-layer log-shift ~ log-line-length slope per role, over the same pair rows.

    The conservative-direction argument needs the sign in *both* roles, not only the failed
    one that 386l's rank correlation reports.
    """
    out = {}
    for role, key in (('failure', 'lf'), ('plant', 'lp')):
        x = np.log(np.asarray([p[key] for p in pairs], float))
        y = np.log(np.asarray([p['hf' if key == 'lf' else 'hp'] for p in pairs], float))
        if len(x) < 20 or np.ptp(x) == 0:
            continue
        out[role] = dict(n=len(x), slope=float(np.polyfit(x, y, 1)[0]))
    return out


def pooled_check(cells, figure):
    """The loader's +1 role cells must reproduce the map's own figure cells."""
    fig = {}
    with open(figure, newline='') as fh:
        for r in csv.DictReader(fh):
            if r['signal'] in ('hs_shift_l%d' % li for li in LAYERS) and r['position'] == '1':
                fig[(r['bank'], r['role'], int(r['signal'][-1]))] = r
    worst, n = 0.0, 0
    rng = np.random.default_rng(SEED)
    for (bank, role, li), cell in sorted(cells.items()):
        st = FM.cell_stats(cell, rng)
        r = fig.get((bank, role, li))
        if r is None or st is None:
            continue
        if int(r['n_attempts']) != st['n_attempts']:
            raise SystemExit('pooled check: n differs for %s/%s/l%d' % (bank, role, li))
        worst = max(worst, abs(float(r['mean']) - st['mean']))
        n += 1
    if n != 32 or worst > 1e-6:
        raise SystemExit('pooled check: %d cells, worst mean difference %.3g' % (n, worst))
    return dict(cells=n, worst_mean_diff=worst)


def analyse(args):
    spec = json.loads(Path(args.pairs).read_text())
    if spec.get('pairs_sha256') != MAP_DIGEST or FM.pairs_digest(spec) != MAP_DIGEST:
        raise SystemExit('pairs do not match the frozen 386 map digest')
    meta = json.loads((MAP / 'map.json').read_text())
    digest = sha256(args.table)
    if digest != meta['provenance']['table_sha256']:
        raise SystemExit('joined table sha256 does not match map.json provenance')
    _, printed = CG.read_classes(spec)
    counts = collections.Counter(printed.values())
    if dict(counts) != CLASS_COUNTS:
        raise SystemExit('class counts differ from 386c\'s printed table: %s'
                         % dict(sorted(counts.items())))
    shifts, lens, cell_rows = read_shifts(args.table)
    check = pooled_check(cell_rows, MAP / 'figure-data.csv')
    out = dict(
        definition=__doc__.strip().split('\n')[0],
        status='post-hoc descriptive contrast written after the primary read; no threshold, '
               'bar or verdict',
        provenance=dict(pairs_sha256=spec['pairs_sha256'],
                        table=dict(path=str(args.table), sha256=digest),
                        record_script_sha=sha256(Path(__file__)),
                        analysis_module_sha=FM.sha_file(Path(FM.__file__))),
        convention='S = log shift(+1) - mean(log shift(0), log shift(-1), log shift(-2)); '
                   'pairs are pair-level, %d theorem-clustered replays, seed %d'
                   % (BOOT, SEED),
        class_convention="first printed Lean header, 386c's convention",
        class_counts=dict(sorted(counts.items())),
        pooled_check=check, banks={})
    cov = dict(map_failures=sum(len(v['failures']) for v in spec['banks'].values()),
               map_plants=sum(len(f['sibs']) for v in spec['banks'].values()
                              for f in v['failures']))
    for layer in LAYERS:
        pairs, missing, total = build_pairs(spec, shifts, lens, printed, layer)
        cov['l%d' % layer] = dict(pair_rows_total=total, paired_rows=len(pairs),
                                  dropped=missing)
        for bank in sorted(spec['banks']):
            sub = [p for p in pairs if p['bank'] == bank]
            cell = dict(split=spec['banks'][bank]['split'], classes={}, length_slope={})
            for cls in CLASSES:
                sel = sub if cls == 'all' else [p for p in sub if p['cls'] == cls]
                if len(sel) < 20:
                    continue
                matched = [p for p in sel if abs(p['lf'] - p['lp']) <= MATCH]
                cell['classes'][cls] = dict(
                    all=describe(sel),
                    matched=describe(matched) if len(matched) >= 20 else dict(n_pairs=len(matched)),
                    regression=regression(sel))
            if layer == 4:
                cell['length_slope'] = {
                    cls: length_slopes([p for p in sub if cls == 'all' or p['cls'] == cls], 4)
                    for cls in CLASSES
                    if sum(1 for p in sub if cls == 'all' or p['cls'] == cls) >= 40}
            out['banks'].setdefault(bank, {})['l%d' % layer] = cell
    out['coverage'] = cov
    Path(args.out).write_text(json.dumps(out, indent=1) + '\n')
    print('wrote %s: %d banks x %d layers'
          % (args.out, len(out['banks']), len(LAYERS)))


def self_test():
    shifts = {('b', 't', '0', 'failure', 5): {k: [v, v, v, v] for k, v in
                                              {0: 2.0, -1: 2.0, -2: 2.0, 1: 4.0, 2: 8.0}.items()},
              ('b', 't', '0', 'failure', 0): {1: [1.0, 1.0, 1.0, 1.0]},
              ('b', 't', '1', 'sibling', 3): {k: [v, v, v, v] for k, v in
                                              {0: 2.0, -1: 2.0, -2: 2.0, 1: 2.0}.items()}}
    lens = {('b', 't', '0', 'failure', 5): {k: 2 for k in (0, -1, -2, 1)},
            ('b', 't', '0', 'failure', 0): {1: 1},
            ('b', 't', '1', 'sibling', 3): {0: 2, -1: 2, -2: 2, 1: 2}}
    lens[('b', 't', '0', 'failure', 5)] = {0: 3, -1: 7, -2: 7, 1: 9, 2: 9}
    s = spike(shifts, lens, ('b', 't', '0', 'failure', 5), 1)
    # log(4) - mean(log 2, log 2, log 2): the target and the k=2 boundary are not baselines
    assert abs(s['s'] - np.log(2.0)) < 1e-12 and s['n_base'] == 3
    # log(3+1) - mean(log(7+1) x2): the target line's own length (k=0) against the lengths of
    # the lines its base shifts span (stored one boundary row below each base shift)
    assert abs(s['rel_len'] - (np.log(4.0) - np.log(8.0))) < 1e-12
    assert spike(shifts, lens, ('b', 't', '1', 'sibling', 3), 1)['s'] == 0.0
    # one baseline is not enough
    assert spike(shifts, lens, ('b', 't', '0', 'failure', 0), 1) is None
    # the missing-baseline counters fire where expected
    spec = dict(banks={'b': dict(split='x', failures=[
        dict(name='t', sample=0, line=5, sibs=[dict(sample=1, line=3)]),
        dict(name='t', sample=0, line=0, sibs=[dict(sample=1, line=3)])])})
    pairs, missing, total = build_pairs(spec, shifts, lens,
                                        {('b', 't', '0'): 'tactic-failed'}, 1)
    assert len(pairs) == 1 and total == 2 and missing == {'failure_fewer_than_two_bases': 1}
    # the bootstrap resamples whole theorems, never single pairs
    pairs = [dict(bank='b', name=n, sample='0', wf=1.0, wp=0.0, rf=0.0, rp=0.0,
                  hf=1.0, hp=1.0)
             for n in ('t1', 't2')]
    assert len(clusters(pairs)) == 2 and len(clusters(pairs)[0]) == 1
    print('self-test ok')


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('analyse')
    a.add_argument('--pairs', type=Path, default=PAIRS)
    a.add_argument('--table', type=Path, default=TABLE)
    a.add_argument('--out', type=Path,
                   default=ROOT / 'experiments' / '386n-state-within' / 'analysis.json')
    sub.add_parser('self-test')
    args = ap.parse_args()
    if args.cmd == 'self-test':
        self_test()
    else:
        analyse(args)


if __name__ == '__main__':
    main()
