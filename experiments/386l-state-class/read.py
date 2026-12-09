"""386l: the hidden-state shift of the 386 map, split by what Lean rejects.

Post-hoc descriptive read. The 386 map pools the hidden-state shift over the two main
failure classes; this script assigns every failure its class at the aligned line (the
first header Lean printed, 386c's convention) and reports the same failure/plant cells
within each class, for the line's own interval (position +1) and the lines around it.
It also carries the secondary length control: refused lines are short and shorter lines
carry larger shifts, so the same cells are recomputed on pairs whose target lines agree
within 2 tokens. No threshold, bar or verdict is declared; the README states the scope
and the limits.

Inputs (outside Git):
  * the frozen 386 pair map  work/leansignal-380/data/pairs.json
    (canonical digest 6f0b673e..., the map's own pairs), and
  * the map's joined table    work/leansignal-386-printed/table.csv
    (365,327 rows; the map's map.json pins its sha256 4ca042a9...).

Run from the repository root:
    python3 experiments/386l-state-class/read.py
"""

import argparse
import collections
import csv
import hashlib
import json
import statistics
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from leansignal.analysis import failure_class_gap as CG  # noqa: E402
from leansignal.analysis import failure_map as FM  # noqa: E402

PAIRS = Path('work/leansignal-380/data/pairs.json')
TABLE = Path('work/leansignal-386-printed/table.csv')
RECORD = ROOT / 'experiments' / '386l-state-class'
MAP = ROOT / 'experiments' / '386-failure-map'

MAP_DIGEST = '6f0b673ee1426500b5215ba4ed691a7e95e98f3679a2da649c2f7fc481b23b18'
# The printed-convention class counts 386c read on the same population. Pinned so a
# silently different population or classifier fails here instead of in the cells.
CLASS_COUNTS = {'tactic-failed': 1234, 'unsolved-goals': 268, 'other': 249,
                'type-mismatch': 147, 'unknown-name': 61, 'parse': 10}
MIN_CLASS = 20          # failures a class needs in a bank before its cells are reported
POSITIONS = (-2, -1, 0, 1, 2)
BOOT = 2000
SEED = 386

DEFINITION = (
    'Per failing attempt of the 386 first-printed map, classify the error header at the '
    'aligned line in 360\'s six-class vocabulary (386c\'s convention), then describe the '
    'hidden-state shift ||h(b_{T+k}) - h(b_{T+k-1})|| at four quarter-depth layers for the '
    'failure and for its up-to-two matched passing siblings; position +1 spans the rejected '
    'line\'s own tokens. Role cells carry the mean and a 95% theorem-clustered bootstrap '
    'interval (2,000 replicates, seed 386); the ratio is the failure mean over the plant '
    'mean, and a cell is called separated when the two roles\' intervals do not overlap. No '
    'threshold, usability judgement or verdict is declared; this is a post-hoc split of a '
    'map that was read pooled. Secondary length control: the same pair-level ratio on the '
    'pairs whose failure and sibling target lines agree within 2 tokens, since refused '
    'lines are shorter and a shorter line carries a larger shift.')
COLUMNS = ('bank', 'prover', 'split', 'class', 'layer', 'position', 'role', 'n_attempts',
           'n_theorems', 'mean', 'lo', 'hi', 'ratio', 'separated')


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def load_table(path):
    """(bank, theorem, sample, pair_sample, role) -> {k: four layer shifts}, line length.

    The line length is the aligned line's own token count, read from the k=0 boundary row
    (`line_tokens = grid[T][end] - grid[T][start]`); it is the interval the +1 shift spans.
    A sibling is keyed by the failure sample it is planted for.
    """
    shifts = collections.defaultdict(dict)
    line_len = {}
    with open(path, newline='') as fh:
        for r in csv.DictReader(fh):
            if r['position_kind'] != 'line':
                continue
            k = int(r['line_index'])
            key = (r['bank'], r['theorem'], r['sample'], r['pair_sample'], r['role'])
            shifts[key][k] = tuple(
                float(r['hs_shift_l%d' % i]) if r['hs_shift_l%d' % i] else None
                for i in range(1, 5))
            if k == 0:
                line_len[key] = int(r['line_tokens'] or 0)
    return shifts, line_len


