#!/usr/bin/env python3
"""387: which paired summary of the hidden-state shift is evidence of an excess?

The hidden-state read is paired: every failing attempt is compared with the same theorem's
passing attempt at the same relative position. Three summaries have been used for "how much
larger is the failure's shift": the ratio of means (the 386 map, 386l, 386m, 386o), the
geometric pair ratio, and the mean of the per-pair ratios (quoted on the strategy page as
"mean of pair ratios 9-18%" for DeepSeek). They do not agree, and the disagreement is the
whole question: the mean of pair ratios has no null at 1, because for positive values
E[f/s]*E[s/f] >= 1 with equality only when every pair carries the same ratio, so a pure-noise
read sits above 1 by about exp(sigma^2).

This record applies `leansignal.analysis.paired_estimand` to the map's frozen pairs on the
386l population (print-classified failures, +-2-token matched target lines) and reports all
three summaries with theorem-clustered intervals, plus the estimator's own no-effect level
measured from the same pairs (the geometric mean of the two directions). The ratio of means
reproduces 386l's committed matched cells exactly, so this is the same pair population.

Inputs (outside Git, the map's own frozen files):
  * work/leansignal-380/data/pairs.json  (digest 6f0b673e..., the map's pairs)
  * work/leansignal-386-printed/table.csv (map.json pins its sha256)
  * experiments/386l-state-class/analysis.json         (the cross-check target)

Run from the repository root:
    python3 experiments/387-pair-estimand/read.py
"""
import argparse
import collections
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from leansignal.analysis import failure_class_gap as CG  # noqa: E402
from leansignal.analysis import failure_map as FM  # noqa: E402
from leansignal.analysis import paired_estimand as PE  # noqa: E402

PAIRS = Path('work/leansignal-380/data/pairs.json')
TABLE = Path('work/leansignal-386-printed/table.csv')
RECORD = ROOT / 'experiments' / '387-pair-estimand'
MAP = ROOT / 'experiments' / '386-failure-map'
CROSS = ROOT / 'experiments' / '386l-state-class' / 'analysis.json'

MAP_DIGEST = '6f0b673ee1426500b5215ba4ed691a7e95e98f3679a2da649c2f7fc481b23b18'
MIN_CLASS = 20          # failures a class needs in a bank before its cells are reported
MATCH_TOK = 2           # 386l's +-2-token length matching
BOOT = 2000
SEED = 386

DEFINITION = (
    'Per failing attempt of the 386 first-printed map, classify the error header at the '
    'aligned line (386c\'s convention), then report three paired summaries of the '
    'hidden-state shift ratio at four quarter-depth layers, position +1 (the rejected line\'s '
    'own tokens), on the pairs whose failure and sibling target lines agree within 2 tokens: '
    'the ratio of role means (rom), the geometric pair ratio (gpr) and the arithmetic mean of '
    'the per-pair ratios (mpr). Intervals resample (bank, theorem) clusters, 2,000 replicates, '
    'seed 386. The estimator\'s own no-effect level is measured from the same pairs as '
    'sqrt(mpr(f,s)*mpr(s,f)), which is 1 exactly when a summary is free of denominator-noise '
    'bias. A class enters a bank at 20 of the bank\'s classified failures, paired or not '
    '(386l\'s gate). Descriptive: no threshold, usability judgement or verdict is declared.')


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def load_table(path):
    """(bank, theorem, sample, pair_sample, role) -> {k: four layer shifts}; k == 0 line length."""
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


def pair_rows(spec, shifts, line_len, printed):
    """One row per (failure, sibling) pair with both +1 shifts and both target-line lengths."""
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
                                lp=line_len[pk], sf=fv, sp=pv,
                                fid='%s|%s|%s' % (bank, name, s)))
    return out


def population_counts(spec, printed):
    """Failures per bank and class over the whole population, paired or not.

    386l's gate counts every classified failure of the bank; a failure with no usable
    sibling still counts towards its class, so a class is reported at the same threshold
    here as there.
    """
    out = collections.defaultdict(collections.Counter)
    for bank, v in spec['banks'].items():
        for f in v['failures']:
            out[bank][printed[(bank, f['name'], str(f['sample']))]] += 1
    return out


