#!/usr/bin/env python3
"""Q (335): the retry's charge curve -- where it crosses zero, and whether the banks agree.

166/176 measure the final-block redraw's gain (U - Fresh) with the prefix charged at a fraction of
its tokens: 0 (a cache hit), 0.1, 0.3 and 1.0 (full re-prefill). The records report the four points
separately; the claim is a *curve*. This module reads F1's per-theorem replay values -- recomputed
from the retained rows by `experiments/335-charge-curve/extract.py`, whose extraction reproduces
`experiments/176-f1-replication/analysis.json` exactly -- and reports:

  curves         per label and budget: the paired contrast at each charge, with a theorem-clustered
                 percentile interval from one joint draw (the same theorems at every charge)
  monotone       whether the curve is non-increasing in the charge in every label and budget
  heterogeneity  at each operating point, the per-bank contrast beside Cochran's Q, I^2 and the
                 sealed-minus-read difference; the banks are disjoint theorem sets
  crossing       the charge at which the contrast reaches zero (linear between the adjacent points
                 that bracket it), with the bootstrap distribution of that crossing
  halves         the same curve recomputed from blocks k in {0, 1} and k in {2, 3} separately, and
                 the paired difference between the halves -- the block-noise stability check

Nothing is regenerated, no Lean runs, no GPU, no model call: saved rows only. Post hoc and
descriptive (F1's sealed split is already open); no new confirmatory gate is claimed. The `334-...`
seed labels predate this record's renumbering to 335 (the drafted PR number); they are arbitrary
strings kept so the recorded JSON stays reproducible.

Commands:
  --self-test                  synthetic curves (no bank, no record)
  run --out F --per-theorem F  the recorded analysis
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import socket
import sys
import time

for _var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '2')

import numpy as np  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
REF_176 = REPO / 'experiments/176-f1-replication/analysis.json'
CHARGES = (0.0, 0.1, 0.3, 1.0)
BUDGETS = (4, 16)
BOOT = 2000
LABELS = {
    'goedel': ('goedel-proofnet-test', 'goedel-minif2f-test'),
    'goedel-proofnet-test': ('goedel-proofnet-test',),
    'goedel-minif2f-test': ('goedel-minif2f-test',),
    'deepseek-minif2f-test': ('deepseek-minif2f-test',),
}
SEALED, READ = 'goedel-proofnet-test', ('goedel-minif2f-test',)
ALL_BANKS = ('goedel-proofnet-test', 'goedel-minif2f-test', 'deepseek-minif2f-test')


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def seed_of(*parts):
    """F1's seed rule, so the reproduction gate can reuse its bootstrap seeds."""
    return int(sha('/'.join(str(p) for p in parts))[:8], 16)


def key(policy, budget, charge):
    return '%s|%d|%g' % (policy, budget, charge)


# ---------------------------------------------------------------- per-theorem values

def load(path):
    data = json.loads(Path(path).read_text())
    for bank, rows in data['banks'].items():
        n = len(rows['theorems'])
        for k, v in rows.items():
            if k not in ('theorems', 'unit') and len(v) != n:
                raise SystemExit('%s/%s: %d values for %d theorems' % (bank, k, len(v), n))
    return data


def diffs(data, banks, budget, charge):
    """[(bank, per-theorem U - Fresh as a fraction of theorems)] for one operating point."""
    out = []
    for b in banks:
        rows = data['banks'][b]
        u = np.asarray(rows[key('U', budget, charge)], dtype=float)
        f = np.asarray(rows[key('fresh', budget, charge)], dtype=float)
        out.append((b, (u - f) / data['replicates']))
    return out


def point(ds):
    """Pooled contrast in pp of theorems."""
    n = sum(len(d) for _, d in ds)
    return 100.0 * sum(d.sum() for _, d in ds) / n


def f1_bootstrap(data, banks, budget, charge, seed):
    """F1's own bootstrap (reformalise.bootstrap), for the reproduction gate."""
    ds = [d for _, d in diffs(data, banks, budget, charge)]
    rng = np.random.default_rng(seed)
    n = sum(len(d) for d in ds)
    reps = np.zeros(BOOT)
    for d in ds:
        idx = rng.integers(0, len(d), size=(BOOT, len(d)))
        reps += d[idx].sum(axis=1)
    reps = 100 * reps / n
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return dict(point_pp=100.0 * sum(d.sum() for d in ds) / n, lo_pp=float(lo), hi_pp=float(hi),
                theorems=n, point_theorems=sum(d.sum() for d in ds))


