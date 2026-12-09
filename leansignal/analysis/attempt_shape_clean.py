#!/usr/bin/env python3
"""340b: does the sealed attempt-shape signal survive decontamination?

The sealed read (340) found that keeping the attempt whose proof text agrees most with its siblings
solves more of the mixed miniF2F-test theorems than a uniform pick. 172 of the 244 test statements
have a near-duplicate in five public Lean corpora (131, whose overlap rule and labels were computed
from statements before any outcome was joined). If the signal is a memorised-template detector, the
72 clean theorems should carry little of it.

This is a pre-registered **sensitivity** on that existing subgroup, frozen before the subgroup
outcome is joined. It defines no new primary and no GO: it repeats 340's policy and AUROC reads on
the clean theorems only and reports the point with its theorem-clustered interval.

Commands:
  analyse --freeze F --out O
  freeze --out F
  self-test

Requires Python 3.9+ and numpy. Development/sealed banks as in 340; CPU only, no GPU, Lean or model.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

from leansignal.analysis.attempt_shape import BANKS, interval, load_sealed, policy
from leansignal.analysis.attempt_shape import auroc as _auroc

SPLIT = 'test'
KEY = 'text5'
POLICY = 'text5'
BOOT = 4000
SEED = 341
OVERLAP = Path(__file__).resolve().parents[2] / 'experiments' / '131-test-bank-audit' / 'overlap.json'
PLAN = Path(__file__).resolve().parents[2] / 'experiments' / '340b-clean-attempt-shape' / 'PLAN.md'


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def clean_theorems():
    doc = json.loads(OVERLAP.read_text())
    if doc['split'] != SPLIT or doc['theorems'] != 244:
        raise SystemExit('unexpected overlap population')
    return set(doc['clean'])


def read(table, clean):
    sub = {name: rows for name, rows in table.items() if name in clean}
    diffs, solved, expected = policy(sub, POLICY)
    names = sorted(diffs)
    D = np.array([diffs[n][0] for n in names])
    rng = np.random.default_rng(SEED)
    W = rng.multinomial(len(names), np.full(len(names), 1 / len(names)), size=BOOT).astype(float)
    reps = (W @ D) / len(names)
    a = _auroc(sub, KEY, boot=BOOT, seed=SEED)
    return dict(mixed_theorems=len(names), policy=dict(solved=solved, expected=round(expected, 3),
                                                       gain=float(D.mean()) if len(D) else None,
                                                       ci95=list(interval(reps, 95))),
                auroc=a)


def analyse(args):
    check_freeze(args.freeze)
    clean = clean_theorems()
    out = {}
    for bank in BANKS:
        table, count = load_sealed(bank)
        out[bank] = dict(count=count, **read(table, clean))
    result = dict(definition='340 policy (keep max text5) and AUROC on the 131 clean-72 subgroup only; '
                            'sensitivity, no GO rule', clean_theorems=len(clean), split=SPLIT, banks=out)
    Path(args.out).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    return 0


def bank_digests():
    out = {}
    for bank, run in BANKS.items():
        run = Path(run)
        files = sorted((run / 'gen' / SPLIT).glob('*.jsonl')) + sorted((run / 'verify' / SPLIT).glob('*.jsonl'))
        h = hashlib.sha256()
        for p in files:
            h.update(p.name.encode())
            h.update(sha_file(p).encode())
        out[bank] = dict(files=len(files), digest=h.hexdigest(), bank_json=sha_file(run / 'bank.json'))
    return out


def freeze(args):
    doc = dict(module='leansignal/analysis/attempt_shape_clean.py', module_sha=sha_file(__file__),
               plan='experiments/340b-clean-attempt-shape/PLAN.md', plan_sha=sha_file(PLAN),
               overlap='experiments/131-test-bank-audit/overlap.json', overlap_sha=sha_file(OVERLAP),
               split=SPLIT, banks=bank_digests(), key=KEY, boot=BOOT, seed=SEED)
    Path(args.out).write_text(json.dumps(doc, indent=2) + '\n')
    print(json.dumps(doc, indent=2))
    return 0


def check_freeze(path):
    doc = json.loads(Path(path).read_text())
    if doc['module_sha'] != sha_file(__file__):
        raise SystemExit('freeze mismatch: module changed')
    if doc['plan_sha'] != sha_file(PLAN):
        raise SystemExit('freeze mismatch: plan changed')
    if doc['overlap_sha'] != sha_file(OVERLAP):
        raise SystemExit('freeze mismatch: overlap file changed')
    if doc['banks'] != bank_digests():
        raise SystemExit('freeze mismatch: sealed inputs changed')


def self_test():
    assert clean_theorems() and len(clean_theorems()) == 72
    rows = {'t': [dict(passed=True, text5=0.9), dict(passed=False, text5=0.1)],
            'u': [dict(passed=True, text5=0.1), dict(passed=False, text5=0.9)]}
    r = read(rows, {'t'})
    assert r['mixed_theorems'] == 1 and r['policy']['solved'] == 1.0 and r['policy']['expected'] == 0.5
    assert r['auroc']['point'] == 1.0 and r['auroc']['pairs'] == 1
    print('attempt_shape_clean self-test passed')


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd', required=True)
    q = sub.add_parser('analyse'); q.add_argument('--freeze', required=True); q.add_argument('--out', required=True)
    q = sub.add_parser('freeze'); q.add_argument('--out', required=True)
    sub.add_parser('self-test')
    args = p.parse_args()
    if args.cmd == 'analyse':
        return analyse(args)
    if args.cmd == 'freeze':
        return freeze(args)
    self_test()
    return 0


if __name__ == '__main__':
    sys.exit(main())
