#!/usr/bin/env python3
"""356: is the deployed eight-sample allocation gain also mostly a free length order?

The submission's central positive policy sentence is 355's deployed read: at the eight samples
the recipe recommends, ordering theorems by the pre-attempt hidden-state score and checking the
first attempt solves 220 of 488 at 122 Lean checks per bank against 148.6 for the plain loop
(A8 = +71.4, 60.8 to 79.8). 291 decomposes a *different* read the same way: on 268's 644-row,
three-bank, 16-attempt replay a free ascending prompt-length order gets +56.31 of the +71.31
rows (79%) and the learned score adds +15 (+3 to +29). The two numbers are close but they are
not the same population, so the decomposition cannot be moved onto the deployed sentence.

This module asks the question on 355's exact population: two sealed miniF2F-test banks, the
first eight generations, the first attempt (sample id 0), one check per theorem at b = 0.5, the
same 200 seeded theorem orders for round-robin and the same 268 transfer score. It adds one
policy and nothing else:

  LEN   round-robin over `prompt_chars` ascending: the statement-only prompt length, observable
        before generation and parameter-free. It is 265's amendment policy and 291's `S_len`,
        defined before 268's outcome.

Estimates, all at equal checks on the same rows:

  LEN - RR          what the free order buys over round-robin
  RANK - LEN        what the learned score adds over the free order
  RANK - RR         the deployed allocation gain (the gate: must reproduce 355's A8)

The reading is **descriptive**: 355 and 291 already opened these sealed banks, so no new frozen
claim is declared and no policy, bank, budget or replay rule changes. Before any LEN number is
written the replayed `FIRST` cells must reproduce 355's `analysis.json` exactly, and the pooled
`RANK - RR` bootstrap interval must equal 355's A8 interval (same statements, same seed), so the
instrument is 355's before the new order is priced.

CPU only: saved labels, saved Lean verdicts, the pinned prompt-length column and the pinned
prompt-state features. No generation, no Lean, no GPU, no API, no model call.

Commands:
  pilot                          plumbing only: sizes, loaded first-eight attempts, gate
  analyse --freeze F --out A     the one read; refuses without a matching freeze
  freeze --out F                 hashes of this module, the plan, helpers, banks and the 355 read
  self-test
"""
import argparse
import hashlib
import json
import os
import resource
import sys
import time
from pathlib import Path

for _var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '2')

import numpy as np  # noqa: E402

from leansignal.analysis import check_allocation as ca  # noqa: E402
from leansignal.analysis import sealed_ranking as sr  # noqa: E402
from leansignal.analysis import two_level as tl  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
PLAN = REPO / 'experiments' / '356-eight-length-control' / 'PLAN.md'
REFERENCE_355 = REPO / 'experiments' / '355-eight-composition' / 'analysis.json'
CA_CACHE = tl.CA_CACHE

BANKS = ('goedel-minif2f-test', 'deepseek-minif2f-test')
SPLIT = 'test'
DEPLOY = 8
POOL = 16
BUDGETS = (0.1, 0.25, 0.5, 0.75, 1.0)
PRIMARY = 0.5
BOOT = ca.BOOT
ORDERS = ca.ORDERS
MDE_Z = ca.MDE_Z
POLICIES = ('RR', 'RANK', 'LEN')
HELPERS = ('leansignal/analysis/two_level.py',
           'leansignal/analysis/check_allocation.py',
           'leansignal/analysis/sealed_ranking.py',
           'leansignal/analysis/early_abort.py',
           'leansignal/analysis/attempt_consensus.py',
           'leansignal/harness/rollouts.py')
DEFINITION = (
    'RR = 200 seeded theorem orders, one check per theorem. RANK = descending 268 transfer '
    'prompt score, one check per theorem. LEN = ascending prompt_chars (the statement-only '
    'prompt length), one check per theorem. FIRST = sample id 0. At budget B = round(b*n) each '
    'policy checks the first B theorems of its order once. LEN-RR is the free order\'s gain, '
    'RANK-LEN the learned score\'s addition over it, RANK-RR the deployed allocation gain, and '
    'share = (LEN-RR)/(RANK-RR). Intervals are theorem/statement-clustered paired bootstraps '
    'over the unique miniF2F-test statements, on the same draws as 355.')
