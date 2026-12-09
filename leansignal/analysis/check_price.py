#!/usr/bin/env python3
"""P (293): the check is a purchase -- what 236/268's ranking costs in measured Lean CPU-s.

236 (development banks) and 268 (sealed test banks) price a Lean check as **one count**: at the
frozen b = 0.5 budget the ordering is replayed over a branch's saved attempts, and the currency is
"one compiled attempt".  The S pack (215), C (224) and Pi (254) show that a check is not a
constant-price unit: the verifier bill is failure-dominated (94% of the sealed bank's CPU-s go to
checks that fail) and tail-dominated.  This module asks whether the ranking's advantage survives
when each check is priced by its **own measured Lean CPU-s**:

  dominance(b)   at the frozen check budget b: solved rows AND measured bill for RR / S_len / RANK
  bill_bootstrap statement-clustered paired draws of the pooled bill and solved counts
  frontier       solved rows when the budget is CPU-s instead of checks (0.25x-4x RR's bill)
  prices         where the bill goes: per-check cost, zero-cost rows, the failed-check share

Populations, attempt permutations, seeded orders, budgets, scores and the reproduction gate are
236/268's: nothing is regenerated, no Lean runs, and with every check priced at 1 the replay must
reproduce 236's +71.42 and 268's +71.31 (both sealed modes) exactly before a CPU number is
reported.  Post hoc and descriptive (the sealed split is already open), no gate: the record states
the contrasts, not a new confirmatory verdict.

Commands:
  --self-test   synthetic checks (no bank, no feature file)
  run           the frozen analysis on the four populations (writes the JSON with --out)
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

for _var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '2')

import numpy as np  # noqa: E402

from leansignal.analysis import allocation_currency as ac  # noqa: E402
from leansignal.analysis import check_allocation as ca  # noqa: E402
from leansignal.analysis import early_abort as ea  # noqa: E402
from leansignal.analysis import sealed_ranking as sr  # noqa: E402

BASE = ca.BASE
DEV_BANKS = ('goedel-minif2f', 'goedel-proofnet', 'deepseek-minif2f')
SEALED_BANKS = tuple(sr.TEST_BANKS)
MODES = ('within', 'transfer')
PRIMARY = ca.PRIMARY
BUDGETS = ca.BUDGETS
ORDERS = ca.ORDERS
BOOT = ca.BOOT
POOL = ca.POOL
POLICIES = ('RR', 'S_len', 'RANK')
FRONTIER = (0.25, 0.5, 1.0, 2.0, 4.0)
TOL = 1e-6
DEFAULT_CACHE = 'work/ls265/cache'
REF_236 = Path('experiments/236-check-allocation')
REF_268 = Path('experiments/268-sealed-ranking')
REPO = Path(__file__).resolve().parents[2]


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def bkey(b):
    return '%g' % b


# ---------------------------------------------------------------- measured prices

def load_costs(run, split, names):
    """(n, POOL) measured Lean CPU-s and reached-Lean flags for a bank's saved attempts.

    The price is the bank verify row's `cpu_seconds` (the 016 policy's measured CPU time); a row
    that never reached Lean -- no code, a pre-Lean stop -- costs 0 and consumes a check (254's
    convention).  Every sample 0..POOL-1 must have a verdict row: a missing row is an error."""
    cost = np.zeros((len(names), POOL), float)
    reached = np.zeros((len(names), POOL), bool)
    untimed = 0
    for i, name in enumerate(names):
        rows = {}
        for r in ea.read_jsonl(Path(run) / 'verify' / split / (name + '.jsonl')):
            rows[r['sample']] = r
        for s in range(POOL):
            if s not in rows:
                raise SystemExit('missing verdict: %s sample %d' % (name, s))
            r = rows[s]
            cost[i, s] = float(r.get('cpu_seconds') or 0.0)
            reached[i, s] = 'code_sha256' in r
            untimed += 0 if 'cpu_seconds' in r else 1
    return cost, reached, untimed


def permuted(cost, reached, name, names):
    """Apply 236's within-theorem attempt permutation (k = 0) to the prices and the flags."""
    out_c, out_r = np.empty_like(cost), np.empty_like(reached)
    for i, theorem in enumerate(names):
        perm = ca.attempt_permutation(name, theorem)
        out_c[i] = cost[i][perm]
        out_r[i] = reached[i][perm]
    return out_c, out_r


