#!/usr/bin/env python3
"""394: do the token, state and attention marks at Lean's refused line coincide?

The 386 map's three step-level channels, crossed pair by pair on one population. The token
mark (Δ, the line-probability gap) and the state mark (D, the within-attempt shift contrast)
are imported from [389](../../experiments/389-rejection-cases/cases.py) rather than
re-derived; the attention mark (A) is read from the 386b extraction this record ran on the
map's own pairs. Observation only: no threshold, usability bar or verdict.

Commands (from the repository root):
    python3 experiments/394-attention-cross/cross.py self-test
    python3 experiments/394-attention-cross/cross.py analyse \
        --data work/leansignal-394/data \
        --features work/leansignal-394/features \
        --freeze experiments/394-attention-cross/freeze.json \
        --out experiments/394-attention-cross/analysis.json
"""
import argparse
import collections
import hashlib
import importlib.util
import json
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from leansignal.features import failure_attention as fa

CASES = HERE.parent / '389-rejection-cases' / 'cases.py'
PLAN = HERE / 'PLAN.md'
BOOT = 2000
SEED = 394
BANKS = ('goedel-minif2f', 'goedel-minif2f-test', 'deepseek-minif2f', 'deepseek-minif2f-test')
PRE = fa.GROUPS.index('prompt_pre')
OWN = fa.GROUPS.index('own_line')
ENT = fa.METRICS.index('entropy')
DEEP = -1          # deepest quarter-depth layer in the extraction's sorted layer list
CONTROLS = ('log_prefix', 'line_diff')
# A pair's four attention quantities: preamble mass at the line's own query set, the line's own
# mass, the attention entropy, and the preamble mass at the `dec` token (the plan's secondary).
A_KEYS = ('A_pre', 'A_own', 'A_ent', 'A_dec')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load_cases():
    """389's module, so Δ and D are its construction and not re-derived here."""
    spec = importlib.util.spec_from_file_location('rejection_cases_389', CASES)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def role_key(role):
    return json.dumps(role['qlines'], sort_keys=True)


def attempt_metrics(z, qlines):
    """The four attention quantities at the deepest layer, heads averaged.

    `A_pre` is the prompt-preamble mass at the line's own query set (the primary mark);
    `A_own` the line's own mass; `A_ent` the attention entropy; `A_dec` the preamble mass
    at the `dec` token, the token whose row predicts the line's first token (the plan's
    secondary). One `attempt_values` call serves all four."""
    vals = fa.attempt_values(z, qlines)
    dec = vals.get('dec')
    return dict(A_pre=float(vals['0'][DEEP, PRE]),
                A_own=float(vals['0'][DEEP, OWN]),
                A_ent=float(vals['0'][DEEP, ENT]),
                A_dec=None if dec is None else float(dec[DEEP, PRE]))


def collect_attention(spec, features):
    """{(bank, name, sample, role-qline-key): metrics or None}; one array load per attempt."""
    roles = collections.defaultdict(list)
    for bank, v in spec['banks'].items():
        for r in v['pairs']:
            for role in [r] + r['sibs']:
                roles[(bank, r['name'], role['sample'])].append(role)
    out, missing = {}, collections.Counter()
    for (bank, name, sample), rs in sorted(roles.items()):
        try:
            z = fa.load_features(features, fa.family_of(bank), bank, name, sample)
        except FileNotFoundError:
            missing[bank] += 1
            z = None
        for role in rs:
            out[((bank, name, sample), role_key(role))] = (
                None if z is None else attempt_metrics(z, role['qlines']))
    return out, dict(missing)


def pair_attention_rows(spec, attention):
    """{(bank, theorem, failure, sibling): {A_pre, A_own, A_ent, A_dec} or None}."""
    out = {}
    for bank, v in spec['banks'].items():
        for r in v['pairs']:
            f = attention[((bank, r['name'], r['sample']), role_key(r))]
            for s in r['sibs']:
                p = attention[((bank, r['name'], s['sample']), role_key(s))]
                if f is None or p is None:
                    out[(bank, r['name'], r['sample'], s['sample'])] = None
                    continue
                out[(bank, r['name'], r['sample'], s['sample'])] = {
                    k: None if f[k] is None or p[k] is None else f[k] - p[k] for k in A_KEYS}
    return out