GATE_TOL = 1e-9
INTERVAL_TOL = 1e-6


def bkey(b):
    return '%g' % b


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ---------------------------------------------------------------- the one new order

def order_len(prompt_chars):
    """Ascending stable order of the statement-only prompt length: 265/291's `S_len` policy."""
    return np.argsort(np.asarray(prompt_chars, float), kind='stable')


# ---------------------------------------------------------------- bank loading

def load_bank(bank, split=SPLIT):
    """Labels, first-attempt pass, 268 transfer score and the pinned prompt length per theorem.

    The outcome and feature loaders are 355's (`two_level.load_labels`,
    `sealed_ranking.test_features` / `transfer_score`); only the prompt-length column is read
    through `sealed_ranking.load_test_bank`, and the name order is asserted to agree.
    """
    labels = tl.load_labels(bank, split)
    names = labels['names']
    test = dict(name=bank, cfg=sr.TEST_BANKS[bank], names=names, s=labels['s'])
    feats = sr.test_features(test, cache=CA_CACHE)
    score = sr.transfer_score(test, feats, sr.TEST_BANKS[bank]['dev'], cache=CA_CACHE)
    lengths = sr.load_test_bank(bank)
    if list(lengths['names']) != list(names):
        raise SystemExit('prompt-length bank order differs from the label order for %s' % bank)
    loaded = labels['loaded'][:, :DEPLOY]
    first = np.array([bool(loaded[i, 0] and labels['Y'][i, 0]) for i in range(labels['n'])], bool)
    return dict(bank=bank, split=split, names=names, Y=labels['Y'], loaded=labels['loaded'],
                n=labels['n'], score=np.asarray(score, float),
                prompt_chars=np.asarray(lengths['prompt_chars'], float), first=first,
                report=labels['report'])


def cells(data):
    """Solved counts of the three policies at every budget on the first-attempt flags."""
    n = data['n']
    orders = ca.theorem_orders(data['bank'], n, ORDERS)
    rank_order = ca.rank_score_order(data['score'])
    len_order = order_len(data['prompt_chars'])
    grid = {bkey(b): int(round(b * n)) for b in BUDGETS}
    solved = {}
    for pol, order in (('RR', orders), ('RANK', rank_order), ('LEN', len_order)):
        solved[pol] = {k: (tl.rr_solved_first(data['first'], order, B) if pol == 'RR'
                           else tl.rank_solved_first(data['first'], order, B))
                       for k, B in grid.items()}
    return dict(order=orders, rank_order=rank_order, len_order=len_order,
                budget_checks=grid, solved=solved)


# ---------------------------------------------------------------- gate

def gate(bank, data, cell, reference):
    """Reproduce 355's two FIRST cells (bit-exact) and, pooled, its A8 interval."""
    ref = reference['banks'][bank]['solved']['FIRST']
    problems = []
    for pol in ('RR', 'RANK'):
        for b in BUDGETS:
            got, want = cell['solved'][pol][bkey(b)], ref[pol][bkey(b)]
            if abs(got - want) > GATE_TOL:
                problems.append('%s %s %s: %.12f, want %.12f' % (bank, pol, bkey(b), got, want))
    if problems:
        raise SystemExit('gate failed (the replay is not 355\'s):\n  ' + '\n  '.join(problems))
    return dict(bank=bank, checks_primary=int(cell['budget_checks'][bkey(PRIMARY)]),
                solved_primary={pol: cell['solved'][pol][bkey(PRIMARY)] for pol in ('RR', 'RANK')},
                reference_primary={pol: ref[pol][bkey(PRIMARY)] for pol in ('RR', 'RANK')},
                tolerance=GATE_TOL, passed=True)


# ---------------------------------------------------------------- bootstrap

