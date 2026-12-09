#!/usr/bin/env python3
"""Allocation currency: is the theorem-level ranking gain a currency effect or a scarcity effect?

Experiment 265 (record 265). 236 (merged `5ee3de7`) shows that round-robin over the out-of-fold
prompt-score order solves +71.4 more theorems than verifier-only round-robin when half the bank can
be checked once (76% of the oracle's headroom), and reads it as "the currency was the confound, not
the signal" against 045's token-budget kill. That reading was never tested. 045 spent 20-30% of
the all-16 *token* budget (~3.2-4.8 attempts/theorem), where the oracle headroom was only ~12
theorems; 236's own `b = 2` and `b = 4` rows are +0.9 and +0.6 against +20.9 and +6.6 of headroom.
So the gap between 045 and 236 may be the **budget fraction** (scarcity), not the unit of the
budget. This experiment holds the policy and `b` fixed and varies only the price of an attempt.

  RR       verifier-only round-robin over a seeded theorem order (the exchangeable baseline)
  RANK     round-robin over the out-of-fold prompt-score order: 236's policy, unchanged
  S_len    round-robin over prompt length (the statement-only, difficulty-blind cheap-first order)
  CHEAP    round-robin over the realised mean generated tokens (a clairvoyant cheap-first bound)
  ORACLE   round-robin over the true pass-count order (labels only, an upper bound)

One attempt costs:
  token    output_tokens + 0.3 * prompt_tokens                 B = b * n * mean(cost)
  rate r   output_tokens + 0.3 * prompt_tokens + r * cpu_s      B = b * n * mean(cost)
  check    1                                                   B = b * n

`r` is generated tokens per Lean CPU-second, the exchange rate of Q (240). `r = 0` is the token
currency, `r -> inf` the CPU-time currency, and `check` the uniform price of 236. Every currency
uses the same budget fraction `b`, the same per-theorem attempt permutation and the same seeded
theorem orders, so `RANK - RR` at one `b` differs only by the price of an attempt. At `b >= 1`
every theorem receives one attempt per round under both policies, so those rows are structural
controls, not evidence.

The primary (`b = 0.5`) is RANK - RR under the token currency, with its theorem-clustered interval,
its 40-shuffle score placebo and a 40-shuffle **cost** placebo. Because the score also predicts
generated length, three controls decide whether the token-currency excess is the signal or just
cheap-first: `S_len` (observable length order), `CHEAP` (clairvoyant realised-cost order) and a
predicted-cost budget that charges every attempt the out-of-fold cost predicted from observables
instead of its realised length.

Amendment 1 (2026-11-24, after the frozen run and an independent critic review): adds `S_len`,
`CHEAP`, the predicted-cost sensitivity, the centred bootstrap interval, the exact 236
reproduction gate, the pooled decomposition and the fresh label verification. The frozen run's
numbers are unchanged and kept in `analysis-frozen.json`; the amendment is exploratory.

Commands:
  --self-test                       synthetic checks, no bank and no feature file
  check-inputs --out F              every input exists and is pinned by a manifest digest
  headroom --out F                  labels only, budget arithmetic (allowed before the freeze)
  run --out F                       the analysis on the real labels

Only the valid split is accepted; the test split is never read. CPU only, cached features only: no
GPU, no Lean, no generation, no API.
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
from leansignal.analysis import early_abort as ea  # noqa: E402
from leansignal.analysis import check_allocation as ca  # noqa: E402

BASE = ca.BASE
BANKS = ca.BANKS
POOL = ca.POOL
BUDGETS = ca.BUDGETS
PRIMARY = ca.PRIMARY
ORDERS = ca.ORDERS
BOOT = ca.BOOT
CONTROLS = ca.CONTROL_SHUFFLES
PERMUTATIONS = ca.ATTEMPT_PERMUTATIONS
MIN_GAIN = ca.MIN_GAIN
MDE_Z = ca.MDE_Z
PREFIX_CHARGE = 0.3
# Generated tokens per Lean CPU-second. 750 is the Q (240) measured boundary (723-761); the grid
# spans the token currency (0) to a CPU-dominated price (3000). `check` is the uniform price of 236.
RATES = (0.0, 30.0, 100.0, 300.0, 750.0, 1500.0, 3000.0)
CHECK = 'check'
CURRENCIES = tuple(ca.bkey(r) for r in RATES) + (CHECK,)
# The bootstrap only needs the primary budgets: b = 0.25 and 0.5 are where the allocation matters.
BOOT_BUDGETS = (0.25, 0.5)
BOOT_CURRENCIES = ('0', '300', '750', '3000', CHECK)
POLICIES = ('RR', 'RANK', 'S_len', 'CHEAP', 'ORACLE')
ORDERED = ('RANK', 'S_len', 'CHEAP', 'ORACLE')
PREDICT_FOLDS = 5
# The 236 pooled primary at b = 0.5: the shared pipeline must reproduce this point exactly.
CHECK_DELTA_236 = 71.42
DEFAULT_CACHE = 'work/ls265/cache'


def bkey(b):
    return ca.bkey(b)


def rate_of(currency):
    return None if currency == CHECK else float(currency)


# ---------------------------------------------------------------- inputs

def load_costs(data, base=BASE):
    """Per-attempt output tokens, prompt tokens and Lean CPU seconds, in the label loader's order.

    The labels (Y) come from the hash-keyed `load_bank_data` cache; the costs are read from the
    bank's own `gen/` and `verify/` rows by the same loader, and the theorem order is asserted to
    agree so a row cannot be paired with another theorem's cost."""
    theorem_rows, report = ea.load_bank(Path(base) / data['cfg']['run'], 'valid', POOL)
    names = [t.name for t in theorem_rows]
    if names != list(data['names']):
        raise SystemExit('cost loader and label loader disagree on the theorem order')
    L = np.array([[s.length for s in t.samples] for t in theorem_rows], float)
    P = np.array([[s.prompt_tokens for s in t.samples] for t in theorem_rows], float)
    C = np.array([[s.verify_cpu for s in t.samples] for t in theorem_rows], float)
    if not (L.shape == P.shape == C.shape == data['Y'].shape):
        raise SystemExit('cost shape differs from the label shape')
    return dict(L=L, P=P, C=C, report=report)