def dev_contexts(cache=DEFAULT_CACHE):
    """The three valid banks of 236 with their measured prices and their frozen policy orders."""
    out = {}
    for name in DEV_BANKS:
        prep = ca.prepare(name, cache=cache)
        ctx = ca.replay_bank(prep, with_bootstrap=False)
        cost, reached, untimed = load_costs(BASE / ca.BANKS[name]['run'], 'valid', ctx['names'])
        Cp, Rp = permuted(cost, reached, name, ctx['names'])
        prompt_chars = np.asarray(prep['data']['prompt_chars'], float)
        out[name] = dict(
            name=name, kind='dev', ctx=ctx, n=ctx['n'], names=list(ctx['names']),
            Yp=ctx['Yp'], Cp=Cp, reached=Rp, untimed=untimed,
            c=ca.rr_checks_needed(ctx['Yp']), s=ctx['s'], oof=ctx['oof'],
            prompt_chars=prompt_chars,
            orders={'RR': ctx['order'],
                    'S_len': ac.order_on(prompt_chars)[None, :],
                    'RANK': ca.rank_score_order(ctx['oof'])[None, :]},
            anchor_checks=ctx['result']['solved_at'])
    return out


def sealed_contexts(cache=sr.CACHE):
    """The three sealed banks of 268, both score modes, with their measured prices."""
    out = {}
    for name in SEALED_BANKS:
        test = sr.load_test_bank(name)
        feats = sr.test_features(test, cache=cache)
        scores = dict(within=sr.within_score(test, feats),
                      transfer=sr.transfer_score(test, feats, sr.TEST_BANKS[name]['dev'], cache=cache))
        cost, reached, untimed = load_costs(BASE / sr.TEST_BANKS[name]['run'], 'test', test['names'])
        Cp, Rp = permuted(cost, reached, name, test['names'])
        prompt_chars = np.asarray(test['prompt_chars'], float)
        for mode in MODES:
            ctx = sr.replay(test, scores[mode], mode)
            out[(mode, name)] = dict(
                name=name, kind='sealed', mode=mode, ctx=ctx, n=ctx['n'], names=list(ctx['names']),
                Yp=ctx['Yp'], Cp=Cp, reached=Rp, untimed=untimed,
                c=ca.rr_checks_needed(ctx['Yp']), s=ctx['s'], oof=ctx['oof'],
                prompt_chars=prompt_chars,
                orders={'RR': ctx['order'],
                        'S_len': ac.order_on(prompt_chars)[None, :],
                        'RANK': ca.rank_score_order(ctx['oof'])[None, :]},
                anchor_checks=ctx['result']['solved_at'])
    return out


# ---------------------------------------------------------------- one check budget

def check_budget(pop, b=PRIMARY):
    """The frozen total check budget of one population, and each bank's share (rounded)."""
    return int(sum(int(round(b * pop[k]['n'])) for k in pop)), \
        {k: int(round(b * pop[k]['n'])) for k in pop}


def bill_point(pop, policy, checks=None):
    """Pooled solved rows and measured bill at a frozen check budget, over each policy's orders."""
    solved = bill = 0.0
    for k, bank in pop.items():
        B = checks[k] if checks else int(round(PRIMARY * bank['n']))
        order = bank['orders'][policy]
        sel = order[:, :B]
        solved += float(bank['Yp'][sel, 0].sum(1).mean())
        bill += float(bank['Cp'][sel, 0].sum(1).mean())
    return solved, bill


# ---------------------------------------------------------------- CPU budget

