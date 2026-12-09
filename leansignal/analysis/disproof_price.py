#!/usr/bin/env python3
"""397: price of a disproof — breakeven frontier and adaptive stopping.

CPU arithmetic over saved records only. The frontier compares, after 16/16
failed checks, searching a statement's negation with resampling the original
at a shared check budget k, following the 362 deployment rule generalised
to k and priced with the 362/377 cost accounting (tokens, A40-equivalent
GPU-minutes at 81.5 tokens/s, Lean CPU-seconds per check). Negation recall
is the 323 curve; resample recall at k=1..8 is derived from the saved 368
per-draw verify rows (the single passed row is at the 5th fresh draw);
resample recall beyond k=8 was never generated and is reported unavailable.
The stopping evaluation reads per-draw goal reach in sample order from the
saved 323 rows, using the 378 goal-reaching definition.

Commands:
  run --out F     write the frontier and stopping analysis
  check F         re-derive it and fail if the committed file moved
  --self-test     synthetic checks with hand-computed answers
"""
import argparse
import datetime
import glob
import json
import math
import os
import resource
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

WORK_323 = Path('work/leansignal-323')
WORK_368 = Path('work/leansignal-368')
RECORD = ROOT / 'experiments/397-disproof-price'
GOAL_STATUSES = frozenset(('verified', 'goals'))
A40_TOKENS_PER_SECOND = 81.5
P_GRID = (0.0, 0.01, 0.05, 0.1, 60.0 / 308.0, 0.25, 0.5, 0.75, 0.9, 1.0)


def load_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def break_even_yield(b_f, q):
    """False share where p*b_f == (1-p)*q; None when both yields are zero."""
    if not (0.0 <= b_f <= 1.0 and 0.0 <= q <= 1.0):
        raise ValueError('rates must lie in [0, 1]')
    if b_f == 0.0 and q == 0.0:
        return None
    if q == 0.0:
        return 0.0
    if b_f == 0.0:
        return 1.0
    return q / (b_f + q)


def mix_price(p, false_price, true_price):
    if not 0.0 <= p <= 1.0:
        raise ValueError('p must lie in [0, 1]')
    return p * false_price + (1.0 - p) * true_price


def cost_per_certified(k, price_mix, yield_rate):
    """Full-k cost per certified statement; None when the yield is zero."""
    if k < 0:
        raise ValueError('k must be non-negative')
    if not 0.0 <= yield_rate <= 1.0:
        raise ValueError('yield must lie in [0, 1]')
    if yield_rate == 0.0:
        return None
    return k * price_mix / yield_rate


def break_even_cost(n_false, n_true, r_false, r_true, b_f, q):
    """False share where cost per certified is equal for the two arms.

    Solves c_N(p)*(1-p)*q == c_R(p)*p*b_f with c(p) linear in p, i.e. one
    quadratic in p, and returns its root in (0, 1). With q == 0 < b_f the
    resample arm certifies nothing, so the root is 0; symmetrically 1.
    Both yields zero gives None.
    """
    if b_f == 0.0 and q == 0.0:
        return None
    if q == 0.0:
        return 0.0
    if b_f == 0.0:
        return 1.0
    dn = n_false - n_true
    dr = r_false - r_true
    a = -(q * dn + b_f * dr)
    b = q * (dn - n_true) - b_f * r_true
    c = q * n_true
    if a == 0.0:
        if b == 0.0:
            return None
        root = -c / b
        return root if 0.0 < root < 1.0 else None
    disc = b * b - 4.0 * a * c
    if disc < 0.0:
        return None
    sq = math.sqrt(disc)
    roots = [(-b + sq) / (2.0 * a), (-b - sq) / (2.0 * a)]
    inside = [r for r in roots if 0.0 < r < 1.0]
    if len(inside) != 1:
        return None
    return inside[0]