def role_values(spec, shifts, line_len, classify=None):
    """Failure and plant shift values and line lengths, per class (or unfiltered).

    Returns (fail, plant, lengths, counts) where fail[(cls, layer, k)] is a
    theorem -> [values] cell, plant likewise; lengths[(cls, role)] lists the aligned
    lines' token counts. `classify` is None for the unfiltered pooled check.
    """
    fail, plant = collections.defaultdict(dict), collections.defaultdict(dict)
    lengths, counts = collections.defaultdict(list), collections.Counter()
    for bank, v in spec['banks'].items():
        for f in v['failures']:
            s = str(f['sample'])
            name = f['name']
            cls = classify[(bank, name, s)] if classify else 'all'
            counts[cls] += 1
            fk = (bank, name, s, s, 'failure')
            if line_len.get(fk):
                lengths[(cls, 'failure')].append(line_len[fk])
            for k, vals in shifts.get(fk, {}).items():
                for li, x in enumerate(vals, 1):
                    if x is not None:
                        fail[(cls, li, k)].setdefault(name, []).append(x)
            for sib in f['sibs']:
                pk = (bank, name, str(sib['sample']), s, 'sibling')
                if line_len.get(pk):
                    lengths[(cls, 'sibling')].append(line_len[pk])
                for k, vals in shifts.get(pk, {}).items():
                    for li, x in enumerate(vals, 1):
                        if x is not None:
                            plant[(cls, li, k)].setdefault(name, []).append(x)
    return fail, plant, lengths, counts


def cells_of(bank, fail, plant, counts, rng):
    """One failure/plant role-cell pair per class x layer x position, ratio and separation.

    A class enters only when the bank holds at least MIN_CLASS failures of it (the gate
    386b/386c use); a cell inside an entered class can still have a smaller n.
    """
    out = []
    for cls in sorted(set(c[0] for c in fail)):
        if counts[cls] < MIN_CLASS:
            continue
        for k in POSITIONS:
            for li in range(1, 5):
                fc, pc = fail[(cls, li, k)], plant[(cls, li, k)]
                if not fc or not pc:
                    continue
                fs, ps = FM.cell_stats(fc, rng), FM.cell_stats(pc, rng)
                sep = fs['lo'] > ps['hi'] or ps['lo'] > fs['hi']
                ratio = fs['mean'] / ps['mean'] if ps['mean'] else None
                for role, st, rt in (('failure', fs, ratio), ('sibling', ps, ratio)):
                    out.append(dict(bank=bank, prover=FM.PROVER[FM.family_of(bank)],
                                    split=FM.BANKS[bank]['split'], **{'class': cls},
                                    layer=li, position=k, role=role,
                                    n_attempts=st['n_attempts'], n_theorems=st['n_theorems'],
                                    mean=st['mean'], lo=st['lo'], hi=st['hi'],
                                    ratio=rt, separated=sep))
    return out


def pooled_check(rows, figure):
    """The unfiltered +1 cells must reproduce the map's own figure cells exactly."""
    fig = {}
    for r in csv.DictReader(open(figure, newline='')):
        if r['signal'].startswith('hs_shift_') and r['position'] == '1':
            fig[(r['bank'], int(r['signal'][-1]), r['role'])] = r
    worst, n = 0.0, 0
    for c in rows:
        key = (c['bank'], c['layer'], c['role'])
        r = fig.get(key)
        if r is None:
            continue
        if int(r['n_attempts']) != c['n_attempts']:
            raise SystemExit('pooled check: n differs for %s: %s vs %s'
                             % (key, r['n_attempts'], c['n_attempts']))
        worst = max(worst, abs(float(r['mean']) - c['mean']))
        n += 1
    return n, worst