def sequence(cost, c, order):
    """One static policy order as a check sequence: cumulative cost and cumulative passes.

    Round r gives every still-unsolved theorem its (r+1)-th check, in `order`; a theorem with
    c = first-pass-index+1 stops after its passing check, a never-solved theorem spends all POOL."""
    k = cost.shape[1]
    costs, passes = [], []
    for r in range(k):
        keep = c[order] > r
        costs.append(cost[order[keep], r])
        passes.append((c[order[keep]] == r + 1).astype(np.int64))
    cum_cost = np.concatenate([[0.0], np.cumsum(np.concatenate(costs))])
    cum_pass = np.concatenate([[0], np.cumsum(np.concatenate(passes))])
    return cum_cost, cum_pass


def solved_at_cpu(cost, c, order, budget):
    """Solved theorems and checks afforded when total measured CPU-s is `budget` (strict stop)."""
    cum_cost, cum_pass = sequence(cost, c, order)
    m = int(np.searchsorted(cum_cost, budget, side='right') - 1)
    return float(cum_pass[m]), m


def frontier_point(pop, bill, policy, factor):
    """Pooled solved rows at `factor` x the RR bill, split over the banks by row share."""
    n_total = sum(bank['n'] for bank in pop.values())
    solved = checks = 0.0
    for bank in pop.values():
        budget = factor * bill * bank['n'] / n_total
        row = bank['orders'][policy]
        if row.shape[0] == 1:
            s, m = solved_at_cpu(bank['Cp'], bank['c'], row[0], budget)
        else:
            vals = [solved_at_cpu(bank['Cp'], bank['c'], row[o], budget) for o in range(row.shape[0])]
            s = float(np.mean([v[0] for v in vals]))
            m = float(np.mean([v[1] for v in vals]))
        solved += s
        checks += m
    return solved, checks


# ---------------------------------------------------------------- bootstrap

def name_maps(pop):
    """Union of the population's statement names and each bank's row/order positions."""
    union, uidx = [], {}
    for bank in pop.values():
        for nm in bank['names']:
            if nm not in uidx:
                uidx[nm] = len(union)
                union.append(nm)
    per = {}
    for k, bank in pop.items():
        idx = np.array([uidx[nm] for nm in bank['names']], int)
        pos = np.full((bank['orders']['RR'].shape[0], len(union)), -1, int)
        for o in range(bank['orders']['RR'].shape[0]):
            pos[o, idx[bank['orders']['RR'][o]]] = np.arange(len(idx))
        per[k] = dict(idx=idx, pos=pos, n=bank['n'])
    return union, per


def bill_bootstrap(pop, boot_reps=BOOT, b=PRIMARY):
    """Statement-clustered paired draws of pooled solved rows and pooled measured bill.

    One draw of the unique statements is shared by every bank (the two miniF2F banks share every
    name); a sampled statement contributes its row(s) to each bank that has it, the check budget
    scales with the replicate's own row count, and each policy's order is restricted to the drawn
    rows exactly as in 236's `bootstrap_pooled`."""
    union, per = name_maps(pop)
    U = len(union)
    rng = np.random.default_rng(ca.seed_int('check-price', U))
    draws_idx = rng.integers(0, U, (boot_reps, U))
    vals = {p: dict(solved=np.zeros(boot_reps), bill=np.zeros(boot_reps)) for p in POLICIES}
    for r in range(boot_reps):
        counts = np.bincount(draws_idx[r], minlength=U)
        for k, bank in pop.items():
            m = per[k]
            rows = np.repeat(np.arange(m['n']), counts[m['idx']])
            if not len(rows):
                raise SystemExit('bootstrap replicate has no rows in %s' % k)
            B = int(round(b * len(rows)))
            Yr, Cr = bank['Yp'][rows], bank['Cp'][rows]
            # RR averages the seeded row orders; S_len and RANK are one static order each (as in
            # the point estimate), recomputed on the drawn rows only.
            order_rr = np.argsort(m['pos'][:, m['idx'][rows]], axis=1, kind='stable')[:, :B]
            order_len = np.argsort(bank['prompt_chars'][rows], kind='stable')[:B]
            order_rank = ca.rank_score_order(bank['oof'][rows])[:B]
            vals['RR']['solved'][r] += float(Yr[order_rr, 0].sum(1).mean())
            vals['RR']['bill'][r] += float(Cr[order_rr, 0].sum(1).mean())
            vals['S_len']['solved'][r] += float(Yr[order_len, 0].sum())
            vals['S_len']['bill'][r] += float(Cr[order_len, 0].sum())
            vals['RANK']['solved'][r] += float(Yr[order_rank, 0].sum())
            vals['RANK']['bill'][r] += float(Cr[order_rank, 0].sum())
    return dict(replicates=boot_reps, unique_statements=U,
                seed_rule="sha256('check-price', n_unique)[:63]", values=vals)


