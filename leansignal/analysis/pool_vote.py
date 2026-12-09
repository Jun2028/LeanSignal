#!/usr/bin/env python3
"""341: how many samples does the proof-consensus vote need, and what does it buy?

340 showed that keeping the attempt whose proof text agrees most with its siblings solves more of
the mixed sealed theorems than a uniform pick, at the full 16-sample pool. A loop must pay for those
samples and for one Lean check. This module reads the price curve: for k = 2 ... 16, keep the
best-agreeing attempt inside a k-subset of the pool, check only that one, and count the solved
theorems. The k = 16 read must reproduce 340.

No new hypothesis test and no GO: a descriptive curve, frozen before it is computed.

Commands:
  analyse --freeze F --out O
  freeze --out F
  self-test

Requires Python 3.9+ and numpy. CPU only; no GPU, Lean, API, generation or model call.
"""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import sys

import numpy as np

from leansignal.analysis.attempt_consensus import shingles
from leansignal.analysis.attempt_shape import BANKS, interval
from leansignal.analysis.lemma_extract import theorem_header_end
from leansignal.harness.rollouts import full_code, read_jsonl

SPLIT = 'test'
KS = (2, 3, 4, 5, 6, 8, 12, 16)
# 340's k = 16 read, which the whole-pool row must reproduce: solved, theorems, expected.
REPRODUCE = {'goedel-minif2f-test': (80.0, 121, 73.5), 'deepseek-minif2f-test': (67.0, 94, 57.0)}
SUBSETS = 5000
BOOT = 2000
SEED = 341
PLAN = Path(__file__).resolve().parents[2] / 'experiments' / '341-pool-vote-price' / 'PLAN.md'


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_bank(bank):
    """{theorem: (J, passed)} for mixed theorems: pairwise proof-text Jaccard and the verdicts."""
    run = Path(BANKS[bank])
    theorems = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    verdict = {}
    for p in sorted((run / 'verify' / SPLIT).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    out = {}
    for gen_path in sorted((run / 'gen' / SPLIT).glob('*.jsonl')):
        name = gen_path.stem
        if theorems[name]['split'] != SPLIT:
            raise SystemExit('refusing a non-sealed theorem: ' + name)
        sh, passed, bad = {}, {}, 0
        for g in read_jsonl(gen_path):
            s = str(g['sample'])
            v = verdict[(name, s)]
            if g['finish_reason'] != 'stop':
                continue
            code, _ = full_code(theorems[name]['lean4_code'], g['text'])
            if code is None:
                continue
            if v.get('code_sha256') != sha_text(code):
                bad += 1
                continue
            sh[s] = shingles(code)
            passed[s] = v.get('passed') is True
        if bad:
            raise SystemExit('%d attempts of %s do not hash to the verifier row' % (bad, name))
        samples = sorted(sh)
        if len(samples) < 2:
            continue
        J = np.zeros((len(samples), len(samples)))
        for i in range(len(samples)):
            for j in range(i + 1, len(samples)):
                a, b = sh[samples[i]], sh[samples[j]]
                J[i, j] = J[j, i] = (len(a & b) / len(a | b)) if (a and b) else 0.0
        y = np.array([passed[s] for s in samples], float)
        if 0 < y.sum() < len(y):
            out[name] = (J, y)
    return out


def subsets(n, k, seed):
    total = 1
    for i in range(k):
        total = total * (n - i) // (i + 1)
    if total <= SUBSETS:
        return np.array(list(itertools.combinations(range(n), k)))
    rng = np.random.default_rng(seed)
    return np.array([rng.choice(n, size=k, replace=False) for _ in range(SUBSETS)])


def curve(tables):
    """Per theorem, the mean solved indicator over k-subsets, and the theorem's pass rate."""
    out = {k: ([], []) for k in KS}
    for name, (J, y) in tables.items():
        rate = float(y.mean())
        for k in KS:
            kk = min(k, len(y))     # a theorem with fewer loaded attempts uses its whole pool
            if kk < 2:
                continue
            subs = subsets(len(y), kk, SEED + k)
            solved = []
            for s in subs:
                js = J[np.ix_(s, s)]
                score = (js.sum(axis=1) - 1.0) / (kk - 1)   # mean Jaccard to the other members
                solved.append(y[s[int(np.argmax(score))]])
            out[k][0].append(float(np.mean(solved)))
            out[k][1].append(rate)
    return out, len(tables)


def analyse(args):
    check_freeze(args.freeze)
    out = {}
    for bank in BANKS:
        tables = load_bank(bank)
        c, n = curve(tables)
        doc = {}
        for k in KS:
            solved, rate = c[k]
            if not solved:
                continue
            D = np.array(solved) - np.array(rate)
            nk = len(D)
            rng = np.random.default_rng(SEED)
            W = rng.multinomial(nk, np.full(nk, 1 / nk), size=BOOT).astype(float)
            reps = (W @ D) / nk
            doc[str(k)] = dict(solved=round(float(np.sum(solved)), 3), expected=round(float(np.sum(rate)), 3),
                               theorems=nk, gain=float(D.mean()), ci95=list(interval(reps, 95)))
        want = REPRODUCE.get(bank)
        if want:
            got = doc['16']
            if (abs(got['solved'] - want[0]) > 1e-9 or got['theorems'] != want[1]
                    or abs(got['expected'] - want[2]) > 0.05):
                raise SystemExit('%s: k=16 does not reproduce 340 (%s vs %s)' % (bank, got, want))
        out[bank] = dict(mixed_theorems=n, curve=doc)
    result = dict(definition='keep the best-agreeing attempt inside a k-subset (a theorem with '
                            'fewer than k loaded attempts uses its whole pool); count a mixed '
                            'theorem solved if that attempt passed; the expected reference is a '
                            'uniform pick (the theorem pass rate); descriptive, no GO',
                  split=SPLIT, ks=list(KS), banks=out)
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
    doc = dict(module='leansignal/analysis/pool_vote.py', module_sha=sha_file(__file__),
               plan='experiments/341-pool-vote-price/PLAN.md', plan_sha=sha_file(PLAN),
               split=SPLIT, ks=list(KS), subsets=SUBSETS, boot=BOOT, seed=SEED, banks=bank_digests())
    Path(args.out).write_text(json.dumps(doc, indent=2) + '\n')
    print(json.dumps(doc, indent=2))
    return 0


def check_freeze(path):
    doc = json.loads(Path(path).read_text())
    if doc['module_sha'] != sha_file(__file__):
        raise SystemExit('freeze mismatch: module changed')
    if doc['plan_sha'] != sha_file(PLAN):
        raise SystemExit('freeze mismatch: plan changed')
    if doc['banks'] != bank_digests():
        raise SystemExit('freeze mismatch: sealed inputs changed')


def self_test():
    J = np.array([[1.0, 0.5, 0.0], [0.5, 1.0, 0.1], [0.0, 0.1, 1.0]])
    y = np.array([0.0, 1.0, 0.0])
    tables = {'t': (J, y)}
    c, n = curve(tables)
    assert n == 1 and abs(np.sum(c[2][1]) - 1 / 3) < 1e-12
    # k=2: {0,1} ties at 0.5 and picks 0 (fail); {0,2} ties at 0 and picks 0 (fail);
    # {1,2} ties at 0.1 and picks 1 (pass) -> mean 1/3.
    assert abs(c[2][0][0] - 1 / 3) < 1e-12, c[2][0][0]
    # k=3: mean Jaccard to the others is 0.25, 0.30, 0.05 -> picks attempt 1 (pass) -> 1.0.
    assert abs(c[3][0][0] - 1.0) < 1e-12, c[3][0][0]
    assert len(subsets(6, 2, 1)) == 15 and len(subsets(16, 8, 1)) == SUBSETS
    print('pool_vote self-test passed')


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
