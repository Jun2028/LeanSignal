#!/usr/bin/env python3
"""386o: does the hidden-state shift's excess survive length and token-surprise matching together?

Joint secondary control for `experiments/386-failure-map`, written **after** the primary read
and after the two one-at-a-time controls. `386m` matched pairs on mean line log-probability
gap (token surprise); the length control matched pairs on line token counts. Neither
conditions on the other, so on the pairs where both confounds are held fixed the shift's
failed-versus-plant ratio is not pinned by either read alone. This script crosses the two
selections on the same pairs: a 2x2 partition (surprise-matched only, length-matched only,
both, neither) of the map's frozen paired population, with the same paired ratio-of-means
estimator, theorem-clustered bootstrap and positive control (the other token signals' gaps must
collapse on the surprise-matched cells) as `386m`.

Line length is the tokens of the line the shift spans (the joined table's `line_tokens` on the
k=0 boundary row, the same interval the k=1 shift covers), so the length match and the shift
are read from one consistent per-attempt quantity. It adds no primary estimate, reads no new
outcome and declares no threshold, bar or verdict.

Commands:
  analyse [--pairs P] [--table T] [--record R] [--out O]
  self-test

CPU only; no GPU, Lean or model call.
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
from leansignal.analysis import failure_map as FM  # noqa: E402
from leansignal.analysis import failure_class_gap as CG  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
MAP = ROOT / 'experiments' / '386-failure-map'
RECORD = ROOT / 'experiments' / '386o-joint-control'
PAIRS = Path('work/leansignal-386/data-printed/pairs.json')
TABLE = Path('work/leansignal-386-printed/table.csv')
MAP_DIGEST = '6f0b673ee1426500b5215ba4ed691a7e95e98f3679a2da649c2f7fc481b23b18'  # 386's frozen population

TOKEN_SIGNALS = ('logprob', 'entropy', 'top20_mean_logprob', 'mass_above')
LAYERS = (1, 2, 3, 4)
TOL = 0.05          # primary tolerance on the pair's mean line log-probability gap (nats)
TOL_WIDE = 0.10     # sensitivity
LEN_TOL = 2         # primary tolerance on the line token count difference (tokens)
LEN_TOL_WIDE = 5    # sensitivity
BOOT = 2000
SEED = 386
CLASSES = ('all', 'tactic-failed', 'unsolved-goals')


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for block in iter(lambda: fh.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def rank(x):
    """Average ranks, ties shared (0-based; a shift that leaves a correlation unchanged)."""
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
    rx, ry = np.asarray(rank(list(x))), np.asarray(rank(list(y)))
    sx, sy = rx.std(), ry.std()
    if not sx or not sy:
        return None
    return float(np.mean((rx - rx.mean()) * (ry - ry.mean())) / (sx * sy))


def read_table(path):
    """(bank, name, sample, role, target_line) -> token means, line length, four shifts.

    The line's token value is the mean over its own tokens (the map's convention); the line
    length is the k=0 boundary row's `line_tokens` (the interval the k=1 shift spans); the
    shifts are the k=1 boundary row's `hs_shift_l1..l4`.
    """
    sums = collections.defaultdict(lambda: collections.defaultdict(float))
    counts = collections.defaultdict(int)
    length, shift = {}, {}
    cells = collections.defaultdict(lambda: collections.defaultdict(list))
    with open(path, newline='') as fh:
        for row in csv.DictReader(fh):
            key = (row['bank'], row['theorem'], row['sample'], row['role'],
                   int(row['target_line']))
            if row['position_kind'] == 'token' and row['region'] == 'line':
                for sig in TOKEN_SIGNALS:
                    sums[key][sig] += float(row[sig])
                counts[key] += 1
            elif row['position_kind'] == 'line':
                k = int(row['line_index'])
                if k == 0:
                    length[key] = int(row['line_tokens'] or 0)
                elif k == 1:
                    vals = [None if row['hs_shift_l%d' % li] in ('', 'nan')
                            else float(row['hs_shift_l%d' % li]) for li in LAYERS]
                    shift[key] = vals
                    # the map's state cells are built from every pair-level row, so a
                    # repeated attempt counts each time; keep the same construction
                    for li, v in zip(LAYERS, vals):
                        if v is not None:
                            cells[(row['bank'], row['role'], li)][row['theorem']].append(v)
    tok = {k: {sig: sums[k][sig] / counts[k] for sig in TOKEN_SIGNALS}
           for k in counts if counts[k]}
    return tok, length, shift, cells


def build_pairs(spec, tok, length, shift, classes):
    """One row per (failure, matched plant) with both roles' token means, lengths and shifts."""
    pairs = []
    missing = collections.Counter()
    for bank, b in spec['banks'].items():
        for f in b['failures']:
            name, sample, line = f['name'], str(f['sample']), f['line']
            fk = (bank, name, sample, 'failure', line)
            if fk not in tok or fk not in shift or fk not in length:
                missing['failure'] += 1
                continue
            for sib in f['sibs']:
                pk = (bank, name, str(sib['sample']), 'sibling', sib['line'])
                if pk not in tok or pk not in shift or pk not in length:
                    missing['plant'] += 1
                    continue
                if any(shift[fk][li - 1] is None or shift[pk][li - 1] is None
                       for li in LAYERS):
                    missing['shift'] += 1
                    continue
                pairs.append(dict(
                    bank=bank, name=name, sample=sample, cls=classes[(bank, name, sample)],
                    dlp=tok[fk]['logprob'] - tok[pk]['logprob'],
                    d={sig: tok[fk][sig] - tok[pk][sig] for sig in TOKEN_SIGNALS},
                    dh={li: shift[fk][li - 1] - shift[pk][li - 1] for li in LAYERS},
                    f={sig: tok[fk][sig] for sig in TOKEN_SIGNALS},
                    p={sig: tok[pk][sig] for sig in TOKEN_SIGNALS},
                    fh={li: shift[fk][li - 1] for li in LAYERS},
                    ph={li: shift[pk][li - 1] for li in LAYERS},
                    dlen=length[fk] - length[pk],
                    flen=length[fk], plen=length[pk]))
    return pairs, dict(missing)