def pair_rows(spec, shifts, line_len, printed):
    """One row per (failure, sibling) pair whose two +1 shifts exist: lengths and values."""
    out = []
    for bank, v in spec['banks'].items():
        for f in v['failures']:
            s = str(f['sample'])
            name = f['name']
            cls = printed[(bank, name, s)]
            fk = (bank, name, s, s, 'failure')
            fv = shifts.get(fk, {}).get(1)
            if fv is None or line_len.get(fk) is None:
                continue
            for sib in f['sibs']:
                pk = (bank, name, str(sib['sample']), s, 'sibling')
                pv = shifts.get(pk, {}).get(1)
                if pv is None or line_len.get(pk) is None:
                    continue
                out.append(dict(bank=bank, cls=cls, theorem=name, lf=line_len[fk],
                                lp=line_len[pk], sf=fv, sp=pv))
    return out


def ratio_cell(pairs, layer):
    """Pair-level failure/sibling ratio with a theorem-clustered bootstrap interval.

    Each selected pair contributes one failure and one sibling value (386's length-control convention);
    the interval resamples (bank, theorem) clusters, 2,000 replicates, seed 386.
    """
    if not pairs:
        return None
    f = np.array([p['sf'][layer] for p in pairs], float)
    s = np.array([p['sp'][layer] for p in pairs], float)
    by = collections.defaultdict(list)
    for i, p in enumerate(pairs):
        by[(p['bank'], p['theorem'])].append(i)
    keys = sorted(by)
    reps = []
    rng = np.random.default_rng(SEED)
    for _ in range(BOOT):
        idx = []
        for k in rng.integers(0, len(keys), len(keys)):
            idx.extend(by[keys[k]])
        sub = np.asarray(idx, int)
        if s[sub].mean() == 0:
            continue
        reps.append(f[sub].mean() / s[sub].mean())
    r = float(f.mean() / s.mean())
    ci = [float(np.percentile(reps, 2.5)), float(np.percentile(reps, 97.5))] if reps else None
    return dict(n_pairs=len(pairs), n_theorems=len(keys), ratio=r, ratio_ci=ci,
                failure_mean=float(f.mean()), sibling_mean=float(s.mean()),
                median_failure_line=float(np.median([p['lf'] for p in pairs])),
                median_sibling_line=float(np.median([p['lp'] for p in pairs])))


def rank(x):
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