def attempt_costs(costs, currency):
    """One attempt's price in the currency: tokens, a token + CPU composite, or one uniform check."""
    if currency == CHECK:
        return np.ones_like(costs['L'])
    return costs['L'] + PREFIX_CHARGE * costs['P'] + rate_of(currency) * costs['C']


def spend_budget(n, cost, b):
    """`b` attempts per theorem at the bank's mean attempt price (or `b * n` uniform checks)."""
    return float(b) * n * float(cost.mean())


# ---------------------------------------------------------------- replay

def replay(cost_p, Yp, order, budget, skip=False):
    """Round-robin over `order`, one attempt per unsolved theorem per round.

    A theorem stops at its first pass. When the next attempt cannot be afforded the policy stops
    (`skip=False`, the frozen rule: the budget is a hard cap and no policy reorders around an
    unaffordable attempt) or passes over that theorem to the next one (`skip=True`, a sensitivity
    that spends the budget on any affordable attempt; a round that can afford nothing ends it).
    Returns (solved, checks, spent)."""
    n, k = cost_p.shape
    solved = np.zeros(n, bool)
    spent = 0.0
    checks = 0
    for j in range(k):
        progress = False
        for t in order:
            if solved[t]:
                continue
            c = cost_p[t, j]
            if spent + c > budget:
                if skip:
                    continue
                return int(solved.sum()), checks, spent
            spent += c
            checks += 1
            progress = True
            if Yp[t, j]:
                solved[t] = True
        if skip and not progress:
            break
    return int(solved.sum()), checks, spent


def order_on(values):
    """Ascending stable order of a per-theorem value (the static policies' order)."""
    return np.argsort(np.asarray(values, float), kind='stable')


def context(prep, currency, shuffle=None, attempt_k=0):
    """The permuted labels/costs and every policy's theorem order for one bank and currency."""
    data, n, name = prep['data'], prep['n'], prep['name']
    perms = [ca.attempt_permutation(name, t, attempt_k) for t in data['names']]
    Yp = np.stack([data['Y'][i][perms[i]] for i in range(n)])
    cost = attempt_costs(prep['costs'], currency)
    Cp = np.stack([cost[i][perms[i]] for i in range(n)])
    oof = prep['oof']
    if shuffle is not None:
        perm = np.random.default_rng(ca.seed_int('currency-null', name, shuffle)).permutation(n)
        oof = oof[perm]
    prompt_chars = np.asarray(data['prompt_chars'], float)
    mean_tokens = prep['costs']['L'].mean(1)
    s = prep['s']
    return dict(name=name, n=n, names=list(data['names']), Yp=Yp, Cp=Cp, cost=cost, s=s,
                score=oof, prompt_chars=prompt_chars, mean_tokens=mean_tokens,
                orders=dict(RANK=ca.rank_score_order(oof), S_len=order_on(prompt_chars),
                            CHEAP=order_on(mean_tokens), ORACLE=ca.rank_score_order(s.astype(float))))


def orders_for(ctx, rows):
    """The static policies' orders over a resampled row set (for the bootstrap)."""
    return dict(RANK=ca.rank_score_order(ctx['score'][rows]),
                S_len=order_on(ctx['prompt_chars'][rows]),
                CHEAP=order_on(ctx['mean_tokens'][rows]),
                ORACLE=ca.rank_score_order(ctx['s'][rows].astype(float)))


def curve(ctx, currency, budgets=BUDGETS, orders=None):
    """RR (averaged over the seeded orders) and every static policy at every budget."""
    orders = ca.theorem_orders(ctx['name'], ctx['n'], ORDERS) if orders is None else orders
    out = {}
    for b in budgets:
        B = spend_budget(ctx['n'], ctx['cost'], b)
        rr = [replay(ctx['Cp'], ctx['Yp'], orders[o], B) for o in range(len(orders))]

        def row(res):
            return dict(solved=res[0], checks=res[1], spent=res[2],
                        unused=float(max(0.0, 1 - res[2] / B)))

        entry = dict(budget=B, RR=dict(solved=float(np.mean([x[0] for x in rr])),
                                       sd=float(np.std([x[0] for x in rr])),
                                       checks=float(np.mean([x[1] for x in rr])),
                                       unused=float(np.mean([max(0.0, 1 - x[2] / B) for x in rr]))))
        for p in ORDERED:
            entry[p] = row(replay(ctx['Cp'], ctx['Yp'], ctx['orders'][p], B))
        out[bkey(b)] = entry
    return out