def select(pairs, tol):
    return [p for p in pairs if abs(p['dlp']) <= tol]


def select_len(pairs, dtol):
    return [p for p in pairs if abs(p['dlen']) <= dtol]


def select_both(pairs, tol, dtol):
    return [p for p in pairs if abs(p['dlp']) <= tol and abs(p['dlen']) <= dtol]


def select_quadrants(pairs, tol, dtol):
    """Partition the pairs by which of the two matches they pass."""
    out = dict(surprise_only=[], length_only=[], both=[], neither=[])
    for p in pairs:
        s = abs(p['dlp']) <= tol
        l = abs(p['dlen']) <= dtol
        out['both' if s and l else 'surprise_only' if s else 'length_only' if l
            else 'neither'].append(p)
    return out


def clusters(pairs):
    by = collections.defaultdict(list)
    for i, p in enumerate(pairs):
        by[(p['bank'], p['name'])].append(i)
    return [np.asarray(by[k], int) for k in sorted(by)]


def boot_index(by, rng):
    reps = []
    for _ in range(BOOT):
        idx = np.concatenate([by[k] for k in rng.integers(0, len(by), len(by))])
        reps.append(idx)
    return reps


def ratio_reps(pairs, idxs, layer):
    f = np.asarray([p['fh'][layer] for p in pairs], float)
    s = np.asarray([p['ph'][layer] for p in pairs], float)
    return np.asarray([f[i].mean() / s[i].mean() for i in idxs], float)


def gap_reps(pairs, idxs, sig):
    f = np.asarray([p['f'][sig] for p in pairs], float)
    s = np.asarray([p['p'][sig] for p in pairs], float)
    return np.asarray([f[i].mean() - s[i].mean() for i in idxs], float)


def rho_reps(pairs, idxs, layer):
    dl = np.asarray([p['dlp'] for p in pairs], float)
    dh = np.asarray([p['dh'][layer] for p in pairs], float)
    return np.asarray([spearman(dl[i], dh[i]) for i in idxs], float)


def summary(reps):
    reps = reps[np.isfinite(reps)]
    return None if not len(reps) else [float(np.percentile(reps, 2.5)),
                                       float(np.percentile(reps, 97.5))]


