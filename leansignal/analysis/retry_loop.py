#!/usr/bin/env python3
"""352: at a fixed check budget, is the next check better spent on the runner-up
or on the next theorem?

350 read the fail path inside a theorem: on the sealed miniF2F banks the
completed pool's agreement order is one-shot, while on the sealed eight-sample
Lean Workbook bank it still guides the next check. 346/349 price the composed
loop that checks each theorem exactly once. This module reads the decision
between theorems: at a fixed Lean-check budget, does spending the next check on
the same theorem's next-agreeing attempt solve more theorems than spending it
on the next theorem in the allocation order?

Policies, on the frozen allocation and attempt orders of 346 (miniF2F,
RANK+VOTE) and 349 (Lean Workbook, LEN+VOTE):
  ONE     walk the allocation order, check the rank-1 attempt once per theorem
  RETRY   after a failed rank-1 check, spend the next check on the same
          theorem's rank-2 attempt before moving on (at most 2 per theorem)
  RETRY2  up to 3 checks per theorem before moving on

Budgets B = round(b * n), b in {0.25, 0.5, 0.75}. A retry is a check not spent
on the next theorem, so every comparison is at equal checks. Gate: ONE at
b = 0.5 must reproduce the frozen composed-loop counts exactly
(113 / 109 of 244, 74 of 448) before any retry statistic is read.

Primary: pooled miniF2F RETRY - ONE at b = 0.5, statement-clustered paired
bootstrap (2,000 replicates, one shared draw of the unique statements).
Secondary: RETRY2 - ONE, the other budgets, per-bank splits, and the Lean
Workbook replication with its own theorem-level bootstrap.

This is a descriptive re-analysis: the banks' outcomes were read in
340/344/346/349/350. The freeze pins this module's simulation, which is
arithmetic on saved outcomes; it adds no fresh sealed confirmation.

Commands:
  pilot                             plumbing only: sizes, budgets, self-test
  analyse --freeze F --out O        the one read; refuses without a matching freeze
  freeze --out F                    hashes of this module, the plan, helpers, orders
  self-test

Requires Python 3.9+ and numpy. CPU only; no GPU, Lean, API, generation or model call.
"""
import argparse
import hashlib
import json
import os
import time
from pathlib import Path
import sys

for _var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '2')

import numpy as np  # noqa: E402

from leansignal.analysis import check_allocation as ca
from leansignal.analysis import two_level as tl
from leansignal.analysis import two_level_lw as tlw

REPO = Path(__file__).resolve().parents[2]
PLAN = REPO / 'experiments' / '352-retry-vs-next' / 'PLAN.md'
ORDERS346 = REPO / 'experiments' / '346-two-level-loop' / 'orders-test.json'
LW_VOTE = REPO / 'experiments' / '349-twolevel-lw' / 'vote-orders.json'
LW_LEN = REPO / 'experiments' / '349-twolevel-lw' / 'length-order.json'

MINIF2F = ('goedel-minif2f-test', 'deepseek-minif2f-test')
BUDGETS = (0.25, 0.5, 0.75)
PRIMARY = 0.5
BOOT = 2000
POLICIES = (('ONE', 1), ('RETRY', 2), ('RETRY2', 3))
REFERENCE = dict(zip(MINIF2F, (113.0, 109.0)))
LW_REFERENCE = 74.0
HELPERS = ('leansignal/analysis/two_level.py',
           'leansignal/analysis/two_level_lw.py',
           'leansignal/analysis/check_allocation.py',
           'leansignal/analysis/sealed_ranking.py',
           'leansignal/analysis/early_abort.py',
           'leansignal/analysis/attempt_consensus.py',
           'leansignal/harness/rollouts.py')
DEFINITION = ('Policies walk the frozen allocation order under a check budget '
              'B = round(b * n). ONE checks the rank-1 agreement attempt once per '
              'theorem; RETRY spends a second check on the same theorem after a '
              'failure before moving on; RETRY2 allows a third. solved(B) counts '
              'theorems passed within B checks; every contrast is at equal checks. '
              'The primary is the pooled miniF2F RETRY - ONE at b = 0.5 with a '
              'statement-clustered paired bootstrap (one shared draw of the unique '
              'statements; each bank re-ranks and rescales its budget per replicate).')


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def bkey(b):
    return '%g' % b


