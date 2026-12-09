#!/usr/bin/env python3
"""389: what the failure mark looks like in one attempt, and how often it is there.

The 386 map reports means over 1,969 paired failures. This record re-reads the same
frozen pairs at the level of the pair: one token-logprob difference and one
within-attempt hidden-state spike per failure/sibling pair, a per-bank distribution,
and one worked case per bank chosen by the median of that distribution (not by how
convincing it looks).

Read-only and post-hoc. It reproduces, from the same table and pairs, the map's own
per-pair quantities; it declares no threshold, bar or verdict.

Commands (from the repository root):
    python3 experiments/389-rejection-cases/cases.py self-test
    python3 experiments/389-rejection-cases/cases.py analyse
"""
import argparse
import collections
import csv
import json
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from leansignal.analysis.error_localisation import BANKS, sha_text
from leansignal.analysis.failure_class_gap import class_of_printed
from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes
from leansignal.harness.rollouts import full_code, read_jsonl

HERE = pathlib.Path(__file__).resolve().parent
PAIRS = pathlib.Path('work/leansignal-386/data-printed/pairs.json')
TABLE = pathlib.Path('work/leansignal-386-printed/table.csv')
MAP_DIGEST = '6f0b673ee1426500b5215ba4ed691a7e95e98f3679a2da649c2f7fc481b23b18'
CLASS = 'tactic-failed'
BANKS_ORDER = ('goedel-minif2f', 'goedel-minif2f-test', 'deepseek-minif2f', 'deepseek-minif2f-test')


def load_pairs():
    spec = json.loads(PAIRS.read_text())
    if spec.get('pairs_sha256') != MAP_DIGEST:
        raise SystemExit('pairs digest %r is not the corrected 386 map %r'
                         % (spec.get('pairs_sha256'), MAP_DIGEST))
    return spec


def load_classes(spec):
    """{(bank, theorem, sample): class} for the map's failed attempts."""
    out = {}
    for bank, v in spec['banks'].items():
        cfg = BANKS[bank]
        run = pathlib.Path(cfg['run'])
        msgs = {}
        for p in sorted((run / 'verify' / cfg['split']).glob('*.jsonl')):
            for r in read_jsonl(p):
                msgs[(p.stem, str(r['sample']))] = r.get('messages') or ''
        for f in v['failures']:
            out[(bank, f['name'], str(f['sample']))] = class_of_printed(
                msgs.get((f['name'], str(f['sample'])), ''))
    return out


def load_table():
    """Per-pair line means, boundary shifts and line/prefix lengths."""
    acc, shifts = collections.defaultdict(list), collections.defaultdict(dict)
    lens = {}
    with TABLE.open() as fh:
        for row in csv.DictReader(fh):
            key = (row['bank'], row['theorem'], row['sample'], row['pair_sample'],
                   row['role'], row['target_line'])
            if row['region'] == 'line':
                acc[key].append(float(row['logprob']))
                tok = int(row['token_index'])
                if key not in lens:
                    lens[key] = [int(row['line_tokens']), tok]
                else:
                    lens[key][1] = min(lens[key][1], tok)
            elif row['region'] == 'line_boundary' and row['hs_shift_l4']:
                shifts[key][int(row['line_index'])] = float(row['hs_shift_l4'])
    means = {k: sum(v) / len(v) for k, v in acc.items()}
    lens = {k: dict(line_tokens=v[0], prefix_tokens=v[1]) for k, v in lens.items()}
    return means, shifts, lens


def spike(shifts):
    """S = log shift(+1) - mean(log shift(0), log shift(-1), log shift(-2)), or None."""
    if not all(k in shifts for k in (-2, -1, 0, 1)):
        return None
    return float(np.log(shifts[1]) - np.mean([np.log(shifts[0]), np.log(shifts[-1]),
                                              np.log(shifts[-2])]))


