#!/usr/bin/env python3
"""386j: does the sealed paired mark survive on theorems with no public near-duplicate?

Post-hoc descriptive sensitivity of 359's sealed paired read to benchmark exposure.
Population: 131's outcome-blind clean flags (72 miniF2F-test theorems with no near-
or exact formal/informal match in any of five public Lean corpora; overlap.json was
committed before any outcome was joined). Statistic: 359's exact construction
(collect + gap_bootstrap, theorem-clustered, 4000 replicates, seed 359), restricted
to the clean theorems, and beside it the flagged theorems. No bar, no verdict.

Run from the repository root: python3 experiments/386j-clean-subset/read.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from leansignal.analysis import error_localisation as E  # noqa: E402

BANKS = ('goedel-minif2f-test', 'deepseek-minif2f-test')
RECORD = Path(__file__).resolve().parent
AUDIT = ROOT / 'experiments' / '131-test-bank-audit' / 'overlap.json'


def restricted(table, keep):
    return {n: rows for n, rows in table.items() if n in keep}


def main():
    audit = json.loads(AUDIT.read_text())
    clean, flagged = set(audit['clean']), set(audit['flagged'])
    allt = {}
    per_bank = {}
    for bank in BANKS:
        table, _ = E.collect(bank)
        per_bank[bank] = {
            'full': E.gap_bootstrap(table, 'logprob'),
            'clean': E.gap_bootstrap(restricted(table, clean), 'logprob'),
            'flagged': E.gap_bootstrap(restricted(table, flagged), 'logprob'),
            'theorems': len(table),
            'clean_theorems': len(restricted(table, clean)),
            'flagged_theorems': len(restricted(table, flagged)),
        }
        for n, rows in table.items():
            allt.setdefault(bank + '/' + n, [])
            allt[bank + '/' + n].extend(rows)
    # union keyed bank/theorem exactly like error_localisation.analyse()
    def by_name(tab, keep):
        return {k: v for k, v in tab.items() if k.split('/', 1)[1] in keep}
    allnames = sorted({k.split('/', 1)[1] for k in allt})
    clean_tab = by_name(allt, clean)
    flag_tab = by_name(allt, flagged)
    out = dict(
        definition=('Post-hoc sensitivity of 359\u2019s sealed paired mark to benchmark '
                    'exposure: 359\u2019s exact statistic (near-band percentile gap, '
                    'failed minus sibling plant at the same relative position, '
                    'theorem-clustered bootstrap, 4000 replicates, seed 359) restricted to '
                    'the 72 miniF2F-test theorems with no near-duplicate in any public '
                    'corpus (131\u2019s outcome-blind flags) versus the 172 flagged. '
                    'Descriptive; no bar, no verdict.'),
        audit=dict(file=str(AUDIT.relative_to(ROOT)),
                   clean_n=len(clean), flagged_n=len(flagged)),
        banks=per_bank,
        pooled=dict(
            full=E.gap_bootstrap(allt, 'logprob'),
            clean=E.gap_bootstrap(clean_tab, 'logprob'),
            flagged=E.gap_bootstrap(flag_tab, 'logprob')),
        theorems_pooled=dict(n=len(allnames), clean=len(clean_tab),
                             flagged=len(flag_tab)),
    )
    (RECORD / 'analysis.json').write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    print(json.dumps(out, indent=1, sort_keys=True))


if __name__ == '__main__':
    main()
