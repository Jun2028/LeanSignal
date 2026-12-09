#!/usr/bin/env python3
"""344: does the sealed pool-agreement signal replicate on Lean Workbook?

340 found that keeping the attempt whose proof text agrees most with its siblings (mean Jaccard of
5-word shingles, statement excluded) solves more mixed theorems than a uniform pick on the sealed
miniF2F-test banks. Both banks are miniF2F; an open question asks whether the signal is a
property of that benchmark family. This module runs the identical label-free feature and the
identical two reads **once** on the sealed Lean Workbook bank (129: 448 theorems x 8 samples), a
different generator and distribution whose sealed half entered neither 339's development read nor
340's miniF2F reads.

Reads (frozen in experiments/344-sealed-leanworkbook-shape/PLAN.md before any outcome is joined):
  auroc   within-theorem pass/fail pair AUROC for text5 (primary)
  policy  keep the max-text5 attempt; solved theorems versus the theorem's own pass rate (secondary)

Commands:
  pilot                                  plumbing only: extraction yield and hash matches, no outcome
  analyse --freeze F --out O             the one sealed read; refuses without a matching freeze
  freeze --out F                         hashes of this module, the plan, helpers and bank inputs
  self-test

Requires Python 3.9+ and numpy. CPU only; no GPU, Lean, API, generation or model call.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

from leansignal.analysis.attempt_consensus import theorem_features
from leansignal.analysis.attempt_shape import auroc, boot_mean, interval, policy
from leansignal.harness.rollouts import full_code, read_jsonl

RUN = Path('data/129-lean-workbook/bank')
SPLIT = 'test'
KEY = 'text5'
POLICY = 'text5'
KEYS = ('text5', 'support', 'jacc', 'body')
BOOT = 4000
SEED = 344
AUROC_BAR = 0.60
AUROC_FLOOR = 0.55
PLAN = Path(__file__).resolve().parents[2] / 'experiments' / '344-sealed-leanworkbook-shape' / 'PLAN.md'
HELPERS = ('leansignal/analysis/attempt_shape.py', 'leansignal/analysis/attempt_consensus.py',
           'leansignal/harness/rollouts.py')
DEFINITION = ('text5 = mean Jaccard of the attempt proof body\'s 5-word shingles with each sibling\'s; '
              'policy = keep the max-text5 attempt and count a mixed theorem solved, the random '
              'reference is the theorem\'s own pass rate; auroc = within-theorem pass-vs-fail pair '
              'AUROC, ties 1/2.')


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def body_tokens(code):
    from leansignal.analysis.lemma_extract import theorem_header_end
    end = theorem_header_end(code)
    return float(len(code[end:].split()) if end is not None else len(code.split()))


def load():
    """{theorem: [row, ...]} of the sealed bank's loaded attempts with features and the verdict.

    Population is 144's (finish_reason stop, restorable code, sha256 equal to the verifier row's
    code_sha256), the same rule as 340. Only mixed theorems are kept: a theorem with a single
    outcome has no pass/fail pair and no choice."""
    bank = json.loads((RUN / 'bank.json').read_text())['theorems']
    names = {t['name']: t for t in bank}
    verdict = {}
    for p in sorted((RUN / 'verify' / SPLIT).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    table, bad, loaded, skipped = {}, 0, 0, collections.Counter()
    for gen_path in sorted((RUN / 'gen' / SPLIT).glob('*.jsonl')):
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
                skipped['finish:' + str(g['finish_reason'])] += 1
                continue
            code, reason = full_code(names[name]['lean4_code'], g['text'])
            if code is None:
                skipped[reason] += 1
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
    count = dict(theorems=len(names), gen_files=len(list((RUN / 'gen' / SPLIT).glob('*.jsonl'))),
                 verify_files=len(list((RUN / 'verify' / SPLIT).glob('*.jsonl'))),
                 loaded_attempts=loaded, skipped=dict(skipped), mixed_theorems=len(table))
    return table, count



def ranking_verdict(a):
    ok = a['point'] >= AUROC_BAR and a['ci95'][0] > AUROC_FLOOR
    return 'REPLICATES' if ok else 'NOT REPLICATED AT THIS POWER'


def policy_verdict(gain):
    return 'RESOLVED' if gain['ci95'][0] > 0 else 'UNRESOLVED'


def analyse(args):
    check_freeze(args.freeze)
    table, count = load()
    diffs, solved, expected = policy(table, POLICY)
    reps = boot_mean(diffs, boot=BOOT, seed=SEED)
    gain = dict(point=float(np.mean([d[0] for d in diffs.values()])), solved=solved,
                expected=round(expected, 3), mixed=len(table),
                ci95=list(interval(reps, 95)))
    a = auroc(table, KEY, boot=BOOT, seed=SEED)
    result = dict(definition=DEFINITION, split=SPLIT, bank='129-lean-workbook',
                  rule=dict(auroc_bar=AUROC_BAR, auroc_floor=AUROC_FLOOR,
                            policy_ci_lower='> 0 (secondary)'),
                  count=count,
                  auroc=dict(a, verdict=ranking_verdict(a)),
                  policy=dict(key=POLICY, **gain, verdict=policy_verdict(gain)),
                  secondary={k: dict(policy=dict(zip(('solved', 'expected'), policy(table, k)[1:])),
                                     auroc=auroc(table, k, boot=BOOT, seed=SEED))
                             for k in KEYS if k != KEY})
    Path(args.out).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    return 0


def bank_digest():
    files = sorted((RUN / 'gen' / SPLIT).glob('*.jsonl')) + sorted((RUN / 'verify' / SPLIT).glob('*.jsonl'))
    h = hashlib.sha256()
    for p in files:
        h.update(p.name.encode())
        h.update(sha_file(p).encode())
    return dict(run=str(RUN), files=len(files), digest=h.hexdigest(),
                bank_json=sha_file(RUN / 'bank.json'), protocol=sha_file(RUN / 'protocol.json'))


def freeze(args):
    doc = dict(module='leansignal/analysis/attempt_shape_lw.py', module_sha=sha_file(__file__),
               plan='experiments/344-sealed-leanworkbook-shape/PLAN.md', plan_sha=sha_file(PLAN),
               helpers={p: sha_file(PLAN.parents[2] / p) for p in HELPERS},
               split=SPLIT, bank=bank_digest(),
               rule=dict(auroc_bar=AUROC_BAR, auroc_floor=AUROC_FLOOR, primary='auroc',
                         secondary='policy'))
    Path(args.out).write_text(json.dumps(doc, indent=2) + '\n')
    print(json.dumps(doc, indent=2))
    return 0


def check_freeze(path):
    doc = json.loads(Path(path).read_text())
    if doc['module_sha'] != sha_file(__file__):
        raise SystemExit('freeze mismatch: module changed')
    if doc['plan_sha'] != sha_file(PLAN):
        raise SystemExit('freeze mismatch: plan changed')
    if doc['helpers'] != {p: sha_file(PLAN.parents[2] / p) for p in HELPERS}:
        raise SystemExit('freeze mismatch: helper module changed')
    if doc['bank'] != bank_digest():
        raise SystemExit('freeze mismatch: sealed bank inputs changed')


def pilot(args):
    """Plumbing only: extraction yield and hash agreement, never the pass label."""
    table, count = load()
    print(json.dumps(count, indent=2))
    return 0


def self_test():
    rows = {'t': [dict(passed=True, text5=0.9, support=0.0, jacc=0.0, body=10.0),
                  dict(passed=False, text5=0.1, support=0.0, jacc=0.0, body=11.0)],
            'u': [dict(passed=True, text5=0.1, support=0.0, jacc=0.0, body=10.0),
                  dict(passed=False, text5=0.9, support=0.0, jacc=0.0, body=11.0)]}
    diffs, solved, expected = policy(rows, 'text5')
    assert solved == 1.0 and expected == 1.0 and diffs['t'][0] == 0.5 and diffs['u'][0] == -0.5
    a = auroc(rows, 'text5', boot=20, seed=1)
    assert a['point'] == 0.5 and a['pairs'] == 2 and len(a['ci95']) == 2
    assert ranking_verdict(dict(point=0.68, ci95=[0.62, 0.74])) == 'REPLICATES'
    assert ranking_verdict(dict(point=0.58, ci95=[0.52, 0.64])) == 'NOT REPLICATED AT THIS POWER'
    assert ranking_verdict(dict(point=0.62, ci95=[0.54, 0.70])) == 'NOT REPLICATED AT THIS POWER'
    assert policy_verdict(dict(ci95=[0.02, 0.2])) == 'RESOLVED'
    assert policy_verdict(dict(ci95=[-0.01, 0.2])) == 'UNRESOLVED'
    print('attempt_shape_lw self-test passed')


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd', required=True)
    q = sub.add_parser('pilot')
    q = sub.add_parser('analyse'); q.add_argument('--freeze', required=True); q.add_argument('--out', required=True)
    q = sub.add_parser('freeze'); q.add_argument('--out', required=True)
    sub.add_parser('self-test')
    args = p.parse_args()
    if args.cmd == 'analyse':
        return analyse(args)
    if args.cmd == 'freeze':
        return freeze(args)
    if args.cmd == 'pilot':
        return pilot(args)
    self_test()
    return 0


if __name__ == '__main__':
    sys.exit(main())