def joint_reps(data, banks, budget, seed):
    """(BOOT x CHARGES) pooled contrasts; one theorem draw per bank, shared by every charge."""
    per_charge = [[d for _, d in diffs(data, banks, budget, lam)] for lam in CHARGES]
    rng = np.random.default_rng(seed)
    idx = [rng.integers(0, len(per_charge[0][i]), size=(BOOT, len(per_charge[0][i])))
           for i in range(len(banks))]
    n = sum(len(d) for d in per_charge[0])
    reps = np.zeros((BOOT, len(CHARGES)))
    for j in range(len(CHARGES)):
        for i in range(len(banks)):
            reps[:, j] += per_charge[j][i][idx[i]].sum(axis=1)
    return 100 * reps / n, per_charge, n


def sign_of(point_pp, lo, hi):
    return '+' if lo > 0 else '-' if hi < 0 else '0'


def curve(data, banks, budget, seed):
    """The four points with joint-bootstrap intervals and their resolved sign."""
    reps, per_charge, n = joint_reps(data, banks, budget, seed)
    out = []
    for j, lam in enumerate(CHARGES):
        p = 100.0 * sum(d.sum() for d in per_charge[j]) / n
        lo, hi = np.percentile(reps[:, j], [2.5, 97.5])
        out.append(dict(charge=lam, point_pp=p, lo_pp=float(lo), hi_pp=float(hi),
                        sign=sign_of(p, lo, hi), theorems=n))
    return out, reps


# ---------------------------------------------------------------- the curve's shape

def monotone(curve_points):
    """True when the contrast never rises as the charge rises."""
    ys = [c['point_pp'] for c in curve_points]
    return all(b <= a + 1e-12 for a, b in zip(ys, ys[1:]))


def crossing(values, charges=CHARGES):
    """Charge where a piecewise-linear curve through `values` reaches zero, or None."""
    for i in range(len(values) - 1):
        a, b = float(values[i]), float(values[i + 1])
        if a > 0 >= b:
            return charges[i] + (charges[i + 1] - charges[i]) * a / (a - b)
        if a <= 0 < b:
            return charges[i] + (charges[i + 1] - charges[i]) * (-a) / (b - a)
    return None


def crossing_summary(curve_points, reps):
    """Point crossing and the bootstrap distribution of it, with the censored shares stated."""
    pts = [c['point_pp'] for c in curve_points]
    point = crossing(pts)
    xs = [crossing(row) for row in reps]
    inside = [x for x in xs if x is not None]
    above = sum(1 for row in reps if row[0] > 0 and crossing(row) is None and row[-1] > 0)
    below = sum(1 for row in reps if crossing(row) is None and row[-1] <= 0)
    out = dict(point=point, share_in_range=len(inside) / len(xs),
               share_still_positive_at_last=above / len(xs), share_never_positive=below / len(xs))
    if inside:
        lo, hi = np.percentile(inside, [2.5, 97.5])
        out.update(lo=float(lo), hi=float(hi), median=float(np.median(inside)))
    return out


def chi2_sf(x, df):
    """Survival function of chi-square. df = 1, 2 are exact (the case here: three banks)."""
    if df == 1:
        return math.erfc(math.sqrt(x / 2))
    if df == 2:
        return math.exp(-x / 2)
    # Wilson-Hilferty normal approximation for larger df.
    z = ((x / df) ** (1 / 3) - (1 - 2 / (9 * df))) / math.sqrt(2 / (9 * df))
    return 0.5 * math.erfc(z / math.sqrt(2))


def heterogeneity(points, ses):
    """Cochran's Q, I^2 and p over k independent estimates (disjoint theorem sets)."""
    points, ses = np.asarray(points, float), np.asarray(ses, float)
    w = 1 / np.square(ses)
    pooled = float(np.sum(w * points) / np.sum(w))
    q = float(np.sum(np.square((points - pooled) / ses)))
    df = len(points) - 1
    return dict(pooled_pp=pooled, Q=q, df=df, p_value=chi2_sf(q, df),
                I2=max(0.0, (q - df) / q) if q > 0 else 0.0)


