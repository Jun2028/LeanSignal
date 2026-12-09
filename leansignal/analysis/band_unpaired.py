#!/usr/bin/env python3
"""386h: does the position-matched within-band mark survive without a plant?

359's headline mark is a matched-position excess: a failed attempt's log-probability at the
first printed Lean error line ranks at the 64th percentile of its own +-10% relative-position
band, against the 50th for the same theorem's passing plant. That read needs a passing
sibling, so it covers 1,969 of 5,289 failures (37.2%); the 3,069 failures on theorems the
prover never solved have no plant. The band percentile itself is computed inside one attempt,
so nothing in it needs a sibling. This module computes 359's exact statistic on the aligned
never-solved failures and reports it beside the in-map failed/plant control and the line-class
split. Observation only: no threshold, usability bar, decision rule or verdict.

Population: 386g's live `derive_bank` over the four 359/365 banks (Goedel and DeepSeek
miniF2F, valid and sealed), keeping every aligned failure that found no plant; a theorem is
never-solved when no passing attempt of it exists in the same bank's loaded attempts (386f).
Never-solved (2,420 aligned under the printed rule) and band rows are kept apart, and every
failed attempt gets one status. Statistic: `error_localisation.near_percentile` unchanged --
the 16-token window mean (stride 4) at the window nearest the error line's token-centre, its
rank among the attempt's own +-10% band windows. Class: `class_of_printed` (379's first
printed header, 360's vocabulary). Null: 0.50, with the in-map plant cell as the estimator's
empirical null. Two pre-registered tests (PLAN.md): the pooled sealed never-solved mean is above
0.50, and its tactic-failed minus unsolved-goals contrast is above 0, each with a
theorem-clustered 95% bootstrap interval. Everything else is descriptive.

Commands:
  freeze --out F               hash this module, the plan and the four banks' input files
  run --freeze F --out O       the read; refuses a freeze mismatch
  check --record R             byte-for-byte re-run of the record's analysis.json
  --self-test                  percentile reuse, bands, bootstrap, class rules
CPU only; no GPU, Lean or model call. Token spend by the reading agent is unmetered on this
host: unavailable, not zero.
"""
import argparse
import collections
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from leansignal.analysis import error_localisation as E  # noqa: E402
from leansignal.analysis import failure_within_attempt as W  # noqa: E402
from leansignal.analysis.failure_class_gap import class_of_printed  # noqa: E402

BANKS = ('goedel-minif2f-test', 'deepseek-minif2f-test',
         'goedel-minif2f', 'deepseek-minif2f')
