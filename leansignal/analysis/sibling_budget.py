#!/usr/bin/env python3
"""393: does checking in sibling-agreement order certify more theorems than generation order?

340 showed that keeping the attempt whose proof text agrees most with its siblings (text5)
solves more sealed mixed theorems than a uniform pick, and the strategy still leaves "gain
over the first attempt" as not established. This module compares agreement order against
generation order (sample 0 first) at equal check budgets m = 1, 2, 4, 8 on 340's exact
population, reporting the uniform pick only as the reference that must reproduce 340.

For each mixed theorem and budget m: certified_agreement(m) is 1 iff any of the top-m attempts
in agreement order (descending text5, ties by earlier position) passed; certified_first(m) is
1 iff any of the first m attempts in generation order (ascending position) passed; uniform(m)
= 1 - C(n-k, m)/C(n, m) is the exact expectation for a uniform m-subset.

Commands:
  analyse --freeze F --out O   the one read
  freeze --out F               hashes of this module, the plan, attempt_shape, and the sealed inputs
  self-test

Requires Python 3.9+ and numpy. No GPU, Lean or model call; reads 340's sealed banks only.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from leansignal.analysis.attempt_shape import BANKS, auroc as _auroc
from leansignal.analysis.attempt_shape import interval, load_sealed

SPLIT = 'test'
KEY = 'text5'
BUDGETS = (1, 2, 4, 8)
AUROC_BAR = 0.60
AUROC_FLOOR = 0.55
BOOT = 2000
SEED = 392
PLAN = Path(__file__).resolve().parents[2] / 'experiments' / '393-sibling-budget' / 'PLAN.md'
DEFINITION = ('certified_agreement(m) = any pass among the top-m attempts by descending text5 '
              '(ties by earlier sample position); certified_first(m) = any pass among the first m '
              'in generation order (ascending sample position); uniform(m) = 1 - C(n-k, m)/C(n, m). '
              'Gains are means over mixed theorems with theorem-clustered bootstrap intervals.')


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def uniform(m, n, k):
    if m >= n:
        return 1.0 if k > 0 else 0.0
    if k == 0:
        return 0.0
    return 1.0 - math.comb(n - k, m) / math.comb(n, m)


def ranked(rows):
    agree = sorted(rows, key=lambda r: (-round(r[KEY], 12), r['position']))
    first = sorted(rows, key=lambda r: r['position'])
    return agree, first


def certified(ranking, m):
    return 1.0 if any(r['passed'] for r in ranking[:m]) else 0.0


def budget_gain(table, m):
    """(diffs_vs_first, diffs_vs_uniform, counts) at budget m."""
    diff_first, diff_uniform, counts = {}, {}, {}
    for name, rows in table.items():
        n = len(rows)
        k = sum(1 for r in rows if r['passed'])
        mm = min(m, n)
        agree, first = ranked(rows)
        c_a = certified(agree, mm)
        c_f = certified(first, mm)
        u = uniform(mm, n, k)
        diff_first[name] = c_a - c_f
        diff_uniform[name] = c_a - u
        counts[name] = dict(agree=c_a, first=c_f, uniform=u, n=n, k=k)
    return diff_first, diff_uniform, counts


def boot_mean(diffs, boot=BOOT, seed=SEED):
    names = sorted(diffs)
    d = np.array([diffs[n] for n in names])
    rng = np.random.default_rng(seed)
    w = rng.multinomial(len(names), np.full(len(names), 1 / len(names)), size=boot).astype(float)
    return ((w @ d) / len(names)).tolist()


def gain(diffs):
    reps = boot_mean(diffs)
    return dict(point=float(np.mean(list(diffs.values()))), ci95=list(interval(reps, 95)),
                theorems=len(diffs))


def verdict(a, gain_first):
    confirmed = a['point'] >= AUROC_BAR and a['ci95'][0] > AUROC_FLOOR and gain_first['ci95'][0] > 0
    return 'CONFIRMED' if confirmed else 'NOT CONFIRMED'


def bank_digests(banks):
    out = {}
    for bank in banks:
        run = Path(BANKS[bank])
        files = sorted((run / 'gen' / SPLIT).glob('*.jsonl')) + sorted((run / 'verify' / SPLIT).glob('*.jsonl'))
        h = hashlib.sha256()
        for p in files:
            h.update(p.name.encode())
            h.update(sha_file(p).encode())
        out[bank] = dict(run=str(run), files=len(files), digest=h.hexdigest(),
                         bank_json=sha_file(run / 'bank.json'), protocol=sha_file(run / 'protocol.json'))
    return out


def analyse(args):
    banks = args.banks.split(',')
    check_freeze(args.freeze, banks)
    out = {}
    for bank in banks:
        table, count = load_sealed(bank)
        for m in BUDGETS:
            d_first, d_uniform, _ = budget_gain(table, m)
            out.setdefault(bank, {})[f'gain_first_{m}'] = gain(d_first)
            out.setdefault(bank, {})[f'gain_uniform_{m}'] = gain(d_uniform)
        a = _auroc(table, KEY, boot=BOOT, seed=SEED)
        per_bank = out[bank]
        per_bank['auroc'] = a
        per_bank['count'] = count
        per_bank['verdict'] = verdict(a, per_bank['gain_first_1'])
        _, _, counts1 = budget_gain(table, 1)
        per_bank['solved_first_1'] = int(sum(1 for c in counts1.values() if c['first'] == 1.0))
        per_bank['solved_agreement_1'] = int(sum(1 for c in counts1.values() if c['agree'] == 1.0))
        
    result = dict(definition=DEFINITION, split=SPLIT, budgets=list(BUDGETS),
                  rule=dict(auroc_bar=AUROC_BAR, auroc_floor=AUROC_FLOOR,
                            primary='gain_first_1', primary_ci_lower='> 0'),
                  banks=out)
    Path(args.out).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    return 0


def freeze(args):
    banks = args.banks.split(',')
    import leansignal.analysis.attempt_shape as shape
    doc = dict(module='leansignal/analysis/sibling_budget.py', module_sha=sha_file(__file__),
               plan='experiments/393-sibling-budget/PLAN.md', plan_sha=sha_file(PLAN),
               imported=dict(module='leansignal/analysis/attempt_shape.py',
                             module_sha=sha_file(inspect_path(shape))),
               split=SPLIT, budgets=list(BUDGETS), banks=bank_digests(banks),
               rule=dict(auroc_bar=AUROC_BAR, auroc_floor=AUROC_FLOOR, primary='gain_first_1'))
    Path(args.out).write_text(json.dumps(doc, indent=2) + '\n')
    print(json.dumps(doc, indent=2))
    return 0


def inspect_path(module):
    return Path(module.__file__)


def check_freeze(path, banks):
    doc = json.loads(Path(path).read_text())
    if doc['module_sha'] != sha_file(__file__):
        raise SystemExit('freeze mismatch: module changed')
    if doc['plan_sha'] != sha_file(PLAN):
        raise SystemExit('freeze mismatch: plan changed')
    import leansignal.analysis.attempt_shape as shape
    if doc['imported']['module_sha'] != sha_file(inspect_path(shape)):
        raise SystemExit('freeze mismatch: imported attempt_shape changed')
    if sorted(doc['banks']) != sorted(banks):
        raise SystemExit('freeze mismatch: bank set')
    if doc['banks'] != bank_digests(banks):
        raise SystemExit('freeze mismatch: sealed inputs changed')


def self_test():
    rows = {'t': [dict(passed=True, text5=0.9, position=1.0), dict(passed=False, text5=0.5, position=0.0), dict(passed=True, text5=0.1, position=2.0)],
            'u': [dict(passed=False, text5=0.9, position=0.0), dict(passed=True, text5=0.1, position=1.0)]}
    d_first, d_uniform, counts = budget_gain(rows, 1)
    assert counts['t']['agree'] == 1.0 and counts['t']['first'] == 0.0
    assert counts['u']['agree'] == 0.0 and counts['u']['first'] == 0.0
    assert d_first['t'] == 1.0 and abs(d_uniform['t'] - 1 / 3) < 1e-12
    assert abs(uniform(1, 3, 2) - 2 / 3) < 1e-12 and uniform(2, 3, 2) == 1.0
    d2, _, c2 = budget_gain(rows, 2)
    assert d2['u'] == 0.0 and c2['u']['agree'] == 1.0 and c2['u']['first'] == 1.0
    g = gain({'t': 1.0, 'u': 0.0})
    assert g['point'] == 0.5 and g['theorems'] == 2 and len(g['ci95']) == 2
    assert verdict(dict(point=0.68, ci95=[0.62, 0.74]), dict(ci95=[0.02, 0.20])) == 'CONFIRMED'
    assert verdict(dict(point=0.68, ci95=[0.62, 0.74]), dict(ci95=[-0.01, 0.20])) == 'NOT CONFIRMED'
    print('sibling_budget self-test passed')


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd', required=True)
    q = sub.add_parser('analyse'); q.add_argument('--banks', default=','.join(BANKS)); q.add_argument('--freeze', required=True); q.add_argument('--out', required=True)
    q = sub.add_parser('freeze'); q.add_argument('--banks', default=','.join(BANKS)); q.add_argument('--out', required=True)
    sub.add_parser('self-test')
    args = p.parse_args()
    if args.cmd == 'analyse':
        return analyse(args)
    if args.cmd == 'freeze':
        return freeze(args)
    self_test()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
