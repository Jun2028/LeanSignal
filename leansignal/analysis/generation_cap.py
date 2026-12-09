#!/usr/bin/env python3
"""Generation cap: how much of the token-currency ranking gain survives a 4,096-token cap?

Experiment 271 (record 271), a sensitivity for 265. 265 shows that at half an attempt per theorem
the out-of-fold prompt-score ordering pays +157.1 theorems under a generated-token budget against
+71.4 under a uniform check budget, and that the excess is a cost channel: the score's top half
generates ~4x shorter attempts, so the same tokens buy 456 checks against RR's 316. But 265 charges
each attempt its saved, uncapped length. A deployment that caps generation at `c` tokens would
truncate the long failed attempts, compress cost heterogeneity, and shrink that channel.

For each cap `c` this experiment re-prices and re-labels every saved attempt:
  - an attempt passes iff it passed and its saved length is <= c (a proof that needed more than `c`
    tokens is truncated and fails);
  - it costs min(length, c) + 0.3 * prompt_tokens.
The prompt score is **refitted out of fold on the capped pass counts**, because a deployment under a
cap would train on capped data. `c = inf` is 265's currency and must reproduce its +157.1 exactly.

Policies: RR (200 seeded orders), RANK (refitted score order), S_len (prompt length), CHEAP
(clairvoyant capped cost order), ORACLE (capped pass count). Budget `B = b*n*mean(capped cost)`;
primary `c = 4096`, `b = 0.5`.

Commands:
  --self-test                       synthetic checks
  check-inputs --out F              pins the shared inputs (delegates to 265's verifier)
  run --out F                       the analysis on the real labels

Only the valid split is accepted. CPU only, cached features only: no GPU, no Lean, no generation.
"""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time

for _var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '2')

import numpy as np  # noqa: E402

from leansignal.analysis import allocation as alloc  # noqa: E402
from leansignal.analysis import allocation_currency as ac  # noqa: E402
from leansignal.analysis import check_allocation as ca  # noqa: E402

BASE = ac.BASE
BANKS = ac.BANKS
POOL = ac.POOL
BUDGETS = ac.BUDGETS
PRIMARY = ac.PRIMARY
ORDERS = ac.ORDERS
BOOT = ac.BOOT
MDE_Z = ac.MDE_Z
PREFIX_CHARGE = ac.PREFIX_CHARGE
CAPS = (None, 8192, 4096, 2048)      # None = uncapped, 265's currency
PRIMARY_CAP = 4096
POLICIES = ('RR', 'RANK', 'S_len', 'CHEAP', 'ORACLE')
ORDERED = ('RANK', 'S_len', 'CHEAP', 'ORACLE')
UNCAPPED_DELTA_265 = 157.125          # 265 pooled RANK - RR at b = 0.5, the exact gate
DEFAULT_CACHE = ac.DEFAULT_CACHE


def cap_key(cap):
    return 'inf' if cap is None else str(int(cap))


def bkey(b):
    return ca.bkey(b)


def order_on(values):
    return np.argsort(np.asarray(values, float), kind='stable')


def capped_labels(costs, cap):
    """(pass mask, attempt cost) under a hard generation cap: an attempt over the cap fails."""
    L, P = costs['L'], costs['P']
    if cap is None:
        return None, L + PREFIX_CHARGE * P
    return L <= cap, np.minimum(L, cap) + PREFIX_CHARGE * P


def prepare(name, base=BASE, cache=None):
    return ac.prepare(name, base=base, cache=cache)


def context(prep, cap, attempt_k=0):
    """Capped labels/costs and every policy's theorem order, with the score refitted on the cap."""
    data, n, name = prep['data'], prep['n'], prep['name']
    perms = [ca.attempt_permutation(name, t, attempt_k) for t in data['names']]
    Yp_unc = np.stack([data['Y'][i][perms[i]] for i in range(n)])
    costs = prep['costs']
    Lp = np.stack([costs['L'][i][perms[i]] for i in range(n)])
    Pp = np.stack([costs['P'][i][perms[i]] for i in range(n)])
    keep, Cp = capped_labels(dict(L=Lp, P=Pp), cap)
    Yp = Yp_unc if keep is None else (Yp_unc & keep)
    s_cap = Yp.sum(1)
    if cap is None:
        score = prep['oof']
    else:
        score, _, _ = ca.stage1_crossfit(prep['feats']['prompt'].astype(float), s_cap / POOL,
                                        data['names'])
    mean_cost = Cp.mean(1)
    prompt_chars = np.asarray(data['prompt_chars'], float)
    return dict(name=name, n=n, names=list(data['names']), Yp=Yp, Cp=Cp, cost=Cp, score=score,
                prompt_chars=prompt_chars, mean_cost=mean_cost, s=s_cap,
                orders=dict(RANK=ca.rank_score_order(score), S_len=order_on(prompt_chars),
                            CHEAP=order_on(mean_cost), ORACLE=ca.rank_score_order(s_cap.astype(float))))