def budget_grid(n):
    return {bkey(b): int(round(b * n)) for b in BUDGETS}


# ---------------------------------------------------------------- data loading

def load_minif2f(bank):
    labels, score, vote, _seq = tl.prepare_bank(bank, 'test', ORDERS346, 'transfer')
    alloc = ca.rank_score_order(score)
    return dict(bank=bank, names=labels['names'], Y=np.asarray(labels['Y'], bool),
                score=np.asarray(score, float), alloc=np.asarray(alloc, int),
                vote=np.asarray(vote, int), n=labels['n'])


def load_lw():
    labels = tlw.load_labels()
    length_file = json.loads(LW_LEN.read_text())
    len_order = tlw.length_order_index(length_file, labels['names'])
    lens = np.array([length_file['lens'][n] for n in labels['names']], float)
    raw = json.loads(LW_VOTE.read_text())
    names = labels['names']
    if sorted(raw) != sorted(names):
        raise SystemExit('vote-orders file does not cover exactly the sealed theorems')
    vote = np.stack([np.asarray(raw[nm], int) for nm in names])
    if vote.shape != (labels['n'], tlw.POOL):
        raise SystemExit('vote-orders file has the wrong shape')
    for i in range(labels['n']):
        if sorted(vote[i].tolist()) != list(range(tlw.POOL)):
            raise SystemExit('orders row is not a permutation: %s' % names[i])
    return dict(bank='lean-workbook-test', names=names,
                Y=np.asarray(labels['Y'], bool), lens=lens,
                alloc=np.asarray(len_order, int), vote=vote, n=labels['n'])


# ---------------------------------------------------------------- simulation

def simulate(Y, alloc, vote, budgets, max_checks):
    """Solved count at each budget while walking `alloc` in order.

    `budgets` is a sorted container of check budgets; the walk stops spending
    once the largest budget is reached and reports solved at each budget. A
    theorem is solved by its first passing attempt in vote order; a failure
    on the last allowed attempt moves the loop to the next theorem."""
    wanted = sorted(budgets)
    out = {B: None for B in wanted}
    used = solved = 0
    limit = max(wanted)
    for i in alloc:
        if used >= limit:
            break
        for k in range(min(max_checks, vote.shape[1])):
            if used >= limit:
                break
            used += 1
            if Y[i, vote[i, k]]:
                solved += 1
                break
            if used in out:
                out[used] = solved
        if used in out and out[used] is None:
            out[used] = solved
    for B in wanted:
        if out[B] is None:
            out[B] = solved
    return out


def solved_table(ctx):
    grid = budget_grid(ctx['n'])
    return {name: {bkey(b): simulate(ctx['Y'], ctx['alloc'], ctx['vote'],
                                     [grid[bkey(b)]], cap)[grid[bkey(b)]]
                   for b in BUDGETS}
            for name, cap in POLICIES}


def gate(tables, lw_table):
    doc = {}
    for bank in MINIF2F:
        got = float(tables[bank]['ONE'][bkey(PRIMARY)])
        want = REFERENCE[bank]
        doc[bank] = dict(one_at_primary=got, reference=want, match=(got == want))
        if got != want:
            raise SystemExit('reproduction gate failed on %s: ONE@0.5 is %r, want %r'
                             % (bank, got, want))
    got = float(lw_table['ONE'][bkey(PRIMARY)])
    doc['lean-workbook-test'] = dict(one_at_primary=got, reference=LW_REFERENCE,
                                     match=(got == LW_REFERENCE))
    if got != LW_REFERENCE:
        raise SystemExit('reproduction gate failed on Lean Workbook: ONE@0.5 is %r, want %r'
                         % (got, LW_REFERENCE))
    return doc


# ---------------------------------------------------------------- bootstraps

