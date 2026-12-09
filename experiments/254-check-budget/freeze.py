#!/usr/bin/env python3
"""Freeze Pi (254): hash every input and record every constant before the analysis runs.

Writes freeze.json. Re-running refuses if an input changed since it was pinned: the point of the
file is that the record's numbers were produced by exactly these bytes.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'experiments' / '224-verifier-currency'))

import currency as C  # noqa: E402
from leansignal.analysis import check_budget as K  # noqa: E402
from leansignal.studies import reformalise as r1  # noqa: E402

HERE = Path(__file__).resolve().parent
FREEZE = HERE / 'freeze.json'
CODE = [
    ROOT / 'experiments' / '224-verifier-currency' / 'currency.py',
    ROOT / 'experiments' / '224-verifier-currency' / 'currency.json',
    ROOT / 'leansignal' / 'analysis' / 'check_budget.py',
    ROOT / 'leansignal' / 'studies' / 'reformalise.py',
    ROOT / 'leansignal' / 'studies' / 'reformalise_f1.py',
    HERE / 'PLAN.md',
    HERE / 'run.py',
    HERE / 'loader.py',
    HERE / 'freeze.py',
]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    if FREEZE.exists():
        raise SystemExit('freeze.json exists; the freeze is one-shot')
    banks = {}
    for bank, run in C.BANK_RUNS.items():
        base = C.RUNS / run
        rows = sorted(p for sub in ('gen/test', 'verify/test') for p in (base / sub).glob('*.jsonl'))
        banks[bank] = dict(run=run, files=len(rows), sha256=C.manifest(C.RUNS, rows)['sha256'])
    frozen = dict(
        date='2026-11-24',
        caps=list(K.CAPS),
        definitions=dict(
            cost='the verify row\'s recorded cpu_seconds; 0 when kind never reached Lean',
            solved='theorem with >=1 passing check of cost <= cap',
            cpu='sum over rows of min(cost, cap)',
            cpu_per_solved='cpu(cap) / solved(cap)',
        ),
        selection=dict(
            no_loss='smallest cap with solved(cap) == solved(300)',
            half_bill='smallest cap with cpu(cap) <= 0.5 * cpu(300), else null',
        ),
        replay=dict(mode='cpu', equivalents=16, samples=r1.SAMPLES, orderings=200,
                    budget='16 x the theorem mean capped fresh check (C\'s cpu_budget scaled by cap)',
                    cap_join=300.0),
        bootstrap=dict(reps=r1.BOOT, seeds={'frontier': 'cap-boot', 'contrast': 'cap-boot-c'}),
        c_revision=json.load(open(ROOT / 'experiments' / '224-verifier-currency' /
                                  'currency.json')).get('revision'),
        spend_only='exploratory, read before the freeze: the bill shares in the issue body',
    )
    payload = dict(frozen=frozen, inputs=banks, code={str(p.relative_to(ROOT)): sha(p) for p in CODE})
    FREEZE.write_text(json.dumps(payload, indent=1, sort_keys=True) + '\n')
    print('wrote', FREEZE)
    for p in CODE:
        print('  %s %s' % (sha(p)[:12], p.relative_to(ROOT)))
    for bank, v in banks.items():
        print('  %-22s %s %d rows' % (bank, v['sha256'][:12], v['files']))


if __name__ == '__main__':
    raise SystemExit(main())