def orders_for(ctx, rows):
    return dict(RANK=ca.rank_score_order(ctx['score'][rows]),
                S_len=order_on(ctx['prompt_chars'][rows]),
                CHEAP=order_on(ctx['mean_cost'][rows]),
                ORACLE=ca.rank_score_order(ctx['s'][rows].astype(float)))


def curve(ctx, budgets=BUDGETS):
    th = ca.theorem_orders(ctx['name'], ctx['n'], ORDERS)
    out = {}
    for b in budgets:
        B = ac.spend_budget(ctx['n'], ctx['cost'], b)
        rr = [ac.replay(ctx['Cp'], ctx['Yp'], th[o], B) for o in range(len(th))]

        def row(res):
            return dict(solved=res[0], checks=res[1], unused=float(max(0.0, 1 - res[2] / B)))

        entry = dict(budget=B, RR=dict(solved=float(np.mean([x[0] for x in rr])),
                                       sd=float(np.std([x[0] for x in rr])),
                                       checks=float(np.mean([x[1] for x in rr])),
                                       unused=float(np.mean([max(0.0, 1 - x[2] / B) for x in rr]))))
        for p in ORDERED:
            entry[p] = row(ac.replay(ctx['Cp'], ctx['Yp'], ctx['orders'][p], B))
        out[bkey(b)] = entry
    return out


def bootstrap(preps, banks, cap, budget=PRIMARY, reps=BOOT, orders_used=20):
    """Statement-clustered paired bootstrap for the capped primary (one shared statement draw)."""
    contexts = {b: context(preps[b], cap) for b in banks}
    union, seen = [], set()
    for b in banks:
        for nm in contexts[b]['names']:
            if nm not in seen:
                union.append(nm); seen.add(nm)
    uidx = {nm: i for i, nm in enumerate(union)}
    U = len(union)
    draws = np.random.default_rng(ca.seed_int('capboot', cap_key(cap), U)).integers(0, U, (reps, U))
    vals = {p: np.zeros(reps) for p in POLICIES}
    orders = {b: ca.theorem_orders(contexts[b]['name'], contexts[b]['n'], orders_used) for b in banks}
    idx = {b: np.array([uidx[nm] for nm in contexts[b]['names']], int) for b in banks}
    pos = {}
    for b in banks:
        p = np.full((orders_used, U), -1, int)
        for o in range(orders_used):
            p[o, idx[b][orders[b][o]]] = np.arange(contexts[b]['n'])
        pos[b] = p
    for r in range(reps):
        counts = np.bincount(draws[r], minlength=U)
        for b in banks:
            rows = np.repeat(np.arange(contexts[b]['n']), counts[idx[b]])
            if not len(rows):
                raise SystemExit('bootstrap replicate has no rows in %s' % b)
            ctx = contexts[b]
            cp, Yp = ctx['Cp'][rows], ctx['Yp'][rows]
            pred = orders_for(ctx, rows)
            order_rows = [np.argsort(pos[b][o][idx[b][rows]], kind='stable') for o in range(orders_used)]
            B = float(budget) * len(rows) * float(ctx['cost'].mean())
            for p in POLICIES:
                if p == 'RR':
                    v = float(np.mean([ac.replay(cp, Yp, o, B)[0] for o in order_rows]))
                else:
                    v = float(ac.replay(cp, Yp, pred[p], B)[0])
                vals[p][r] += v
    return dict(replicates=reps, unique_statements=U, vals=vals, seed_rule="sha256('capboot', cap, n)[:63]")