def length_control(spec, shifts, line_len, printed):
    """Within-class length control: all-pairs versus +-2-token matched ratio, per layer.

    Secondary control written after the read: refused lines are short and a shorter line
    carries a larger shift, so this asks whether the class excess survives matching the
    target lines' token counts. Matches 386's length-control pair-level convention.
    """
    rows = pair_rows(spec, shifts, line_len, printed)
    fcounts = collections.Counter()
    for bank, v in spec['banks'].items():
        for f in v['failures']:
            fcounts[(bank, printed[(bank, f['name'], str(f['sample']))])] += 1
    cells, corr = [], []
    for bank in sorted(spec['banks']):
        for cls in sorted(set(r['cls'] for r in rows if r['bank'] == bank)):
            if fcounts[(bank, cls)] < MIN_CLASS:
                continue
            sub = [r for r in rows if r['bank'] == bank and r['cls'] == cls]
            for li in range(4):
                allc = ratio_cell(sub, li)
                mat = ratio_cell([r for r in sub if abs(r['lf'] - r['lp']) <= 2], li)
                cells.append(dict(bank=bank, **{'class': cls}, layer=li + 1,
                                  all=allc, matched_2tok=mat))
            corr.append(dict(bank=bank, **{'class': cls}, layer=4,
                             spearman_failure=spearman([r['lf'] for r in sub],
                                                       [r['sf'][3] for r in sub]),
                             spearman_sibling=spearman([r['lp'] for r in sub],
                                                       [r['sp'][3] for r in sub])))
    return cells, corr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pairs', type=Path, default=PAIRS)
    ap.add_argument('--table', type=Path, default=TABLE)
    ap.add_argument('--record', type=Path, default=RECORD)
    args = ap.parse_args()

    spec = json.loads(args.pairs.read_text())
    if spec.get('pairs_sha256') != MAP_DIGEST or FM.pairs_digest(spec) != MAP_DIGEST:
        raise SystemExit('pairs do not match the frozen 386 map digest %s' % MAP_DIGEST)
    meta = json.loads((MAP / 'map.json').read_text())
    table_sha = sha_file(args.table)
    if table_sha != meta['provenance']['table_sha256']:
        raise SystemExit('joined table sha256 does not match map.json provenance')
    _, printed = CG.read_classes(spec)
    counts = collections.Counter(printed.values())
    if dict(counts) != CLASS_COUNTS:
        raise SystemExit('printed class counts %s differ from 386c\'s %s'
                         % (dict(counts), CLASS_COUNTS))

    shifts, line_len = load_table(args.table)
    cells, lengths = [], {}
    for bank, v in spec['banks'].items():
        fail, plant, ln, counts = role_values({'banks': {bank: v}}, shifts, line_len, printed)
        cells += cells_of(bank, fail, plant, counts, np.random.default_rng(SEED))
        for (cls, role), xs in ln.items():
            lengths[(bank, cls, role)] = xs
    line_rows = [dict(bank=b, **{'class': c}, role=r, n=len(xs),
                      median=float(statistics.median(xs)), mean=float(np.mean(xs)))
                 for (b, c, r), xs in sorted(lengths.items())]
    len_cells, len_corr = length_control(spec, shifts, line_len, printed)

    pooled = []
    for bank, v in spec['banks'].items():
        fail, plant, _, _ = role_values({'banks': {bank: v}}, shifts, line_len)
        pooled += [c for c in cells_of(bank, fail, plant, collections.Counter({'all': 10**9}), np.random.default_rng(SEED))
                   if c['position'] == 1]
    n_fig, worst = pooled_check(pooled, MAP / 'figure-data.csv')
    if not n_fig or worst > 1e-6:
        raise SystemExit('pooled check failed: %d cells, worst %g' % (n_fig, worst))

    counts_by_bank = collections.defaultdict(collections.Counter)
    for bank, v in spec['banks'].items():
        for f in v['failures']:
            counts_by_bank[bank][printed[(bank, f['name'], str(f['sample']))]] += 1
    doc = dict(definition=DEFINITION,
               provenance=dict(pairs=str(args.pairs), pairs_sha256=MAP_DIGEST,
                               pairs_file_sha256=sha_file(args.pairs),
                               table=str(args.table), table_sha256=table_sha,
                               map_json_sha256=sha_file(MAP / 'map.json'),
                               analysis_module_sha=sha_file(__file__),
                               population=meta['population']),
               class_counts={b: dict(sorted(c.items())) for b, c in sorted(counts_by_bank.items())},
               class_convention='first printed Lean header, 386c\'s convention',
               min_class=MIN_CLASS, positions=list(POSITIONS), seed=SEED, boot=BOOT,
               checks=dict(class_counts_match_386c=True, pooled_cells=n_fig,
                           pooled_max_abs_mean_diff=worst),
               line_lengths=line_rows, length_control=len_cells,
               length_spearman=len_corr, cells=cells)
    args.record.mkdir(parents=True, exist_ok=True)
    (args.record / 'analysis.json').write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')

    print('%d cells, %d line-length rows, %d length-control cells; pooled check %d cells, worst %.2e'
          % (len(cells), len(line_rows), len(len_cells), n_fig, worst))
    for c in cells:
        if c['position'] == 1 and c['role'] == 'failure' and c['layer'] in (1, 4):
            print('%-22s %-14s L%d n=%4d ratio=%.4f %-3s'
                  % (c['bank'], c['class'], c['layer'], c['n_attempts'], c['ratio'],
                     'SEP' if c['separated'] else ''))


if __name__ == '__main__':
    main()