def frontier_row(k, b_f, q, prices, p):
    """Yields and costs per certified for one budget at one false share."""
    b_f = float(b_f)
    yield_n = p * b_f
    cost_n = {}
    cost_r = {}
    for currency in ('tokens', 'gpu_min', 'lean_cpu_s'):
        price_n = mix_price(p, prices['negation_false'][currency],
                            prices['negation_true'][currency])
        price_r = mix_price(p, prices['resample_false'][currency],
                            prices['resample_true'][currency])
        cost_n[currency] = cost_per_certified(k, price_n, yield_n)
        if q is None:
            cost_r[currency] = None
        else:
            cost_r[currency] = cost_per_certified(
                k, price_r, (1.0 - p) * float(q))
    row = dict(k=int(k), p=float(p), b_f=b_f,
               q=(None if q is None else float(q)),
               yield_negation=yield_n,
               yield_resample=(None if q is None else (1.0 - p) * float(q)),
               cost_per_certified_negation=cost_n,
               cost_per_certified_resample=cost_r,
               breakeven_yield=(None if q is None else break_even_yield(b_f, float(q))),
               breakeven_cost_tokens=(None if q is None else break_even_cost(
                   prices['negation_false']['tokens'], prices['negation_true']['tokens'],
                   prices['resample_false']['tokens'], prices['resample_true']['tokens'],
                   b_f, float(q))),
               breakeven_cost_lean_cpu=(None if q is None else break_even_cost(
                   prices['negation_false']['lean_cpu_s'],
                   prices['negation_true']['lean_cpu_s'],
                   prices['resample_false']['lean_cpu_s'],
                   prices['resample_true']['lean_cpu_s'],
                   b_f, float(q))))
    return row


def stopping_eval(statuses_by_statement, budget, probe):
    """Adaptive stop: zero goal-reaching draws in the first `probe` draws.

    statuses_by_statement maps a statement to its statuses in sample order.
    With probe == 0 the empty prefix has zero goal draws, so every statement
    stops and every certified statement is lost. With probe == budget a
    stopped statement was never certified, so nothing is saved or lost.
    """
    if budget < 0 or probe < 0 or probe > budget:
        raise ValueError('probe must lie in [0, budget]')
    stopped = 0
    saved_checks = 0
    lost = 0
    certified = 0
    for statuses in statuses_by_statement.values():
        first = list(statuses)[:budget]
        is_certified = any(s == 'verified' for s in first)
        if is_certified:
            certified += 1
        if probe == 0 or not any(s in GOAL_STATUSES for s in first[:probe]):
            stopped += 1
            saved_checks += budget - probe
            if is_certified:
                lost += 1
    total = len(statuses_by_statement) * budget
    return dict(budget=int(budget), probe=int(probe), statements=len(statuses_by_statement),
                stopped=stopped, saved_checks=saved_checks, total_checks=total,
                saved_fraction=(saved_checks / total if total else None),
                certified_at_budget=certified, recall_lost=lost,
                recall_retained=certified - lost)


def zero_goal_probability(goal_count, total, probe):
    """Hypergeometric chance of no goal draw in the first `probe` of `total`."""
    if probe < 0 or probe > total or goal_count < 0 or goal_count > total:
        raise ValueError('invalid goal count or probe')
    if probe == 0 or goal_count == 0:
        return 1.0
    if total - goal_count < probe:
        return 0.0
    return math.comb(total - goal_count, probe) / math.comb(total, probe)


def exchangeable_stopping(goal_counts, certified_flags, total, probe):
    """Expected stopped/saved/lost under a random draw order."""
    probs = [zero_goal_probability(g, total, probe) for g in goal_counts]
    expected_stopped = sum(probs)
    expected_lost = sum(pr for pr, cert in zip(probs, certified_flags) if cert)
    certified = sum(1 for c in certified_flags if c)
    return dict(budget=int(total), probe=int(probe), statements=len(goal_counts),
                expected_stopped=expected_stopped,
                expected_saved_checks=expected_stopped * (total - probe),
                certified_at_budget=certified, expected_recall_lost=expected_lost,
                expected_recall_retained=certified - expected_lost)