def _contrast(point, draws):
    diffs = np.asarray(draws, dtype=float)
    return dict(point=float(point), low95=float(np.percentile(diffs, 2.5)),
                high95=float(np.percentile(diffs, 97.5)),
                se=float(diffs.std(ddof=1)), mde=float(ca.MDE_Z * diffs.std(ddof=1)),
                replicates=int(len(diffs)))


def _verdict(c):
    if c['low95'] > 0:
        return 'SEPARABLE_POSITIVE'
    if c['high95'] < 0:
        return 'SEPARABLE_NEGATIVE'
    return 'UNRESOLVED'


def pooled_bootstrap(ctxs, boot=BOOT):
    """Statement-clustered bootstrap for the pooled miniF2F contrast.

    Mirrors 346's `bootstrap_pooled`: one shared draw of the unique statement
    names feeds both banks; each bank replays its own policies on its
    resampled rows with its own score ranking and its own budget
    B = round(b * len(rows))."""
    union, seen = [], set()
    for b in MINIF2F:
        for nm in ctxs[b]['names']:
            if nm not in seen:
                union.append(nm)
                seen.add(nm)
    uidx = {nm: i for i, nm in enumerate(union)}
    per = {b: np.array([uidx[nm] for nm in ctxs[b]['names']], int) for b in MINIF2F}
    U = len(union)
    rng = np.random.default_rng(ca.seed_int('checkboot-pooled', U))
    drawn = rng.integers(0, U, (boot, U))
    vals = {(b, p): {bkey(bb): np.zeros(boot) for bb in BUDGETS}
            for b in MINIF2F for p, _cap in POLICIES}
    for r in range(boot):
        counts = np.bincount(drawn[r], minlength=U)
        for b in MINIF2F:
            ctx = ctxs[b]
            rows = np.repeat(np.arange(ctx['n']), counts[per[b]])
            if not len(rows):
                raise SystemExit('bootstrap replicate has no rows in %s' % b)
            alloc = ca.rank_score_order(ctx['score'][rows])
            grid = {bb: int(round(bb * len(rows))) for bb in BUDGETS}
            for p, cap in POLICIES:
                got = simulate(ctx['Y'][rows], alloc, ctx['vote'][rows],
                               list(grid.values()), cap)
                for bb in BUDGETS:
                    vals[(b, p)][bkey(bb)][r] = got[grid[bb]]
    return union, vals


def pooled_result(ctxs, tables):
    union, vals = pooled_bootstrap(ctxs)
    pooled_solved = {p: {bkey(bb): float(sum(tables[b][p][bkey(bb)] for b in MINIF2F))
                         for bb in BUDGETS}
                     for p, _cap in POLICIES}
    contrasts = {}
    for alt in ('RETRY', 'RETRY2'):
        contrasts[alt + '_minus_ONE'] = {}
        for bb in BUDGETS:
            point = pooled_solved[alt][bkey(bb)] - pooled_solved['ONE'][bkey(bb)]
            draws = [vals[(b, alt)][bkey(bb)] - vals[(b, 'ONE')][bkey(bb)]
                     for b in MINIF2F]
            draws = np.sum(draws, axis=0)
            c = _contrast(point, draws)
            c['verdict'] = _verdict(c)
            contrasts[alt + '_minus_ONE'][bkey(bb)] = c
    per_bank = {}
    for b in MINIF2F:
        per_bank[b] = {}
        for alt in ('RETRY', 'RETRY2'):
            per_bank[b][alt + '_minus_ONE'] = {}
            for bb in BUDGETS:
                point = (float(tables[b][alt][bkey(bb)])
                         - float(tables[b]['ONE'][bkey(bb)]))
                c = _contrast(point, vals[(b, alt)][bkey(bb)] - vals[(b, 'ONE')][bkey(bb)])
                c['verdict'] = _verdict(c)
                per_bank[b][alt + '_minus_ONE'][bkey(bb)] = c
    return dict(unique_statements=len(union), replicates=BOOT,
                seed_rule="sha256('checkboot-pooled', n_unique)[:63] (the 346 draw)",
                solved=pooled_solved, contrasts=contrasts, per_bank=per_bank)