def grid_line_tokens(grid, line):
    _boundary, start, end = grid[int(line)]
    return int(end) - int(start)


def grid_line_start(grid, line):
    spans = [(int(st), int(en)) for _b, st, en in grid]
    return int(fa.qlines(spans, int(line))['0']['q'][0])


def join_rows(map_spec, att_rows, cases):
    """389's pair rows plus the four attention marks and the two controls.

    A row enters the read when Δ, D and the primary attention mark A_pre are all measurable
    (the plan's rule); A_dec is a secondary and may be missing without dropping the row."""
    classes = cases.load_classes(map_spec)
    means, shifts, _lens = cases.load_table()
    rows = cases.pair_rows(map_spec, classes, means, shifts)
    out, excluded = [], collections.Counter()
    grids = {b: v['lines'] for b, v in map_spec['banks'].items()}
    for row in rows:
        bank = row['bank']
        a = att_rows[(bank, row['theorem'], row['failure_sample'], row['sibling_sample'])]
        if row['D'] is None:
            excluded['no_state'] += 1
            continue
        if a is None:
            excluded['no_attention'] += 1
            continue
        fg = grids[bank][row['theorem'] + '#' + row['failure_sample']]
        sg = grids[bank][row['theorem'] + '#' + row['sibling_sample']]
        row = dict(row)
        row.update(A_pre=a['A_pre'], A_own=a['A_own'], A_ent=a['A_ent'], A_dec=a['A_dec'],
                   log_prefix=float(np.log((grid_line_start(fg, row['failure_line']) + 1.0) /
                                           (grid_line_start(sg, row['sibling_line']) + 1.0))),
                   line_diff=float(grid_line_tokens(fg, row['failure_line']) -
                                   grid_line_tokens(sg, row['sibling_line'])))
        out.append(row)
    return out, dict(excluded)


def _boot_clusters(rows, stat, seed=SEED, boot=BOOT):
    by = collections.defaultdict(list)
    for i, r in enumerate(rows):
        by[r['theorem']].append(i)
    names = sorted(by)
    idx = [np.asarray(by[n], int) for n in names]
    rng = np.random.default_rng(seed)
    reps = []
    for _ in range(boot):
        pick = rng.integers(0, len(names), len(names))
        reps.append(stat([rows[i] for i in np.concatenate([idx[k] for k in pick])]))
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return float(stat(rows)), float(lo), float(hi)


def _pearson(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) < 3 or np.std(x) == 0 or np.std(y) == 0:
        return float('nan')
    return float(np.corrcoef(x, y)[0, 1])


def _residuals(y, controls):
    X = np.column_stack([np.ones(len(y))] + controls)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return y - X @ beta


def partial_r(rows, x_key, y_key):
    x = np.asarray([r[x_key] for r in rows], float)
    y = np.asarray([r[y_key] for r in rows], float)
    ctl = [np.asarray([r[c] for r in rows], float) for c in CONTROLS]
    return _pearson(_residuals(x, ctl), _residuals(y, ctl))


def _marked(row, key):
    return row[key] > 0 if key != 'delta' else row[key] < 0