def gpu_min_from_tokens(tokens):
    return tokens / A40_TOKENS_PER_SECOND / 60.0


def derive_q_curve(work368=WORK_368):
    """q(k) for k=1..8 from the saved 368 verify rows, plus the passed rows."""
    if not Path(work368).is_dir():
        raise SystemExit('368 work folder not found: %s' % work368)
    passed = []
    statements = set()
    rows = 0
    for path in sorted(glob.glob(str(Path(work368) / 'verify' / '*' / '*.jsonl'))):
        name = os.path.basename(path)[:-len('.jsonl')]
        statements.add(name)
        for line in Path(path).read_text(encoding='utf-8').splitlines():
            if not line.strip():
                continue
            rows += 1
            row = json.loads(line)
            if row.get('passed'):
                passed.append(dict(statement=name, sample=int(row['sample'])))
    if len(statements) != 188 or rows != 1504 or len(passed) != 1:
        raise SystemExit('368 population drift: %d statements, %d rows, %d passed'
                         % (len(statements), rows, len(passed)))
    hit_sample = passed[0]['sample']
    if not 16 <= hit_sample <= 23:
        raise SystemExit('368 passed sample outside 16..23: %r' % passed)
    hit_k = hit_sample - 16 + 1
    curve = [dict(k=k, hits=(1 if k >= hit_k else 0), n=188,
                  q=(1.0 / 188.0 if k >= hit_k else 0.0)) for k in range(1, 9)]
    return curve, passed, dict(statements=len(statements), rows=rows)


def wall_means(work323=WORK_323, work368=WORK_368):
    """Mean Lean wall seconds per draw over the stated sample ranges."""
    def mean_wall(base, samples):
        total = 0
        wall = 0.0
        for path in sorted(glob.glob(str(Path(base) / 'verify' / '*' / '*.jsonl'))):
            for line in Path(path).read_text(encoding='utf-8').splitlines():
                if not line.strip():
                    continue
                row = json.loads(line)
                if int(row['sample']) not in samples:
                    continue
                total += 1
                if 'wall_seconds' in row:
                    wall += float(row['wall_seconds'])
        if total == 0:
            raise SystemExit('no verify rows in %s' % base)
        return wall / total, total, wall

    neg_false, n_nf, w_nf = mean_wall(Path(work323) / 'cued-false', set(range(0, 8)))
    neg_true, n_nt, w_nt = mean_wall(Path(work323) / 'cued-true', set(range(0, 8)))
    res_true, n_rt, w_rt = mean_wall(Path(work368), set(range(16, 24)))
    return dict(
        negation_false=dict(wall_s=neg_false, draws=n_nf, wall_total_s=w_nf,
                            samples='0..7'),
        negation_true=dict(wall_s=neg_true, draws=n_nt, wall_total_s=w_nt,
                           samples='0..7'),
        resample_true=dict(wall_s=res_true, draws=n_rt, wall_total_s=w_rt,
                           samples='16..23'),
        resample_false=None)


def statuses_from_work(base):
    from leansignal.analysis.refutation_census import load_arm
    _per, _diag, rows = load_arm(Path(base))
    by = {}
    for row in rows:
        by.setdefault(row['name'], []).append(row)
    out = {}
    for name, items in by.items():
        items = sorted(items, key=lambda r: (r['sample'] is None, r['sample']))
        out[name] = [r['status'] for r in items]
    return out