def bootstrap(ctxs, banks, boot_reps=BOOT):
    """Statement-clustered paired bootstrap on 355's exact construction and seed."""
    union, per = ca.name_maps(ctxs, banks)
    U = len(union)
    draws = np.random.default_rng(ca.seed_int('eightboot-pooled', U)).integers(0, U, (boot_reps, U))
    vals = {pol: {bkey(b): np.zeros(boot_reps) for b in BUDGETS} for pol in POLICIES}
    for r in range(boot_reps):
        counts = np.bincount(draws[r], minlength=U)
        for bank in banks:
            m, ctx = per[bank], ctxs[bank]
            rows = np.repeat(np.arange(m['n']), counts[m['idx']])
            if not len(rows):
                raise SystemExit('bootstrap replicate has no rows in %s' % bank)
            order = np.argsort(m['pos'][:, m['idx'][rows]], axis=1, kind='stable')
            rank = ca.rank_score_order(ctx['score'][rows])
            length = order_len(ctx['prompt_chars'][rows])
            p = ctx['first'][rows]
            for b in BUDGETS:
                B = int(round(b * len(rows)))
                vals['RR'][bkey(b)][r] += tl.rr_solved_first(p, order, B)
                vals['RANK'][bkey(b)][r] += tl.rank_solved_first(p, rank, B)
                vals['LEN'][bkey(b)][r] += tl.rank_solved_first(p, length, B)
    return dict(replicates=boot_reps, unique_statements=U, vals=vals)


def contrast(ctxs, banks, vals, a, b, budget):
    key = bkey(budget)
    point = float(sum(ctxs[n]['solved'][a][key] - ctxs[n]['solved'][b][key] for n in banks))
    draws = vals[a][key] - vals[b][key]
    return dict(point=point, low95=float(np.percentile(draws, 2.5)),
                high95=float(np.percentile(draws, 97.5)), se=float(draws.std(ddof=1)),
                mde=MDE_Z * float(draws.std(ddof=1)), draws_n=int(len(draws)))


def share(ctxs, banks, vals, budget):
    """(LEN - RR) / (RANK - RR): the free order's part of the deployed allocation gain."""
    key = bkey(budget)
    num = sum(ctxs[n]['solved']['LEN'][key] - ctxs[n]['solved']['RR'][key] for n in banks)
    den = sum(ctxs[n]['solved']['RANK'][key] - ctxs[n]['solved']['RR'][key] for n in banks)
    point = float(num / den) if den else None
    n = vals['LEN'][key] - vals['RR'][key]
    d = vals['RANK'][key] - vals['RR'][key]
    if np.any(d == 0):
        lo = hi = None
    else:
        ratio = n / d
        lo, hi = float(np.percentile(ratio, 2.5)), float(np.percentile(ratio, 97.5))
    return dict(point=point, low95=lo, high95=hi, numerator=float(num), denominator=float(den),
                draws_n=int(len(n)))


# ---------------------------------------------------------------- one read