# ---------------------------------------------------------------- predicted cost

def ridge(x, y, lam=1.0):
    """Closed-form L2 regression with an unpenalised intercept (column 0 is ones)."""
    d = x.shape[1]
    pen = np.full(d, lam)
    pen[0] = 0.0
    return np.linalg.solve(x.T @ x + np.diag(pen), x.T @ y)


def predicted_mean_tokens(prep):
    """Out-of-fold prediction of a theorem's mean generated tokens from ex-ante observables.

    Features are the intercept, log prompt length and the out-of-fold prompt score — everything a
    deployment has before generating. The target is log(mean output tokens + 1). Folds are 236's
    theorem folds, so a theorem's own length never enters its prediction."""
    data, n = prep['data'], prep['n']
    x = np.column_stack([np.ones(n), np.log(np.asarray(data['prompt_chars'], float) + 1.0), prep['oof']])
    y = np.log(prep['costs']['L'].mean(1) + 1.0)
    folds = prep['folds']
    pred = np.full(n, np.nan)
    for f in range(PREDICT_FOLDS):
        tr = folds != f
        pred[folds == f] = x[folds == f] @ ridge(x[tr], y[tr])
    if not np.isfinite(pred).all():
        raise SystemExit('predicted-cost fit left a theorem without a prediction')
    return np.exp(pred)


# ---------------------------------------------------------------- pooled bootstrap

def name_map(contexts, banks):
    """Union of statement names and each bank's row -> union index and order-position matrix."""
    union, seen = [], set()
    for b in banks:
        for nm in contexts[b]['names']:
            if nm not in seen:
                union.append(nm)
                seen.add(nm)
    uidx = {nm: i for i, nm in enumerate(union)}
    per = {}
    for b in banks:
        ctx = contexts[b]
        idx = np.array([uidx[nm] for nm in ctx['names']], int)
        orders = ca.theorem_orders(ctx['name'], ctx['n'], ORDERS)
        pos = np.full((len(orders), len(union)), -1, int)
        for o in range(len(orders)):
            pos[o, idx[orders[o]]] = np.arange(ctx['n'])
        per[b] = dict(idx=idx, pos=pos, n=ctx['n'])
    return union, per


def bootstrap_pooled(preps, banks, boot_reps=BOOT, currencies=BOOT_CURRENCIES, budgets=BOOT_BUDGETS,
                     orders_used=20):
    """Statement-clustered paired bootstrap for every (currency, budget) contrast.

    One draw of the unique statements is shared by every bank, because the two miniF2F banks share
    every statement name. A bank replays at its own budget fraction, which scales with the
    replicate's row count (the estimand is price per theorem, not a fixed total); the mean attempt
    price that defines the budget is the bank's full-bank mean, so the replicate does not re-price
    the currency. RR is the average over `orders_used` seeded orders; RANK uses its score order."""
    started = time.monotonic()
    contexts = {b: context(preps[b], currencies[0]) for b in banks}
    union, per = name_map(contexts, banks)
    U = len(union)
    draws_idx = np.random.default_rng(ca.seed_int('currency-boot', U)).integers(0, U, (boot_reps, U))
    vals = {c: {bkey(b): {p: np.zeros(boot_reps) for p in POLICIES} for b in budgets} for c in currencies}
    orders = {b: ca.theorem_orders(contexts[b]['name'], per[b]['n'], orders_used) for b in banks}
    Yp_all = {b: contexts[b]['Yp'] for b in banks}
    cost_by_cur = {c: {b: attempt_costs(preps[b]['costs'], c) for b in banks} for c in currencies}
    for r in range(boot_reps):
        counts = np.bincount(draws_idx[r], minlength=U)
        for b in banks:
            m = per[b]
            rows = np.repeat(np.arange(m['n']), counts[m['idx']])
            if not len(rows):
                raise SystemExit('bootstrap replicate has no rows in %s' % b)
            order_rows = [np.argsort(m['pos'][o][m['idx'][rows]], kind='stable') for o in range(orders_used)]
            Yp = Yp_all[b][rows]
            pol = orders_for(contexts[b], rows)
            for c in currencies:
                cp = cost_by_cur[c][b][rows]
                mean_price = float(cost_by_cur[c][b].mean())
                for bb in budgets:
                    B = float(bb) * len(rows) * mean_price
                    for p in POLICIES:
                        if p == 'RR':
                            v = float(np.mean([replay(cp, Yp, o, B)[0] for o in order_rows]))
                        else:
                            v = float(replay(cp, Yp, pol[p], B)[0])
                        vals[c][bkey(bb)][p][r] += v
    return dict(replicates=boot_reps, unique_statements=U, seed_rule="sha256('currency-boot', n_unique)[:63]",
                currencies=list(currencies), budgets=[bkey(b) for b in budgets],
                orders_used=orders_used, seconds=time.monotonic() - started, vals=vals)