def bank_table(data, banks, budget, charge, seed):
    """Per-bank point + interval, the heterogeneity test and sealed-minus-read."""
    per_charge = [d for _, d in diffs(data, banks, budget, charge)]
    rng = np.random.default_rng(seed)
    idx = [rng.integers(0, len(d), size=(BOOT, len(d))) for d in per_charge]
    reps = np.stack([100 * d[i].sum(axis=1) / len(d) for d, i in zip(per_charge, idx)])
    rows = {}
    for i, b in enumerate(banks):
        lo, hi = np.percentile(reps[i], [2.5, 97.5])
        p = 100.0 * float(per_charge[i].sum()) / len(per_charge[i])
        rows[b] = dict(point_pp=p, lo_pp=float(lo), hi_pp=float(hi), se_pp=float(reps[i].std(ddof=1)),
                       theorems=len(per_charge[i]), sign=sign_of(p, lo, hi))
    het = heterogeneity([rows[b]['point_pp'] for b in banks], [rows[b]['se_pp'] for b in banks])
    out = dict(banks=rows, theorems=sum(len(d) for d in per_charge), **het)
    read = [b for b in READ if b in banks]
    if SEALED in banks and read:
        i_s = banks.index(SEALED)
        idxs = [banks.index(b) for b in read]
        read_rep = sum(reps[i] * len(per_charge[i]) for i in idxs) / sum(len(per_charge[i]) for i in idxs)
        diff = reps[i_s] - read_rep
        lo, hi = np.percentile(diff, [2.5, 97.5])
        n_read = sum(len(per_charge[i]) for i in idxs)
        point = 100.0 * float(per_charge[i_s].sum()) / len(per_charge[i_s]) - \
            100.0 * sum(float(per_charge[i].sum()) for i in idxs) / n_read
        out['sealed_minus_read'] = dict(point_pp=point, lo_pp=float(lo), hi_pp=float(hi),
                                        sign=sign_of(point, float(lo), float(hi)),
                                        banks=[SEALED] + read)
    return out


def halves_summary(a, b, label_banks):
    """The paired difference between the two block halves at every operating point."""
    out = {}
    for budget in BUDGETS:
        for lam in CHARGES:
            da = [d for _, d in diffs(a, label_banks, budget, lam)]
            db = [d for _, d in diffs(b, label_banks, budget, lam)]
            diff = [x - y for x, y in zip(da, db)]
            rng = np.random.default_rng(seed_of('334-half-diff', '-'.join(label_banks), budget, lam))
            idx = rng.integers(0, len(diff[0]), size=(BOOT, len(diff[0])))
            reps = 100 * sum(d[idx].sum(axis=1) for d in diff) / sum(len(d) for d in diff)
            lo, hi = np.percentile(reps, [2.5, 97.5])
            point = 100.0 * sum(float(d.sum()) for d in diff) / sum(len(d) for d in diff)
            out['%d|%g' % (budget, lam)] = dict(point_pp=point, lo_pp=float(lo),
                                                hi_pp=float(hi), sign=sign_of(point, lo, hi))
    return out


# ---------------------------------------------------------------- the recorded analysis