def build():
    doc323 = load_json(ROOT / 'experiments/323-negation/analysis.json')
    doc368 = load_json(ROOT / 'experiments/368-resample-population/analysis.json')
    doc377 = load_json(ROOT / 'experiments/377-check-cost/analysis.json')
    doc378 = load_json(ROOT / 'experiments/378-formalisation-tax/analysis.json')

    curve323 = doc323['curve']
    if [c['k'] for c in curve323] != list(range(1, 17)):
        raise SystemExit('323 curve drift')
    b_by_k = {c['k']: c['statements'] / 60.0 for c in curve323}
    if doc323['cued_at_8']['hits'] != 8 or doc368['primary']['hits'] != 1 \
            or doc368['primary']['n'] != 188:
        raise SystemExit('323/368 headline drift')

    q_curve, passed, q_check = derive_q_curve()
    q_by_k = {c['k']: c['q'] for c in q_curve}
    if abs(q_by_k[8] - doc368['primary']['q8']) > 1e-15:
        raise SystemExit('derived q8 does not match committed 368 q8')

    tokens = doc377['prices']['tokens_per_check']
    lean = doc377['primary']['lean_cpu']
    if abs(doc377['design']['a40_tokens_per_second'] - A40_TOKENS_PER_SECOND) > 1e-12:
        raise SystemExit('377 A40 rate drift')
    prices = {
        'negation_false': dict(tokens=float(tokens['refutation_false']),
                               gpu_min=gpu_min_from_tokens(float(tokens['refutation_false'])),
                               lean_cpu_s=float(lean['refutation_false'])),
        'negation_true': dict(tokens=float(tokens['refutation_true']),
                              gpu_min=gpu_min_from_tokens(float(tokens['refutation_true'])),
                              lean_cpu_s=float(lean['refutation_true'])),
        'resample_false': dict(tokens=float(tokens['retry_false']),
                               gpu_min=gpu_min_from_tokens(float(tokens['retry_false'])),
                               lean_cpu_s=float(lean['retry_false'])),
        'resample_true': dict(tokens=float(tokens['retry_true']),
                              gpu_min=gpu_min_from_tokens(float(tokens['retry_true'])),
                              lean_cpu_s=float(lean['retry_true'])),
    }
    walls = wall_means()
    # Cross-check negation wall against the committed 323 totals (all draws).
    cost323 = doc323['cost']
    if abs(cost323['cued-true']['lean_wall_seconds'] / 480.0
           - walls['negation_true']['wall_s']) > 1e-3:
        raise SystemExit('negation true wall drift against 323 total')

    p_audited = 60.0 / 308.0
    frontier = []
    for k in range(1, 17):
        q = q_by_k.get(k)
        row = frontier_row(k, b_by_k[k], q, prices, p_audited)
        row['b_hits'] = int(round(b_by_k[k] * 60))
        row['b_n'] = 60
        if q is None:
            row['q_hits'] = None
            row['q_n'] = None
            row['breakeven_yield'] = None
            row['breakeven_cost_tokens'] = None
            row['breakeven_cost_lean_cpu'] = None
        else:
            row['q_hits'] = int(round(q * 188))
            row['q_n'] = 188
        frontier.append(row)
    p_grid_rows = []
    for k in range(1, 9):
        for p in P_GRID:
            p_grid_rows.append(frontier_row(k, b_by_k[k], q_by_k[k], prices, p))

    # Fresh-resample sensitivity prices from the committed 368 totals.
    cost368 = doc368['cost']
    fresh_true = dict(tokens=cost368['output_tokens'] / cost368['draws'],
                      gpu_min=cost368['gpu_hours'] * 60.0 / cost368['draws'],
                      lean_cpu_s=cost368['lean_cpu_hours'] * 3600.0 / cost368['draws'])
    prices_fresh = dict(prices)
    prices_fresh['resample_true'] = fresh_true
    sensitivity = []
    for k in (5, 6, 7, 8):
        sensitivity.append(dict(
            k=k,
            breakeven_yield=break_even_yield(b_by_k[k], q_by_k[k]),
            breakeven_cost_tokens=break_even_cost(
                prices['negation_false']['tokens'], prices['negation_true']['tokens'],
                prices['resample_false']['tokens'], fresh_true['tokens'],
                b_by_k[k], q_by_k[k]),
            breakeven_cost_lean_cpu_fresh=break_even_cost(
                prices['negation_false']['lean_cpu_s'],
                prices['negation_true']['lean_cpu_s'],
                prices['resample_false']['lean_cpu_s'], fresh_true['lean_cpu_s'],
                b_by_k[k], q_by_k[k])))

    stopping = {}
    arms = [('cued_false', WORK_323 / 'cued-false', 16, 'negation_false'),
            ('cued_false_k8', WORK_323 / 'cued-false', 8, 'negation_false'),
            ('cued_true_k8', WORK_323 / 'cued-true', 8, 'negation_true'),
            ('plain_false_k8', WORK_323 / 'plain-false', 8, 'negation_false')]
    for label, base, budget, price_key in arms:
        statuses = statuses_from_work(base)
        if len(statuses) != 60:
            raise SystemExit('%s: expected 60 statements, found %d' % (label, len(statuses)))
        rows = []
        for probe in range(0, budget + 1):
            ev = stopping_eval(statuses, budget, probe)
            price = prices[price_key]
            wall = walls['negation_false']['wall_s'] if price_key == 'negation_false' \
                else walls['negation_true']['wall_s']
            ev['saved_tokens'] = ev['saved_checks'] * price['tokens']
            ev['saved_gpu_min'] = ev['saved_checks'] * price['gpu_min']
            ev['saved_lean_cpu_s'] = ev['saved_checks'] * price['lean_cpu_s']
            ev['saved_lean_wall_s'] = ev['saved_checks'] * wall
            spent_checks = ev['total_checks'] - ev['saved_checks']
            ev['cost_per_retained_certified_tokens'] = (
                spent_checks * price['tokens'] / ev['recall_retained']
                if ev['recall_retained'] else None)
            ev['baseline_cost_per_certified_tokens'] = (
                ev['total_checks'] * price['tokens'] / ev['certified_at_budget']
                if ev['certified_at_budget'] else None)
            rows.append(ev)
        stopping[label] = dict(budget=budget, price_class=price_key, rows=rows)

    # Exchangeable sensitivity for cued-false at K=16 from 378 counts only.
    per378 = doc378['cued_false']['per_statement']
    if len(per378) != 60:
        raise SystemExit('378 per-statement drift')
    goal_counts = []
    certified_flags = []
    for name in sorted(per378):
        slot = per378[name]
        goal_counts.append(int(slot['goal_checks']) + int(slot['verified']))
        certified_flags.append(bool(slot['verified']))
    if sum(goal_counts) != doc378['cued_false']['whole_arm']['goal_reaching_checks']:
        raise SystemExit('378 goal total drift')
    exchangeable = [exchangeable_stopping(goal_counts, certified_flags, 16, m)
                    for m in range(0, 17)]

    return dict(
        analysis='397-disproof-price', issue=753,
        created=datetime.datetime.now().astimezone().strftime('%Y-%m-%dT%H:%M:%S%z'),
        inputs=dict(
            negation_recall=dict(source='experiments/323-negation/analysis.json curve',
                                 n=60, hits_by_k={str(k): int(round(b_by_k[k] * 60))
                                                  for k in range(1, 17)}),
            resample_recall=dict(
                source='368 verify rows in work/leansignal-368/verify '
                       '(188 statements, samples 16-23)',
                derivation='q(k) = share with a passed row in samples 16..15+k; '
                           'the only passed row is listed in passed_rows',
                passed_rows=passed, check=q_check, curve=q_curve,
                unavailable='k=9..16: no fresh draws beyond sample 23 in any saved record'),
            prices=dict(source='experiments/377-check-cost/analysis.json '
                               'prices.tokens_per_check and primary.lean_cpu; '
                               'GPU-min = tokens/81.5/60 (362 A40-equivalent)',
                        per_check=prices),
            lean_wall=dict(source='mean wall_seconds over saved verify rows in the '
                                  'stated sample ranges; resample false unavailable',
                           per_check=walls),
            fresh_resample_sensitivity=dict(
                source='experiments/368-resample-population/analysis.json cost totals '
                       'over 1504 draws', per_check_true=fresh_true),
            stopping_source='leansignal.analysis.refutation_census.load_arm on saved '
                            '323 rows; goal-reaching = verified or goals (378)'),
        frontier=dict(audited_p=p_audited, rows=frontier, p_grid=p_grid_rows),
        stopping=stopping,
        exchangeable_k16=exchangeable,
        sensitivity=sensitivity)