def contrast(draws_a, draws_b, point):
    """Paired contrast with the percentile interval and a basic-bootstrap interval centred on the
    reported point (the replicate RR uses 20 orders, the point 200, so the two need not coincide)."""
    d = draws_a - draws_b
    lo, hi = np.percentile(d, 2.5), np.percentile(d, 97.5)
    se = float(d.std(ddof=1))
    return dict(point=float(point), low95=float(lo), high95=float(hi),
                low95_centered=float(2 * point - hi), high95_centered=float(2 * point - lo),
                bootstrap_mean=float(d.mean()), se=se, mde=MDE_Z * se)


# ---------------------------------------------------------------- placebos

def score_placebo(preps, banks, currency, budget, controls=CONTROLS):
    """Shuffle the prompt score across theorems: the RANK order becomes random in expectation."""
    real_delta = 0.0
    for nb in banks:
        row = curve(context(preps[nb], currency), currency, [budget])[bkey(budget)]
        real_delta += row['RANK']['solved'] - row['RR']['solved']
    out = []
    for k in range(controls):
        d = 0.0
        for nb in banks:
            ctx = context(preps[nb], currency, shuffle=k)
            row = curve(ctx, currency, [budget])[bkey(budget)]
            d += row['RANK']['solved'] - row['RR']['solved']
        out.append(float(d))
    arr = np.array(out)
    return dict(controls=controls, seed_rule="sha256('currency-null', bank, k)[:63]",
                real_point=real_delta, shuffled=[float(x) for x in arr],
                mean=float(arr.mean()), sd=float(arr.std(ddof=1)), low=float(arr.min()),
                high=float(arr.max()), p=(1 + int((arr >= real_delta).sum())) / (1 + len(arr)))


def cost_placebo(preps, banks, currency, b, controls=CONTROLS):
    """Permute the cost matrix's theorem rows: the score can no longer select cheaper attempts.

    The cost multiset and the attempt count are unchanged; only the association between a
    theorem's score and its attempts' prices is broken. It is a permutation null for the score-cost
    association, not a length-only policy (that is `S_len` and `CHEAP`)."""
    real = 0.0
    base_rows = {}
    for b_ in banks:
        ctx = context(preps[b_], currency)
        base_rows[b_] = ctx
        real += curve(ctx, currency, [b])[bkey(b)]['RANK']['solved'] - \
            curve(ctx, currency, [b])[bkey(b)]['RR']['solved']
    out = []
    for k in range(controls):
        d = 0.0
        for b_ in banks:
            ctx = base_rows[b_]
            rng = np.random.default_rng(ca.seed_int('currency-cost', ctx['name'], k))
            perm = rng.permutation(ctx['n'])
            cp = ctx['Cp'][perm]
            B = spend_budget(ctx['n'], ctx['cost'], b)
            orders = ca.theorem_orders(ctx['name'], ctx['n'], 20)
            rr = float(np.mean([replay(cp, ctx['Yp'], o, B)[0] for o in orders]))
            rk = float(replay(cp, ctx['Yp'], ctx['orders']['RANK'], B)[0])
            d += rk - rr
        out.append(float(d))
    arr = np.array(out)
    return dict(controls=controls, seed_rule="sha256('currency-cost', bank, k)[:63]",
                real_point=float(real), shuffled=[float(x) for x in arr], mean=float(arr.mean()),
                sd=float(arr.std(ddof=1)), low=float(arr.min()), high=float(arr.max()))


def attempt_sensitivity(preps, banks, currencies, b, permutations=PERMUTATIONS):
    """RANK - RR at the primary under other within-theorem attempt permutations."""
    out = {c: [] for c in currencies}
    for k in range(permutations):
        for c in currencies:
            d = 0.0
            for b_ in banks:
                row = curve(context(preps[b_], c, attempt_k=k), c, [b])[bkey(b)]
                d += row['RANK']['solved'] - row['RR']['solved']
            out[c].append(float(d))
    return {c: dict(points=v, mean=float(np.mean(v)), sd=float(np.std(v, ddof=1)),
                    low=float(np.min(v)), high=float(np.max(v)),
                    share_positive=float(np.mean(np.array(v) > 0))) for c, v in out.items()}


def predicted_cost_budget(preps, banks, b, orders=ORDERS):
    """Charge each attempt the out-of-fold cost predicted from ex-ante observables, not its length.

    A deployment cannot know an attempt's realised length before generating it; this sensitivity
    removes that clairvoyance by pricing every attempt of a theorem at its predicted mean cost
    (intercept + log prompt length + out-of-fold prompt score). It brackets the token-currency
    result between the realised-length replay and the uniform check price."""
    out = {}
    for nb in banks:
        prep = preps[nb]
        ctx = context(prep, '0')
        pred = predicted_mean_tokens(prep)
        cp = np.broadcast_to(pred[:, None], (ctx['n'], POOL))
        B = spend_budget(ctx['n'], pred, b)
        th = ca.theorem_orders(ctx['name'], ctx['n'], orders)
        rr = float(np.mean([replay(cp, ctx['Yp'], o, B)[0] for o in th]))
        rows = dict(RR=rr)
        for p in ORDERED:
            rows[p] = float(replay(cp, ctx['Yp'], ctx['orders'][p], B)[0])
        rows['spearman_predicted_realised'] = alloc.spearman(pred, prep['costs']['L'].mean(1))
        rows['mean_predicted_tokens'] = float(pred.mean())
        rows['mean_realised_tokens'] = float(prep['costs']['L'].mean(1).mean())
        out[nb] = rows
    out['pooled'] = {k: float(sum(out[nb][k] for nb in banks)) for k in ('RR',) + ORDERED}
    out['pooled']['RANK_minus_RR'] = out['pooled']['RANK'] - out['pooled']['RR']
    out['pooled']['S_len_minus_RR'] = out['pooled']['S_len'] - out['pooled']['RR']
    out['pooled']['CHEAP_minus_RR'] = out['pooled']['CHEAP'] - out['pooled']['RR']
    return out


