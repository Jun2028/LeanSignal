#!/usr/bin/env python3
"""355: does the two-level loop compose at the deployed eight samples?

The submission supports the two-level loop with 16-sample pools (346: RANK+VOTE solves 113 and
109 of 244 on the two sealed miniF2F-test banks, against 74.88 and 69.615 for RR+SEQ) while its
recommended recipe is eight samples and one Lean check (341). The headline pair is not
generation-matched: the composed arm votes over sixteen saved attempts, the baseline checks one.
349 measured the eight-sample composition only on the synthetic Lean Workbook bank (PARTIAL).
This module reads the composition at the deployed size on the two sealed miniF2F banks.

Design (frozen in experiments/355-eight-composition/PLAN.md):

  pool        the first eight generations, sample ids 0-7; text5 recomputed *within* the eight
              (mean 5-word-shingle Jaccard with the other loaded attempts), not inherited
  allocation  RR    round-robin over 200 seeded theorem orders
              RANK  descending transfer prompt score of 268 (no sealed label)
  attempt     FIRST sample id 0, the loop default
              VOTE8 descending text5 within the eight; ties by sample id; unloaded last
  2 x 2 at b checks/theorem, b in {0.1, 0.25, 0.5, 0.75, 1.0}; primary b = 0.5 (122 checks/bank)
  primary     C8 = RANK+VOTE8 - RANK+FIRST: does the pool add on top of the allocation at eight?
  deployment  T8 = RANK+VOTE8 - RR+FIRST: the two-level loop at eight generations per theorem
              against the plain loop; the composed cells need eight generations per theorem and
              the FIRST cells one, and that price is stated, not removed
  secondary   A8 = RANK+FIRST - RR+FIRST, S8 = RR+VOTE8 - RR+FIRST, I8 = C8 - S8, all budgets
  gate        full-16 RANK+VOTE at b = 0.5 reproduces 113/109; RR+SEQ reproduces 74.88/69.615;
              the recomputed 16-sample vote order equals the committed orders-test.json

Subset sensitivity: 15 seeded eight-subsets per theorem beside the first eight, their C8/T8 spread,
and a hierarchical bootstrap that resamples statements and draws one subset per resampled theorem
(the run-level interval that includes the subset draw).

Commands:
  pilot                                  plumbing only: sizes, loaded attempts, pool coverage
  analyse --freeze F --out A             the one read; refuses without a matching freeze
  freeze --out F                         hashes of this module, the plan, helpers, banks, orders
  self-test

Requires Python 3.9+ and numpy. CPU only; no GPU, Lean, API, generation or model call.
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

from leansignal.analysis import attempt_consensus as ac  # noqa: E402
from leansignal.analysis import check_allocation as ca  # noqa: E402
from leansignal.analysis import sealed_ranking as sr  # noqa: E402
from leansignal.analysis import two_level as tl  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
PLAN = REPO / 'experiments' / '355-eight-composition' / 'PLAN.md'
ORDERS346 = REPO / 'experiments' / '346-two-level-loop' / 'orders-test.json'
CA_CACHE = tl.CA_CACHE

BANKS = ('goedel-minif2f-test', 'deepseek-minif2f-test')
SPLIT = 'test'
POOL = 16
DEPLOY = 8
FIRST8 = tuple(range(DEPLOY))
SENS_DRAWS = 15
SUBSETS = 1 + SENS_DRAWS
BUDGETS = (0.1, 0.25, 0.5, 0.75, 1.0)
PRIMARY = 0.5
BOOT = ca.BOOT
ORDERS = ca.ORDERS
MDE_Z = ca.MDE_Z
VARIANTS = ('FIRST', 'VOTE8')
REFERENCE = dict(zip(BANKS, (113.0, 109.0)))
RR_SEQ_REFERENCE = dict(zip(BANKS, (74.88, 69.615)))
HELPERS = ('leansignal/analysis/two_level.py',
           'leansignal/analysis/check_allocation.py',
           'leansignal/analysis/sealed_ranking.py',
           'leansignal/analysis/early_abort.py',
           'leansignal/analysis/attempt_consensus.py',
           'leansignal/harness/rollouts.py')
DEFINITION = (
    'Pool = first eight generations (sample ids 0-7). FIRST = sample id 0. VOTE8 = descending '
    'text5 within the eight (mean 5-word-shingle Jaccard with the other loaded attempts), ties by '
    'sample id, unloaded last. At budget B = round(b*n) a policy checks the first B theorems of its '
    'order once; C8 = RANK+VOTE8 - RANK+FIRST, T8 = RANK+VOTE8 - RR+FIRST, A8 = RANK+FIRST - '
    'RR+FIRST, S8 = RR+VOTE8 - RR+FIRST, I8 = C8 - S8. Intervals are theorem/statement-clustered '
    'paired bootstraps over the unique miniF2F-test statements.')


def bkey(b):
    return '%g' % b


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ---------------------------------------------------------------- pools and orders

def pool_draws(bank, name):
    """[first eight] + 15 seeded eight-subsets, sorted within each pool (generation order proxy)."""
    pools = [list(FIRST8)]
    for j in range(SENS_DRAWS):
        rng = np.random.default_rng(ca.seed_int('eight-pool', bank, name, j))
        pools.append(sorted(int(x) for x in rng.permutation(POOL)[:DEPLOY]))
    return pools


def vote_order(pool, loaded, J, peer_order=None):
    """Pool members by descending text5 within the pool; ties by sample id; unloaded attempts last.

    `peer_order` fixes the summation order of the mean so the 16-sample order can be compared to
    346's committed orders bit for bit (build_orders sums over the gen file's own sample order).
    """
    S = np.full(len(pool), -1.0)
    peers = [s for s in (pool if peer_order is None else peer_order) if loaded[s]]
    if len(peers) >= 2:
        for i, s in enumerate(pool):
            if loaded[s]:
                S[i] = float(np.mean([J[s, t] for t in peers if t != s]))
    rank = sorted(range(len(pool)), key=lambda i: (-S[i], pool[i]))
    return [pool[i] for i in rank]


def first_of(pool):
    return min(pool)


# ---------------------------------------------------------------- bank loading

def load_bank(bank, split=SPLIT):
    """Labels, restored codes, prompt score and the 16 x 16 shingle-Jaccard matrix per theorem."""
    labels = tl.load_labels(bank, split)
    codes = tl.read_codes(bank, split)
    names = labels['names']
    test = dict(name=bank, cfg=sr.TEST_BANKS[bank], names=names, s=labels['s'])
    feats = sr.test_features(test, cache=CA_CACHE)
    score = sr.transfer_score(test, feats, sr.TEST_BANKS[bank]['dev'], cache=CA_CACHE)
    J = {}
    for name in names:
        sh = {s: ac.shingles(code) for s, code in codes.get(name, {}).items()}
        m = np.zeros((POOL, POOL))
        for s, a in sh.items():
            for t, b in sh.items():
                if s < t:
                    m[s, t] = m[t, s] = ac._jaccard(a, b)
        J[name] = m
    loaded = np.array([[s in codes.get(name, {}) for s in range(POOL)] for name in names], bool)
    return dict(bank=bank, split=split, names=names, Y=labels['Y'], loaded=loaded,
                report=labels['report'], score=np.asarray(score, float), J=J, codes=codes,
                n=len(names))


# ---------------------------------------------------------------- cells

def flags_for(data, pools):
    """(n, SUBSETS) first-pick pass of FIRST and VOTE8 for every pool definition."""
    n = data['n']
    first_pass = np.zeros((n, len(pools)), bool)
    vote_pass = np.zeros((n, len(pools)), bool)
    for i, name in enumerate(data['names']):
        Y, loaded, J = data['Y'][i], data['loaded'][i], data['J'][name]
        for k, pool in enumerate(pools[i]):
            f = first_of(pool)
            first_pass[i, k] = bool(loaded[f] and Y[f])
            pick = vote_order(pool, loaded, J)[0]
            vote_pass[i, k] = bool(loaded[pick] and Y[pick])
    return first_pass, vote_pass


def cells(data, first_pass, vote_pass):
    """Solved counts of the four cells at every budget; column 0 is the primary first-8 pool."""
    n = data['n']
    orders = ca.theorem_orders(data['bank'], n, ORDERS)
    rank_order = ca.rank_score_order(data['score'])
    grid = {bkey(b): int(round(b * n)) for b in BUDGETS}
    out = {}
    for variant, flags in (('FIRST', first_pass), ('VOTE8', vote_pass)):
        p = flags[:, 0]
        out[variant] = dict(
            RR={k: tl.rr_solved_first(p, orders, B) for k, B in grid.items()},
            RANK={k: tl.rank_solved_first(p, rank_order, B) for k, B in grid.items()})
    return dict(order=orders, rank_order=rank_order, budget_checks=grid, solved=out)


def bootstrap(ctxs, banks, boot_reps=BOOT):
    """Statement-clustered paired bootstrap for the four cells; one shared draw of the statements."""
    union, per = ca.name_maps(ctxs, banks)
    U = len(union)
    draws = np.random.default_rng(ca.seed_int('eightboot-pooled', U)).integers(0, U, (boot_reps, U))
    vals = {(v, pol): {bkey(b): np.zeros(boot_reps) for b in BUDGETS}
            for v in VARIANTS for pol in ('RR', 'RANK')}
    for r in range(boot_reps):
        counts = np.bincount(draws[r], minlength=U)
        for bank in banks:
            m, ctx = per[bank], ctxs[bank]
            rows = np.repeat(np.arange(m['n']), counts[m['idx']])
            if not len(rows):
                raise SystemExit('bootstrap replicate has no rows in %s' % bank)
            order = np.argsort(m['pos'][:, m['idx'][rows]], axis=1, kind='stable')
            rank = ca.rank_score_order(ctx['score'][rows])
            for v in VARIANTS:
                p = ctx['flags'][v][rows]
                for b in BUDGETS:
                    B = int(round(b * len(rows)))
                    vals[(v, 'RR')][bkey(b)][r] += tl.rr_solved_first(p, order, B)
                    vals[(v, 'RANK')][bkey(b)][r] += tl.rank_solved_first(p, rank, B)
    return dict(replicates=boot_reps, unique_statements=U, vals=vals)


def bootstrap_subsets(ctxs, banks, sub_flags, boot_reps=BOOT):
    """Hierarchical bootstrap: resample statements and draw one of the 16 pools per theorem.

    `sub_flags[bank][variant]` is (n, SUBSETS) pass flags; the run-level interval carries the
    subset draw as well as the theorem draw. Returns C8/T8 draws only (the sensitivity read).
    """
    union, per = ca.name_maps(ctxs, banks)
    U = len(union)
    draws = np.random.default_rng(ca.seed_int('eightboot-subsets', U)).integers(0, U, (boot_reps, U))
    rng = np.random.default_rng(ca.seed_int('eightboot-subsetpick', U))
    out = {'C8': np.zeros(boot_reps), 'T8': np.zeros(boot_reps)}
    for r in range(boot_reps):
        counts = np.bincount(draws[r], minlength=U)
        for bank in banks:
            m, ctx = per[bank], ctxs[bank]
            rows = np.repeat(np.arange(m['n']), counts[m['idx']])
            if not len(rows):
                raise SystemExit('subset bootstrap replicate has no rows in %s' % bank)
            choice = rng.integers(0, SUBSETS, len(rows))
            order = np.argsort(m['pos'][:, m['idx'][rows]], axis=1, kind='stable')
            rank = ca.rank_score_order(ctx['score'][rows])
            first = sub_flags[bank]['FIRST'][rows, choice]
            vote = sub_flags[bank]['VOTE8'][rows, choice]
            B = int(round(PRIMARY * len(rows)))
            f_rr = tl.rr_solved_first(first, order, B)
            v_rr = tl.rr_solved_first(vote, order, B)
            f_rank = tl.rank_solved_first(first, rank, B)
            v_rank = tl.rank_solved_first(vote, rank, B)
            out['C8'][r] += v_rank - f_rank
            out['T8'][r] += v_rank - f_rr
    return dict(replicates=boot_reps, C8=out['C8'], T8=out['T8'])


def contrast(ctxs, banks, vals, a, b, budget):
    key = bkey(budget)
    point = float(sum(ctxs[n]['solved'][a[0]][a[1]][key] -
                      ctxs[n]['solved'][b[0]][b[1]][key] for n in banks))
    draws = vals[a][key] - vals[b][key]
    return dict(point=point, low95=float(np.percentile(draws, 2.5)),
                high95=float(np.percentile(draws, 97.5)),
                se=float(draws.std(ddof=1)), mde=MDE_Z * float(draws.std(ddof=1)),
                draws_n=int(len(draws)))


def contrast_subsets(a, b):
    draws = a - b
    return dict(point=float(draws.mean()), low95=float(np.percentile(draws, 2.5)),
                high95=float(np.percentile(draws, 97.5)), se=float(draws.std(ddof=1)),
                mde=MDE_Z * float(draws.std(ddof=1)), draws_n=int(len(draws)))


# ---------------------------------------------------------------- gate

def gate(data):
    """The three full-16 reproductions; a mismatch refuses the read."""
    bank, n = data['bank'], data['n']
    committed = json.loads(ORDERS346.read_text())[bank]
    orders16 = {}
    for i, name in enumerate(data['names']):
        order = vote_order(list(range(POOL)), data['loaded'][i], data['J'][name],
                           peer_order=list(data['codes'][name]))
        if [int(x) for x in order] != [int(x) for x in committed[name]]:
            raise SystemExit('gate 3 failed: 16-sample vote order differs for %s/%s'
                             % (bank, name))
        orders16[name] = order
    vote16 = np.array([data['Y'][i, orders16[name][0]] for i, name in enumerate(data['names'])],
                      bool)
    seq16 = np.array([data['Y'][i, ca.attempt_permutation(bank, name, 0)[0]]
                      for i, name in enumerate(data['names'])], bool)
    orders = ca.theorem_orders(bank, n, ORDERS)
    rank = ca.rank_score_order(data['score'])
    B = int(round(PRIMARY * n))
    got_rank = tl.rank_solved_first(vote16, rank, B)
    got_rr = tl.rr_solved_first(seq16, orders, B)
    if abs(got_rank - REFERENCE[bank]) > 1e-9:
        raise SystemExit('gate 1 failed for %s: RANK+VOTE16 %.3f, want %.1f'
                         % (bank, got_rank, REFERENCE[bank]))
    if abs(got_rr - RR_SEQ_REFERENCE[bank]) > 5e-3:
        raise SystemExit('gate 2 failed for %s: RR+SEQ %.3f, want %.3f'
                         % (bank, got_rr, RR_SEQ_REFERENCE[bank]))
    return dict(bank=bank, vote16_rank_solved=float(got_rank), rr_seq_solved=float(got_rr),
                order16_matches_committed=True, checks=int(B),
                reference_rank=REFERENCE[bank], reference_rr_seq=RR_SEQ_REFERENCE[bank])


# ---------------------------------------------------------------- one read

def analyse(freeze_path, out):
    started, cpu0 = time.monotonic(), time.process_time()
    check_freeze(Path(freeze_path))
    result = dict(script='leansignal/analysis/eight_pool.py', mode='run', split=SPLIT,
                  bank_names=list(BANKS), deploy=DEPLOY, budgets=list(BUDGETS), primary=PRIMARY,
                  orders=ORDERS, boot=BOOT, variants=list(VARIANTS), subsets=SUBSETS,
                  definition=DEFINITION, freeze=Path(freeze_path).name)
    ctxs, sub_flags, gates = {}, {}, {}
    for bank in BANKS:
        data = load_bank(bank)
        gates[bank] = gate(data)
        pools = [pool_draws(bank, name) for name in data['names']]
        first_pass, vote_pass = flags_for(data, pools)
        cell = cells(data, first_pass, vote_pass)
        n8 = data['Y'][:, :DEPLOY].sum(1)
        ctxs[bank] = dict(names=data['names'], score=data['score'], order=cell['order'],
                          rank_order=cell['rank_order'],
                          flags={'FIRST': first_pass[:, 0], 'VOTE8': vote_pass[:, 0]},
                          solved=cell['solved'])
        sub_flags[bank] = dict(FIRST=first_pass, VOTE8=vote_pass)
        result.setdefault('banks', {})[bank] = dict(
            n=data['n'], solve8_mean=float(n8.mean()), never8=int((n8 == 0).sum()),
            always8=int((n8 == DEPLOY).sum()), mixed8=int(((n8 > 0) & (n8 < DEPLOY)).sum()),
            loaded_attempts=int(data['loaded'][:, :DEPLOY].sum()),
            budget_checks=cell['budget_checks'], solved=cell['solved'],
            report=dict(incomplete=len(data['report']['incomplete_excluded']),
                        verdict_kinds=data['report']['verdict_kinds']))
    result['gate'] = gates
    pooled = bootstrap(ctxs, BANKS, boot_reps=BOOT)
    result['unique_statements'] = pooled['unique_statements']
    result['bootstrap'] = dict(replicates=pooled['replicates'], seed_rule=(
        "sha256('eightboot-pooled', n_unique)[:63]"))
    result['contrasts'] = {}
    cells4 = {
        'C8_pool_on_allocation': (('VOTE8', 'RANK'), ('FIRST', 'RANK')),
        'T8_deployed_loop': (('VOTE8', 'RANK'), ('FIRST', 'RR')),
        'A8_allocation': (('FIRST', 'RANK'), ('FIRST', 'RR')),
        'S8_pool_alone': (('VOTE8', 'RR'), ('FIRST', 'RR')),
    }
    for name, (a, b) in cells4.items():
        result['contrasts'][name] = {
            bkey(bud): contrast(ctxs, BANKS, pooled['vals'], a, b, bud) for bud in BUDGETS}
    C = result['contrasts']['C8_pool_on_allocation'][bkey(PRIMARY)]
    S = result['contrasts']['S8_pool_alone'][bkey(PRIMARY)]
    T = result['contrasts']['T8_deployed_loop'][bkey(PRIMARY)]
    key = bkey(PRIMARY)
    i_draws = (pooled['vals'][('VOTE8', 'RANK')][key] - pooled['vals'][('FIRST', 'RANK')][key]
               - pooled['vals'][('VOTE8', 'RR')][key] + pooled['vals'][('FIRST', 'RR')][key])
    result['interaction'] = dict(point=float(C['point'] - S['point']),
                                 low95=float(np.percentile(i_draws, 2.5)),
                                 high95=float(np.percentile(i_draws, 97.5)))
    adds = C['low95'] > 0
    result['decision'] = dict(
        rule=('ADDS-AT-EIGHT iff the primary C8 at b=0.5 has a theorem-clustered 95% lower '
              'bound above zero; otherwise NOT DETECTED at the stated MDE. Descriptive read; '
              'a null closes nothing.'),
        verdict='ADDS-AT-EIGHT' if adds else 'NOT DETECTED', C8=C, T8=T)

    # ---- subset sensitivity: the 16 C8/T8 points and the hierarchical interval
    sensitivity = {}
    # compute the 16 points directly from the cell replay at the primary budget
    for name, (a, b) in {'C8': cells4['C8_pool_on_allocation'],
                         'T8': cells4['T8_deployed_loop']}.items():
        points = []
        for k in range(SUBSETS):
            total = 0.0
            for bank in BANKS:
                data_orders = ctxs[bank]['order']
                rank = ctxs[bank]['rank_order']
                B = int(round(PRIMARY * len(rank)))
                first = sub_flags[bank]['FIRST'][:, k]
                vote = sub_flags[bank]['VOTE8'][:, k]
                if a[1] == 'RANK':
                    aa = tl.rank_solved_first(vote if a[0] == 'VOTE8' else first, rank, B)
                else:
                    aa = tl.rr_solved_first(vote if a[0] == 'VOTE8' else first, data_orders, B)
                if b[1] == 'RANK':
                    bb = tl.rank_solved_first(vote if b[0] == 'VOTE8' else first, rank, B)
                else:
                    bb = tl.rr_solved_first(vote if b[0] == 'VOTE8' else first, data_orders, B)
                total += aa - bb
            points.append(float(total))
        sensitivity[name] = dict(points=points, mean=float(np.mean(points)),
                                 sd=float(np.std(points, ddof=1)),
                                 min=float(np.min(points)), max=float(np.max(points)),
                                 first_eight=points[0])
    hier = bootstrap_subsets(ctxs, BANKS, sub_flags, boot_reps=BOOT)
    for name in ('C8', 'T8'):
        sensitivity[name]['run_level_interval'] = contrast_subsets(hier[name], np.zeros(len(hier[name])))
        sensitivity[name]['run_level_note'] = (
            'hierarchical bootstrap: statements resampled and one of the 16 pools drawn per '
            'theorem; the interval is a run-to-run interval, not the primary theorem-clustered one')
    result['sensitivity'] = sensitivity

    # ---- per-bank intervals for the two primary contrasts
    result['per_bank'] = {}
    for bank in BANKS:
        pb = bootstrap({bank: ctxs[bank]}, (bank,), boot_reps=BOOT)
        result['per_bank'][bank] = {
            name: contrast({bank: ctxs[bank]}, (bank,), pb['vals'], a, b, PRIMARY)
            for name, (a, b) in cells4.items()}

    result['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                             cpu_seconds=time.process_time() - cpu0,
                             peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                             gpu_seconds=0, lean_processes=0, api_calls=0, gpu=False, lean=False)
    if out:
        Path(out).write_text(json.dumps(result, indent=2, default=float) + '\n')
    return result


# ---------------------------------------------------------------- freeze

def freeze(out):
    res = dict(script='leansignal/analysis/eight_pool.py', mode='freeze', split=SPLIT,
               banks=list(BANKS), deploy=DEPLOY, budgets=list(BUDGETS), primary=PRIMARY,
               orders=ORDERS, boot=BOOT, subsets=SUBSETS,
               pool='first eight generations (sample ids 0-7)',
               seed_rules=dict(subsets="sha256('eight-pool', bank, theorem, j) -> permutation(16)[:8]",
                               bootstrap="sha256('eightboot-pooled', n_unique)[:63]",
                               subset_bootstrap="sha256('eightboot-subsets', n_unique)[:63]"),
               helpers={p: sha_file(REPO / p) for p in
                        HELPERS + ('leansignal/analysis/eight_pool.py',
                                   'experiments/355-eight-composition/PLAN.md')},
               orders_file='experiments/346-two-level-loop/orders-test.json',
               orders_sha256=sha_file(ORDERS346),
               bank_manifests={b: tl.bank_manifest(b, SPLIT) for b in BANKS})
    Path(out).write_text(json.dumps(res, indent=2) + '\n')
    return res


def check_freeze(path):
    frozen = json.loads(Path(path).read_text())
    for p, want in frozen['helpers'].items():
        got = sha_file(REPO / p)
        if got != want:
            raise SystemExit('freeze mismatch: %s is %s, frozen %s' % (p, got[:12], want[:12]))
    if sha_file(ORDERS346) != frozen['orders_sha256']:
        raise SystemExit('freeze mismatch: the 346 orders file moved')
    for b in BANKS:
        got = tl.bank_manifest(b, SPLIT)
        if got['manifest_sha256'] != frozen['bank_manifests'][b]['manifest_sha256']:
            raise SystemExit('freeze mismatch: bank %s moved' % b)
    return frozen


# ---------------------------------------------------------------- pilot and self-test

def pilot():
    for bank in BANKS:
        data = load_bank(bank)
        loaded8 = data['loaded'][:, :DEPLOY]
        n8 = data['Y'][:, :DEPLOY].sum(1)
        print('%s: %d theorems, loaded first-8 %d, always %d, never %d, mixed %d'
              % (bank, data['n'], int(loaded8.sum()), int((n8 == DEPLOY).sum()),
                 int((n8 == 0).sum()), int(((n8 > 0) & (n8 < DEPLOY)).sum())))
    print('pool: first eight generations (sample ids 0-7); %d subsets per theorem' % SUBSETS)


def self_test():
    # vote order: descending score, ties by sample id, unloaded last
    loaded = np.array([True, True, True, False] + [False] * (POOL - 4))
    J = np.zeros((POOL, POOL))
    J[0, 1] = J[1, 0] = 1.0
    J[0, 2] = J[2, 0] = 0.5
    J[1, 2] = J[2, 1] = 0.5
    order = vote_order([0, 1, 2, 3], loaded, J)
    assert order[0] == 0 and order[1] in (1, 2) and order[-1] == 3, order
    # the first generated attempt of a pool is its smallest sample id
    assert first_of([5, 1, 3]) == 1 and first_of(FIRST8) == 0
    # seeded subsets are deterministic, size 8, distinct ids
    a = pool_draws('bank', 'thm')[1]
    b = pool_draws('bank', 'thm')[1]
    assert a == b and len(a) == DEPLOY and len(set(a)) == DEPLOY and set(a) <= set(range(POOL))
    assert pool_draws('bank', 'thm')[0] == list(FIRST8)
    # RR solved is the mean over orders of the pass count over the first B theorems
    p = np.array([1, 0, 1, 0], float)
    orders = np.array([[0, 1, 2, 3], [3, 2, 1, 0]])
    assert abs(tl.rr_solved_first(p, orders, 2) - 1.0) < 1e-12
    assert abs(tl.rank_solved_first(p, np.array([0, 2, 1, 3]), 2) - 2.0) < 1e-12
    # a pass flip moves the cell by exactly one check's worth
    q = p.copy()
    q[1] = 1
    assert tl.rr_solved_first(q, orders, 2) - tl.rr_solved_first(p, orders, 2) == 0.5
    print('eight_pool self-test passed')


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