def strip_time(doc):
    return {k: v for k, v in doc.items() if k not in ('created', 'compute')}


def run(args):
    started = time.time()
    usage0 = resource.getrusage(resource.RUSAGE_SELF)
    doc = build()
    doc['compute'] = dict(
        wall_seconds=round(time.time() - started, 2),
        cpu_seconds=round((resource.getrusage(resource.RUSAGE_SELF).ru_utime
                           + resource.getrusage(resource.RUSAGE_SELF).ru_stime)
                          - (usage0.ru_utime + usage0.ru_stime), 2),
        gpu='none', lean='none (saved rows only)')
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')
    row8 = [r for r in doc['frontier']['rows'] if r['k'] == 8][0]
    print('k=8 breakeven yield %.4f tokens %.4f lean %.4f'
          % (row8['breakeven_yield'], row8['breakeven_cost_tokens'],
             row8['breakeven_cost_lean_cpu']))
    print('wrote %s' % args.out)


def check(args):
    path = Path(args.path) if args.path else RECORD / 'analysis.json'
    committed = load_json(path)
    fresh = build()
    if strip_time(committed) != strip_time(fresh):
        raise SystemExit('the read changed: %s' % path)
    print('ok: %s reproduces' % path)


def self_test():
    # Yield breakeven, including both-zero and one-zero edges.
    assert break_even_yield(0.0, 0.0) is None
    assert break_even_yield(0.13333333333333333, 0.0) == 0.0
    assert break_even_yield(0.0, 0.005319148936170213) == 1.0
    assert abs(break_even_yield(8.0 / 60.0, 1.0 / 188.0) - 0.038363171355498715) < 1e-12
    # Cost breakeven with equal class prices reduces to the yield breakeven.
    equal = break_even_cost(10.0, 10.0, 10.0, 10.0, 8.0 / 60.0, 1.0 / 188.0)
    assert abs(equal - break_even_yield(8.0 / 60.0, 1.0 / 188.0)) < 1e-12
    assert break_even_cost(1.0, 1.0, 1.0, 1.0, 0.0, 0.0) is None
    assert break_even_cost(1.0, 1.0, 1.0, 1.0, 0.1, 0.0) == 0.0
    assert break_even_cost(1.0, 1.0, 1.0, 1.0, 0.0, 0.1) == 1.0
    # Measured 377 prices at k=8 (hand-checked against the quadratic).
    tok = break_even_cost(13335.452083333334, 17898.772916666665,
                          14737.881355932202, 12339.7255, 8.0 / 60.0, 1.0 / 188.0)
    assert abs(tok - 0.053469374264209446) < 1e-9, tok
    lean = break_even_cost(7.03295689166667, 4.938484024999999,
                           6.623430968220338, 6.067991352500003, 8.0 / 60.0, 1.0 / 188.0)
    assert abs(lean - 0.03176749093370444) < 1e-9, lean
    # Mixing and cost per certified at the prevalence edges.
    assert mix_price(0.0, 10.0, 20.0) == 20.0
    assert mix_price(1.0, 10.0, 20.0) == 10.0
    assert cost_per_certified(8, 100.0, 0.0) is None
    assert abs(cost_per_certified(8, 100.0, 0.25) - 3200.0) < 1e-9
    assert cost_per_certified(0, 100.0, 0.0) is None
    # Frontier at p=0 and p=1: one arm has no yield.
    prices = {
        'negation_false': dict(tokens=100.0, gpu_min=1.0, lean_cpu_s=5.0),
        'negation_true': dict(tokens=200.0, gpu_min=2.0, lean_cpu_s=6.0),
        'resample_false': dict(tokens=150.0, gpu_min=1.5, lean_cpu_s=7.0),
        'resample_true': dict(tokens=120.0, gpu_min=1.2, lean_cpu_s=8.0)}
    at_zero = frontier_row(1, 0.1, 0.05, prices, 0.0)
    assert at_zero['yield_negation'] == 0.0
    assert at_zero['cost_per_certified_negation']['tokens'] is None
    assert at_zero['cost_per_certified_resample']['tokens'] is not None
    at_one = frontier_row(16, 0.16, 0.05, prices, 1.0)
    assert at_one['yield_resample'] == 0.0
    assert at_one['cost_per_certified_resample']['tokens'] is None
    assert at_one['cost_per_certified_negation']['tokens'] is not None
    unavailable = frontier_row(16, 0.16666666666666666, None, prices, 0.5)
    assert unavailable['q'] is None and unavailable['breakeven_yield'] is None
    assert unavailable['cost_per_certified_resample']['tokens'] is None
    # Stopping on synthetic statements.
    statuses = {
        'late': ['type', 'syntax', 'goals', 'type', 'verified'],
        'never': ['type', 'type', 'type', 'type', 'type'],
        'early': ['verified', 'type', 'type', 'type', 'type']}
    ev0 = stopping_eval(statuses, 5, 0)
    assert ev0['stopped'] == 3 and ev0['saved_checks'] == 15
    assert ev0['recall_lost'] == 2 and ev0['recall_retained'] == 0
    ev1 = stopping_eval(statuses, 5, 1)
    assert ev1['stopped'] == 2 and ev1['saved_checks'] == 8 and ev1['recall_lost'] == 1
    ev3 = stopping_eval(statuses, 5, 3)
    assert ev3['stopped'] == 1 and ev3['saved_checks'] == 2 and ev3['recall_lost'] == 0
    ev_all = stopping_eval(statuses, 5, 5)
    assert ev_all['stopped'] == 1 and ev_all['saved_checks'] == 0
    assert ev_all['recall_lost'] == 0 and ev_all['recall_retained'] == 2
    try:
        stopping_eval(statuses, 5, 6)
    except ValueError:
        pass
    else:
        raise AssertionError('probe above budget must raise')
    # Exchangeable probabilities.
    assert zero_goal_probability(1, 16, 3) == 455.0 / 560.0
    assert zero_goal_probability(0, 16, 3) == 1.0
    assert zero_goal_probability(16, 16, 3) == 0.0
    assert zero_goal_probability(5, 5, 0) == 1.0
    ex = exchangeable_stopping([1, 0], [True, False], 16, 3)
    assert abs(ex['expected_recall_lost'] - 455.0 / 560.0) < 1e-12
    assert abs(ex['expected_stopped'] - (455.0 / 560.0 + 1.0)) < 1e-12
    print('self-test ok')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--self-test', action='store_true')
    sub = parser.add_subparsers(dest='phase')
    p_run = sub.add_parser('run')
    p_run.add_argument('--out', required=True)
    p_run.set_defaults(func=run)
    p_check = sub.add_parser('check')
    p_check.add_argument('path', nargs='?')
    p_check.set_defaults(func=check)
    args = parser.parse_args()
    if args.self_test:
        self_test()
    elif getattr(args, 'func', None):
        args.func(args)
    else:
        parser.error('choose run or check, or pass --self-test')


if __name__ == '__main__':
    main()