def lw_result(ctx, table):
    n = ctx['n']
    rng = np.random.default_rng(ca.seed_int('lenboot-pooled', n))
    drawn = rng.integers(0, n, (BOOT, n))
    vals = {p: {bkey(bb): np.zeros(BOOT) for bb in BUDGETS} for p, _cap in POLICIES}
    for r in range(BOOT):
        rows = drawn[r]
        alloc = np.argsort(ctx['lens'][rows], kind='stable')
        grid = {bb: int(round(bb * len(rows))) for bb in BUDGETS}
        for p, cap in POLICIES:
            got = simulate(ctx['Y'][rows], alloc, ctx['vote'][rows],
                           list(grid.values()), cap)
            for bb in BUDGETS:
                vals[p][bkey(bb)][r] = got[grid[bb]]
    contrasts = {}
    for alt in ('RETRY', 'RETRY2'):
        contrasts[alt + '_minus_ONE'] = {}
        for bb in BUDGETS:
            point = (float(table[alt][bkey(bb)]) - float(table['ONE'][bkey(bb)]))
            c = _contrast(point, vals[alt][bkey(bb)] - vals['ONE'][bkey(bb)])
            c['verdict'] = _verdict(c)
            contrasts[alt + '_minus_ONE'][bkey(bb)] = c
    return dict(replicates=BOOT, seed_rule="sha256('lenboot-pooled', n)[:63] (the 349 draw)",
                contrasts=contrasts)


# ---------------------------------------------------------------- freeze

def file_digest(root, split):
    files = sorted((Path(root) / 'gen' / split).glob('*.jsonl')) + \
        sorted((Path(root) / 'verify' / split).glob('*.jsonl'))
    h = hashlib.sha256()
    for p in files:
        h.update(p.name.encode())
        h.update(sha_file(p).encode())
    return dict(run=str(root), files=len(files), digest=h.hexdigest(),
                bank_json=sha_file(Path(root) / 'bank.json'))


def bank_inputs():
    doc = {b: file_digest(tl.bank_spec(b, 'test')['run'], 'test') for b in MINIF2F}
    doc['lean-workbook-test'] = file_digest(tlw.RUN, 'test')
    return doc


def freeze(args):
    doc = dict(module='leansignal/analysis/retry_loop.py', module_sha=sha_file(__file__),
               plan='experiments/352-retry-vs-next/PLAN.md', plan_sha=sha_file(PLAN),
               helpers={p: sha_file(REPO / p) for p in HELPERS},
               orders=dict(minif2f_orders=dict(
                   file='experiments/346-two-level-loop/orders-test.json',
                   sha256=sha_file(ORDERS346)),
                   lw_vote=dict(file='experiments/349-twolevel-lw/vote-orders.json',
                                sha256=sha_file(LW_VOTE)),
                   lw_length=dict(file='experiments/349-twolevel-lw/length-order.json',
                                  sha256=sha_file(LW_LEN))),
               banks=bank_inputs(),
               rule=dict(primary='pooled miniF2F RETRY - ONE at b = 0.5, 95% lower bound > 0',
                         bootstrap=dict(replicates=BOOT, unit='statement')))
    Path(args.out).write_text(json.dumps(doc, indent=2) + '\n')
    print(json.dumps(doc, indent=2))
    return 0


def check_freeze(path):
    doc = json.loads(Path(path).read_text())
    if doc['module_sha'] != sha_file(__file__):
        raise SystemExit('freeze mismatch: module changed')
    if doc['plan_sha'] != sha_file(PLAN):
        raise SystemExit('freeze mismatch: plan changed')
    if doc['helpers'] != {p: sha_file(REPO / p) for p in HELPERS}:
        raise SystemExit('freeze mismatch: helper module changed')
    if doc['banks'] != bank_inputs():
        raise SystemExit('freeze mismatch: bank inputs changed')


# ---------------------------------------------------------------- reads