def describe(pairs, layer=4, with_rho=True):
    """Every statistic the control reports, on one fixed pair set (one bootstrap resample)."""
    rng = np.random.default_rng(SEED)
    by = clusters(pairs)
    idxs = boot_index(by, rng)
    def med(xs):
        xs = sorted(xs)
        return None if not xs else xs[len(xs) // 2]
    out = dict(n_pairs=len(pairs),
               n_failures=len({(p['bank'], p['name'], p['sample']) for p in pairs}),
               n_theorems=len(by), ratio={}, gap={}, rho={},
               lengths=dict(failure=med([p['flen'] for p in pairs]),
                            sibling=med([p['plen'] for p in pairs]),
                            diff=med([p['dlen'] for p in pairs])))
    for li in LAYERS:
        reps = ratio_reps(pairs, idxs, li)
        fm = float(np.mean([p['fh'][li] for p in pairs]))
        pm = float(np.mean([p['ph'][li] for p in pairs]))
        out['ratio']['l%d' % li] = dict(ratio=fm / pm, failure_mean=fm, sibling_mean=pm,
                                        ci=summary(reps))
    for sig in TOKEN_SIGNALS:
        reps = gap_reps(pairs, idxs, sig)
        out['gap'][sig] = dict(
            gap=float(np.mean([p['f'][sig] for p in pairs])
                      - np.mean([p['p'][sig] for p in pairs])),
            ci=summary(reps))
    if not with_rho:
        return out
    for li in (1, 4):
        reps = rho_reps(pairs, idxs, li)
        out['rho']['l%d' % li] = dict(
            rho=spearman([p['dlp'] for p in pairs], [p['dh'][li] for p in pairs]),
            ci=summary(reps))
    # theorem-level: mean each gap inside a theorem, correlate across theorems
    th = collections.defaultdict(lambda: ([], []))
    for p in pairs:
        th[(p['bank'], p['name'])][0].append(p['dlp'])
        th[(p['bank'], p['name'])][1].append(p['dh'][layer])
    xs = [float(np.mean(v[0])) for _, v in sorted(th.items())]
    ys = [float(np.mean(v[1])) for _, v in sorted(th.items())]
    rng2 = np.random.default_rng(SEED + 1)
    reps = []
    for _ in range(BOOT):
        pick = rng2.integers(0, len(xs), len(xs))
        r = spearman([xs[i] for i in pick], [ys[i] for i in pick])
        if r is not None:
            reps.append(r)
    out['rho']['theorem_l%d' % layer] = dict(rho=spearman(xs, ys), ci=summary(np.asarray(reps)))
    return out


def pooled_check(cells, figure):
    """The unfiltered +1 role cells must reproduce the map's own figure cells."""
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
            raise SystemExit('pooled check: n differs for %s/%s/l%d: %s vs %s'
                             % (bank, role, li, r['n_attempts'], st['n_attempts']))
        worst = max(worst, abs(float(r['mean']) - st['mean']))
        n += 1
    if n != 4 * 4 * 2:
        raise SystemExit('pooled check: reproduced %d cells, expected 32' % n)
    if worst > 1e-6:
        raise SystemExit('pooled check: largest mean difference %.3g' % worst)
    return dict(cells=n, worst_mean_diff=worst)


def analyse(args):
    spec = json.loads(Path(args.pairs).read_text())
    if spec.get('pairs_sha256') != MAP_DIGEST or FM.pairs_digest(spec) != MAP_DIGEST:
        raise SystemExit('pairs do not match the frozen 386 map digest %s' % MAP_DIGEST)
    meta = json.loads((MAP / 'map.json').read_text())
    digest = sha256(args.table)
    if digest != meta['provenance']['table_sha256']:
        raise SystemExit('joined table sha256 does not match map.json provenance')
    _, printed = CG.read_classes(spec)
    tok, length, shift, cells = read_table(args.table)
    pairs, missing = build_pairs(spec, tok, length, shift, printed)
    check = pooled_check(cells, MAP / 'figure-data.csv')
    out = dict(definition=__doc__.strip().split('\n')[0],
               status='post-hoc descriptive control, written after the primary read; no '
                      'threshold, bar or verdict',
               provenance=dict(pairs_sha256=spec['pairs_sha256'],
                               table=dict(path=str(args.table), sha256=digest),
                               record_script_sha=sha256(Path(__file__)),
                               analysis_module_sha=FM.sha_file(Path(FM.__file__)),
                               record=RECORD.name),
               tolerances=dict(primary_nats=TOL, wide_nats=TOL_WIDE,
                               primary_tokens=LEN_TOL, wide_tokens=LEN_TOL_WIDE),
               convention='pair-level; %d theorem-clustered replays per cell, seed %d'
                          % (BOOT, SEED),
               class_convention='first printed Lean header, 386c\'s convention',
               class_counts=dict(sorted(collections.Counter(printed.values()).items())),
               coverage=dict(map_failures=sum(len(v['failures'])
                                               for v in spec['banks'].values()),
                              map_plants=sum(len(f['sibs'])
                                             for v in spec['banks'].values()
                                             for f in v['failures']),
                              paired_failures=len({(p['bank'], p['name'], p['sample'])
                                                   for p in pairs}),
                              paired_rows=len(pairs), missing=missing),
               pooled_check=check, banks={})
    for bank in sorted(spec['banks']):
        sub = [p for p in pairs if p['bank'] == bank]
        cell = dict(split=spec['banks'][bank]['split'], classes={})
        for cls in CLASSES:
            sel = sub if cls == 'all' else [p for p in sub if p['cls'] == cls]
            if not sel:
                continue
            q = select_quadrants(sel, TOL, LEN_TOL)
            cell['classes'][cls] = dict(
                all=describe(sel),
                cells={k: describe(v, with_rho=False) for k, v in q.items()},
                matched=dict({str(TOL): describe(select(sel, TOL), with_rho=False)},
                             **{str(TOL_WIDE): describe(select(sel, TOL_WIDE),
                                                       with_rho=False)}))
            # the sharpest cell at the wide tolerances as well
            q_wide = select_quadrants(sel, TOL_WIDE, LEN_TOL_WIDE)
            cell['classes'][cls]['both_wide'] = describe(q_wide['both'], with_rho=False)
        out['banks'][bank] = cell
    Path(args.out).write_text(json.dumps(out, indent=1) + '\n')
    print('pairs %d, failures %d, banks %d; wrote %s'
          % (len(pairs), len({(p['bank'], p['name'], p['sample']) for p in pairs}),
             len(out['banks']), args.out))


def self_test():
    assert rank([1.0, 2.0, 3.0]) == [0.0, 1.0, 2.0]
    assert rank([1.0, 1.0, 2.0]) == [0.5, 0.5, 2.0]
    assert abs(spearman([1, 2, 3], [1, 2, 3]) - 1.0) < 1e-12
    assert abs(spearman([1, 2, 3], [3, 2, 1]) + 1.0) < 1e-12
    # a pair whose token gap is outside the tolerance is dropped, and only that one
    pairs = [dict(dlp=x) for x in (0.0, 0.049, 0.051, -0.2)]
    assert len(select(pairs, TOL)) == 2
    assert len(select(pairs, TOL_WIDE)) == 3
    jp = [dict(dlp=x, dlen=y) for x, y in ((0.0, 0), (0.0, 5), (0.2, 0), (0.2, 5))]
    assert len(select_len(jp, LEN_TOL)) == 2
    assert len(select_both(jp, TOL, LEN_TOL)) == 1
    assert len(select_both(jp, TOL_WIDE, LEN_TOL_WIDE)) == 2
    q = select_quadrants(jp, TOL, LEN_TOL)
    assert sorted(len(v) for v in q.values()) == [1, 1, 1, 1]
    assert sum(len(v) for v in q.values()) == len(jp)
    # the bootstrap resamples whole theorems, never single pairs
    pairs = [dict(bank='b', name='t1', sample='0', fh={4: 2.0}, ph={4: 1.0},
                  f={s: 1.0 for s in TOKEN_SIGNALS}, p={s: 0.0 for s in TOKEN_SIGNALS},
                  dh={4: 1.0}, dlp=0.0),
             dict(bank='b', name='t2', sample='1', fh={4: 4.0}, ph={4: 1.0},
                  f={s: 1.0 for s in TOKEN_SIGNALS}, p={s: 0.0 for s in TOKEN_SIGNALS},
                  dh={4: 1.0}, dlp=0.0)]
    by = clusters(pairs)
    assert len(by) == 2 and len(by[0]) == 1
    print('self-test ok')


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('analyse')
    a.add_argument('--pairs', type=Path, default=PAIRS)
    a.add_argument('--table', type=Path, default=TABLE)
    a.add_argument('--out', type=Path, default=RECORD / 'analysis.json')
    sub.add_parser('self-test')
    args = ap.parse_args()
    if args.cmd == 'self-test':
        self_test()
    else:
        analyse(args)


if __name__ == '__main__':
    main()