def contrast(point, values, a, b, field):
    """Paired pooled contrast of one field from the statement-clustered draws."""
    d = values[a][field] - values[b][field]
    return dict(point=float(point), low95=float(np.percentile(d, 2.5)),
                high95=float(np.percentile(d, 97.5)), se=float(d.std(ddof=1)),
                draws_n=int(len(d)))


# ---------------------------------------------------------------- prices and gate

def prices(pop, checks):
    """Where the frozen check budget's bill goes, and the price of one check under each policy.

    One *order* is one replay; the RR policy is a family of 200 seeded orders, so the bill and the
    solved rows are summed across banks and averaged over orders (never summed over orders). The
    failed share is the pooled bill on checks that failed, and the per-check distribution equally
    weights every check of every order."""
    out = {}
    for p in POLICIES:
        bill = failed = solved = 0.0
        all_c = []
        for k, bank in pop.items():
            B = checks[k]
            sel = bank['orders'][p][:, :B]              # (R, B) rows checked in round 0
            c = bank['Cp'][sel, 0]                      # (R, B) measured CPU-s
            y = bank['Yp'][sel, 0]                      # (R, B) passes
            bill += float(c.sum(1).mean())
            failed += float(np.where(~y, c, 0.0).sum(1).mean())
            solved += float(y.sum(1).mean())
            all_c.append(c.ravel())
        c = np.concatenate(all_c)
        out[p] = dict(
            orders=1 if p != 'RR' else int(ORDERS), checks_per_order=int(sum(checks.values())),
            bill=bill, solved=solved,
            mean_cpu_s=float(c.mean()), median_cpu_s=float(np.median(c)),
            p90_cpu_s=float(np.percentile(c, 90)),
            zero_cost_share=float((c == 0).mean()),
            failed_share_of_bill=float(failed / bill) if bill else None,
            cpu_s_per_solved=float(bill / solved) if solved else None)
    return out


def gate(ref_236, ref_268, anchors):
    """236's and 268's recorded points, recomputed from this module's own replay.

    With every check priced at 1, the frozen check replay must match the records exactly before a
    CPU number is reported: a mismatch means the policies/orders/permutations drifted."""
    dev = anchors['dev']
    sealed = anchors['sealed']
    out = dict(
        dev=dict(point=dev, reference=ref_236, match=abs(dev - ref_236) < TOL),
        sealed={m: dict(point=sealed[m], reference=ref_268[m],
                        match=abs(sealed[m] - ref_268[m]) < TOL) for m in MODES},
        tolerance=TOL)
    bad = [k for k in ('dev',) if not out[k]['match']] + \
          [m for m in MODES if not out['sealed'][m]['match']]
    if bad:
        raise SystemExit('reproduction gate failed: %s' % bad)
    return out


def anchor_points(dev, sealed):
    """The recorded check-currency contrast, recomputed (priced at 1: solved rows only)."""
    at = {k: bank['anchor_checks'] for k, bank in dev.items()}
    dev_point = float(sum(at[k]['RANK'][bkey(PRIMARY)] - at[k]['RR'][bkey(PRIMARY)] for k in DEV_BANKS))
    sealed_point = {}
    for mode in MODES:
        vals = [sealed[(mode, k)]['anchor_checks'] for k in SEALED_BANKS]
        sealed_point[mode] = float(sum(v['RANK'][bkey(PRIMARY)] - v['RR'][bkey(PRIMARY)] for v in vals))
    return dict(dev=dev_point, sealed=sealed_point)


# ---------------------------------------------------------------- one population

