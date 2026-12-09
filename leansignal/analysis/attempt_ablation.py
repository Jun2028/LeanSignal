#!/usr/bin/env python3
"""342: why does proof-text agreement work, and is a cheaper statistic enough?

Descriptive ablation of 340's text5 on the saved sealed miniF2F-test banks.
Same population and hash checks as leansignal.analysis.attempt_shape
(finish_reason stop, restorable code, mixed theorems only); features are
label-free and computed from the completed 16-sample pool, statement excluded:

  text3 / text5 / text8 / text12  mean Jaccard of n-word shingles of the whole
      proof body with each sibling's (text5 is the 340 instrument)
  text5_last  the same mean Jaccard on the final blank-line block only
  support     mean fraction of siblings stating each of the attempt's lemmas
      (340 control, from attempt_consensus.theorem_features)
  body        proof-body token count (negative-length control, 340)

Read per feature per bank: keep-the-best policy (solved theorems vs the
theorem's own pass rate, theorem-clustered bootstrap) and within-theorem pair
AUROC. Stopping probe: the prefix of the pool in sample order at k = 4 and
k = 8; the fraction whose highest-text5 attempt matches the full-pool pick.

No head is selected from this read; the frozen 340 candidate stays text5.
No GPU, Lean, API, generation or model call; reads only the sealed banks'
saved generations and verifier verdicts.

Commands:
  analyse --freeze F --out O
  freeze --out F
  self-test

Requires Python 3.9+ and numpy.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from leansignal.analysis.attempt_consensus import shingles, theorem_features
from leansignal.analysis.attempt_shape import BANKS, auroc, bank_digests, boot_mean, interval, policy, sha_file
from leansignal.analysis.lemma_extract import theorem_header_end
from leansignal.harness.rollouts import full_code, read_jsonl

SPLIT = 'test'
SEED = 342
FEATURES = ('text3', 'text5', 'text8', 'text12', 'text5_last', 'support', 'body')
DEFINITION = ('descriptive ablation of text5 on the 340 population: '
              'text{n} = mean jaccard of whole-body n-word shingles with siblings; '
              'text5_last = the same on the final blank-line block only; '
              'policy = keep the attempt with the highest score, '
              'the random reference is the theorem\'s own pass rate; '
              'auroc = within-theorem pass-vs-fail pair AUROC, ties 1/2. '
              'No head is selected from this read.')
PLAN = Path(__file__).resolve().parents[2] / 'experiments' / '342-attempt-ablation' / 'PLAN.md'


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def block_shingles(code, n=5):
    """n-word shingles of the final blank-line block of the proof body."""
    end = theorem_header_end(code)
    body = code[end:] if end is not None else code
    blocks = [b for b in body.split('\n\n') if b.strip()]
    toks = (blocks[-1] if blocks else body).split()
    if len(toks) < n:
        return frozenset()
    return frozenset(' '.join(toks[i:i + n]) for i in range(len(toks) - n + 1))


def _jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _mean_agreement(shingle_map):
    """Mean jaccard of each sample's shingle set with its siblings'."""
    samples = sorted(shingle_map)
    n = len(samples)
    out = {}
    for s in samples:
        peers = [t for t in samples if t != s]
        out[s] = sum(_jaccard(shingle_map[s], shingle_map[t]) for t in peers) / (n - 1) if peers else 0.0
    return out


def load_bank(bank):
    """{theorem: [row, ...]} for mixed theorems, 340 population, with the 342 features."""
    run = Path(BANKS[bank])
    bank_json = json.loads((run / 'bank.json').read_text())['theorems']
    names = {t['name']: t for t in bank_json}
    verdict = {}
    for p in sorted((run / 'verify' / SPLIT).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    from leansignal.analysis.attempt_shape import body_tokens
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
        feats, _ = theorem_features(attempts)
        samples = sorted(attempts)
        extra = {}
        for n_gram in (3, 8, 12):
            extra['text%d' % n_gram] = _mean_agreement(
                {s: shingles(attempts[s]['code'], n_gram) for s in samples})
        extra['text5_last'] = _mean_agreement(
            {s: block_shingles(attempts[s]['code']) for s in samples})
        rows = [dict(feats[s], passed=passed[s], body=body_tokens(attempts[s]['code']),
                     empty=not feats[s].get('n_lemmas', 0), sample=s,
                     text3=extra['text3'][s], text8=extra['text8'][s],
                     text12=extra['text12'][s], text5_last=extra['text5_last'][s])
                for s in samples]
        if 0 < sum(r['passed'] for r in rows) < len(rows):
            table[name] = rows
    return table, dict(loaded_attempts=loaded, mixed_theorems=len(table))


def _top(rows, key='text5'):
    return max(rows, key=lambda r: round(r[key], 12))['sample']


def _prefix(rows, k):
    return sorted(rows, key=lambda r: int(r['sample']))[:k]


def stopping(table):
    """Prefix (numeric sample order) top pick vs full-pool top pick, descriptive."""
    out = {}
    for k in (4, 8):
        terms = [rows for rows in table.values() if len(rows) > k]
        if not terms:
            continue
        match = sum(1 for rows in terms if _top(_prefix(rows, k)) == _top(rows))
        solved_prefix = sum(1 for rows in terms
                            if next(r for r in rows if r['sample'] == _top(_prefix(rows, k)))['passed'])
        solved_full = sum(1 for rows in terms
                          if next(r for r in rows if r['sample'] == _top(rows))['passed'])
        out[str(k)] = dict(theorems=len(terms), top_match=float(match / len(terms)),
                           solved_prefix=int(solved_prefix), solved_full=int(solved_full))
    return out


def analyse(args):
    banks = args.banks.split(',')
    check_freeze(args.freeze, banks)
    out = {}
    for bank in banks:
        table, count = load_bank(bank)
        feats = {}
        for key in FEATURES:
            diffs, solved, expected = policy(table, key)
            reps = boot_mean(diffs, seed=SEED)
            feats[key] = dict(
                policy=dict(point=float(np.mean([d[0] for d in diffs.values()])),
                            ci95=list(interval(reps, 95)),
                            solved=solved, expected=round(expected, 3), mixed=len(table)),
                auroc=auroc(table, key, seed=SEED))
        out[bank] = dict(count=count, features=feats, stopping=stopping(table))
    result = dict(definition=DEFINITION, split=SPLIT, banks=out)
    Path(args.out).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    return 0


def freeze(args):
    banks = args.banks.split(',')
    doc = dict(module='leansignal/analysis/attempt_ablation.py', module_sha=sha_file(__file__),
               plan='experiments/342-attempt-ablation/PLAN.md', plan_sha=sha_file(PLAN),
               split=SPLIT, banks=bank_digests(banks),
               rule=dict(features=list(FEATURES), policy='text5', select_no_head=True))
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
    code = 'theorem t : 1 = 1 := by\n  first\n  second\n  third\n  fourth\n  fifth\n\n  last block here yes ok\n'
    bs = block_shingles(code)
    assert bs == frozenset({'last block here yes ok'}), bs
    assert all('first' not in s for s in bs), bs
    a = _mean_agreement({'0': frozenset({'a b', 'b c'}), '1': frozenset({'a b', 'x y'})})
    assert abs(a['0'] - 1 / 3) < 1e-9 and abs(a['1'] - 1 / 3) < 1e-9, a
    rows = {'t': [dict(passed=True, text5=0.9, sample='0')]
                  + [dict(passed=False, text5=0.1, sample=str(i)) for i in range(1, 5)],
            'u': [dict(passed=True, text5=0.9, sample='7')]
                  + [dict(passed=False, text5=0.1, sample=str(i)) for i in range(8, 13)]}
    st = stopping(rows)
    assert st['4']['top_match'] == 1.0 and st['4']['solved_prefix'] == 2, st
    print('attempt_ablation self-test passed')


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd', required=True)
    q = sub.add_parser('analyse')
    q.add_argument('--banks', default=','.join(BANKS))
    q.add_argument('--freeze', required=True)
    q.add_argument('--out', required=True)
    q = sub.add_parser('freeze')
    q.add_argument('--banks', default=','.join(BANKS))
    q.add_argument('--out', required=True)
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