def pair_rows(spec, classes, means, shifts, lens=None):
    """One row per failure/sibling pair with delta (token mark), D (local spike), and the
failure line's length and prefix length, so the token/state overlap can be re-read
after partialling out line length and prefix length."""
    rows = []
    for bank, v in spec['banks'].items():
        for f in v['failures']:
            fs = str(f['sample'])
            kf = (bank, f['name'], fs, fs, 'failure', str(f['line']))
            if kf not in means:
                continue
            for sib in f['sibs']:
                ps = str(sib['sample'])
                ks = (bank, f['name'], ps, fs, 'sibling', str(sib['line']))
                if ks not in means:
                    continue
                sf, ss = spike(shifts.get(kf, {})), spike(shifts.get(ks, {}))
                lf = (lens or {}).get(kf)
                rows.append(dict(
                    bank=bank, theorem=f['name'], failure_sample=fs, sibling_sample=ps,
                    failure_line=int(f['line']), sibling_line=int(sib['line']),
                    cls=classes.get((bank, f['name'], fs), 'other'),
                    failure_mean=means[kf], sibling_mean=means[ks],
                    delta=means[kf] - means[ks],
                    s_failure=sf, s_sibling=ss,
                    D=None if sf is None or ss is None else sf - ss,
                    line_tokens=None if lf is None else lf['line_tokens'],
                    prefix_tokens=None if lf is None else lf['prefix_tokens'],
                ))
    return rows


def _partial_corr(d, dd, covs):
    """Pearson r of d and dd after OLS-residualising both on [1, covs]."""
    X = np.column_stack([np.ones(len(d))] + list(covs))
    rd = d - X @ np.linalg.lstsq(X, d, rcond=None)[0]
    rdd = dd - X @ np.linalg.lstsq(X, dd, rcond=None)[0]
    if np.std(rd) <= 1e-12 * (1.0 + np.std(d)) or np.std(rdd) <= 1e-12 * (1.0 + np.std(dd)):
        return None
    return float(np.corrcoef(rd, rdd)[0, 1])


def _overlap(sel):
    """Pearson r and joint share of the two marks, with theorem-clustered bootstrap CIs."""
    both = [r for r in sel if r['D'] is not None]
    d = np.array([r['delta'] for r in both])
    dd = np.array([r['D'] for r in both])
    if len(both) < 3:
        return dict(n_both=len(both), corr=None, corr_ci=None, share_both=None, share_both_ci=None)
    theorems = sorted({r['theorem'] for r in both})
    idx = collections.defaultdict(list)
    for i, r in enumerate(both):
        idx[r['theorem']].append(i)
    rng = np.random.default_rng(386)
    rs, shares, excess = [], [], []
    pl, ppfx, pboth = [], [], []
    expected = (d < 0).mean() * (dd > 0).mean()
    have_len = all(r.get('line_tokens') is not None for r in both)
    have_pfx = all(r.get('prefix_tokens') is not None for r in both)
    lv = np.array([r['line_tokens'] for r in both], dtype=float) if have_len else None
    pv = np.array([r['prefix_tokens'] for r in both], dtype=float) if have_pfx else None
    for _ in range(2000):
        pick = rng.choice(len(theorems), len(theorems), replace=True)
        ii = [i for j in pick for i in idx[theorems[j]]]
        a, b = d[ii], dd[ii]
        rs.append(np.corrcoef(a, b)[0, 1])
        joint = ((a < 0) & (b > 0)).mean()
        shares.append(joint)
        excess.append(joint - (a < 0).mean() * (b > 0).mean())
        if have_len:
            pl.append(_partial_corr(a, b, [lv[ii]]))
        if have_pfx:
            ppfx.append(_partial_corr(a, b, [pv[ii]]))
        if have_len and have_pfx:
            pboth.append(_partial_corr(a, b, [lv[ii], pv[ii]]))
    def _ci(v):
        v = [x for x in v if x is not None]
        return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] if v else None
    out = dict(
        n_both=len(both),
        corr=float(np.corrcoef(d, dd)[0, 1]),
        corr_ci=[float(np.percentile(rs, 2.5)), float(np.percentile(rs, 97.5))],
        share_both=float(((d < 0) & (dd > 0)).mean()),
        share_both_ci=[float(np.percentile(shares, 2.5)), float(np.percentile(shares, 97.5))],
        expected_both=float(expected),
        excess_both=float(((d < 0) & (dd > 0)).mean() - expected),
        excess_both_ci=[float(np.percentile(excess, 2.5)), float(np.percentile(excess, 97.5))],
    )
    if have_len:
        out['partial_corr_line'] = _partial_corr(d, dd, [lv])
        out['partial_corr_line_ci'] = _ci(pl)
    if have_pfx:
        out['partial_corr_prefix'] = _partial_corr(d, dd, [pv])
        out['partial_corr_prefix_ci'] = _ci(ppfx)
    if have_len and have_pfx:
        out['partial_corr_both'] = _partial_corr(d, dd, [lv, pv])
        out['partial_corr_both_ci'] = _ci(pboth)
    return out