def cell(rows):
    """Shares with intervals, excess over independence, r and the partial r for the pairs."""
    out = {'n': len(rows)}
    for name, key in (('delta', 'delta'), ('state', 'D'), ('attention', 'A_pre')):
        out[name + '_share'] = _boot_clusters(
            rows, lambda sel, key=key: float(np.mean([_marked(r, key) for r in sel])))
    for pair, ka in (('delta_attention', 'delta'), ('state_attention', 'D')):
        def stat(sel, ka=ka):
            a = np.asarray([_marked(r, ka) for r in sel], float)
            b = np.asarray([_marked(r, 'A_pre') for r in sel], float)
            return float(np.mean(a * b) - np.mean(a) * np.mean(b))
        out[pair] = dict(
            observed=float(np.mean([_marked(r, ka) and _marked(r, 'A_pre') for r in rows])),
            expected=float(np.mean([_marked(r, ka) for r in rows]) *
                           np.mean([_marked(r, 'A_pre') for r in rows])),
            excess=_boot_clusters(rows, stat),
            r=_boot_clusters(rows, lambda sel, ka=ka: _pearson(
                [r[ka] for r in sel], [r['A_pre'] for r in sel])),
            partial_r=_boot_clusters(rows, lambda sel, ka=ka: partial_r(sel, ka, 'A_pre')))
    for name, key in (('attention_own', 'A_own'), ('attention_entropy', 'A_ent'),
                      ('attention_dec', 'A_dec')):
        sub = [r for r in rows if r.get(key) is not None]
        out[name] = dict(
            n=len(sub),
            share=_boot_clusters(
                sub, lambda sel, key=key: float(np.mean([r[key] > 0 for r in sel])))
            if sub else None,
            r=_boot_clusters(sub, lambda sel, key=key: _pearson(
                [r['delta'] for r in sel], [r[key] for r in sel])) if len(sub) >= 3 else None)
    return out


def decision(out, pair='delta_attention'):
    """Apply the plan's declared rule across the four headline cells of the primary class.

    Partly shared when the excess's lower bound is above zero in all four banks; no detectable
    dependence when it is at or below zero in at least three. The second outcome is not a
    separateness claim: one shared cause seen through two imperfect detectors produces the same
    near-product joint share as two causes (the plan's AMENDMENT). Anything else, or a
    missing/degenerate bank, is not resolved and is reported, not filled in."""
    los, missing = [], []
    for bank in BANKS:
        c = out['banks'][bank]
        if not c.get('n'):
            missing.append(bank)
            continue
        lo = c[pair]['excess'][1]
        if not np.isfinite(lo):
            missing.append(bank)
            continue
        los.append(float(lo))
    if missing:
        return dict(pair=pair, outcome='not resolved', lower_bounds=los, missing=missing,
                    rule='needs a finite lower bound in all four banks')
    above = sum(lo > 0 for lo in los)
    if above == 4:
        outcome = 'partly shared'
    elif sum(lo <= 0 for lo in los) >= 3:
        outcome = 'no detectable dependence'
    else:
        outcome = 'not resolved'
    return dict(pair=pair, outcome=outcome, lower_bounds=los)


def analyse(rows):
    out = {'definition': 'per-bank pair-level cells on the map\'s pairs; Δ from 389, '
                         'A_pre the primary attention mark; excess = joint − product of the '
                         'marginals; theorem-clustered 95%% intervals, %d replicates seed %d'
                         % (BOOT, SEED),
           'banks': {}, 'all_classes': {}, 'by_class': {}, 'counts': {}}
    for bank in BANKS:
        sel = [r for r in rows if r['bank'] == bank]
        headline = [r for r in sel if r['cls'] == 'tactic-failed']
        out['banks'][bank] = cell(headline) if headline else {'n': 0}
        out['all_classes'][bank] = cell(sel) if sel else {'n': 0}
        out['counts'][bank] = dict(
            all=len(sel), tactic_failed=len(headline),
            by_class=dict(sorted(collections.Counter(r['cls'] for r in sel).items())))
        for cls in sorted({r['cls'] for r in sel}):
            sub = [r for r in sel if r['cls'] == cls]
            out['by_class'].setdefault(cls, {})[bank] = cell(sub)
    out['pooled'] = cell(rows) if rows else {'n': 0}   # reading only, never the claim
    out['decision'] = dict(primary=decision(out, 'delta_attention'),
                           descriptive_state=decision(out, 'state_attention'))
    return out