def population(pop, label, prior_rr_bill=None):
    """The frozen readings of one population: dominance at b=0.5, its bootstrap, the frontier."""
    total_checks, checks = check_budget(pop)
    boot = bill_bootstrap(pop)
    solved = {p: bill_point(pop, p, checks)[0] for p in POLICIES}
    bill = {p: bill_point(pop, p, checks)[1] for p in POLICIES}
    contrasts = {}
    for a, b in (('RANK', 'RR'), ('S_len', 'RR'), ('RANK', 'S_len')):
        contrasts['%s-%s|solved' % (a, b)] = contrast(solved[a] - solved[b], boot['values'],
                                                      a, b, 'solved')
        contrasts['%s-%s|bill' % (a, b)] = contrast(bill[a] - bill[b], boot['values'], a, b, 'bill')
    rr_bill = bill['RR']
    front = {p: {str(f): frontier_point(pop, rr_bill, p, f) for f in FRONTIER} for p in POLICIES}
    out = dict(label=label, banks=list(pop), n=sum(bank['n'] for bank in pop.values()),
               budget_checks=total_checks, checks_per_bank=checks,
               untimed_rows=sum(bank['untimed'] for bank in pop.values()),
               bill=bill, solved=solved, contrasts=contrasts,
               prices=prices(pop, checks), frontier=front, frontier_budget_cpu_s=rr_bill,
               boot=dict(replicates=boot['replicates'], unique_statements=boot['unique_statements'],
                         seed_rule=boot['seed_rule'],
                         summaries={p: {k: dict(mean=float(v.mean()), sd=float(v.std(ddof=1)))
                                        for k, v in d.items()} for p, d in boot['values'].items()}))
    if prior_rr_bill is not None:
        out['rr_bill_reference'] = prior_rr_bill
    return out


# ---------------------------------------------------------------- the analysis

def run(out=None):
    started, cpu0 = time.monotonic(), time.process_time()
    result = dict(script='leansignal/analysis/check_price.py', mode='run', task='293',
                  split=dict(dev='valid', sealed='test'), policies=list(POLICIES),
                  budgets=list(BUDGETS), primary=PRIMARY, orders=ORDERS, boot=BOOT,
                  frontier=list(FRONTIER),
                  reading='post hoc and descriptive; the check-currency anchor reproduces 236/268 '
                          'exactly before any measured-CPU number is reported')
    dev = dev_contexts()
    sealed = sealed_contexts()
    anchors = anchor_points(dev, sealed)
    ref_236 = json.loads((REPO / REF_236 / 'analysis.json').read_text())['primary']['point']
    ref_268 = json.loads((REPO / REF_268 / 'analysis.json').read_text())
    ref_268 = {m: ref_268[m]['primary']['point'] for m in MODES}
    result['gate'] = gate(ref_236, ref_268, anchors)
    result['anchors'] = anchors
    result['dev'] = population(dev, 'development (valid) banks')
    result['sealed'] = {}
    for mode in MODES:
        pop = {k: sealed[(mode, k)] for k in SEALED_BANKS}
        result['sealed'][mode] = population(pop, 'sealed test banks, %s score' % mode)
    result['compute'] = dict(
        host=os.uname().nodename, wall_seconds=time.monotonic() - started,
        cpu_seconds=time.process_time() - cpu0,
        peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
        gpu_seconds=0, lean_processes=0, api_calls=0, gpu=False, lean=False,
        data='saved bank rows and pinned feature caches only')
    if out:
        Path(out).write_text(json.dumps(result, default=float, indent=1) + '\n')
    return result


# ---------------------------------------------------------------- self-test

