#!/usr/bin/env python3
"""343: a fixed token-window subset of the proof-consensus vote.

Same 340 population as 342 (sealed miniF2F-test: finish_reason stop,
restorable code, mixed theorems only, statement excluded). The whole-body
5-word-shingle instrument (text5) is the replication line; the cheap-subset
question is tested on fixed windows of the proof body:

  text5          mean sibling jaccard of whole-body 5-word shingles
  text5_last128  the same on the final 128 body tokens
  text5_first128 the same on the first 128 body tokens (contrast)

Read per feature per bank: keep-the-best policy gain (solved vs the theorem's
own pass rate, theorem-clustered bootstrap) and within-theorem pair AUROC.
No head is selected from this read; text5 stays the frozen candidate.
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

from leansignal.analysis.attempt_ablation import _mean_agreement
from leansignal.analysis.attempt_consensus import theorem_features
from leansignal.analysis.attempt_shape import BANKS, auroc, bank_digests, boot_mean, interval, policy, sha_file
from leansignal.analysis.lemma_extract import theorem_header_end
from leansignal.harness.rollouts import full_code, read_jsonl

SPLIT = 'test'
SEED = 343
FEATURES = ('text5', 'text5_last128', 'text5_first128')
WINDOW = 128
DEFINITION = ('descriptive fixed-window subset read on the 340 population: '
              'text5 = mean jaccard of whole-body 5-word shingles with siblings; '
              'text5_last128 / text5_first128 = the same on the final / first 128 body tokens; '
              'policy = keep the best and count solved vs the theorem pass rate; '
              'auroc = within-theorem pass-vs-fail pair AUROC, ties 1/2. '
              'No head is selected from this read.')
PLAN = Path(__file__).resolve().parents[2] / 'experiments' / '343-cheap-subset' / 'PLAN.md'


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def window_shingles(code, which, window=WINDOW, n=5):
    """5-word shingles of the final/first `window` tokens of the proof body."""
    end = theorem_header_end(code)
    body = code[end:] if end is not None else code
    toks = body.split()
    toks = toks[-window:] if which == 'last' else toks[:window]
    if len(toks) < n:
        return frozenset()
    return frozenset(' '.join(toks[i:i + n]) for i in range(len(toks) - n + 1))


def load_bank(bank):
    """{theorem: [row, ...]} for mixed theorems (340 population) with window features."""
    run = Path(BANKS[bank])
    bank_json = json.loads((run / 'bank.json').read_text())['theorems']
    names = {t['name']: t for t in bank_json}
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
        feats, _ = theorem_features(attempts)
        samples = sorted(attempts)
        windows = {
            'text5_last128': _mean_agreement(
                {s: window_shingles(attempts[s]['code'], 'last') for s in samples}),
            'text5_first128': _mean_agreement(
                {s: window_shingles(attempts[s]['code'], 'first') for s in samples}),
        }
        rows = [dict(feats[s], passed=passed[s], sample=s,
                     text5_last128=windows['text5_last128'][s],
                     text5_first128=windows['text5_first128'][s]) for s in samples]
        if 0 < sum(r['passed'] for r in rows) < len(rows):
            table[name] = rows
    return table, dict(loaded_attempts=loaded, mixed_theorems=len(table))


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
        out[bank] = dict(count=count, features=feats)
    result = dict(definition=DEFINITION, split=SPLIT, window=WINDOW, banks=out)
    Path(args.out).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    return 0


def freeze(args):
    banks = args.banks.split(',')
    doc = dict(module='leansignal/analysis/attempt_cheap.py', module_sha=sha_file(__file__),
               plan='experiments/343-cheap-subset/PLAN.md', plan_sha=sha_file(PLAN),
               split=SPLIT, banks=bank_digests(banks),
               rule=dict(features=list(FEATURES), window=WINDOW, policy='text5', select_no_head=True))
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
    code = 'theorem t : 1 = 1 := by\n' + ' '.join('w%d' % i for i in range(200)) + '\n'
    last = window_shingles(code, 'last')
    first = window_shingles(code, 'first')
    assert last and all('w0' not in s and 'w1 ' not in s for s in last), last
    assert first and all('w199' not in s for s in first), first
    short = window_shingles('theorem t : 1 = 1 := by\na b c\n', 'last')
    assert short == frozenset(), short
    print('attempt_cheap self-test passed')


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