def contrast(vals, a, b, point):
    d = vals[a] - vals[b]
    lo, hi = np.percentile(d, 2.5), np.percentile(d, 97.5)
    se = float(d.std(ddof=1))
    return dict(point=float(point), low95=float(lo), high95=float(hi),
                low95_centered=float(2 * point - hi), high95_centered=float(2 * point - lo),
                bootstrap_mean=float(d.mean()), se=se, mde=MDE_Z * se)


def run_analysis(banks, base=BASE, cache=None, reps=BOOT, out=None):
    started, cpu0 = time.monotonic(), time.process_time()
    preps = {b: prepare(b, base=base, cache=cache) for b in banks}
    circuits = {b: {cap_key(c): curve(context(preps[b], c)) for c in CAPS} for b in banks}
    result = dict(script='leansignal/analysis/generation_cap.py', mode='run', split='valid',
                  caps=[cap_key(c) for c in CAPS], primary_cap=cap_key(PRIMARY_CAP), budgets=list(BUDGETS),
                  primary=PRIMARY, policies=list(POLICIES), bootstrap_reps=reps,
                  uncapped_gate_265=UNCAPPED_DELTA_265)
    result['banks'] = circuits
    result['pooled'] = {c: {bkey(b): {p: float(sum(circuits[n][c][bkey(b)][p]['solved'] for n in banks))
                                     for p in POLICIES} for b in BUDGETS} for c in result['caps']}
    result['pooled_checks'] = {c: {bkey(b): float(sum(circuits[n][c][bkey(b)]['RR']['checks'] for n in banks))
                                   for b in BUDGETS} for c in result['caps']}
    # the cap curve at the primary: solved and RANK - RR per cap
    result['cap_curve'] = {c: dict(rank_minus_rr=float(result['pooled'][c][bkey(PRIMARY)]['RANK'] -
                                                      result['pooled'][c][bkey(PRIMARY)]['RR']),
                                   rr=float(result['pooled'][c][bkey(PRIMARY)]['RR']),
                                   rank=float(result['pooled'][c][bkey(PRIMARY)]['RANK']),
                                   s_len_minus_rr=float(result['pooled'][c][bkey(PRIMARY)]['S_len'] -
                                                        result['pooled'][c][bkey(PRIMARY)]['RR']),
                                   checks_rr=float(result['pooled_checks'][c][bkey(PRIMARY)]))
                             for c in result['caps']}
    # exact gate: the uncapped arm must reproduce 265's pooled primary
    got = result['cap_curve']['inf']['rank_minus_rr']
    if abs(got - UNCAPPED_DELTA_265) > 1e-6:
        raise SystemExit('uncapped RANK-RR is %r, not 265 value %r' % (got, UNCAPPED_DELTA_265))
    result['uncapped_gate'] = dict(got=float(got), expected=UNCAPPED_DELTA_265, tolerance=1e-6)
    # bootstrap the capped primary and the ordering controls
    boot = bootstrap(preps, banks, PRIMARY_CAP, reps=reps)
    kb = bkey(PRIMARY)
    result['primary_contrasts'] = {}
    for p in ('RANK', 'S_len', 'CHEAP'):
        point = float(result['pooled'][cap_key(PRIMARY_CAP)][kb][p] -
                      result['pooled'][cap_key(PRIMARY_CAP)][kb]['RR'])
        result['primary_contrasts']['%s_minus_RR' % p] = contrast(boot['vals'], p, 'RR', point)
    point = float(result['pooled'][cap_key(PRIMARY_CAP)][kb]['RANK'] -
                  result['pooled'][cap_key(PRIMARY_CAP)][kb]['S_len'])
    result['primary_contrasts']['RANK_minus_S_len'] = contrast(boot['vals'], 'RANK', 'S_len', point)
    point = float(result['pooled'][cap_key(PRIMARY_CAP)][kb]['RANK'] -
                  result['pooled'][cap_key(PRIMARY_CAP)][kb]['CHEAP'])
    result['primary_contrasts']['RANK_minus_CHEAP'] = contrast(boot['vals'], 'RANK', 'CHEAP', point)
    result['bootstrap'] = dict(replicates=boot['replicates'], unique_statements=boot['unique_statements'],
                               seed_rule=boot['seed_rule'], cap=cap_key(PRIMARY_CAP))
    # what the cap does to the pass counts and to cost heterogeneity
    result['diagnostics'] = {}
    for nb in banks:
        ctx = context(preps[nb], PRIMARY_CAP)
        unc = context(preps[nb], None)
        result['diagnostics'][nb] = dict(
            solvable_uncapped=int((unc['s'] > 0).sum()), solvable_capped=int((ctx['s'] > 0).sum()),
            mean_cost_uncapped=float(unc['cost'].mean()), mean_cost_capped=float(ctx['cost'].mean()),
            cost_sd_uncapped=float(unc['cost'].mean(1).std()),
            cost_sd_capped=float(ctx['cost'].mean(1).std()),
            spearman_score_mean_cost=alloc.spearman(ctx['score'], ctx['cost'].mean(1)),
            spearman_cost_pass=alloc.spearman(ctx['cost'].mean(1), ctx['s']))
    result['decision'] = dict(
        rule='report the fraction of 265\'s +157.1 that survives the standard 4096-token cap at '
             'b = 0.5, and whether RANK still beats the difficulty-blind length order under the cap',
        uncapped=result['cap_curve']['inf']['rank_minus_rr'],
        capped_4096=result['cap_curve']['4096']['rank_minus_rr'],
        surviving_fraction=float(result['cap_curve']['4096']['rank_minus_rr'] /
                                 result['cap_curve']['inf']['rank_minus_rr']),
        capped_4096_checks=result['cap_curve']['4096']['checks_rr'])
    result['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                             cpu_seconds=time.process_time() - cpu0,
                             peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                             gpu_seconds=0, api_calls=0, lean_processes=0, gpu=False, lean=False)
    if out:
        Path(out).write_text(json.dumps(_strip(result), default=float) + '\n')
    return result


