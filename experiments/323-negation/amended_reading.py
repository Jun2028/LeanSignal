#!/usr/bin/env python3
"""323's amended soundness reading: the clean guard is the 51 rows the audit calls faithful.

Reads only the frozen work folder's bank and verify rows, through the same
`leansignal.studies.negation` helpers the frozen analysis uses, and applies
[AMENDMENT-2.md](AMENDMENT-2.md): a verified disproof on a guard row with an audit error type
(`q4 != none`) is a finding/new Lean label, not a soundness failure; USABLE is decided on the 51
`q4 == none` rows, with the full 60 and the frozen full-guard reading reported beside it.

  python3 experiments/323-negation/amended_reading.py --work work/leansignal-323
  python3 experiments/323-negation/amended_reading.py --work ... --allow-partial --print

The frozen plan, module and analysis are untouched; this script is the post-data amendment's own
reproduction and writes amended_reading.json. Each guard cut carries the number of draws that
actually completed and a `upper_exposure_adjusted` 95% upper bound that treats a truncated draw as
unobserved exposure (the pooled 60-statement read needs this: a 0-count over the scheduled draws
would understate the bound when truncation is heavy).
"""
import argparse
import json
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from leansignal.studies import negation  # noqa: E402

OUT = REPO / 'experiments/323-negation/amended_reading.json'


def guard_cut(guard, keep):
    return {name: row for name, row in guard.items() if keep(row)}


def hits(rows):
    return [dict(name=name, original=row['original'], split=row['split'], q4=row['q4'],
                 samples=row['hits']) for name, row in sorted(rows.items()) if row['verified']]


def reading(primary, guard):
    if primary['hits'] >= 6 and guard['hits'] == 0:
        return 'USABLE'
    if primary['hits'] >= 1:
        return 'LOW-RECALL'
    return 'NONE DETECTED'


def seen_rows(rows):
    return [r for r in rows if r['seen']]


def completed_draws(work, read):
    """Non-truncated verify draws over the statements in a read ({name: view})."""
    total = 0
    for split in ('valid', 'test'):
        ver = negation.load_verify(work / 'cued-true', split)
        for name in read:
            total += sum(1 for v in ver.get(name, {}).values() if v.get('kind') != 'truncated')
    return total


def exposure_adjusted(rated, completed, draws=negation.SAMPLES['cued-true']):
    """95% upper for a 0-hit statement rate when only `completed` draws were exposed.

    Treats truncation as missing exposure: the per-draw Clopper-Pearson upper bound on the
    completed draws is extrapolated to a full `draws`-sample statement. It is a conservative
    reading, not a second estimate; a non-zero hit count returns None."""
    if rated['hits'] or not completed:
        return None
    _, hi = negation.clopper_pearson(0, completed)
    return round(100.0 * (1.0 - (1.0 - hi) ** draws), 1)


def build(work, allow_partial):
    for run in negation.RUNS:
        scheduled, seen, missing = negation.completeness(work, run)
        if seen < scheduled and not allow_partial:
            raise SystemExit('%s: %d/%d samples verified (%d missing); refusing a partial reading '
                             '(pass --allow-partial only for a diagnostic)' % (
                                 run, seen, scheduled, len(missing)))
    primary_rows = negation.verified_by_statement(work / 'cued-false')
    guard = negation.verified_by_statement(work / 'cued-true')
    clean = guard_cut(guard, lambda r: r['q4'] == 'none')
    flagged = guard_cut(guard, lambda r: r['q4'] != 'none')
    seen = {run: negation.completeness(work, run)[1] for run in negation.RUNS}
    complete = seen == {run: negation.SAMPLES[run] * 60 for run in negation.RUNS}
    if complete:
        primary_rows_read, guard_read = primary_rows, guard
        clean_read, flagged_read = clean, flagged
    else:
        # A partial read is a diagnostic, never a verdict: rates over the statements that
        # actually have draws, and no USABLE/LOW-RECALL/NONE reading until the run is complete.
        primary_rows_read = {n: r for n, r in primary_rows.items() if r['seen']}
        guard_read = {n: r for n, r in guard.items() if r['seen']}
        clean_read = {n: r for n, r in clean.items() if r['seen']}
        flagged_read = {n: r for n, r in flagged.items() if r['seen']}

    def guard_reading(read, basis):
        rated = negation.rate(list(read.values()))
        completed = completed_draws(work, read)
        rated['completed_draws'] = completed
        rated['upper_exposure_adjusted'] = exposure_adjusted(rated, completed)
        return dict(n_basis=basis, **rated)

    primary = negation.rate(list(primary_rows_read.values()))
    full = guard_reading(guard_read, 'all 60 guard rows')
    clean_rate = guard_reading(clean_read, '51 rows with audit q4 == none (25 valid, 26 test)')
    flagged_rate = guard_reading(flagged_read, '9 rows with audit q4 != none')
    return dict(
        issue=323,
        amendment='AMENDMENT-2.md',
        rule=('USABLE = cued recall >= 6/60 and 0 verified disproofs on the clean guard '
              '(q4 == none); a hit on a q4 != none guard row is a finding/new Lean label, '
              'reported separately and not a soundness failure'),
        complete=complete,
        seen=seen,
        primary=primary,
        guard_clean=clean_rate,
        guard_full=full,
        guard_flagged=flagged_rate,
        guard_hits=dict(clean=hits(clean), flagged=hits(flagged)),
        reading=reading(primary, clean_rate) if complete else 'INCOMPLETE',
        frozen_full_guard_reading=reading(primary, full) if complete else 'INCOMPLETE',
        anchor=('The frozen analysis (leansignal.studies.negation.analyse) still reports the '
                'full-guard reading; this file is the amended reading AMENDMENT-2 declares.'),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--work', type=Path, default=negation.WORK)
    p.add_argument('--allow-partial', action='store_true',
                   help='diagnostic dry run on an incomplete work folder; the record refuses one')
    p.add_argument('--print', dest='print_only', action='store_true')
    args = p.parse_args()
    doc = build(args.work, args.allow_partial)
    text = json.dumps(doc, indent=1) + '\n'
    if args.print_only:
        print(text, end='')
        return
    if not doc['complete']:
        raise SystemExit('refusing to write a partial amended_reading.json; --print is the '
                         'diagnostic path')
    OUT.write_text(text)
    print('wrote %s: primary %d/%d, clean guard %d/%d, full guard %d/%d, reading %s (frozen %s)%s' % (
        OUT.relative_to(REPO), doc['primary']['hits'], doc['primary']['n'],
        doc['guard_clean']['hits'], doc['guard_clean']['n'],
        doc['guard_full']['hits'], doc['guard_full']['n'],
        doc['reading'], doc['frozen_full_guard_reading'],
        '' if doc['complete'] else ' [PARTIAL: diagnostic, not the record]'))


if __name__ == '__main__':
    main()
