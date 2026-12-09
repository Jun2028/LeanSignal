#!/usr/bin/env python3
"""390: the planned descriptive breakdown the frozen module did not emit.

Post-hoc descriptive read, written after the frozen read. The [plan](PLAN.md) names per-bank
cells and first-word family cells as descriptive; the frozen module
(`leansignal/analysis/failure_own_lines.py`, pinned in `freeze.json`) emitted the class and
population cells but not those two, and its case/pseudo components are pooled over all classes.
Everything here is computed from the same frozen population, after the frozen read, and no signal
value chose a cell. No test, threshold or verdict; the two pre-registered tests are in
`analysis.json` and are not recomputed here.

Statistic: the plan's within-attempt test, D2 = the case's `delta` (its word-window mean minus
its own references' mean) minus its pseudo-target's own `delta`; `components` are those two
deltas, and `matched` is the case's word-window mean minus the pseudo's. The plant
difference-in-differences components are the failure's and the plant's delta. Family cells follow
386i's split of the first word (`rw`, `nlinarith`, `have`, `<;>`, `omega`, rest pooled). Cells
are all-class unless their name says `cls:` or the block is `_tactic`; the pre-registered cells
are the `tactic-failed` rows. Intervals are theorem-clustered 95%, 80% minimum detectable effect
beside them.

Command: `python3 experiments/390-own-lines/families.py`, from the repository root, with the
frozen population on scratch. CPU only.
"""
import argparse
import collections
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from leansignal.analysis import failure_own_lines as F  # noqa: E402

FAMILIES = ('rw', 'nlinarith', 'have', '<;>', 'omega')


def family_of(word):
    return word if word in FAMILIES else 'other'


def split(targets, vals, window):
    """Within-attempt D2, components and matched differences, by class, family and bank."""
    d2 = collections.defaultdict(lambda: collections.defaultdict(list))
    comp = collections.defaultdict(lambda: collections.defaultdict(
        lambda: collections.defaultdict(list)))
    gaps = []
    for t in targets:
        if t['role'] != 'failure' or not t['pseudo']:
            continue
        r = vals.get(F.target_id(t)) or {}
        if r.get(window) is None or r.get('pseudo_' + window) is None:
            continue
        d = r[window] - r['pseudo_' + window]
        fam = family_of(t['word'])
        d2['cls:' + t['cls']][t['name']].append(d)
        d2['fam:' + fam][t['name']].append(d)
        d2['bank:' + t['bank']][t['name']].append(d)
        if t['cls'] == 'tactic-failed':
            d2['fam_tactic:' + fam][t['name']].append(d)
            d2['bank_tactic:' + t['bank']][t['name']].append(d)
        keys = ('cls:' + t['cls'], 'fam:' + fam, 'bank:' + t['bank'])
        if t['cls'] == 'tactic-failed':
            keys += ('cls_tactic:' + t['cls'],)
        for k in keys:
            comp[k]['case'][t['name']].append(r[window])
            comp[k]['pseudo'][t['name']].append(r['pseudo_' + window])
            if r.get(window + '_mean') is not None and \
                    r.get('pseudo_' + window + '_mean') is not None:
                comp[k]['matched'][t['name']].append(r[window + '_mean'] -
                                                     r['pseudo_' + window + '_mean'])
        gaps.append(abs(t['pseudo']['rel'] - t['rel']))
    return (dict(by_class={k: v for k, v in d2.items() if k.startswith('cls:')},
                 by_family={k: v for k, v in d2.items() if k.startswith('fam:')},
                 by_bank={k: v for k, v in d2.items() if k.startswith('bank:')},
                 by_family_tactic={k: v for k, v in d2.items() if k.startswith('fam_tactic:')},
                 by_bank_tactic={k: v for k, v in d2.items() if k.startswith('bank_tactic:')}),
            comp, gaps)