def distribution(rows, cls=CLASS):
    """Per-bank summary over the rows of one class (or all rows when cls is None)."""
    out = {}
    for bank in sorted({r['bank'] for r in rows}):
        sel = [r for r in rows if r['bank'] == bank and (cls is None or r['cls'] == cls)]
        d = np.array([r['delta'] for r in sel], dtype=float)
        dd = np.array([r['D'] for r in sel if r['D'] is not None], dtype=float)
        if not len(d):
            continue
        out[bank] = dict(
            n_pairs=int(len(sel)),
            share_less_likely=float((d < 0).mean()),
            median_delta=float(np.median(d)),
            mean_delta=float(d.mean()),
            q10_delta=float(np.percentile(d, 10)),
            q90_delta=float(np.percentile(d, 90)),
            n_spike=int(len(dd)),
            share_spike_positive=float((dd > 0).mean()) if len(dd) else None,
            median_spike=float(np.median(dd)) if len(dd) else None,
            overlap=_overlap(sel),
        )
    return out


def robust_scale(x):
    """IQR/1.349, the normal-consistent robust scale."""
    q1, q3 = np.percentile(x, [25, 75])
    return float((q3 - q1) / 1.349) or 1.0


def pick_case(rows, bank):
    """The refused-step pair closest to both marginal medians, in robust sigmas.

    This is a "typical on both axes" choice, not the most convincing case: the pick
    minimises the squared distance to the median token gap and the median state spike
    separately, with each axis scaled by its own IQR. Ties break on the theorem name and
    sample ids, so the choice is deterministic.
    """
    sel = [r for r in rows if r['bank'] == bank and r['cls'] == CLASS and r['D'] is not None]
    if not sel:
        return None
    d = np.array([r['delta'] for r in sel])
    dd = np.array([r['D'] for r in sel])
    md, mD = float(np.median(d)), float(np.median(dd))
    sd, sD = robust_scale(d), robust_scale(dd)
    return min(sel, key=lambda r: (((r['delta'] - md) / sd) ** 2
                                  + ((r['D'] - mD) / sD) ** 2,
                                  r['theorem'], int(r['failure_sample']),
                                  int(r['sibling_sample'])))


def load_attempts(bank, theorem):
    """The bank's generation and verification rows for one theorem."""
    cfg = BANKS[bank]
    run = pathlib.Path(cfg['run'])
    names = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    gen = {str(g['sample']): g for g in read_jsonl(run / 'gen' / cfg['split'] / (theorem + '.jsonl'))}
    ver = {str(r['sample']): r for r in read_jsonl(run / 'verify' / cfg['split'] / (theorem + '.jsonl'))}
    return names[theorem], gen, ver


def case_detail(bank, row, rows):
    """The worked case: line texts, Lean's first error, token logprobs and the spike."""
    from leansignal.analysis.error_localisation import first_error_line
    from leansignal.analysis.failure_map import align, line_records

    cfg = BANKS[bank]
    family = 'deepseek' if bank.startswith('deepseek') else 'goedel'
    theorem, gen, ver = load_attempts(bank, row['theorem'])
    g = gen[row['failure_sample']]
    v = ver[row['failure_sample']]
    code, _ = full_code(theorem['lean4_code'], g['text'])
    if code is None or v.get('code_sha256') != sha_text(code):
        raise SystemExit('case %s/%s/%s has no restorable code or a hash mismatch'
                         % (bank, row['theorem'], row['failure_sample']))
    tb = token_bytes(TOKENIZERS[family])
    got, reason = align(dict(g, _messages=v.get('messages') or ''), code, tb)
    if got is None:
        raise SystemExit('case %s/%s/%s no longer aligns: %s'
                         % (bank, row['theorem'], row['failure_sample'], reason))
    grid = got['grid']
    fline = grid[row['failure_line']]
    sib_gen = gen[row['sibling_sample']]
    sgrid = line_records(sib_gen, tb)
    sline = sgrid[row['sibling_line']] if sgrid is not None else None
    arr = np.load(pathlib.Path(cfg['features']) / ('%s.%s.npz' % (row['theorem'],
                                                                   row['failure_sample'])))['logprob']
    pieces = [tb.get(t) for t in g['token_ids']]
    if any(p is None for p in pieces):
        raise SystemExit('case %s/%s/%s has undecodable tokens' % (bank, row['theorem'],
                                                                   row['failure_sample']))
    toks = [dict(text=pieces[i].decode('utf-8', 'replace'), logprob=float(arr[i]))
            for i in range(fline[2], fline[3])]
    messages = v.get('messages') or ''
    errs = [ln for ln in messages.split('\n') if ': error:' in ln]
    err = errs[0] if errs else (messages.split('\n')[0] if messages else '')
    eline = first_error_line(code, messages)
    bank_rows = [r for r in rows if r['bank'] == bank and r['cls'] == CLASS]
    delta_pct = float(np.mean([r['delta'] < row['delta'] for r in bank_rows]))
    spike_pct = float(np.mean([r['D'] < row['D'] for r in bank_rows if r['D'] is not None]))
    return dict(
        bank=bank, theorem=row['theorem'], failure_sample=row['failure_sample'],
        sibling_sample=row['sibling_sample'], failure_line=row['failure_line'],
        sibling_line=row['sibling_line'], cls=row['cls'],
        lean_line=int(eline) if eline else None,
        lean_error=err,
        failure_line_text=fline[4], sibling_line_text=sline[4] if sline else None,
        failure_mean=row['failure_mean'], sibling_mean=row['sibling_mean'],
        delta=row['delta'], s_failure=row['s_failure'], s_sibling=row['s_sibling'],
        D=row['D'], delta_percentile=delta_pct, spike_percentile=spike_pct,
        tokens=toks,
        token_mean=float(np.mean([t['logprob'] for t in toks])),
    )