def run(per_theorem, halves, out_path):
    t0, c0 = time.time(), time.process_time()
    data = load(per_theorem)
    ref = json.loads(REF_176.read_text())
    res = {'record': 335, 'question': 'where does the retry\'s charge curve cross zero, and do the '
                                     'banks agree?', 'unit': 'pp of theorems', 'post_hoc': True,
           'population': {lab: dict(banks=list(banks), theorems=sum(
               len(data['banks'][b]['theorems']) for b in banks)) for lab, banks in LABELS.items()},
           'curves': {}, 'monotone': {}, 'crossing': {}, 'heterogeneity': {}}

    gate_bad, gate_cells, max_point, max_iv = 0, 0, 0.0, 0.0
    for lab, banks in LABELS.items():
        res['curves'][lab] = {}
        res['crossing'][lab] = {}
        for budget in BUDGETS:
            pts, reps = curve(data, banks, budget, seed_of('334-boot', lab, budget))
            res['curves'][lab][str(budget)] = pts
            res['monotone']['%s|%d' % (lab, budget)] = monotone(pts)
            res['crossing'][lab][str(budget)] = crossing_summary(pts, reps)
            for lam in CHARGES:
                pub = ref['all_differences'].get('U-fresh|%s|b%d|c%g' % (lab, budget, lam))
                if pub is None:
                    continue
                got = f1_bootstrap(data, banks, budget, lam, seed_of('f1-boot', lab, budget, lam, 'U', 'fresh'))
                gate_cells += 1
                max_point = max(max_point, abs(got['point_pp'] - pub['point_pp']))
                max_iv = max(max_iv, abs(got['lo_pp'] - pub['lo_pp']), abs(got['hi_pp'] - pub['hi_pp']))
                if not (abs(got['point_pp'] - pub['point_pp']) < 1e-9 and abs(got['theorems'] - pub['theorems']) == 0
                        and abs(got['lo_pp'] - pub['lo_pp']) < 1e-6 and abs(got['hi_pp'] - pub['hi_pp']) < 1e-6):
                    gate_bad += 1
        for budget in BUDGETS:
            for lam in CHARGES:
                res['heterogeneity']['%d|%g' % (budget, lam)] = bank_table(
                    data, ALL_BANKS, budget, lam, seed_of('334-het', budget, lam))
    res['gate'] = dict(cells=gate_cells, failed=gate_bad, max_abs_point_diff_pp=max_point,
                       max_abs_interval_diff_pp=max_iv, reference='experiments/176-f1-replication/analysis.json',
                       passed=gate_bad == 0)
    if gate_bad:
        raise SystemExit('gate failed: %d of %d cells' % (gate_bad, gate_cells))

    res['resolved'] = {lab: {'%d|%g' % (b, lam): rows_sign(res['curves'][lab][str(b)], lam)
                             for b in BUDGETS for lam in CHARGES} for lab in LABELS}
    if halves:
        a, b = load(halves['01']), load(halves['23'])
        res['halves'] = {'curves': {}, 'monotone': {}, 'crossing': {}, 'difference': {}}
        for lab, banks in LABELS.items():
            res['halves']['curves'][lab] = {}
            res['halves']['crossing'][lab] = {}
            for budget in BUDGETS:
                pa, ra = curve(a, banks, budget, seed_of('334-half-01', lab, budget))
                pb, rb = curve(b, banks, budget, seed_of('334-half-23', lab, budget))
                res['halves']['curves'][lab][str(budget)] = {'01': pa, '23': pb}
                res['halves']['monotone']['%s|%d' % (lab, budget)] = {
                    '01': monotone(pa), '23': monotone(pb)}
                res['halves']['crossing'][lab][str(budget)] = {
                    '01': crossing_summary(pa, ra), '23': crossing_summary(pb, rb)}
            res['halves']['difference'][lab] = halves_summary(a, b, banks)
    res['compute'] = dict(phase='CPU only: no GPU, no Lean, no model call, no API',
                          wall_seconds=round(time.time() - t0, 1),
                          cpu_seconds=round(time.process_time() - c0, 1),
                          peak_rss_mb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
                          host=socket.gethostname(),
                          per_theorem_sha=hashlib.sha256(Path(per_theorem).read_bytes()).hexdigest(),
                          halves_sha=({k: hashlib.sha256(Path(v).read_bytes()).hexdigest()
                                       for k, v in halves.items()} if halves else {}),
                          orderings=data['replicates'], bootstrap=BOOT)
    text = json.dumps(res, indent=1, sort_keys=True)
    if out_path:
        Path(out_path).write_text(text + '\n')
        print('wrote', out_path)
    return res


def rows_sign(points, lam):
    for c in points:
        if c['charge'] == lam:
            return c['sign']
    raise KeyError(lam)