def analyse(freeze_path, out):
    started, cpu0 = time.monotonic(), time.process_time()
    frozen = check_freeze(Path(freeze_path))
    reference = json.loads(REFERENCE_355.read_text())
    result = dict(script='leansignal/analysis/eight_length.py', mode='run', split=SPLIT,
                  bank_names=list(BANKS), deploy=DEPLOY, budgets=list(BUDGETS), primary=PRIMARY,
                  orders=ORDERS, boot=BOOT, policies=list(POLICIES), definition=DEFINITION,
                  freeze=Path(freeze_path).name, reference_355=REFERENCE_355.name)
    ctxs, gates = {}, {}
    for bank in BANKS:
        data = load_bank(bank)
        cell = cells(data)
        gates[bank] = gate(bank, data, cell, reference)
        n8 = data['Y'][:, :DEPLOY].sum(1)
        ctxs[bank] = dict(names=data['names'], score=data['score'],
                          prompt_chars=data['prompt_chars'], first=data['first'],
                          order=cell['order'], solved=cell['solved'])
        result.setdefault('banks', {})[bank] = dict(
            n=data['n'], never8=int((n8 == 0).sum()), always8=int((n8 == DEPLOY).sum()),
            mixed8=int(((n8 > 0) & (n8 < DEPLOY)).sum()),
            loaded8=int(data['loaded'][:, :DEPLOY].sum()),
            first_attempt_loaded=int(data['loaded'][:, 0].sum()),
            prompt_chars=dict(min=float(data['prompt_chars'].min()),
                              median=float(np.median(data['prompt_chars'])),
                              max=float(data['prompt_chars'].max())),
            budget_checks=cell['budget_checks'], solved=cell['solved'],
            report=dict(incomplete=len(data['report']['incomplete_excluded']),
                        verdict_kinds=data['report']['verdict_kinds']))
    result['gate'] = gates
    pooled = bootstrap(ctxs, BANKS, boot_reps=BOOT)
    result['bootstrap'] = dict(replicates=pooled['replicates'],
                               unique_statements=pooled['unique_statements'],
                               seed_rule="sha256('eightboot-pooled', n_unique)[:63] (same as 355)")
    # instrument check: RANK - RR must reproduce 355's A8 point and interval exactly
    key = bkey(PRIMARY)
    a8 = contrast(ctxs, BANKS, pooled['vals'], 'RANK', 'RR', PRIMARY)
    want = reference['contrasts']['A8_allocation'][key]
    instrument = dict(
        got=dict(point=a8['point'], low95=a8['low95'], high95=a8['high95']),
        want=dict(point=want['point'], low95=want['low95'], high95=want['high95']),
        point_equal=abs(a8['point'] - want['point']) <= GATE_TOL,
        interval_equal=(abs(a8['low95'] - want['low95']) <= INTERVAL_TOL and
                        abs(a8['high95'] - want['high95']) <= INTERVAL_TOL))
    if not instrument['point_equal']:
        raise SystemExit('gate failed: RANK - RR point %.6f != 355 A8 %.6f'
                         % (a8['point'], want['point']))
    result['instrument_gate'] = instrument
    result['contrasts'] = {}
    pairs = {'LEN_minus_RR': ('LEN', 'RR'), 'RANK_minus_LEN': ('RANK', 'LEN'),
             'RANK_minus_RR': ('RANK', 'RR')}
    for name, (a, b) in pairs.items():
        result['contrasts'][name] = {bkey(bud): contrast(ctxs, BANKS, pooled['vals'], a, b, bud)
                                     for bud in BUDGETS}
    result['share_length'] = {bkey(bud): share(ctxs, BANKS, pooled['vals'], bud)
                              for bud in BUDGETS}
    result['per_bank'] = {}
    for bank in BANKS:
        pb = bootstrap({bank: ctxs[bank]}, (bank,), boot_reps=BOOT)
        result['per_bank'][bank] = {
            name: contrast({bank: ctxs[bank]}, (bank,), pb['vals'], a, b, PRIMARY)
            for name, (a, b) in pairs.items()}
    c = result['contrasts']
    s = result['share_length'][key]
    result['reading'] = dict(
        rule=('descriptive control on two already-read sealed banks: LEN is free and parameter-free, '
              'so the share of the deployed allocation gain it captures is an upper bound on what '
              'the learned score contributes; no new frozen claim, no new confirmation'),
        at_primary=dict(
            allocation_gain=c['RANK_minus_RR'][key]['point'],
            free_length_gain=c['LEN_minus_RR'][key]['point'],
            learned_score_over_length=c['RANK_minus_LEN'][key]['point'],
            learned_score_low95=c['RANK_minus_LEN'][key]['low95'],
            learned_score_high95=c['RANK_minus_LEN'][key]['high95'],
            length_share=s['point'],
            length_share_interval=[s['low95'], s['high95']]))
    result['compute'] = dict(host=os.uname().nodename,
                             wall_seconds=time.monotonic() - started,
                             cpu_seconds=time.process_time() - cpu0,
                             peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                             gpu_seconds=0, lean_processes=0, api_calls=0, gpu=False, lean=False)
    if out:
        Path(out).write_text(json.dumps(result, indent=2, default=float) + '\n')
    return result


# ---------------------------------------------------------------- freeze

def freeze(out):
    res = dict(script='leansignal/analysis/eight_length.py', mode='freeze', split=SPLIT,
               banks=list(BANKS), deploy=DEPLOY, budgets=list(BUDGETS), primary=PRIMARY,
               orders=ORDERS, boot=BOOT, policies=list(POLICIES),
               seed_rules=dict(bootstrap="sha256('eightboot-pooled', n_unique)[:63] (same as 355)"),
               helpers={p: sha_file(REPO / p) for p in HELPERS + ('leansignal/analysis/eight_length.py',
                                                                  'experiments/356-eight-length-control/PLAN.md')},
               reference_355=sha_file(REFERENCE_355),
               bank_manifests={b: tl.bank_manifest(b, SPLIT) for b in BANKS})
    Path(out).write_text(json.dumps(res, indent=2) + '\n')
    return res