def did_components(targets, vals, window):
    """The failure's and the plant's delta over the paired, both-eligible pairs, by class."""
    plants = collections.defaultdict(list)
    for t in targets:
        if t['role'] == 'plant':
            plants[(t['bank'], t['name'], t['pair_sample'])].append(t)
    out = collections.defaultdict(lambda: collections.defaultdict(
        lambda: collections.defaultdict(list)))
    for t in targets:
        if t['role'] != 'failure' or not t['refs'] or t['population'] != 'in-map':
            continue
        r = vals.get(F.target_id(t)) or {}
        if r.get(window) is None:
            continue
        for pl in plants.get((t['bank'], t['name'], t['sample']), []):
            rp = vals.get(F.target_id(pl)) or {}
            if rp.get(window) is None:
                continue
            for k in ('cls:' + t['cls'], 'bank:' + t['bank']):
                out[k]['failure'][t['name']].append(r[window])
                out[k]['plant'][t['name']].append(rp[window])
    return out


def cells(groups, rng):
    return {k: F.cell(v, rng) for k, v in sorted(groups.items())}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--population', default=str(F.POP))
    p.add_argument('--freeze', default=str(F.RECORD / 'freeze.json'))
    p.add_argument('--out', default=str(F.RECORD / 'families.json'))
    a = p.parse_args()
    population = F.load_population(a.population)
    F.check_freeze(a.freeze, a.population)
    targets = population['targets']
    vals = F.read_targets(targets)
    rng = np.random.default_rng(F.SEED)
    within, did = {}, {}
    for window in ('word', 'line'):
        groups, comp, gaps = split(targets, vals, window)
        flat = {name: cells(grp, rng) for name, grp in groups.items()}
        within[window] = dict(flat,
                              components={'%s|%s' % (k, side): F.cell(v, rng)
                                          for k, sides in sorted(comp.items())
                                          for side, v in sorted(sides.items())},
                              position_gap=dict(median=float(np.median(gaps)),
                                                p90=float(np.percentile(gaps, 90)),
                                                n=len(gaps)))
        dc = did_components(targets, vals, window)
        did[window] = {'%s|%s' % (k, side): F.cell(v, rng)
                       for k, sides in sorted(dc.items())
                       for side, v in sorted(sides.items())}
    doc = dict(status='post-hoc descriptive breakdown; not part of the frozen read',
               plan='experiments/390-own-lines/PLAN.md',
               population_sha=F.sha_file(a.population), seed=F.SEED, boot=F.BOOT,
               families=list(FAMILIES), within=within, did=did)
    with open(a.out, 'w') as fh:
        json.dump(F.doc_clean(doc), fh, indent=1, sort_keys=True)
        fh.write('\n')
    for window in ('word', 'line'):
        print('==', window)
        for block in ('by_class', 'by_family', 'by_bank', 'by_family_tactic',
                      'by_bank_tactic'):
            for k, v in within[window][block].items():
                print(' %-16s %-24s %+.3f [%+.3f, %+.3f] n=%d thms=%d'
                      % (block, k, v['mean'], v['lo'], v['hi'], v['n_attempts'],
                         v['n_theorems']))
        for k in ('cls:tactic-failed', 'cls:unsolved-goals'):
            for side in ('case', 'pseudo', 'matched'):
                v = within[window]['components'].get('%s|%s' % (k, side))
                if v:
                    print('  %s %-8s %+.3f [%+.3f, %+.3f] n=%d'
                          % (k, side, v['mean'], v['lo'], v['hi'], v['n_attempts']))
            f = did[window].get('%s|failure' % k)
            p_ = did[window].get('%s|plant' % k)
            if f and p_:
                print('  %s did failure %+.3f [%+.3f, %+.3f] plant %+.3f [%+.3f, %+.3f]'
                      % (k, f['mean'], f['lo'], f['hi'], p_['mean'], p_['lo'], p_['hi']))
    print('position gap', within['word']['position_gap'])


if __name__ == '__main__':
    main()