def self_test():
    # a known linear curve: 2, 1, 0.5, -1 at charges 0, .1, .3, 1 -> crossing 0.3 + 0.5/1.5*0.7
    pts = [dict(charge=c, point_pp=p) for c, p in zip(CHARGES, (2.0, 1.0, 0.5, -1.0))]
    assert abs(crossing([c['point_pp'] for c in pts]) - (0.3 + 0.5 / 1.5 * 0.7)) < 1e-12
    assert monotone(pts) and not monotone(list(reversed(pts)))
    assert crossing([1.0, 1.0, 1.0, 1.0]) is None
    assert crossing([-1.0, -1.0, -1.0, -1.0]) is None
    # heterogeneity: identical estimates -> Q = 0; a 3-sigma spread -> p small
    same = heterogeneity([1.0, 1.0, 1.0], [0.5, 0.5, 0.5])
    assert abs(same['Q']) < 1e-12 and same['p_value'] == 1.0
    spread = heterogeneity([1.0, 2.0, 4.0], [0.5, 0.5, 0.5])
    assert spread['Q'] > 10 and spread['p_value'] < 0.01 and spread['I2'] > 0.5, spread
    assert abs(chi2_sf(0.0, 2) - 1.0) < 1e-12 and abs(chi2_sf(5.991, 2) - 0.05) < 1e-3
    # crossing_summary: every replicate crosses; censored shares are 0
    reps = np.tile(np.array([2.0, 1.0, 0.5, -1.0]), (100, 1))
    s = crossing_summary(pts, reps)
    assert s['share_in_range'] == 1.0 and s['lo'] == s['hi'] == s['point']
    # monotone survivors are counted as "still positive at the last charge"
    pts2 = [dict(charge=c, point_pp=p) for c, p in zip(CHARGES, (2.0, 1.5, 1.0, 0.5))]
    reps2 = np.tile(np.array([2.0, 1.5, 1.0, 0.5]), (100, 1))
    s2 = crossing_summary(pts2, reps2)
    assert s2['point'] is None and s2['share_still_positive_at_last'] == 1.0
    # a synthetic record round-trips through diffs/point/curve, and the gate's two paths agree
    data = {'replicates': 10, 'banks': {}}
    rng = np.random.default_rng(7)
    for b in LABELS['goedel']:
        rows = {'theorems': ['t%d' % i for i in range(50)]}
        for budget in BUDGETS:
            for lam in CHARGES:
                u = rng.integers(0, 11, size=50)
                f = rng.integers(0, 11, size=50)
                rows[key('U', budget, lam)] = u.tolist()
                rows[key('fresh', budget, lam)] = f.tolist()
        data['banks'][b] = rows
    d = diffs(data, LABELS['goedel'], 4, 0.1)
    assert abs(point(d) - 100 * sum(x.sum() for _, x in d) / 100) < 1e-12
    bs = f1_bootstrap(data, LABELS['goedel'], 4, 0.1, seed_of('x'))
    assert abs(bs['point_pp'] - point(d)) < 1e-9 and bs['theorems'] == 100
    cur, reps3 = curve(data, LABELS['goedel'], 16, seed_of('y'))
    assert len(cur) == len(CHARGES) and reps3.shape == (BOOT, len(CHARGES))
    tab = bank_table(data, LABELS['goedel'], 4, 0.3, seed_of('z'))
    assert set(tab['banks']) == set(LABELS['goedel']) and tab['theorems'] == 100
    assert set(('Q', 'df', 'p_value', 'I2')) <= set(tab)
    exact = point(diffs(data, (LABELS['goedel'][0],), 4, 0.3))
    assert abs(tab['banks'][LABELS['goedel'][0]]['point_pp'] - exact) < 1e-9
    assert tab['sealed_minus_read']['lo_pp'] <= tab['sealed_minus_read']['hi_pp']
    print('charge_curve self-test: ok')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('run', nargs='?')
    ap.add_argument('--per-theorem', type=Path, help='extract.py --half all output')
    ap.add_argument('--halves', nargs='*', default=[], metavar='LABEL=PATH',
                    help='split-half inputs, e.g. 01=halves-01.json 23=halves-23.json')
    ap.add_argument('--out', type=Path)
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.per_theorem:
        raise SystemExit('run needs --per-theorem')
    halves = dict(x.split('=', 1) for x in a.halves)
    res = run(a.per_theorem, halves, a.out)
    print(json.dumps({k: res[k] for k in ('gate', 'monotone', 'crossing', 'compute')}, indent=1)[:8000])
    return 0


if __name__ == '__main__':
    sys.exit(main())