def phase_analyse(args):
    freeze, spec = fa.check_freeze(args.freeze, args.data)
    if freeze.get('record_plan') != sha(PLAN.read_bytes()):
        raise SystemExit('this record\'s plan does not match the freeze: the pre-registration '
                         'was edited after the freeze; re-run pairs_from_map.py build to re-freeze '
                         'before reading')
    cases = load_cases()
    map_spec = cases.load_pairs()
    want = {(b, r['name'], str(r['sample']), str(s['sample']))
            for b, v in map_spec['banks'].items() for r in v['failures'] for s in r['sibs']}
    got_list = [(b, r['name'], r['sample'], s['sample'])
                for b, v in spec['banks'].items() for r in v['pairs'] for s in r['sibs']]
    got = set(got_list)
    if len(got) != len(got_list):
        raise SystemExit('the pairs file names %d duplicate pair rows' % (len(got_list) - len(got)))
    if want != got:
        raise SystemExit('the pairs file does not name the map\'s pairs: %d missing, %d extra'
                         % (len(want - got), len(got - want)))
    attention, missing = collect_attention(spec, args.features)
    if missing:
        raise SystemExit('partial read refused: no arrays for %s' % missing)
    rows, excluded = join_rows(map_spec, pair_attention_rows(spec, attention), cases)
    out = analyse(rows)
    out['inputs'] = dict(pairs=spec['pairs_sha256'], freeze=freeze['freeze_sha256'],
                         map_pairs=cases.MAP_DIGEST, n_pairs=len(rows), excluded=excluded)
    pathlib.Path(args.out).write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    print(json.dumps({b: {'n': c['n'], 'all': out['counts'][b]['all']}
                      for b, c in out['banks'].items()}, sort_keys=True))
    print('excluded', excluded, flush=True)
    print('decision', json.dumps(out['decision'], sort_keys=True), flush=True)