SEALED = ('goedel-minif2f-test', 'deepseek-minif2f-test')
VALID = ('goedel-minif2f', 'deepseek-minif2f')
CLASSES = ('tactic-failed', 'unsolved-goals', 'type-mismatch', 'unknown-name', 'parse', 'other')
FAMS = E.FAMS
PRIMARY = 'logprob'
BOOT, SEED = 4000, 386
SHIFT = 0.05                # placebo window's relative-position shift, in proof lengths
PLAN = ROOT / 'experiments' / '386h-band-unpaired' / 'PLAN.md'
RECORD = ROOT / 'experiments' / '386h-band-unpaired'
DEFINITION = (
    'Near-band percentile of a window-mean per-token family at the first printed Lean error '
    'line (359\'s statistic, unchanged): the 16-token mean (stride 4) at the window centred '
    'nearest the error line\'s token-centre, ranked among the same attempt\'s +-10% '
    'relative-position band windows; percentile = share of band windows more confident than '
    'the error window, so a higher percentile means the error window is more uncertain '
    '(logprob lower = more uncertain, entropy and mass_above higher = more uncertain; '
    'top20_mean_logprob reads the opposite under the flatter-head convention and is not a '
    'named result). Read on the never-solved failures that have no matched plant, beside the '
    'in-map failed/plant control. Descriptive; the two pre-registered tests are the pooled '
    'sealed mean against 0.50 and the tactic-failed minus unsolved-goals contrast against 0.')


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def center_rel(span, n):
    """Relative position of the error line's token-centre (359), not of the last token before it."""
    return ((int(span[0]) + int(span[1])) // 2) / int(n)


def band_of(n, rel):
    """(band windows, clipped at the attempt edge?) for a +-10% band around `rel`.

    Window centres run over [W, n-W) at `stride`; the band is clipped when its reach crosses
    either end of that grid."""
    lo, hi = rel * n - E.BAND * n, rel * n + E.BAND * n
    return dict(clipped=bool(lo < E.W or hi > n - E.W),
                span_lo=max(0.0, lo), span_hi=min(float(n), hi))


def percentiles(features, theorem, sample, rel):
    """359's percentile for every family, or None where the band is too small."""
    arrs = E.load_arrays(features, theorem, sample)
    return {f: E.near_percentile(arrs[f], rel, E.LOSSY[f]) for f in FAMS}


def _row(kind, bank, theorem, sample, span, n, cls, pct, band, placebo):
    return dict(kind=kind, bank=bank, theorem=theorem, sample=sample,
                span=[int(span[0]), int(span[1])], n=int(n), cls=cls,
                rel=center_rel(span, n), pct=pct, band=band, placebo=placebo)


def collect(bank):
    """Never-solved and in-map rows of one bank, plus one status per failed attempt."""
    derived = W.derive_bank(bank)
    feats = E.BANKS[bank]['features']
    msgs = W.verdict_messages(bank)
    rows, y = [], collections.Counter(dict(derived['yield_']))
    for o in derived['orphans']:
        if o['population'] != 'never-solved':
            y[o['population']] += 1
            continue
        y['never_solved_aligned'] += 1
        rel = center_rel(o['span'], o['n'])
        pct = percentiles(feats, o['name'], o['sample'], rel)
        if any(v is None for v in pct.values()):
            y['never_no_percentile'] += 1
            continue
        placebo = {}
        for side, r2 in (('minus', rel - SHIFT), ('plus', rel + SHIFT)):
            if 0.0 < r2 < 1.0:
                placebo[side] = E.near_percentile(
                    E.load_arrays(feats, o['name'], o['sample'])[PRIMARY], r2, E.LOSSY[PRIMARY])
        placebo['sym'] = (placebo['minus'] + placebo['plus']) / 2 if (
            placebo.get('minus') is not None and placebo.get('plus') is not None) else None
        placebo['dip'] = pct[PRIMARY] - placebo['sym'] if placebo['sym'] is not None else None
        cls = class_of_printed(msgs.get((o['name'], o['sample'])) or '')
        rows.append(_row('never', bank, o['name'], o['sample'], o['span'], o['n'], cls, pct,
                         band_of(o['n'], rel), placebo))
        y['never_' + cls] += 1
    for r in derived['rows']:
        rel = center_rel(r['span'], r['n'])
        pct = percentiles(feats, r['name'], r['sample'], rel)
        if any(v is None for v in pct.values()):
            y['in_map_no_percentile'] += 1
            continue
        sibs = []
        for x in r['sibs']:
            sp = percentiles(feats, r['name'], x['sample'], rel)
            if all(v is not None for v in sp.values()):
                sibs.append(sp)
        if not sibs:
            y['in_map_no_plant_percentile'] += 1
            continue
        cls = class_of_printed(msgs.get((r['name'], r['sample'])) or '')
        row = _row('in-map', bank, r['name'], r['sample'], r['span'], r['n'], cls, pct,
                   band_of(r['n'], rel), {})
        row['sibs'] = sibs
        rows.append(row)
        y['in_map'] += 1
    return rows, dict(y)


def by_theorem(rows):
    """(bank, theorem) -> its rows, so the bootstrap resamples theorem clusters."""
    out = collections.defaultdict(list)
    for r in rows:
        out[(r['bank'], r['theorem'])].append(r)
    return dict(out)


def _boot(names, values, stat):
    if not names:
        return None
    point = stat([v for n in names for v in values[n]])
    if point is None:
        return None
    rng = np.random.default_rng(SEED)
    reps = []
    for _ in range(BOOT):
        pick = [names[i] for i in rng.integers(0, len(names), len(names))]
        s = stat([v for n in pick for v in values[n]])
        if s is not None:
            reps.append(s)
    if not reps:
        return None
    return dict(point=float(point), lo=float(np.percentile(reps, 2.5)),
                hi=float(np.percentile(reps, 97.5)), reps=len(reps))


def mean_ci(rows, get, cls=None):
    """Failure-weighted mean of a row field, theorem-clustered 95% bootstrap interval."""
    clusters = by_theorem([r for r in rows if cls is None or r['cls'] == cls])
    names = sorted(clusters)
    values = {n: [v for r in clusters[n] if (v := get(r)) is not None] for n in names}
    return _boot(names, values, lambda v: float(np.mean(v)) if v else None)


def contrast_ci(rows, get):
    """tactic-failed minus unsolved-goals mean of a row field, theorem-clustered."""
    clusters = by_theorem(rows)
    names = sorted(clusters)

    def stat(pairs):
        t = [v for r, v in pairs if r['cls'] == 'tactic-failed' and v is not None]
        u = [v for r, v in pairs if r['cls'] == 'unsolved-goals' and v is not None]
        return float(np.mean(t) - np.mean(u)) if t and u else None

    point = stat([(r, get(r)) for n in names for r in clusters[n]])
    rng = np.random.default_rng(SEED)
    reps = []
    for _ in range(BOOT):
        pick = [names[i] for i in rng.integers(0, len(names), len(names))]
        s = stat([(r, get(r)) for n in pick for r in clusters[n]])
        if s is not None:
            reps.append(s)
    if point is None or not reps:
        return None
    n_t = sum(1 for r in rows if r['cls'] == 'tactic-failed')
    n_u = sum(1 for r in rows if r['cls'] == 'unsolved-goals')
    return dict(point=float(point), lo=float(np.percentile(reps, 2.5)),
                hi=float(np.percentile(reps, 97.5)), n_tactic=n_t, n_goals=n_u, reps=len(reps))


def in_map_gap(rows, fam):
    """359's paired failed-minus-plant gap, with 363's corrected cluster bootstrap.

    The frozen `error_localisation.gap_bootstrap` reuses one pooled sibling array for every
    theorem, which 363 found understates the interval; this groups each theorem's siblings
    with its own failures before resampling theorem clusters."""
    table = collections.defaultdict(list)
    for r in rows:
        table[r['bank'] + '/' + r['theorem']].append(dict(
            fail=r['pct'][fam], sibs=[s[fam] for s in r['sibs']]))
    names = sorted(table)
    if not names:
        return None
    tf = {n: np.array([r['fail'] for r in table[n]]) for n in names}
    ts = {n: np.array([x for r in table[n] for x in r['sibs']]) for n in names}
    f = np.concatenate([tf[n] for n in names])
    s = np.concatenate([ts[n] for n in names])
    rng = np.random.default_rng(SEED)
    reps = []
    for _ in range(BOOT):
        pick = [names[i] for i in rng.integers(0, len(names), len(names))]
        reps.append(np.concatenate([tf[n] for n in pick]).mean()
                    - np.concatenate([ts[n] for n in pick]).mean())
    return dict(point=float(f.mean() - s.mean()), lo=float(np.percentile(reps, 2.5)),
                hi=float(np.percentile(reps, 97.5)), n_failed=int(f.size), n_sib=int(s.size),
                fail_mean=float(f.mean()), sib_mean=float(s.mean()))


def summarize(rows):
    """The read for one scope (sealed, valid or all banks)."""
    never = [r for r in rows if r['kind'] == 'never']
    in_map = [r for r in rows if r['kind'] == 'in-map']
    p = lambda r: r['pct'][PRIMARY]  # noqa: E731
    out = dict(never_solved=dict(
        n=len(never), theorems=len({(r['bank'], r['theorem']) for r in never}),
        rel_mean=float(np.mean([r['rel'] for r in never])) if never else None,
        clipped_share=float(np.mean([r['band']['clipped'] for r in never])) if never else None,
        mean={f: mean_ci(never, lambda r, f=f: r['pct'][f]) for f in FAMS},
        by_class={c: dict(n=len([r for r in never if r['cls'] == c]),
                          theorems=len({(r['bank'], r['theorem']) for r in never
                                       if r['cls'] == c}),
                          mean=mean_ci(never, p, cls=c))
                  for c in CLASSES if any(r['cls'] == c for r in never)},
        by_bank={b: dict(n=len([r for r in never if r['bank'] == b]),
                        theorems=len({r['theorem'] for r in never if r['bank'] == b}),
                        mean=mean_ci([r for r in never if r['bank'] == b], p))
                 for b in BANKS if any(r['bank'] == b for r in never)},
        clipped=dict(
            n_clipped=len([r for r in never if r['band']['clipped']]),
            n_unclipped=len([r for r in never if not r['band']['clipped']]),
            clipped=mean_ci([r for r in never if r['band']['clipped']], p),
            unclipped=mean_ci([r for r in never if not r['band']['clipped']], p)),
        contrast=contrast_ci(never, p),
        placebo=dict(
            minus=mean_ci(never, lambda r: r['placebo_minus']),
            plus=mean_ci(never, lambda r: r['placebo_plus']),
            sym=mean_ci(never, lambda r: r['placebo_sym']),
            dip=mean_ci(never, lambda r: r['placebo_dip']))))
    out['in_map'] = dict(
        n=len(in_map), plant_slots=sum(len(r['sibs']) for r in in_map),
        gaps={f: in_map_gap(in_map, f) for f in FAMS},
        by_class={c: dict(
            n=len([r for r in in_map if r['cls'] == c]),
            fail=mean_ci([r for r in in_map if r['cls'] == c], p),
            plant=mean_ci([dict(bank=r['bank'], theorem=r['theorem'], cls=c, pct=sp)
                           for r in in_map if r['cls'] == c for sp in r['sibs']], p))
            for c in CLASSES if any(r['cls'] == c for r in in_map)})
    return out


def population_digest(rows):
    keys = sorted((r['bank'], r['kind'], r['theorem'], r['sample'], r['cls'],
                   r['span'][0], r['span'][1], r['n']) for r in rows)
    return hashlib.sha256(json.dumps(keys, separators=(',', ':')).encode()).hexdigest()


def read(freeze_path):
    freeze = json.loads(Path(freeze_path).read_text())
    if freeze['module_sha'] != sha_file(Path(__file__)):
        raise SystemExit('module does not match the freeze')
    if freeze['plan_sha'] != sha_file(PLAN):
        raise SystemExit('plan does not match the freeze')
    for bank in BANKS:
        if freeze['banks'].get(bank) != E.inputs_digest(bank):
            raise SystemExit('inputs do not match the freeze for %s' % bank)
    rows, stats = [], {}
    for bank in BANKS:
        bank_rows, bank_stats = collect(bank)
        rows.extend(bank_rows)
        stats[bank] = bank_stats
    # flatten placebo dicts into row fields so the generic mean_ci can read them
    for r in rows:
        pl = r.get('placebo') or {}
        r['placebo_minus'] = pl.get('minus')
        r['placebo_plus'] = pl.get('plus')
        r['placebo_sym'] = pl.get('sym')
        r['placebo_dip'] = pl.get('dip')
    scopes = dict(
        sealed=summarize([r for r in rows if r['bank'] in SEALED]),
        valid=summarize([r for r in rows if r['bank'] in VALID]),
        all=summarize(rows))
    return dict(definition=DEFINITION, freeze=freeze, population=stats,
                population_sha256=population_digest(rows), scopes=scopes)


def default_freeze():
    return dict(
        module='leansignal/analysis/band_unpaired.py', module_sha=sha_file(Path(__file__)),
        plan='experiments/386h-band-unpaired/PLAN.md', plan_sha=sha_file(PLAN),
        banks={b: E.inputs_digest(b) for b in BANKS},
        rule=dict(statistic='near_percentile (error_localisation)', families=list(FAMS),
                  primary=PRIMARY, band=E.BAND, window=2 * E.W, stride=E.STRIDE,
                  placebo_shift=SHIFT, boot=BOOT, seed=SEED))


def freeze(args):
    doc = default_freeze()
    Path(args.out).write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')
    print(json.dumps(doc, indent=1, sort_keys=True))


def run(args):
    out = read(args.freeze)
    Path(args.out).write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    print(json.dumps(out['scopes']['sealed'], indent=1, sort_keys=True))


def check(args):
    record = Path(args.record)
    raw = (record / 'analysis.json').read_bytes()
    want = json.loads(raw)
    with tempfile.TemporaryDirectory() as tmp:
        freeze_path = Path(tmp) / 'freeze.json'
        freeze_path.write_text(json.dumps(want['freeze'], indent=1, sort_keys=True) + '\n')
        got = read(str(freeze_path))
        canonical = (json.dumps(got, indent=1, sort_keys=True) + '\n').encode()
        if canonical != raw:
            raise SystemExit('the committed analysis.json does not reproduce byte for byte '
                             'from the freeze')
    never = want['scopes']['all']['never_solved']
    print('386h check ok: %d never-solved failures, %d theorems, population %s'
          % (never['n'], never['theorems'], want['population_sha256'][:12]))


def self_test(args=None):
    # the statistic is 359's: reuse it rather than re-implementing it
    dip = np.zeros(200)
    dip[95:105] = -5.0
    assert E.near_percentile(dip, 0.5, 'lower') > 0.9
    peak = np.zeros(200)
    peak[95:105] = 5.0
    assert E.near_percentile(peak, 0.5, 'lower') < 0.1
    assert E.near_percentile(dip, 0.5, 'higher') < 0.1
    assert 0.3 < E.near_percentile(np.arange(200, dtype=float), 0.5, 'lower') < 0.7
    # the direction, pinned per family in this module as well (not only via
    # 359's self-test): the most uncertain window reads above 0.9, the most
    # confident below 0.1 (see DEFINITION)
    for fam, direction in E.LOSSY.items():
        uncertain = np.zeros(200)
        confident = np.zeros(200)
        if direction == 'lower':
            uncertain[95:105] = -5.0
            confident[95:105] = 5.0
        else:
            uncertain[95:105] = 5.0
            confident[95:105] = -5.0
        assert E.near_percentile(uncertain, 0.5, direction) > 0.9, fam
        assert E.near_percentile(confident, 0.5, direction) < 0.1, fam
    assert 'more confident than the error window' in DEFINITION
    assert 'more uncertain than the error window' not in DEFINITION
    # the line centre is not the last token before the line
    assert center_rel([98, 102], 200) == 0.5
    assert center_rel([198, 200], 200) == 0.995
    # clipping is at the window grid's edges, not the array's
    assert band_of(400, 0.5)['clipped'] is False
    assert band_of(400, 0.02)['clipped'] is True
    assert band_of(400, 0.98)['clipped'] is True
    # class rules: the first printed header, which is not the earliest position
    msg = ('Candidate.lean:3:5: error: omega could not prove the goal\n'
           'Candidate.lean:2:28: error: unsolved goals\n')
    assert class_of_printed(msg) == 'tactic-failed'
    assert class_of_printed('Candidate.lean:2:28: error: unsolved goals') == 'unsolved-goals'
    assert class_of_printed('Candidate.lean:4:2: error: Type mismatch') == 'type-mismatch'
    # bootstrap: the point estimate is the failure-weighted mean, and the class contrast is
    # computed on the same resampled theorem clusters
    rows = [dict(bank='b', theorem='t1', cls='tactic-failed', pct={'logprob': 0.8}),
            dict(bank='b', theorem='t1', cls='tactic-failed', pct={'logprob': 0.6}),
            dict(bank='b', theorem='t2', cls='unsolved-goals', pct={'logprob': 0.4})]
    got = mean_ci(rows, lambda r: r['pct']['logprob'])
    assert got['point'] == (0.8 + 0.6 + 0.4) / 3 and got['lo'] <= got['point'] <= got['hi']
    con = contrast_ci(rows, lambda r: r['pct']['logprob'])
    assert abs(con['point'] - (0.7 - 0.4)) < 1e-12, con
    # a row with no value is skipped, not imputed
    rows.append(dict(bank='b', theorem='t2', cls='other', pct={'logprob': None}))
    assert mean_ci(rows, lambda r: r['pct']['logprob'])['point'] == (0.8 + 0.6 + 0.4) / 3


def main():
    ap = argparse.ArgumentParser(prog='band_unpaired', description=__doc__)
    ap.add_argument('--self-test', action='store_true')
    sub = ap.add_subparsers(dest='phase')
    p = sub.add_parser('freeze')
    p.add_argument('--out', required=True)
    p.set_defaults(f=freeze)
    p = sub.add_parser('run')
    p.add_argument('--freeze', required=True)
    p.add_argument('--out', required=True)
    p.set_defaults(f=run)
    p = sub.add_parser('check')
    p.add_argument('--record', default=str(RECORD))
    p.set_defaults(f=check)
    args = ap.parse_args()
    if args.self_test:
        self_test()
        print('band_unpaired self-test ok')
    elif args.phase:
        args.f(args)
    else:
        ap.error('choose freeze, run or check, or pass --self-test')


if __name__ == '__main__':
    main()
