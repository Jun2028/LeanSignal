#!/usr/bin/env python3
"""Freeze hashes for 197: the plan, the label table, the protocol and the two code paths.

Written and committed before any sample of the audit-unprovable bank exists; the bank hash and the
job ids are appended by `--amend` after the bank is built and before generation is submitted.

  python3 experiments/197-misformalisation/freeze.py --write
  python3 experiments/197-misformalisation/freeze.py --amend --bank <run>/bank.json --jobs ...
"""
import argparse
import hashlib
import json
import time
from pathlib import Path

RECORD = Path(__file__).resolve().parent
REPO = RECORD.parents[1]
FILES = ('PLAN.md', 'labels.json', 'protocol.json')


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def payload():
    labels = json.loads((RECORD / 'labels.json').read_text())
    counts = labels['counts']
    return dict(
        created=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
        study='197-misformalisation',
        record=dict(file=str(RECORD.relative_to(REPO)), hashes={f: sha256(RECORD / f) for f in FILES}),
        code=dict(
            generation='leansignal/harness/rollouts.py',
            analysis='leansignal/analysis/misformalised.py',
            hashes={'leansignal/harness/rollouts.py': sha256(REPO / 'leansignal/harness/rollouts.py'),
                    'leansignal/analysis/misformalised.py': sha256(REPO / 'leansignal/analysis/misformalised.py')}),
        sources=labels['sources'],
        population=dict(classes=counts, primary=dict(
            false=dict(valid=counts.get('valid/misformalised', 0), test=counts.get('test/misformalised', 0)),
            hard_true=dict(valid=counts.get('valid/true/unsolved', 0), test=counts.get('test/true/unsolved', 0)),
            excluded=dict(audit_conflict=counts.get('test/audit_conflict', 0),
                          unaudited_kept=sum(v for k, v in counts.items() if k.endswith('/none')),
                          true_solved=sum(v for k, v in counts.items() if k.endswith('/true/solved'))))),
        protocol=dict(model=json.loads((RECORD / 'protocol.json').read_text())['model'],
                      samples_per_statement=16, splits=('valid', 'test')),
        reading=dict(primary='transfer AUROC on the test split (train on valid); 95% theorem bootstrap, 2000 reps',
                     helps='point >= 0.70 and low95 > 0.50',
                     no_separation='high95 < 0.70', else_='INCONCLUSIVE',
                     baselines=('statement length', 'TF-IDF', 'length + TF-IDF', 'textbook prior')),
        amendment=dict(
            date='2026-11-24',
            what='the error-class taxonomy was extended from 7 to 9 named classes before any sample of '
                 'the audit-false bank existed',
            why='on the 248 hard-true comparator rows only, 22.2% of captured first errors fell in '
                '`other`; the extension cut that to 2.2% (hard-true rows only)',
            no_leak='the audit-false class had no generated or verified row when this was measured; the '
                    'classifier is fitted on the valid split and read once on the test split',
            before='leansignal/analysis/misformalised.py at commit 7dedd45',
            after=sha256(REPO / 'leansignal/analysis/misformalised.py')),
        compute=dict(gpu_hours_cap=8.0, generation_draws=976, lean_cpu_hours_cap=12.0,
                     lean_wall_hours_cap=8.0, lean_workers=6, walltime_hours_per_job=8.0),
        commands=dict(
            bank=('python3 -m leansignal.harness.rollouts hard-bank --run $RUN --audit unprovable '
                  '--mobench $S/MOBench.jsonl --proofnet-valid $S/proofnet-sharp-valid.jsonl '
                  '--proofnet-test $S/proofnet-sharp-test.jsonl --proofnet-audit $S/audit.jsonl '
                  '--proofnet-audit-index $S/verified-index.jsonl --project $P --workers 3'),
            generate=('python3 -m leansignal.harness.submit --job-dir $J --module leansignal.harness.rollouts '
                      '--hours 8 -- generate --run $RUN --split {valid,test} --family proofnet '
                      '--model models/Goedel-LM__Goedel-Prover-V2-8B '
                      '--samples-start 0 --samples-end 16'),
            verify=('python3 -m leansignal.harness.rollouts verify --run $RUN --split {valid,test} '
                    '--project $P --workers 6 --heartbeats 400000 --cpu-limit 300 --timeout 3600 --silence 300'),
            analyse=('python3 -m leansignal.analysis.misformalised analyse --bank-run $RUN '
                     '--labels experiments/197-misformalisation/labels.json --valid-run $R038 '
                     '--test-run $R145 --out experiments/197-misformalisation/analysis.json')))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--write', action='store_true')
    p.add_argument('--amend', action='store_true')
    p.add_argument('--bank', type=Path)
    p.add_argument('--jobs', nargs='*', default=[])
    p.add_argument('--units', nargs='*', default=[])
    a = p.parse_args()
    path = RECORD / 'freeze.json'
    if a.write:
        d = payload()
        if path.exists():                     # keep what --amend added after the bank and jobs existed
            old = json.loads(path.read_text())
            for key in ('bank', 'jobs', 'units', 'amended'):
                if key in old:
                    d[key] = old[key]
        path.write_text(json.dumps(d, indent=1, sort_keys=True) + '\n')
        print('wrote', path)
    if a.amend:
        d = json.loads(path.read_text())
        d['bank'] = dict(file=str(a.bank), sha256=sha256(a.bank),
                         theorems=len(json.loads(a.bank.read_text())['theorems']))
        d['jobs'] = a.jobs
        d['units'] = a.units
        d['amended'] = time.strftime('%Y-%m-%dT%H:%M:%S%z')
        path.write_text(json.dumps(d, indent=1, sort_keys=True) + '\n')
        print('amended', path, d['bank'])
    if not (a.write or a.amend):
        p.error('one of --write/--amend is required')


if __name__ == '__main__':
    main()