def self_test():
    # partial r must remove a common driver that inflates the raw correlation
    rng = np.random.default_rng(7)
    z = rng.normal(size=400)
    x = z + 0.3 * rng.normal(size=400)
    y = z + 0.3 * rng.normal(size=400)
    w = z + 0.3 * rng.normal(size=400)
    rows = [dict(delta=float(a), D=float(b), A_pre=float(c), A_own=float(c), A_ent=0.0,
                 log_prefix=float(zz), line_diff=float(zz), theorem='t%d' % (i % 20), cls='c')
            for i, (a, b, c, zz) in enumerate(zip(x, y, w, z))]
    raw = _pearson([r['delta'] for r in rows], [r['A_pre'] for r in rows])
    part = partial_r(rows, 'delta', 'A_pre')
    assert raw > 0.35 and abs(part) < raw / 4, (raw, part)
    # contingency arithmetic: a 2x2 with one joint cell of four gives excess 0.25 - 0.125
    rows2 = [dict(delta=-1.0, A_pre=1.0), dict(delta=-1.0, A_pre=-1.0),
             dict(delta=1.0, A_pre=-1.0), dict(delta=1.0, A_pre=-1.0)]
    a = np.asarray([_marked(r, 'delta') for r in rows2], float)
    b = np.asarray([_marked(r, 'A_pre') for r in rows2], float)
    assert abs((np.mean(a * b) - np.mean(a) * np.mean(b)) - 0.125) < 1e-12
    # a tiny extraction array: one load, heads averaged, deepest layer, the three metrics
    tmp = pathlib.Path('/var/tmp/ls394-selftest')
    (tmp / 'goedel').mkdir(parents=True, exist_ok=True)
    mass = np.zeros((2, 2, 2, len(fa.GROUPS)), np.float32)
    mass[0, 1, :, PRE] = 1.0          # first query token, deepest layer: all on prompt_pre
    mass[1, 1, :, OWN] = 1.0          # second query token, deepest layer: all on own_line
    np.savez(tmp / 'goedel' / 'goedel-minif2f.t.0.npz',
             frames=np.asarray([5, 6], np.int32), lines=np.asarray([5, 5], np.int32),
             layers=np.asarray([0, 1], np.int16), mass=mass,
             sub=np.zeros((2, 2, 2, 2), np.float32),
             entropy=np.zeros((2, 2, 2), np.float32), top1=np.zeros((2, 2, 2), np.float32))
    z = fa.load_features(tmp, 'goedel', 'goedel-minif2f', 't', '0')
    m = attempt_metrics(z, {'0': dict(q=[5, 7], line=5), 'dec': dict(q=[5, 6], line=5)})
    assert abs(m['A_pre'] - 0.5) < 1e-9 and abs(m['A_own'] - 0.5) < 1e-9, m
    assert abs(m['A_dec'] - 1.0) < 1e-9, m      # the dec frame is the first one only
    # a pair's attention mark is failure minus that pair's sibling, per role row
    ql = {'0': dict(q=[5, 7], line=5)}
    spec1 = {'banks': {'b': {'pairs': [dict(name='t', sample='0', qlines=ql,
                                           sibs=[dict(name='t', sample='1', qlines=ql)])]}}}
    attention = {((('b', 't', '0')), role_key(dict(qlines=ql))): dict(
                     A_pre=0.10, A_own=-0.2, A_ent=0.0, A_dec=None),
                 ((('b', 't', '1')), role_key(dict(qlines=ql))): dict(
                     A_pre=0.04, A_own=-0.5, A_ent=0.1, A_dec=None)}
    pair = pair_attention_rows(spec1, attention)[('b', 't', '0', '1')]
    assert abs(pair['A_pre'] - 0.06) < 1e-12 and abs(pair['A_own'] - 0.3) < 1e-12, pair
    assert pair['A_dec'] is None, pair
    # the analyse path itself must run (a format or key error used to fire only on real data)
    rows3 = [dict(bank=b, cls='tactic-failed', theorem='t%d' % (i % 3 == 0 and 1 or 2),
                  delta=(-1.0 if i % 2 else 1.0), D=(1.0 if i % 3 else -1.0),
                  A_pre=(1.0 if i % 2 else -1.0), A_own=0.0, A_ent=0.0, A_dec=None,
                  log_prefix=0.0, line_diff=0.0)
             for b in BANKS[:2] for i in range(6)]
    out = analyse(rows3)
    assert out['banks'][BANKS[0]]['n'] == 6 and out['banks'][BANKS[2]]['n'] == 0, out['counts']
    assert out['decision']['primary']['outcome'] == 'not resolved', out['decision']
    assert abs(out['banks'][BANKS[0]]['delta_attention']['excess'][0] - 0.25) < 1e-12, \
        out['banks'][BANKS[0]]['delta_attention']['excess']
    # the amended vocabulary: four positive lower bounds are a shared component, three at or
    # below zero are no detectable dependence (never separatateness), and a missing bank is
    # not resolved
    def fake(los, ns=None):
        banks = {}
        for i, bank in enumerate(BANKS):
            n = 10 if ns is None else ns[i]
            banks[bank] = {'n': n}
            if n:
                banks[bank]['delta_attention'] = {'excess': (0.0, los[i], 0.1)}
        return {'banks': banks}
    assert decision(fake([0.01, 0.02, 0.03, 0.04]))['outcome'] == 'partly shared'
    assert decision(fake([0.01, -0.01, -0.02, 0.0]))['outcome'] == 'no detectable dependence'
    assert decision(fake([0.01, -0.01, 0.02, 0.03]))['outcome'] == 'not resolved'
    assert decision(fake([0.01, 0.02, 0.03, 0.04], [10, 10, 0, 10]))['outcome'] == 'not resolved'
    print('cross self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='phase', required=True)
    a = sub.add_parser('analyse')
    a.add_argument('--data', type=pathlib.Path, required=True)
    a.add_argument('--features', type=pathlib.Path, required=True)
    a.add_argument('--freeze', type=pathlib.Path, required=True)
    a.add_argument('--out', type=pathlib.Path, required=True)
    sub.add_parser('self-test')
    args = p.parse_args()
    if args.phase == 'analyse':
        return phase_analyse(args)
    return self_test()


if __name__ == '__main__':
    main()