def _toy():
    """A 4-theorem toy bank: RR order, a length order and prices that make cheap-first pay."""
    rng = np.random.default_rng(3)
    n, k = 4, 3
    Y = np.array([[1, 0, 0], [1, 0, 0], [1, 0, 0], [0, 0, 0]], bool)
    C = np.array([[5.0, 5.0, 5.0], [1.0, 1.0, 1.0], [1.0, 1.0, 1.0], [2.0, 2.0, 2.0]])
    names = ['t%d' % i for i in range(n)]
    orders = {'RR': np.stack([rng.permutation(n) for _ in range(5)]),
              'S_len': np.array([[2, 1, 3, 0]]), 'RANK': np.array([[2, 1, 0, 3]])}
    pop = {'toy': dict(name='toy', kind='dev', n=n, names=names, Yp=Y, Cp=C,
                       reached=np.ones_like(Y), untimed=0, c=ca.rr_checks_needed(Y),
                       s=Y.sum(1), oof=np.array([0.3, 0.4, 0.5, 0.1]),
                       prompt_chars=np.array([4.0, 2.0, 1.0, 3.0]), orders=orders,
                       anchor_checks={p: {'0.5': 0.0} for p in POLICIES})}
    return pop, Y, C


def self_test():
    pop, Y, C = _toy()
    total, checks = check_budget(pop, 0.5)
    assert total == 2 and checks == {'toy': 2}
    solved, bill = bill_point(pop, 'S_len', checks)
    # S_len checks rows 2 and 1 first; row 2 passes on its first attempt, row 1 too
    assert solved == 2.0, solved
    assert bill == 1.0 + 1.0, bill
    # RR averages over the seeded orders, so its bill lies between the cheapest and priciest pair
    rr_solved, rr_bill = bill_point(pop, 'RR', checks)
    assert 0.0 <= rr_solved <= 2.0 and 2.0 <= rr_bill <= 10.0, (rr_solved, rr_bill)
    # the sequence of the S_len order: checks are (2,0), (1,0) -> pass, then (3,0), (0,0), ...
    cum_cost, cum_pass = sequence(C, ca.rr_checks_needed(Y), np.array([2, 1, 3, 0]))
    assert len(cum_cost) == 1 + sum(min(int(c), k) for c, k in [(1, 3), (1, 3), (1, 3), (3, 3)])
    assert cum_cost[1] == 1.0 and cum_cost[2] == 2.0 and cum_pass[1] == 1 and cum_pass[2] == 2
    s, m = solved_at_cpu(C, ca.rr_checks_needed(Y), np.array([2, 1, 3, 0]), 2.0)
    assert (s, m) == (2.0, 2), (s, m)
    # a CPU budget between the two cheap passing checks affords only the first
    s, m = solved_at_cpu(C, ca.rr_checks_needed(Y), np.array([2, 1, 3, 0]), 1.5)
    assert (s, m) == (1.0, 1), (s, m)
    # bootstrap draws are paired across policies and have the recorded count
    boot = bill_bootstrap(pop, boot_reps=7)
    assert boot['values']['RR']['bill'].shape == (7,)
    assert np.all(boot['values']['S_len']['bill'] >= 0.0)
    assert np.all(boot['values']['RANK']['solved'] <= 2.0)
    d = contrast(0.0, boot['values'], 'S_len', 'RR', 'bill')
    assert d['draws_n'] == 7 and d['point'] == 0.0
    # prices: the failed-check share of the bill is measured on the same checks
    pr = prices(pop, checks)
    assert pr['S_len']['bill'] == 2.0 and pr['S_len']['solved'] == 2.0
    assert pr['S_len']['cpu_s_per_solved'] == 1.0
    assert pr['RR']['checks_per_order'] == 2
    # the frontier is monotone in the budget and never exceeds the solvable theorems
    f = {str(f): frontier_point(pop, 2.0, 'S_len', f) for f in FRONTIER}
    vals = [f[str(x)][0] for x in FRONTIER]
    assert vals == sorted(vals) and vals[0] <= 2.0 and vals[-1] == 2.0, vals
    print('check_price self-test passed')


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('--out')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    res = run(out=a.out)
    print(json.dumps(dict(gate=res['gate'],
                          dev={k: res['dev']['contrasts'][k] for k in res['dev']['contrasts']},
                          sealed={m: {k: res['sealed'][m]['contrasts'][k]
                                      for k in res['sealed'][m]['contrasts']} for m in MODES},
                          compute=res['compute']), default=float)[:4000])
    return 0


if __name__ == '__main__':
    sys.exit(main())
