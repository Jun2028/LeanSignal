"""Reproduction check of 360's bank-qualified pooled primary (drift-audit finding 2).

The 2026-11-25 analyse keyed pooled rows by theorem name alone, so the two sealed
banks (same 488 names) overwrote each other. The analyse now pools with (bank,
theorem) keys (2026-11-26); this re-runs collect_strata/strata_tables/gap_of on the
same saved banks and must reproduce analysis.json's pooled_primary and per-bank gaps.
Run from the repo root: python3 experiments/360-error-localisation-strata/corrected_read.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from leansignal.analysis import error_localisation_strata as S

BANKS = ('goedel-minif2f-test', 'deepseek-minif2f-test')
HELPER = Path(__file__).resolve().parent


def main():
    out = {'banks': {}, 'yield': {}}
    pooled = {}
    totals = {'failed': 0, 'ok': 0}
    for bank in BANKS:
        tab, y = S.collect_strata(bank)
        sub = S.strata_tables(tab, 'cls').get('tactic-failed', {})
        out['banks'][bank] = S.gap_of(sub)
        out['yield'][bank] = {k: int(v) for k, v in y.items()}
        totals['failed'] += y['failed']
        totals['ok'] += y['ok']
        for n, rows in sub.items():
            pooled['%s|%s' % (bank, n)] = rows
    out['pooled_primary'] = S.gap_of(pooled)
    out['yield_total'] = totals
    out['usable_rows'] = totals['ok']
    out['primary_yield'] = out['pooled_primary']['n_failed'] if out['pooled_primary'] else 0
    out['primary_yield_rate'] = (
        out['primary_yield'] / totals['ok'] if totals['ok'] else None)
    out['usable_rate'] = totals['ok'] / totals['failed'] if totals['failed'] else None
    frozen = json.loads((HELPER / 'analysis.json').read_text())
    for bank in BANKS:
        a, b = out['banks'][bank], frozen['banks'][bank]['primary_gap']
        if abs(a['point'] - b['point']) > 1e-9 or a['n_failed'] != b['n_failed']:
            raise SystemExit('corrected_read does not reproduce analysis.json for %s' % bank)
    a, b = out['pooled_primary'], frozen['pooled_primary']
    if abs(a['point'] - b['point']) > 1e-9 or a['n_failed'] != b['n_failed']:
        raise SystemExit('corrected_read does not reproduce analysis.json pooled_primary')
    (HELPER / 'corrected_read.json').write_text(
        json.dumps(out, indent=1, sort_keys=True) + '\n')
    print(json.dumps(out, indent=1, sort_keys=True))


if __name__ == '__main__':
    main()