# ---------------------------------------------------------------- modes

def prepare(name, base=BASE, cache=None):
    prep = ca.prepare(name, base=base, cache=cache)
    prep['costs'] = load_costs(prep['data'], base=base)
    return prep


def check_inputs(banks, base=BASE, cache=None, out=None):
    """Pin every file the run reads, verifying the label cache against a fresh bank read.

    `check_allocation.load_bank_data` returns its npz cache on existence with no hash check, so a
    stale cache could pin stale manifests. This mode re-reads the bank's own gen/verify rows, asserts
    the theorem order and every input sha agree with the cache, and pins the *fresh* report."""
    started, cpu0 = time.monotonic(), time.process_time()
    rows = {}
    for name in banks:
        prep = prepare(name, base=base, cache=cache)
        data, feats, costs = prep['data'], prep['feats'], prep['costs']
        fresh, fresh_report = ea.load_bank(Path(base) / data['cfg']['run'], 'valid', POOL)
        if [t.name for t in fresh] != list(data['names']):
            raise SystemExit('%s label cache order differs from the bank files' % name)
        if fresh_report['input_sha256'] != data['report']['input_sha256']:
            raise SystemExit('%s label cache manifests differ from the bank files' % name)
        gen = fresh_report['input_sha256']
        root = Path(base) / data['cfg']['run']
        gen_rows = sorted('%s %s' % (k, v) for k, v in gen.items() if k.startswith('gen/'))
        ver_rows = sorted('%s %s' % (k, v) for k, v in gen.items() if k.startswith('verify/'))
        rows[name] = dict(
            theorems=prep['n'], attempts_per_theorem=POOL, dropped=len(data['report']['incomplete_excluded']),
            gen_manifest=ca.manifest_digest(gen_rows), verify_manifest=ca.manifest_digest(ver_rows),
            bank_json=gen['bank.json'], protocol_json=gen['protocol.json'],
            features_hash=feats['features_hash'], layer=feats['layer'],
            features_json_sha=feats['features_json_sha'], index_sha=feats['index_sha'],
            npz_manifest_sha256=feats['npz_manifest_sha256'], feature_files=feats['files'],
            features_dir=feats['dir'], runs=str(root), label_cache_verified=True,
            costs=dict(output_tokens=float(costs['L'].sum()), prompt_tokens=float(costs['P'].sum()),
                       lean_cpu_seconds=float(costs['C'].sum()),
                       zero_cpu_rows=int((costs['C'] <= 0).sum()),
                       max_cpu_seconds=float(costs['C'].max())))
    result = dict(script='leansignal/analysis/allocation_currency.py', mode='check-inputs', split='valid',
                  banks=rows, compute=dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                                           cpu_seconds=time.process_time() - cpu0,
                                           peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                                           gpu_seconds=0, api_calls=0, lean_processes=0))
    if out:
        Path(out).write_text(json.dumps(result, indent=1, default=float) + '\n')
    return result


def headroom(banks, base=BASE, cache=None, out=None):
    """Labels and prices only: the budget arithmetic and the oracle curve in each currency."""
    started, cpu0 = time.monotonic(), time.process_time()
    result = dict(script='leansignal/analysis/allocation_currency.py', mode='headroom', split='valid',
                  budgets=list(BUDGETS), rates=list(RATES), check=CHECK)
    for name in banks:
        prep = prepare(name, base=base, cache=cache)
        result.setdefault('banks', {})[name] = {
            c: curve(context(prep, c), c) for c in CURRENCIES}
        result['banks'][name] = {c: {b: {p: v['solved'] for p, v in row.items() if isinstance(v, dict)}
                                     for b, row in cur.items()}
                                 for c, cur in result['banks'][name].items()}
    result['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                             cpu_seconds=time.process_time() - cpu0,
                             peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                             gpu_seconds=0, api_calls=0, lean_processes=0)
    if out:
        Path(out).write_text(json.dumps(result, indent=1, default=float) + '\n')
    return result