def analyse():
    spec = load_pairs()
    classes = load_classes(spec)
    means, shifts, lens = load_table()
    rows = pair_rows(spec, classes, means, shifts, lens)
    refused = distribution(rows, CLASS)
    all_rows = distribution(rows, None)
    cases = {}
    for bank in BANKS_ORDER:
        row = pick_case(rows, bank)
        if row is not None:
            cases[bank] = case_detail(bank, row, rows)
    out = dict(definition=__doc__.strip(), map_digest=MAP_DIGEST,
               pairs_file=str(PAIRS), table=str(TABLE), class_=CLASS,
               distribution_refused=refused, distribution_all=all_rows,
               cases=cases)
    (HERE / 'cases.json').write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n')
    print(json.dumps({b: {k: (round(v, 4) if isinstance(v, float) else v)
                          for k, v in d.items()} for b, d in refused.items()}, indent=1))
    for bank, c in cases.items():
        print('\n%s %s/%s -> sibling %s' % (bank, c['theorem'], c['failure_sample'],
                                            c['sibling_sample']))
        print('  delta %.3f nats; S failure %+.3f, sibling %+.3f, D %+.3f'
              % (c['delta'], c['s_failure'], c['s_sibling'], c['D']))
        print('  failure line: %r' % c['failure_line_text'])
        print('  sibling line: %r' % c['sibling_line_text'])
        print('  Lean: %s' % c['lean_error'][:160])


def self_test():
    # The spike is a log ratio: +1 above three equal boundaries is log(2), not 2.
    d = {-2: 1.0, -1: 1.0, 0: 1.0, 1: 2.0}
    assert abs(spike(d) - np.log(2)) < 1e-12
    assert spike({-2: 1.0, -1: 1.0, 0: 1.0}) is None
    rows = [dict(bank='b', cls=CLASS, delta=x, D=0.1, theorem=str(i), failure_sample='0',
                 sibling_sample='1') for i, x in enumerate([-0.3, -0.2, -0.1, 0.0, 0.1])]
    d = distribution(rows)
    assert d['b']['n_pairs'] == 5 and abs(d['b']['median_delta'] + 0.1) < 1e-12
    picked = pick_case(rows, 'b')
    assert picked['delta'] == -0.1, picked
    rng = np.random.default_rng(0)
    assert _partial_corr(np.full(100, 5.0), rng.normal(size=100), [rng.normal(size=100)]) is None
    z = rng.normal(size=200)
    assert _partial_corr(z, 2 * z, [z]) is None
    d = np.array([0.1, 0.2, 0.3, 0.4, 0.5])
    dd = np.array([0.5, 0.4, 0.3, 0.2, 0.1])
    assert _partial_corr(d, dd, []) == float(np.corrcoef(d, dd)[0, 1])
    print('self-test PASS')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('phase', choices=('self-test', 'analyse'))
    args = ap.parse_args(argv)
    if args.phase == 'self-test':
        self_test()
    else:
        analyse()
    return 0


if __name__ == '__main__':
    sys.exit(main())
