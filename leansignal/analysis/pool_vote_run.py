#!/usr/bin/env python3
"""354: the eight-sample interval, re-priced as a single run.

341 priced the k-curve in the expectation currency: each theorem's solved
indicator averaged over 5,000 k-subsets, bootstrapped over theorems only. A
deployed run draws ONE k-subset per theorem, and that draw has its own
variance. This module replaces the Monte Carlo with exact enumeration of all
C(n, k) subsets and reports the same curve three ways: the expectation with a
theorem bootstrap (which must reproduce 341), a single-run hierarchical
bootstrap (theorems and one fresh subset per resampled copy), and — secondarily
— the vote against the first member of the subset (generation order), paired
from the same subsets. Descriptive re-analysis; no GO.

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

from leansignal.analysis.attempt_shape import BANKS, interval
from leansignal.analysis.pool_vote import load_bank

KS = (2, 3, 4, 5, 6, 8, 12, 16)
SPLIT = 'test'
BOOT = 4000
SEED = 354
# 341's published solved counts (analysis.json, 3 decimals) which the exact
# enumeration must reproduce; exact at k=16, within Monte Carlo slop below.
REPRODUCE_SOLVED = {
    'goedel-minif2f-test': {'2': 73.382, '3': 77.151, '4': 79.009, '5': 80.257,
                            '6': 81.185, '8': 82.141, '12': 81.916, '16': 80.0},
    'deepseek-minif2f-test': {'2': 56.393, '3': 60.58, '4': 62.798, '5': 64.179,
                              '6': 65.11, '8': 66.302, '12': 66.713, '16': 67.0},
}
REPRODUCE_EXPECTED = {'goedel-minif2f-test': 73.549, 'deepseek-minif2f-test': 56.969}
TOL_SVED = 0.5
TOL_EXPECTED = 0.05
PLAN = Path(__file__).resolve().parents[2] / 'experiments' / '354-k-intervals' / 'PLAN.md'
PRIOR = Path(__file__).resolve().parents[2] / 'experiments' / '341-pool-vote-price' / 'analysis.json'


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def subset_stats(J, y, k):
    """Exact vote/first solved probabilities and their joint over all k-subsets."""
    n = len(y)
    kk = min(k, n)
    if kk < 2:
        raise SystemExit('subset_stats needs at least 2 attempts')
    subs = np.array(list(itertools.combinations(range(n), kk)), dtype=int)
    score = (J[subs[:, :, None], subs[:, None, :]].sum(axis=2) - 1.0) / (kk - 1)
    pick = subs[np.arange(len(subs)), np.argmax(score, axis=1)]
    v = y[pick]
    f = y[subs[:, 0]]
    return dict(p=float(v.mean()), q=float(f.mean()),
                joint=(float(((v == 1) & (f == 1)).mean()),
                       float(((v == 1) & (f == 0)).mean()),
                       float(((v == 0) & (f == 1)).mean()),
                       float(((v == 0) & (f == 0)).mean())),
                subsets=int(len(subs)))


def _weights(rng, n, boot):
    return rng.multinomial(n, np.full(n, 1 / n), size=boot).astype(float)


def expectation_reps(D, boot, seed):
    n = len(D)
    W = _weights(np.random.default_rng(seed), n, boot)
    return (W @ D) / n


def single_run_reps(p, rate, boot, seed):
    """One fresh subset per resampled copy: mean of Bernoulli(p_i) minus rate."""
    n = len(p)
    rng = np.random.default_rng(seed)
    W = _weights(rng, n, boot).astype(int)
    count = rng.binomial(W, p)
    return ((count - W * rate).sum(axis=1)) / n


def paired_single_run_reps(p, joint, boot, seed):
    """Single-run reps of vote-minus-first from the joint subset distribution.

    joint = (pi11, pi10, pi01, pi00); per resampled copy, draw via the
    conditionals P(v=1) then P(f=1 | v), counted with binomials so copies
    draw independently.
    """
    pi11, _pi10, pi01 = joint[:, 0], joint[:, 1], joint[:, 2]
    n = len(p)
    rng = np.random.default_rng(seed)
    W = _weights(rng, n, boot).astype(int)
    with np.errstate(invalid='ignore', divide='ignore'):
        p_f_given_v1 = np.where(p > 0, pi11 / np.where(p > 0, p, 1.0), 0.0)
        p_f_given_v0 = np.where(p < 1, pi01 / np.where(p < 1, 1.0 - p, 1.0), 0.0)
    p_f_given_v1 = np.clip(np.nan_to_num(p_f_given_v1), 0.0, 1.0)
    p_f_given_v0 = np.clip(np.nan_to_num(p_f_given_v0), 0.0, 1.0)
    count_v1 = rng.binomial(W, p)
    count_11 = rng.binomial(count_v1, p_f_given_v1)
    count_01 = rng.binomial(W - count_v1, p_f_given_v0)
    diff = (count_v1 - count_11) - count_01
    return diff.sum(axis=1) / n


def run_sd_pp(p):
    """Fixed-population single-run SD of the gain, in percentage points."""
    return float(np.sqrt(np.sum(p * (1 - p))) / len(p) * 100)


def analyse(args):
    doc = json.loads(Path(args.freeze).read_text())
    if doc['module_sha'] != sha_file(__file__):
        raise SystemExit('freeze mismatch: module changed')
    if doc['plan_sha'] != sha_file(PLAN):
        raise SystemExit('freeze mismatch: plan changed')
    if doc['prior_sha'] != sha_file(PRIOR):
        raise SystemExit('freeze mismatch: 341 analysis changed')
    from leansignal.analysis.pool_vote import bank_digests
    if doc['banks'] != bank_digests():
        raise SystemExit('freeze mismatch: sealed inputs changed')
    out = {}
    for bank in BANKS:
        tables = load_bank(bank)
        per_k = {k: {'p': [], 'q': [], 'joint': [], 'rate': [], 'subsets': 0} for k in KS}
        for name in sorted(tables):
            J, y = tables[name]
            rate = float(y.mean())
            for k in KS:
                st = subset_stats(J, y, k)
                per_k[k]['subsets'] = max(per_k[k]['subsets'], st['subsets'])
                per_k[k]['p'].append(st['p'])
                per_k[k]['q'].append(st['q'])
                per_k[k]['joint'].append(st['joint'])
                per_k[k]['rate'].append(rate)
        doc_k = {}
        for k in KS:
            d = per_k[k]
            p = np.array(d['p'])
            q = np.array(d['q'])
            joint = np.array(d['joint'])
            rate = np.array(d['rate'])
            n = len(p)
            D = p - rate
            # Gate: exact enumeration must reproduce 341 before any interval.
            want = REPRODUCE_SOLVED[bank][str(k)]
            got_solved = float(p.sum())
            if k == 16:
                if abs(got_solved - want) > 1e-6:
                    raise SystemExit('%s k=16: %r does not reproduce 341 exactly (%r)' % (bank, got_solved, want))
            elif abs(got_solved - want) > TOL_SVED:
                raise SystemExit('%s k=%d: %r does not reproduce 341 (%r)' % (bank, k, got_solved, want))
            if abs(float(rate.sum()) - REPRODUCE_EXPECTED[bank]) > TOL_EXPECTED:
                raise SystemExit('%s: expected does not reproduce 341' % bank)
            exp_reps = expectation_reps(D, BOOT, SEED)
            run_reps = single_run_reps(p, rate, BOOT, SEED + 1)
            pdiff = p - q
            pair_reps = expectation_reps(pdiff, BOOT, SEED + 2)
            pair_run = paired_single_run_reps(p, joint, BOOT, SEED + 3)
            doc_k[str(k)] = dict(
                theorems=n, subsets_enumerated_max=int(d['subsets']),
                solved=round(got_solved, 3), expected=round(float(rate.sum()), 3),
                gain=float(D.mean()),
                expectation_ci95=list(interval(exp_reps, 95)),
                single_run_ci95=list(interval(run_reps, 95)),
                single_run_p_le_zero=float((run_reps <= 0).mean()),
                single_run_sd_pp=run_sd_pp(p),
                theorem_sd_pp=float(D.std(ddof=1) / np.sqrt(n) * 100),
                vote_minus_first=dict(
                    gain=float(pdiff.mean()),
                    expectation_ci95=list(interval(pair_reps, 95)),
                    single_run_ci95=list(interval(pair_run, 95)),
                    single_run_p_le_zero=float((pair_run <= 0).mean())),
            )
        out[bank] = dict(mixed_theorems=len(tables), curve=doc_k)
    result = dict(definition='exact enumeration of all C(n,k) subsets per theorem (n<=16); vote = '
                            'best-agreeing attempt in the subset (first-argmax ties); first = '
                            'generation-order member of the subset; gain vs the theorem pass rate; '
                            'single-run intervals resample theorems and draw one fresh subset per '
                            'resampled copy; descriptive, no GO',
                  split=SPLIT, ks=list(KS), boot=BOOT, seed=SEED, banks=out)
    Path(args.out).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    return 0


def freeze(args):
    from leansignal.analysis.pool_vote import bank_digests
    doc = dict(module='leansignal/analysis/pool_vote_run.py', module_sha=sha_file(__file__),
               plan='experiments/354-k-intervals/PLAN.md', plan_sha=sha_file(PLAN),
               prior='experiments/341-pool-vote-price/analysis.json', prior_sha=sha_file(PRIOR),
               split=SPLIT, ks=list(KS), boot=BOOT, seed=SEED,
               reproduce_solved=REPRODUCE_SOLVED, reproduce_expected=REPRODUCE_EXPECTED,
               tol_sved=TOL_SVED, tol_expected=TOL_EXPECTED, banks=bank_digests())
    Path(args.out).write_text(json.dumps(doc, indent=2) + '\n')
    print(json.dumps(doc, indent=2))
    return 0


def self_test():
    J = np.array([[1.0, 0.5, 0.0], [0.5, 1.0, 0.1], [0.0, 0.1, 1.0]])
    y = np.array([0.0, 1.0, 0.0])
    st = subset_stats(J, y, 2)
    # {0,1} ties at 0.5 -> picks 0 (fail); {0,2} ties at 0 -> picks 0 (fail);
    # {1,2} ties at 0.1 -> picks 1 (pass). First member: 0, 0, 1.
    assert abs(st['p'] - 1 / 3) < 1e-12 and abs(st['q'] - 1 / 3) < 1e-12, st
    assert abs(st['joint'][0] - 1 / 3) < 1e-12 and abs(st['joint'][3] - 2 / 3) < 1e-12, st
    st3 = subset_stats(J, y, 3)
    # one subset; mean Jaccard ranks attempt 1 first (vote passes, first fails).
    assert st3['p'] == 1.0 and st3['q'] == 0.0 and st3['joint'][1] == 1.0, st3
    assert abs(run_sd_pp(np.array([1.0, 0.0, 0.5])) - 0.5 / 3 * 100) < 1e-9
    p = np.array([0.8, 0.4, 0.6])
    rate = np.array([0.5, 0.5, 0.5])
    reps = single_run_reps(p, rate, 20000, 7)
    assert abs(reps.mean() - (p - rate).mean()) < 0.02, reps.mean()
    # degenerate joint (vote always picks the passing first member): diff is 0.
    reps = paired_single_run_reps(np.array([1.0, 1.0]),
                                  np.array([(1.0, 0.0, 0.0, 0.0)] * 2),
                                  200, 7)
    assert np.all(reps == 0), reps
    # joint with only the (1,0) cell: diff is exactly 1 per copy.
    reps = paired_single_run_reps(np.array([1.0, 1.0]),
                                  np.array([(0.0, 1.0, 0.0, 0.0)] * 2),
                                  200, 7)
    assert np.all(reps == 1), reps
    print('pool_vote_run self-test passed')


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
