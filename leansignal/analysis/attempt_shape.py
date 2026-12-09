#!/usr/bin/env python3
"""340: does sibling proof-text agreement pick the passing attempt on the sealed test bank?

Development read 339 found that keeping the attempt whose proof text agrees most with its
siblings (mean 5-word-shingle Jaccard) solved 124 of 161 mixed development theorems against 101.7
expected from a uniform pick. That is decision-relevant, unlike the AUROCs in the paper, and it
contradicts "no tested signal ranks its attempts". This module runs the same read **once** on the
sealed miniF2F-test banks, after a freeze hashed this module, the plan and every test file it reads.

The three signals, all label-free and all computed from the completed 16-sample pool:
  text5   mean Jaccard of the attempt proof body's 5-word shingles with each sibling's (primary)
  support mean fraction of siblings stating each of the attempt's non-trivial `have` lemmas
  body    the proof body's whitespace-token count (a negative-length signal)

Two reads, both pre-declared:
  policy  keep the attempt with the highest score; solved theorems versus the theorem's own pass
          rate (the expected count of a uniform pick), theorem-clustered bootstrap
  auroc   within-theorem AUROC over pass/fail pairs of one theorem

Commands:
  analyse --banks B1[,B2] --freeze F --out O   the one sealed read
  freeze --banks B1[,B2] --out F               hashes of this module, the plan and the sealed inputs
  self-test

Requires Python 3.9+ and numpy. No GPU, Lean or model call; reads only the sealed banks' saved
generations and verifier verdicts.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

from leansignal.analysis.attempt_consensus import theorem_features
from leansignal.harness.rollouts import full_code, read_jsonl

SPLIT = 'test'
BANKS = {
    'goedel-minif2f-test': 'data/002-rollouts-v2-20261114',
    'deepseek-minif2f-test': 'data/054-second-prover-test-20261114',
}
KEYS = ('text5', 'support', 'jacc', 'body')
POLICY = 'text5'
AUROC_BAR = 0.60
AUROC_FLOOR = 0.55
BOOT = 2000
SEED = 340
PLAN = Path(__file__).resolve().parents[2] / 'experiments' / '340-sealed-attempt-shape' / 'PLAN.md'
DEFINITION = ('policy = keep the attempt with the highest score and count a mixed theorem solved; '
              'the random reference is the theorem\'s own pass rate. auroc = within-theorem '
              'pass-vs-fail pair AUROC, ties 1/2.')


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def body_tokens(code):
    from leansignal.analysis.lemma_extract import theorem_header_end
    end = theorem_header_end(code)
    return float(len(code[end:].split()) if end is not None else len(code.split()))


def load_sealed(bank_name):
    """{theorem: [row, ...]} of the sealed bank's loaded attempts with features and the verdict.

    Population is 144's (finish_reason stop, restorable code), joined to the verifier row by
    sample and checked against its code hash. Only mixed theorems (at least one pass and one
    failure) are kept; a theorem with a single outcome has no pass/fail pair and no choice."""
    run = Path(BANKS[bank_name])
    bank = json.loads((run / 'bank.json').read_text())['theorems']
    names = {t['name']: t for t in bank}
    verdict = {}
    for p in sorted((run / 'verify' / SPLIT).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    table, bad, loaded = {}, 0, 0
    for gen_path in sorted((run / 'gen' / SPLIT).glob('*.jsonl')):
        name = gen_path.stem
        if names[name]['split'] != SPLIT:
            raise SystemExit('refusing a non-sealed theorem: ' + name)
        attempts, passed = {}, {}
        for g in read_jsonl(gen_path):
            s = str(g['sample'])
            v = verdict.get((name, s))
            if v is None:
                raise SystemExit('no verifier row for %s/%s' % (name, s))
            if g['finish_reason'] != 'stop':
                continue
            code, _ = full_code(names[name]['lean4_code'], g['text'])
            if code is None:
                continue
            if v.get('code_sha256') != sha_text(code):
                bad += 1
                continue
            attempts[s] = dict(code=code, output_tokens=int(g['output_tokens']))
            passed[s] = v.get('passed') is True
            loaded += 1
        if bad:
            raise SystemExit('%d attempts of %s do not hash to the verifier row' % (bad, name))
        if len(attempts) < 2:
            continue
        feats, lem = theorem_features(attempts)
        rows = [dict(feats[s], passed=passed[s], body=body_tokens(attempts[s]['code']),
                     empty=not lem[s]) for s in sorted(attempts)]
        if 0 < sum(r['passed'] for r in rows) < len(rows):
            table[name] = rows
    return table, dict(loaded_attempts=loaded, mixed_theorems=len(table))


def policy(table, key):
    """Per-theorem (solved - pass rate) and solved/pass-rate totals for a keep-the-best policy."""
    diffs = {}
    solved = expected = 0.0
    for name, rows in table.items():
        rate = sum(1 for r in rows if r['passed']) / len(rows)
        s = 1.0 if max(rows, key=lambda r: round(r[key], 12))['passed'] else 0.0
        diffs[name] = (s - rate, 1.0)
        solved += s
        expected += rate
    return diffs, solved, expected


def boot_mean(diffs, boot=BOOT, seed=SEED):
    names = sorted(diffs)
    D = np.array([diffs[n][0] for n in names])
    rng = np.random.default_rng(seed)
    W = rng.multinomial(len(names), np.full(len(names), 1 / len(names)), size=boot).astype(float)
    return ((W @ D) / len(names)).tolist()


def interval(reps, level=95.0):
    lo, hi = np.percentile(reps, [(100 - level) / 2, 100 - (100 - level) / 2])
    return float(lo), float(hi)


def pair_auroc(table, key, sign=1.0):
    out = {}
    for name, rows in table.items():
        pos = [sign * round(r[key], 12) for r in rows if r['passed']]
        neg = [sign * round(r[key], 12) for r in rows if not r['passed']]
        if not pos or not neg:
            continue
        c = sum(1.0 if a > b else 0.5 if a == b else 0.0 for a in pos for b in neg)
        out[name] = (c, float(len(pos) * len(neg)))
    return out


def auroc(table, key, boot=BOOT, seed=SEED):
    sign = -1.0 if key == 'body' else 1.0
    t = pair_auroc(table, key, sign)
    names = sorted(t)
    C = np.array([t[n][0] for n in names])
    P = np.array([t[n][1] for n in names])
    rng = np.random.default_rng(seed)
    W = rng.multinomial(len(names), np.full(len(names), 1 / len(names)), size=boot).astype(float)
    reps = ((W @ C) / (W @ P)).tolist()
    return dict(point=float(C.sum() / P.sum()), ci95=list(interval(reps, 95)),
                pairs=int(P.sum()), theorems=len(names))


def verdict(a, gain):
    confirmed = a['point'] >= AUROC_BAR and a['ci95'][0] > AUROC_FLOOR and gain['ci95'][0] > 0
    return 'CONFIRMED' if confirmed else 'NOT CONFIRMED'


def analyse(args):
    banks = args.banks.split(',')
    check_freeze(args.freeze, banks)
    out = {}
    for bank in banks:
        table, count = load_sealed(bank)
        diffs, solved, expected = policy(table, POLICY)
        reps = boot_mean(diffs)
        gain = dict(point=float(np.mean([d[0] for d in diffs.values()])), ci95=list(interval(reps, 95)),
                    solved=solved, expected=round(expected, 3), mixed=len(table))
        a = auroc(table, POLICY)
        out[bank] = dict(count=count, policy=dict(key=POLICY, **gain), auroc=a,
                         verdict=verdict(a, gain),
                         secondary={k: dict(policy=policy(table, k)[1:],
                                            auroc=auroc(table, k)) for k in KEYS if k != POLICY})
    result = dict(definition=DEFINITION, split=SPLIT, rule=dict(auroc_bar=AUROC_BAR,
                                                                auroc_floor=AUROC_FLOOR,
                                                                policy_ci_lower='> 0'),
                  banks=out)
    Path(args.out).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    return 0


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


def freeze(args):
    banks = args.banks.split(',')
    doc = dict(module='leansignal/analysis/attempt_shape.py', module_sha=sha_file(__file__),
               plan='experiments/340-sealed-attempt-shape/PLAN.md', plan_sha=sha_file(PLAN),
               split=SPLIT, banks=bank_digests(banks),
               rule=dict(auroc_bar=AUROC_BAR, auroc_floor=AUROC_FLOOR, policy='text5'))
    Path(args.out).write_text(json.dumps(doc, indent=2) + '\n')
    print(json.dumps(doc, indent=2))
    return 0


def check_freeze(path, banks):
    doc = json.loads(Path(path).read_text())
    if doc['module_sha'] != sha_file(__file__):
        raise SystemExit('freeze mismatch: module changed')
    if doc['plan_sha'] != sha_file(PLAN):
        raise SystemExit('freeze mismatch: plan changed')
    if sorted(doc['banks']) != sorted(banks):
        raise SystemExit('freeze mismatch: bank set')
    if doc['banks'] != bank_digests(banks):
        raise SystemExit('freeze mismatch: sealed inputs changed')


def self_test():
    rows = {'t': [dict(passed=True, text5=0.9, support=0.0), dict(passed=False, text5=0.1, support=0.0)],
            'u': [dict(passed=True, text5=0.1, support=0.0), dict(passed=False, text5=0.9, support=0.0)]}
    diffs, solved, expected = policy(rows, 'text5')
    assert solved == 1.0 and expected == 1.0 and diffs['t'][0] == 0.5 and diffs['u'][0] == -0.5
    a = auroc(rows, 'text5', boot=20, seed=1)
    assert a['point'] == 0.5 and a['pairs'] == 2 and len(a['ci95']) == 2
    assert verdict(dict(point=0.68, ci95=[0.62, 0.74]), dict(ci95=[0.02, 0.20])) == 'CONFIRMED'
    assert verdict(dict(point=0.58, ci95=[0.52, 0.64]), dict(ci95=[0.02, 0.20])) == 'NOT CONFIRMED'
    assert verdict(dict(point=0.68, ci95=[0.62, 0.74]), dict(ci95=[-0.01, 0.20])) == 'NOT CONFIRMED'
    print('attempt_shape self-test passed')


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
    sys.exit(main())