def run_analysis(banks, base=BASE, cache=None, boot_reps=BOOT, controls=CONTROLS,
                 permutations=PERMUTATIONS, out=None):
    started, cpu0 = time.monotonic(), time.process_time()
    result = dict(script='leansignal/analysis/allocation_currency.py', mode='run', split='valid',
                  budgets=list(BUDGETS), primary=PRIMARY, rates=list(RATES), check=CHECK,
                  prefix_charge=PREFIX_CHARGE, orders=ORDERS, boot=boot_reps, controls=controls,
                  attempt_permutations=permutations, mde_z=MDE_Z, min_gain=MIN_GAIN,
                  policies=list(POLICIES), amendment=1)
    preps = {b: prepare(b, base=base, cache=cache) for b in banks}
    # point curves: every currency at every budget
    circuits = {}
    for b in banks:
        circuits[b] = {}
        for c in CURRENCIES:
            circuits[b][c] = curve(context(preps[b], c), c)
    result['banks'] = circuits
    result['pooled'] = {c: {bkey(b): {p: float(sum(circuits[n][c][bkey(b)][p]['solved'] for n in banks))
                                      for p in POLICIES} for b in BUDGETS} for c in CURRENCIES}
    result['pooled_checks'] = {c: {bkey(b): float(sum(circuits[n][c][bkey(b)]['RR']['checks'] for n in banks))
                                   for b in BUDGETS} for c in CURRENCIES}
    result['currency_contrast'] = {bkey(b): {c: contrast_series(circuits, banks, c, b)
                                             for c in CURRENCIES} for b in BUDGETS}
    boot = bootstrap_pooled(preps, banks, boot_reps=boot_reps)
    result['bootstrap'] = dict(replicates=boot['replicates'], unique_statements=boot['unique_statements'],
                               seed_rule=boot['seed_rule'], currencies=boot['currencies'],
                               budgets=boot['budgets'], orders_used=boot['orders_used'],
                               seconds=boot['seconds'])
    result['primary_contrasts'] = {}
    for c in BOOT_CURRENCIES:
        for b in BOOT_BUDGETS:
            kb = bkey(b)
            for p in ('RANK', 'S_len', 'CHEAP', 'ORACLE'):
                point = float(sum(circuits[n][c][kb][p]['solved'] - circuits[n][c][kb]['RR']['solved']
                                  for n in banks))
                result['primary_contrasts']['%s@%s@%s' % (p, c, kb)] = contrast(
                    boot['vals'][c][kb][p], boot['vals'][c][kb]['RR'], point)
    # paired contrasts between policies, in each currency: the score beyond length, and the
    # headroom left to a clairvoyant cheap-first order
    for c in ('0', CHECK):
        for b in BOOT_BUDGETS:
            kb = bkey(b)
            for a, bb in (('RANK', 'S_len'), ('RANK', 'CHEAP'), ('CHEAP', 'S_len')):
                point = float(sum(circuits[n][c][kb][a]['solved'] - circuits[n][c][kb][bb]['solved']
                                  for n in banks))
                result['primary_contrasts']['%s_minus_%s@%s@%s' % (a, bb, c, kb)] = contrast(
                    boot['vals'][c][kb][a], boot['vals'][c][kb][bb], point)
    for b in BOOT_BUDGETS:
        kb = bkey(b)
        for p in ('RANK', 'S_len', 'CHEAP'):
            result['primary_contrasts']['%s_token_minus_check@%s' % (p, kb)] = contrast(
                boot['vals']['0'][kb][p] - boot['vals']['0'][kb]['RR'],
                boot['vals'][CHECK][kb][p] - boot['vals'][CHECK][kb]['RR'],
                float(result['primary_contrasts']['%s@0@%s' % (p, kb)]['point'] -
                      result['primary_contrasts']['%s@%s@%s' % (p, CHECK, kb)]['point']))
    # exact machinery gate: the check-currency RANK - RR must be 236's pooled primary
    got = result['primary_contrasts']['RANK@%s@%s' % (CHECK, bkey(PRIMARY))]['point']
    if abs(got - CHECK_DELTA_236) > 1e-6:
        raise SystemExit('check-currency RANK-RR is %r, not the 236 value %r' % (got, CHECK_DELTA_236))
    result['check_reproduction'] = dict(
        got=float(got), expected=CHECK_DELTA_236, tolerance=1e-6,
        note='the check-currency arm shares 236\'s labels, orders, attempt permutation and policy; '
             'it reproduces the merged pooled primary as an exact point gate')
    key = bkey(PRIMARY)
    result['placebos'] = dict(
        token_score=score_placebo(preps, banks, '0', PRIMARY, controls),
        check_score=score_placebo(preps, banks, CHECK, PRIMARY, controls),
        token_cost=cost_placebo(preps, banks, '0', PRIMARY, controls))
    for name, pl in result['placebos'].items():
        pl['delta'] = float(pl['real_point'] - pl['mean'])
        pl['positive'] = bool(pl['delta'] >= MIN_GAIN and pl['p'] <= 0.05) if 'p' in pl else None
    result['attempt_permutation_sensitivity'] = attempt_sensitivity(
        preps, banks, ('0', CHECK), PRIMARY, permutations)
    # the price of a check is also a policy question: charge predicted, not realised, cost
    result['predicted_cost_budget'] = {bkey(b): predicted_cost_budget(preps, banks, b)
                                       for b in (0.25, 0.5, 0.75)}
    # post-hoc accounting of the token gain at the primary, pooled and per bank
    result['decomposition'] = dict(label='accounting, not causal shares; the residual is reported',
                                   banks={}, pooled={})
    for nb in banks:
        n = preps[nb]['n']
        tok = circuits[nb]['0'][key]
        b_eq_rr, b_eq_rank = tok['RR']['checks'] / n, tok['RANK']['checks'] / n
        cctx = context(preps[nb], CHECK)
        rr_at = curve(cctx, CHECK, [b_eq_rr])[bkey(b_eq_rr)]
        rr_rank_at = curve(cctx, CHECK, [b_eq_rank])[bkey(b_eq_rank)]
        ordering = rr_rank_at['RANK']['solved'] - rr_rank_at['RR']['solved']
        extra = rr_rank_at['RR']['solved'] - rr_at['RR']['solved']
        total = tok['RANK']['solved'] - tok['RR']['solved']
        result['decomposition']['banks'][nb] = dict(
            n=n, checks_rr=tok['RR']['checks'], checks_rank=tok['RANK']['checks'],
            b_eq_rr=float(b_eq_rr), b_eq_rank=float(b_eq_rank), total=float(total),
            ordering_at_equal_checks=float(ordering), extra_attempts=float(extra),
            residual=float(total - ordering - extra))
    for k in ('total', 'ordering_at_equal_checks', 'extra_attempts', 'residual'):
        result['decomposition']['pooled'][k] = float(sum(
            result['decomposition']['banks'][nb][k] for nb in banks))
    result['decomposition']['pooled']['note'] = (
        'total = ordering (RANK - RR under checks at the checks the rank policy affords) + extra '
        'attempts (RR under checks at those checks minus RR at its own) + residual; the ordering term '
        'is evaluated at ~0.6-0.8 checks/theorem, not at b = 0.5')
    # skip-rule sensitivity: spend on any affordable attempt instead of stopping
    result['skip_sensitivity'] = {}
    for c in ('0', '750', '3000'):
        row = {}
        for bb in (0.25, 0.5, 0.75):
            rr = rk = 0.0
            for nb in banks:
                ctx = context(preps[nb], c)
                B = spend_budget(ctx['n'], ctx['cost'], bb)
                th = ca.theorem_orders(ctx['name'], ctx['n'], ORDERS)
                rr += float(np.mean([replay(ctx['Cp'], ctx['Yp'], o, B, skip=True)[0] for o in th]))
                rk += float(replay(ctx['Cp'], ctx['Yp'], ctx['orders']['RANK'], B, skip=True)[0])
            row[bkey(bb)] = dict(RR=rr, RANK=rk, delta=rk - rr)
        result['skip_sensitivity'][c] = row
    # diagnostics: why the token currency can buy more attempts
    result['diagnostics'] = {}
    for b in banks:
        ctx = context(preps[b], '0')
        top = ctx['orders']['RANK'][:ctx['n'] // 2]
        bottom = ctx['orders']['RANK'][ctx['n'] // 2:]
        mean_tok = preps[b]['costs']['L'].mean(1)
        mean_cpu = preps[b]['costs']['C'].mean(1)
        result['diagnostics'][b] = dict(
            spearman_score_pass_count=alloc.spearman(preps[b]['oof'], preps[b]['s']),
            spearman_score_mean_tokens=alloc.spearman(preps[b]['oof'], mean_tok),
            spearman_score_mean_cpu=alloc.spearman(preps[b]['oof'], mean_cpu),
            spearman_tokens_pass_count=alloc.spearman(mean_tok, preps[b]['s']),
            top_half_mean_tokens=float(mean_tok[top].mean()),
            bottom_half_mean_tokens=float(mean_tok[bottom].mean()),
            top_half_mean_cpu=float(mean_cpu[top].mean()),
            bottom_half_mean_cpu=float(mean_cpu[bottom].mean()),
            zero_cpu_rows=int((preps[b]['costs']['C'] <= 0).sum()))
    # the frozen decision (D1 unchanged) plus the amended reading it cannot carry alone
    token = result['primary_contrasts']['RANK@0@%s' % key]
    check = result['primary_contrasts']['RANK@%s@%s' % (CHECK, key)]
    d1 = bool(token['point'] >= MIN_GAIN and token['low95'] > 0)
    result['decision'] = dict(
        rule='D1: token-currency RANK-RR >= 5 theorems and its 95% lower bound > 0. D1 refutes "the '
             'ranking only pays in the check currency"; it does NOT establish that scarcity rather '
             'than the unit is operative. The two-factor reading is: b governs the sign (both '
             'currencies ~0 at b>=1), the unit\'s price heterogeneity governs the size.',
        token=token, check=check, d1=d1,
        two_factor='sign set by the budget fraction b; size set by price heterogeneity',
        s_len=result['primary_contrasts']['S_len@0@%s' % key],
        cheap=result['primary_contrasts']['CHEAP@0@%s' % key],
        predicted_cost=result['predicted_cost_budget'][key]['pooled'])
    result['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                             cpu_seconds=time.process_time() - cpu0,
                             peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                             gpu_seconds=0, api_calls=0, lean_processes=0, gpu=False, lean=False)
    if out:
        Path(out).write_text(json.dumps(_strip(result), default=float) + '\n')
    return result


def contrast_series(circuits, banks, currency, b):
    kb = bkey(b)
    rs = [circuits[n][currency][kb] for n in banks]
    out = {p: float(sum(r[p]['solved'] for r in rs)) for p in POLICIES}
    out['rank_minus_rr'] = out['RANK'] - out['RR']
    out['s_len_minus_rr'] = out['S_len'] - out['RR']
    out['cheap_minus_rr'] = out['CHEAP'] - out['RR']
    out['oracle_minus_rr'] = out['ORACLE'] - out['RR']
    out['checks_rr'] = float(sum(r['RR']['checks'] for r in rs))
    out['checks_rank'] = float(sum(r['RANK']['checks'] for r in rs))
    out['unused_rr'] = float(np.mean([r['RR']['unused'] for r in rs]))
    out['unused_rank'] = float(np.mean([r['RANK']['unused'] for r in rs]))
    return out


def _strip(obj):
    """Drop the in-memory draws (2,000 x currencies x budgets, not a record artifact)."""
    if isinstance(obj, dict):
        return {k: _strip(v) for k, v in obj.items() if k not in ('vals', 'boot', 'Yp', 'Cp')}
    if isinstance(obj, list):
        return [_strip(x) for x in obj]
    return obj


# ---------------------------------------------------------------- self-test

def self_test():
    """Synthetic checks: budget arithmetic, round-robin order, the structural zero, the placebos."""
    # 4 theorems, 2 attempts, uniform cost. Exactly one pass, at theorem 0's second attempt.
    Y = np.array([[False, True], [False, False], [False, False], [False, False]])
    C = np.ones((4, 2))
    order = np.array([0, 1, 2, 3])
    solved, checks, spent = replay(C, Y, order, 2.0)
    assert (solved, checks, spent) == (0, 2, 2.0), (solved, checks, spent)
    solved, checks, spent = replay(C, Y, order, 5.0)
    assert (solved, checks, spent) == (1, 5, 5.0), (solved, checks, spent)
    assert replay(C, Y, order, 4.0)[0] == 0
    assert replay(C, Y, order, 5.0)[0] == 1
    assert spend_budget(10, np.full((10, 3), 7.0), 0.5) == 0.5 * 10 * 7.0
    for b in (0.25, 0.5, 0.75, 1.0):
        assert abs(spend_budget(4, C, b) - b * 4) < 1e-12
    # the structural zero: at b = 1 every theorem gets exactly one attempt under any order
    big = np.zeros((6, 3), bool)
    big[3, 1] = True
    uni = np.ones((6, 3))
    o1 = np.array([0, 1, 2, 3, 4, 5])
    o2 = np.array([5, 4, 3, 2, 1, 0])
    assert replay(uni, big, o1, 6.0)[0] == replay(uni, big, o2, 6.0)[0] == 0
    big[3, 0] = True
    assert replay(uni, big, o1, 6.0)[0] == replay(uni, big, o2, 6.0)[0] == 1
    # currencies: check is uniform, rate 0 is tokens only, rate r adds r * cpu
    costs = dict(L=np.array([[10.0]]), P=np.array([[100.0]]), C=np.array([[2.0]]))
    assert attempt_costs(costs, CHECK)[0, 0] == 1.0
    assert attempt_costs(costs, '0')[0, 0] == 40.0
    assert attempt_costs(costs, '750')[0, 0] == 1540.0
    # static orders: ascending on the value, ties stable
    assert order_on([3.0, 1.0, 2.0]).tolist() == [1, 2, 0]
    assert order_on([1.0, 1.0, 0.0]).tolist() == [2, 0, 1]
    assert ca.rank_score_order(np.array([3.0, 1.0, 2.0])).tolist() == [0, 2, 1]
    # a shuffled score is a permutation of the same multiset and moves the order
    score = np.array([5.0, 4.0, 3.0, 2.0, 1.0, 0.0])
    perm = np.random.default_rng(ca.seed_int('currency-null', 'b', 0)).permutation(len(score))
    shuffled = score[perm]
    assert sorted(shuffled) == sorted(score)
    assert ca.rank_score_order(shuffled).tolist() != ca.rank_score_order(score).tolist()
    # ridge is a closed-form L2 fit and a predicted-cost vector is positive
    x = np.column_stack([np.ones(8), np.arange(8.0)])
    y = 2.0 + 0.5 * np.arange(8.0)
    w = ridge(x, y, lam=0.0)
    assert abs(w[0] - 2.0) < 1e-9 and abs(w[1] - 0.5) < 1e-9
    assert (np.exp(x @ ridge(x, y, lam=1.0)) > 0).all()
    print('allocation_currency self-test: OK')


# ---------------------------------------------------------------- CLI

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('command', nargs='?', choices=('check-inputs', 'headroom', 'run'))
    ap.add_argument('--base', type=Path, default=BASE)
    ap.add_argument('--cache', type=Path, help='hash-keyed npz accelerator outside Git')
    ap.add_argument('--out', type=Path)
    ap.add_argument('--banks', default=','.join(BANKS))
    ap.add_argument('--boot', type=int, default=BOOT)
    ap.add_argument('--controls', type=int, default=CONTROLS)
    ap.add_argument('--attempts', type=int, default=PERMUTATIONS)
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
        check_inputs(banks, base=a.base, cache=a.cache, out=a.out)
    elif a.command == 'headroom':
        headroom(banks, base=a.base, cache=a.cache, out=a.out)
    else:
        run_analysis(banks, base=a.base, cache=a.cache, boot_reps=a.boot, controls=a.controls,
                     permutations=a.attempts, out=a.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