def cells_of(rows, pop, layers=4):
    """Every summary on every bank (pooled over classes) and bank-by-class cell."""
    out = []
    groups = [('all', rows)]
    for bank in sorted(set(r['bank'] for r in rows)):
        sub = [r for r in rows if r['bank'] == bank]
        groups.append((bank, sub))
        # The class gate counts every classified failure of the bank, paired or not
        # (386l's gate): a failure with several siblings is one failure, and a failure
        # with no usable sibling still enters its class.
        fails = pop[bank]
        for cls in sorted(fails):
            if fails[cls] < MIN_CLASS:
                continue
            groups.append(('%s|%s' % (bank, cls), [r for r in sub if r['cls'] == cls]))
    for label, sub in groups:
        matched = [r for r in sub if abs(r['lf'] - r['lp']) <= MATCH_TOK]
        for layer in range(1, layers + 1):
            for kind, sel in (('all_pairs', sub), ('matched_2tok', matched)):
                if len(sel) < 5:
                    continue
                f = np.array([r['sf'][layer - 1] for r in sel], float)
                s = np.array([r['sp'][layer - 1] for r in sel], float)
                clusters = ['%s|%s' % (r['bank'], r['theorem']) for r in sel]
                ex = PE.paired_excess(f, s, clusters=clusters, boot=BOOT, seed=SEED)
                bank, _, cls = label.partition('|')
                out.append(dict(bank=bank, **{'class': cls or 'all'}, layer=layer,
                                selection=kind, **ex))
    return out


def cross_check(cells):
    """The ratio-of-means cells must reproduce 386l's committed matched cells exactly."""
    if not CROSS.exists():
        return dict(cross_check='386l analysis.json absent; skipped')
    ref = json.loads(CROSS.read_text())
    mine = {(c['bank'], c['class'], c['layer']): c['rom']['point'] for c in cells
            if c['selection'] == 'matched_2tok'}
    worst, n, missing = 0.0, 0, []
    for c in ref.get('length_control', []):
        got = mine.get((c['bank'], c['class'], c['layer']))
        want = (c.get('matched_2tok') or {}).get('ratio')
        if got is None or want is None:
            # A cell this read does not report: it must be one 386l itself could not fit
            # (an n=1 cell), never a class the population gate says to report.
            missing.append(dict(bank=c['bank'], **{'class': c['class']}, layer=c['layer']))
            continue
        worst = max(worst, abs(got - want))
        n += 1
    return dict(cells=n, max_abs_ratio_diff=worst, missing=missing,
                source=str(CROSS.relative_to(ROOT)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pairs', type=Path, default=PAIRS)
    ap.add_argument('--table', type=Path, default=TABLE)
    ap.add_argument('--record', type=Path, default=RECORD)
    args = ap.parse_args()

    spec = json.loads(args.pairs.read_text())
    if spec.get('pairs_sha256') != MAP_DIGEST or FM.pairs_digest(spec) != MAP_DIGEST:
        raise SystemExit('pairs do not match the frozen 386 map digest %s' % MAP_DIGEST)
    table_sha = sha_file(args.table)
    if table_sha != json.loads((MAP / 'map.json').read_text())['provenance']['table_sha256']:
        raise SystemExit('joined table sha256 does not match map.json provenance')

    _, printed = CG.read_classes(spec)
    shifts, line_len = load_table(args.table)
    rows = pair_rows(spec, shifts, line_len, printed)
    if not rows:
        raise SystemExit('no pair rows; the table and the pair map disagree')

    pop = population_counts(spec, printed)
    cells = cells_of(rows, pop)
    check = cross_check(cells)
    if isinstance(check.get('max_abs_ratio_diff'), float) and check['max_abs_ratio_diff'] > 1e-9:
        raise SystemExit('ratio-of-means cells do not reproduce 386l: worst %g'
                         % check['max_abs_ratio_diff'])

    doc = dict(definition=DEFINITION,
               provenance=dict(pairs=str(args.pairs), pairs_sha256=MAP_DIGEST,
                               pairs_file_sha256=sha_file(args.pairs),
                               table=str(args.table), table_sha256=table_sha,
                               map_json_sha256=sha_file(MAP / 'map.json'),
                               module=sha_file(PE.__file__),
                               analysis_module_sha=sha_file(__file__)),
               min_class=MIN_CLASS, match_tokens=MATCH_TOK, seed=SEED, boot=BOOT,
               cross_check=check, cells=cells)
    args.record.mkdir(parents=True, exist_ok=True)
    (args.record / 'analysis.json').write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')

    print('%d pair rows, %d cells; cross-check %s' % (len(rows), len(cells), check))
    for c in cells:
        if c['selection'] != 'matched_2tok' or c['layer'] != 4:
            continue
        print('%-20s %-14s L4 n=%4d thm=%3d  rom %.3f [%.3f,%.3f]  gpr %.3f [%.3f,%.3f]  '
              'mpr %.3f [%.3f,%.3f]  bias %.3f'
              % (c['bank'], c['class'], c['n_pairs'], c['n_clusters'],
                 c['rom']['point'], c['rom']['lo'], c['rom']['hi'],
                 c['gpr']['point'], c['gpr']['lo'], c['gpr']['hi'],
                 c['mpr']['point'], c['mpr']['lo'], c['mpr']['hi'], c['null_bias']))


if __name__ == '__main__':
    main()