def _strip(obj):
    if isinstance(obj, dict):
        return {k: _strip(v) for k, v in obj.items() if k not in ('vals',)}
    if isinstance(obj, list):
        return [_strip(x) for x in obj]
    return obj


def self_test():
    """Cap arithmetic: a pass over the cap fails; the cost is the capped length plus the prefix."""
    L = np.array([[10.0, 5000.0], [4096.0, 0.0]])
    P = np.array([[100.0, 100.0], [100.0, 100.0]])
    keep, cost = capped_labels(dict(L=L, P=P), 4096)
    assert keep.tolist() == [[True, False], [True, True]]
    assert cost[0, 1] == 4096.0 + 30.0
    assert cost[1, 0] == 4096.0 + 30.0
    keep_unc, cost = capped_labels(dict(L=L, P=P), None)
    assert keep_unc is None and cost[0, 1] == 5000.0 + 30.0
    keep_4096, _ = capped_labels(dict(L=L, P=P), 4096)
    Y = np.array([[True, True], [True, False]])
    assert (Y & keep_4096).sum() == 2
    assert (Y & keep_4096).tolist() == [[True, False], [True, False]]
    # a pass at exactly the cap is kept; one token over fails
    keep, _ = capped_labels(dict(L=np.array([[4096.0, 4097.0]]), P=np.zeros((1, 2))), 4096)
    assert keep.tolist() == [[True, False]]
    # the budget is b attempts per theorem at the mean capped price
    assert ac.spend_budget(10, np.full((10, 3), 7.0), 0.5) == 0.5 * 10 * 7.0
    print('generation_cap self-test: OK')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('command', nargs='?', choices=('check-inputs', 'run'))
    ap.add_argument('--base', type=Path, default=BASE)
    ap.add_argument('--cache', type=Path, help='hash-keyed npz accelerator outside Git')
    ap.add_argument('--out', type=Path)
    ap.add_argument('--banks', default=','.join(BANKS))
    ap.add_argument('--boot', type=int, default=BOOT)
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return 0
    if not (a.command and a.out):
        ap.error('a command and --out are required')
    banks = [b for b in a.banks.split(',') if b]
    unknown = [b for b in banks if b not in BANKS]
    if unknown:
        raise SystemExit('unknown bank %s' % unknown)
    if a.command == 'check-inputs':
        ac.check_inputs(banks, base=a.base, cache=a.cache, out=a.out)
    else:
        run_analysis(banks, base=a.base, cache=a.cache, reps=a.boot, out=a.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