def analyse(args):
    started, cpu0 = time.monotonic(), time.process_time()
    check_freeze(args.freeze)
    ctxs = {b: load_minif2f(b) for b in MINIF2F}
    lw = load_lw()
    tables = {b: solved_table(ctxs[b]) for b in MINIF2F}
    lw_table = solved_table(lw)
    ref = gate(tables, lw_table)
    pooled = pooled_result(ctxs, tables)
    lw_out = lw_result(lw, lw_table)
    result = dict(script='leansignal/analysis/retry_loop.py', mode='run',
                  definition=DEFINITION, split='test', budgets=list(BUDGETS),
                  primary=PRIMARY, policies=[p for p, _cap in POLICIES], boot=BOOT,
                  status=('descriptive re-analysis on already-read banks; not a new '
                          'sealed confirmation'),
                  banks={b: dict(n=ctxs[b]['n'], budget_checks=budget_grid(ctxs[b]['n']),
                                 solved=tables[b]) for b in MINIF2F},
                  reference=ref,
                  pooled=pooled,
                  lean_workbook=dict(n=lw['n'], budget_checks=budget_grid(lw['n']),
                                     solved=lw_table, **lw_out),
                  compute=dict(host='gpu-login',
                               wall_seconds=time.monotonic() - started,
                               cpu_seconds=time.process_time() - cpu0,
                               peak_rss_mb=float(np.nan),
                               gpu_seconds=0, lean_processes=0, api_calls=0,
                               gpu=False, lean=False))
    Path(args.out).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    return 0


def pilot(args):
    """Plumbing only: bank sizes, budgets; the gate counts are published, still
    only ONE is printed here (no retry statistic before the freeze)."""
    ctxs = {b: load_minif2f(b) for b in MINIF2F}
    lw = load_lw()
    for b, ctx in list(ctxs.items()) + [('lean-workbook-test', lw)]:
        print(ctx['bank'], dict(n=ctx['n'], pool=int(ctx['vote'].shape[1]),
                                budgets=budget_grid(ctx['n'])))
    print('gate (published, ONE@0.5): goedel=%s deepseek=%s lean_workbook=%s'
          % (simulate(ctxs[MINIF2F[0]]['Y'], ctxs[MINIF2F[0]]['alloc'],
                      ctxs[MINIF2F[0]]['vote'], [122], 1)[122],
             simulate(ctxs[MINIF2F[1]]['Y'], ctxs[MINIF2F[1]]['alloc'],
                      ctxs[MINIF2F[1]]['vote'], [122], 1)[122],
             simulate(lw['Y'], lw['alloc'], lw['vote'], [224], 1)[224]))
    return 0


def self_test():
    # t1 needs its rank-2 attempt (vote order [2, 0, 1], sample 2 fails, 0 passes):
    # a retry wins at small budgets, a lost check costs a fresh theorem later.
    Y = np.array([[False, True, False], [True, False, False],
                  [False, False, False], [True, False, False]])
    vote = np.array([[0, 1, 2], [2, 0, 1], [0, 1, 2], [0, 1, 2]])
    alloc = np.array([0, 1, 2, 3])
    assert simulate(Y, alloc, vote, [2], 1) == {2: 0}
    assert simulate(Y, alloc, vote, [3], 1) == {3: 0}
    assert simulate(Y, alloc, vote, [4], 1) == {4: 1}   # fresh theorem 3 solves
    assert simulate(Y, alloc, vote, [2], 2) == {2: 1}   # runner-up of t0 solves
    assert simulate(Y, alloc, vote, [3], 2) == {3: 1}
    assert simulate(Y, alloc, vote, [4], 2) == {4: 2}   # t0 and t1 both by retry
    assert simulate(Y, alloc, vote, [4], 3) == {4: 2}   # extra retry has nothing left to gain
    assert simulate(Y, alloc, vote, [2, 4], 1) == {2: 0, 4: 1}
    assert simulate(Y, alloc, vote, [2, 4], 2) == {2: 1, 4: 2}
    # budget exhausted before the walk ends still reports the solved-at count.
    assert simulate(Y, alloc, vote, [5], 1) == {5: 1}
    print('retry_loop self-test passed')


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('pilot')
    q = sub.add_parser('analyse'); q.add_argument('--freeze', required=True)
    q.add_argument('--out', required=True)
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