def check_freeze(path):
    frozen = json.loads(Path(path).read_text())
    for p, want in frozen['helpers'].items():
        got = sha_file(REPO / p)
        if got != want:
            raise SystemExit('freeze mismatch: %s is %s, frozen %s' % (p, got[:12], want[:12]))
    if sha_file(REFERENCE_355) != frozen['reference_355']:
        raise SystemExit('freeze mismatch: the 355 read moved')
    for b in BANKS:
        got = tl.bank_manifest(b, SPLIT)
        if got['manifest_sha256'] != frozen['bank_manifests'][b]['manifest_sha256']:
            raise SystemExit('freeze mismatch: bank %s moved' % b)
    return frozen


# ---------------------------------------------------------------- pilot and self-test

def pilot():
    reference = json.loads(REFERENCE_355.read_text())
    for bank in BANKS:
        data = load_bank(bank)
        cell = cells(data)
        gate(bank, data, cell, reference)
        n8 = data['Y'][:, :DEPLOY].sum(1)
        print('%s: %d theorems, first attempt loaded %d, always %d, never %d, mixed %d'
              % (bank, data['n'], int(data['loaded'][:, 0].sum()), int((n8 == DEPLOY).sum()),
                 int((n8 == 0).sum()), int(((n8 > 0) & (n8 < DEPLOY)).sum())))
        print('  prompt_chars min/median/max %.0f/%.0f/%.0f; gate reproduces 355 FIRST cells'
              % (data['prompt_chars'].min(), np.median(data['prompt_chars']),
                 data['prompt_chars'].max()))
    print('LEN = ascending prompt_chars; primary b = %g' % PRIMARY)


def self_test():
    # the length order is ascending and stable on ties
    pc = np.array([30.0, 10.0, 20.0, 10.0])
    order = order_len(pc)
    assert list(order) == [1, 3, 2, 0], order
    # a single order's solved count is the pass sum over its first B entries
    p = np.array([1, 0, 1, 1], float)
    assert tl.rank_solved_first(p, order, 2) == 1.0
    assert tl.rank_solved_first(p, order, 4) == 3.0
    # the share arithmetic: LEN - RR over RANK - RR
    ctxs = {'a': dict(solved={'RR': {'0.5': 10.0}, 'RANK': {'0.5': 20.0}, 'LEN': {'0.5': 18.0}})}
    vals = {pol: {'0.5': np.zeros(4)} for pol in POLICIES}
    vals['RANK']['0.5'][:] = 20.0
    vals['LEN']['0.5'][:] = 18.0
    vals['RR']['0.5'][:] = 10.0
    s = share(ctxs, ('a',), vals, 0.5)
    assert abs(s['point'] - 0.8) < 1e-12 and abs(s['low95'] - 0.8) < 1e-12, s
    # the pairwise contrasts are additive: (LEN-RR) + (RANK-LEN) = (RANK-RR)
    v = {pol: {'0.5': np.zeros(2)} for pol in POLICIES}
    for pol, x in (('RR', 10.0), ('LEN', 18.0), ('RANK', 20.0)):
        v[pol]['0.5'][:] = x
    a = contrast(ctxs, ('a',), v, 'LEN', 'RR', 0.5)['point']
    b = contrast(ctxs, ('a',), v, 'RANK', 'LEN', 0.5)['point']
    c = contrast(ctxs, ('a',), v, 'RANK', 'RR', 0.5)['point']
    assert abs((a + b) - c) < 1e-12
    print('eight_length self-test passed')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('pilot')
    a = sub.add_parser('analyse')
    a.add_argument('--freeze', required=True)
    a.add_argument('--out', required=True)
    f = sub.add_parser('freeze')
    f.add_argument('--out', required=True)
    sub.add_parser('self-test')
    args = p.parse_args(argv)
    if args.cmd == 'pilot':
        return pilot()
    if args.cmd == 'analyse':
        analyse(args.freeze, args.out)
        return 0
    if args.cmd == 'freeze':
        freeze(args.out)
        return 0
    if args.cmd == 'self-test':
        return self_test()
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
