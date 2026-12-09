#!/usr/bin/env python3
"""W (325): the check's wall-clock price -- does 293's CPU re-pricing survive in seconds?

236/268 price a Lean check as one count; 293 re-prices it by the check's measured Lean CPU-s and
finds the ranking saves 39-64% of the bill and buys 1.9-2.3x the rows at a matched bill. But the
deployed currency is a slot-second: a check holds one of the host's Lean slots for its **wall**
time. This module asks whether the same contrasts survive when every check is priced by its measured
wall seconds, and what the conversion between the two prices actually is:

  conversion   per-check wall/CPU on every timed verify row of the six banks (distribution, by
               saved-CPU decile, by outcome) and the production batches' effective parallelism
               (children CPU / wall at six workers)
  dominance    293's b = 0.5 replay with wall prices: solved rows and wall bill, paired
               statement-clustered bootstrap, beside the frozen CPU numbers
  frontier     solved rows at f x RR's measured wall bill (strict stop), beside the CPU frontier

The replay is 293's own machinery (`check_price.population`) with one substitution: each bank's
`Cp` matrix holds the verify row's `wall_seconds` instead of `cpu_seconds`. `wall_seconds` is
`run_lean`'s timer, started when the Lean slot is held, so the wait *for* a slot is not in the
price; the batch logs and the probe (`probe.py`) measure that separately. No Lean, no generation,
no GPU, no API: saved rows only.

Commands:
  --self-test    synthetic prices (no bank, no feature file)
  run --out F    the recorded analysis
"""
import argparse
import glob
import json
import os
from pathlib import Path
import resource
import sys
import time

for _var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '2')

import numpy as np  # noqa: E402

from leansignal.analysis import check_allocation as ca  # noqa: E402
from leansignal.analysis import check_price as cp  # noqa: E402
from leansignal.analysis import early_abort as ea  # noqa: E402
from leansignal.analysis import sealed_ranking as sr  # noqa: E402

BASE = ca.BASE
REPO = Path(__file__).resolve().parents[2]
REF_293 = REPO / 'experiments/293-check-price'
PROBE = REPO / 'experiments/325-wall-price/probe.json'
FIELDS = ('cpu_seconds', 'wall_seconds')
TOL = 1e-6


# ---------------------------------------------------------------- the wall price

def load_price(run, split, names, field):
    """(n, POOL) measured price under `field` and reached-Lean flags for a bank's saved attempts.

    `wall_seconds` is run_lean's own outside-the-slot-wait timer; a row that never reached Lean
    carries neither field, costs 0 and still consumes a check (254). Every sample 0..POOL-1 must
    have a verdict row."""
    cost = np.zeros((len(names), cp.POOL), float)
    reached = np.zeros((len(names), cp.POOL), bool)
    untimed = 0
    for i, name in enumerate(names):
        rows = {}
        for r in ea.read_jsonl(Path(run) / 'verify' / split / (name + '.jsonl')):
            rows[r['sample']] = r
        for s in range(cp.POOL):
            if s not in rows:
                raise SystemExit('missing verdict: %s sample %d' % (name, s))
            r = rows[s]
            cost[i, s] = float(r.get(field) or 0.0)
            reached[i, s] = 'code_sha256' in r
            untimed += 0 if field in r else 1
    return cost, reached, untimed


def price_run(bank):
    """The run directory and split that hold one context's verify rows."""
    if bank['kind'] == 'dev':
        return BASE / ca.BANKS[bank['name']]['run'], 'valid'
    return BASE / sr.TEST_BANKS[bank['name']]['run'], 'test'


def reprice(banks, field):
    """293's contexts with each bank's `Cp` replaced by that bank's measured `field` price.

    The reached-Lean masks must agree with the CPU context: a different row set would mean the two
    currencies price different checks, and the comparison would be silent nonsense."""
    out = {}
    for key, bank in banks.items():
        run, split = price_run(bank)
        cost, reached, untimed = load_price(run, split, bank['names'], field)
        price, reached = cp.permuted(cost, reached, bank['name'], bank['names'])
        if not np.array_equal(reached, bank['reached']):
            raise SystemExit('%s: reached-Lean mask disagrees with the CPU context' % (key,))
        ctx = dict(bank)
        ctx['Cp'] = price
        ctx['untimed'] = untimed
        out[key] = ctx
    return out


def relabel(pop, currency):
    """Rename check_price's CPU-specific output keys to the currency that was actually priced."""
    pop = json.loads(json.dumps(pop, default=float))
    pop['currency'] = currency
    if 'frontier_budget_cpu_s' in pop:
        pop['frontier_budget_s'] = pop.pop('frontier_budget_cpu_s')
    for row in pop.get('prices', {}).values():
        for old, new in (('mean_cpu_s', 'mean_s'), ('median_cpu_s', 'median_s'),
                         ('p90_cpu_s', 'p90_s'), ('cpu_s_per_solved', 's_per_solved')):
            if old in row:
                row[new] = row.pop(old)
    return pop


# ---------------------------------------------------------------- conversion

def row_pairs():
    """(bank tag, cpu_s, wall_s, passed, kind) for every timed verify row of the six banks.

    The same six run directories 293 prices; all 16 attempts per theorem, not only the ones a
    policy happens to check. Rows without both timings (never reached Lean) are dropped."""
    groups = [(k, BASE / ca.BANKS[k]['run'], 'valid') for k in cp.DEV_BANKS]
    groups += [(k, BASE / sr.TEST_BANKS[k]['run'], 'test') for k in cp.SEALED_BANKS]
    pairs, attempts = [], 0
    for tag, run, split in groups:
        for path in glob.glob(str(Path(run) / 'verify' / split / '*.jsonl')):
            for line in open(path):
                attempts += 1
                r = json.loads(line)
                if 'cpu_seconds' not in r or 'wall_seconds' not in r:
                    continue
                pairs.append((tag, float(r['cpu_seconds']), float(r['wall_seconds']),
                              r.get('passed'), r.get('kind')))
    return pairs, attempts


def ratio_stats(values):
    v = np.sort(np.asarray([x for x in values if np.isfinite(x)], float))
    if not len(v):
        return dict(n=0)
    q = lambda f: float(np.quantile(v, f))  # noqa: E731
    return dict(n=int(len(v)), median=q(0.5), p10=q(0.10), p25=q(0.25), p75=q(0.75),
                p90=q(0.90), p99=q(0.99), mean=float(v.mean()), max=float(v[-1]))


def conversion(pairs=None):
    """Per-check wall/CPU and the production fleet's effective parallelism."""
    scan_batches = pairs is None
    attempts = len(pairs) if pairs is not None else None
    if pairs is None:
        pairs, attempts = row_pairs()
    timed = [(c, w, p, k) for _, c, w, p, k in pairs]
    pos = [(c, w, p, k) for c, w, p, k in timed if c > 0]
    ratios = [w / c for c, w, _, _ in pos]
    by_decile = []
    order = sorted(range(len(pos)), key=lambda i: pos[i][0])
    for d in range(10):
        chunk = [pos[i] for i in order[d * len(order) // 10:(d + 1) * len(order) // 10]]
        if not chunk:
            continue
        by_decile.append(dict(decile=d, n=len(chunk),
                              cpu_s_median=float(np.median([c for c, _, _, _ in chunk])),
                              wall_s_median=float(np.median([w for _, w, _, _ in chunk])),
                              ratio_median=float(np.median([w / c for c, w, _, _ in chunk])),
                              ratio_p90=float(np.quantile([w / c for c, w, _, _ in chunk], 0.90))))
    out = dict(
        rows_total=attempts, rows_timed=len(timed), rows_untimed=attempts - len(timed),
        rows_zero_cpu=len(timed) - len(pos),
        zero_cpu_share=float((len(timed) - len(pos)) / len(timed)) if timed else None,
        ratio=ratio_stats(ratios),
        wall_over_5x_cpu=sum(1 for r in ratios if r > 5.0),
        totals=dict(cpu_s=float(sum(c for c, _, _, _ in timed)),
                    wall_s=float(sum(w for _, w, _, _ in timed))),
        failed_share=dict(
            cpu=float(sum(c for c, _, p, _ in timed if p is False) / sum(c for c, _, _, _ in timed)),
            wall=float(sum(w for _, w, p, _ in timed if p is False) / sum(w for _, w, _, _ in timed))),
        by_decile=by_decile,
        by_outcome={str(p): ratio_stats([w / c for c, w, pp, _ in pos if pp is p])
                    for p in (True, False)},
        by_kind={k: ratio_stats([w / c for c, w, _, kk in pos if kk == k])
                 for k in sorted({kk for _, _, _, kk in pos})},
        batches=[],
    )
    total_cpu = total_wall = 0.0
    groups = ([(k, BASE / ca.BANKS[k]['run'], 'valid') for k in cp.DEV_BANKS] +
              [(k, BASE / sr.TEST_BANKS[k]['run'], 'test') for k in cp.SEALED_BANKS])
    for tag, run, split in (groups if scan_batches else []):
        rows, cpu, wall = 0, 0.0, 0.0
        for path in glob.glob(str(Path(run) / ('verify-%s-*.json' % split))):
            b = json.loads(Path(path).read_text())
            if b.get('samples', 0) <= 0:
                continue
            rows += 1
            cpu += float(b.get('children_cpu_seconds') or 0.0)
            wall += float(b.get('wall_seconds') or 0.0)
        if wall:
            out['batches'].append(dict(bank=tag, batches=rows, children_cpu_s=cpu,
                                       wall_s=wall, effective_parallelism=cpu / wall))
            total_cpu += cpu
            total_wall += wall
    out['fleet'] = dict(children_cpu_s=total_cpu, wall_s=total_wall,
                        effective_parallelism=total_cpu / total_wall if total_wall else None,
                        workers=6) if scan_batches else None
    return out


# ---------------------------------------------------------------- the recorded analysis

def population(dev, sealed, currency):
    """The three populations of 293, priced in `currency`."""
    out = dict(dev=relabel(cp.population(dev, 'development (valid) banks'), currency),
               sealed={m: relabel(cp.population({k: sealed[(m, k)] for k in cp.SEALED_BANKS},
                                                'sealed test banks, %s score' % m), currency)
                       for m in cp.MODES})
    return out


def contrast_table(pop):
    """The contrast points the record quotes, flat per population."""
    return {name: pop[name]['contrasts'] for name in ('dev',)} | \
           {'sealed/' + m: pop['sealed'][m]['contrasts'] for m in cp.MODES}


def compare(cpu_pop, wall_pop):
    """Wall against the frozen CPU numbers, per population and contrast."""
    out = {}
    for name in ('dev', 'sealed/within', 'sealed/transfer'):
        c = contrast_table(cpu_pop)[name]
        w = contrast_table(wall_pop)[name]
        rows = {}
        for key in c:
            if key not in w:
                continue
            rows[key] = dict(
                cpu=c[key]['point'], wall=w[key]['point'],
                wall_interval=[w[key]['low95'], w[key]['high95']],
                wall_excludes_zero=bool(w[key]['low95'] > 0 or w[key]['high95'] < 0),
                wall_over_cpu=(w[key]['point'] / c[key]['point']
                               if abs(c[key]['point']) > TOL else None))
        out[name] = rows
    return out


def load_cpu_reference():
    """293's frozen population output (the CPU price this record compares against)."""
    a = json.loads((REF_293 / 'analysis.json').read_text())
    return dict(dev=a['dev'], sealed={m: a['sealed'][m] for m in cp.MODES})


def probe_summary(path=PROBE):
    """The frozen probe's own numbers: per-arm ratio, wait and fleet parallelism."""
    if not Path(path).exists():
        return None
    rows = json.loads(Path(path).read_text())
    out = dict(host=rows.get('host'), arms={})
    for arm in rows.get('arms', []):
        checks = [c for c in arm['checks'] if c.get('agrees') and c.get('cpu_seconds', 0) > 0]
        ratios = [c['wall_seconds'] / c['cpu_seconds'] for c in checks]
        waits = [c['wait_seconds'] for c in checks]
        out['arms'][str(arm['workers'])] = dict(
            n=len(checks), repeat_checks=len(arm['checks']),
            ratio=ratio_stats(ratios), wait_s=ratio_stats(waits),
            wall_s=float(sum(c['wall_seconds'] for c in arm['checks'])),
            cpu_s=float(sum(c['cpu_seconds'] for c in arm['checks'])),
            fleet_cpu_s=arm.get('children_cpu_seconds'),
            fleet_wall_s=arm.get('wall_seconds'),
            effective_parallelism=(arm.get('children_cpu_seconds') / arm['wall_seconds']
                                   if arm.get('wall_seconds') else None),
            disagreements=sum(1 for c in arm['checks'] if not c.get('agrees')))
    return out


def run(out=None, with_probe=True):
    started, cpu0 = time.monotonic(), time.process_time()
    result = dict(script='leansignal/analysis/wall_price.py', mode='run', task='325',
                  split=dict(dev='valid', sealed='test'), policies=list(cp.POLICIES),
                  budgets=list(cp.BUDGETS), primary=cp.PRIMARY, orders=cp.ORDERS, boot=cp.BOOT,
                  frontier=list(cp.FRONTIER), prices=list(FIELDS),
                  reading='post hoc and descriptive; 293 gate reproduced first, then every contrast '
                          'is stated in measured wall seconds beside the frozen CPU numbers')
    dev = cp.dev_contexts()
    sealed = cp.sealed_contexts()
    anchors = cp.anchor_points(dev, sealed)
    ref_236 = json.loads((REPO / 'experiments/236-check-allocation/analysis.json').read_text())['primary']['point']
    ref_268 = json.loads((REPO / 'experiments/268-sealed-ranking/analysis.json').read_text())
    ref_268 = {m: ref_268[m]['primary']['point'] for m in cp.MODES}
    result['gate'] = cp.gate(ref_236, ref_268, anchors)
    result['anchors'] = anchors
    wall_dev = reprice(dev, 'wall_seconds')
    wall_sealed = reprice(sealed, 'wall_seconds')
    result['conversion'] = conversion()
    result['wall'] = population(wall_dev, wall_sealed, 'wall_seconds')
    result['cpu_reference'] = load_cpu_reference()
    result['compare'] = compare(result['cpu_reference'], result['wall'])
    result['probe'] = probe_summary() if with_probe else None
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
    """Four theorems, three attempts: prices differ, so a currency swap must move the bill."""
    Y = np.array([[1, 0, 0], [1, 0, 0], [1, 0, 0], [0, 0, 0]], bool)
    cpu = np.array([[5.0, 5.0, 5.0], [1.0, 1.0, 1.0], [1.0, 1.0, 1.0], [2.0, 2.0, 2.0]])
    wall = 1.1 * cpu
    wall[0, 0] = 20.0  # the first theorem's first attempt stalls on the slot
    names = ['t%d' % i for i in range(4)]
    orders = {'RR': np.array([[0, 1, 2, 3]]), 'S_len': np.array([[2, 1, 3, 0]]),
              'RANK': np.array([[2, 1, 0, 3]])}
    bank = dict(name='toy', kind='dev', n=4, names=names, Yp=Y, Cp=cpu, wall=wall,
                reached=np.ones_like(Y), untimed=0, c=ca.rr_checks_needed(Y), s=Y.sum(1),
                oof=np.array([0.3, 0.4, 0.5, 0.1]), prompt_chars=np.array([4.0, 2.0, 1.0, 3.0]),
                orders=orders, anchor_checks={p: {'0.5': 0.0} for p in cp.POLICIES})
    return bank


def self_test():
    bank = _toy()
    dev = {'toy': bank}
    _, checks = cp.check_budget(dev)
    cpu_solved, cpu_bill = cp.bill_point(dev, 'S_len', checks)
    # the S_len order checks t2 then t1; both pass on their first attempt
    assert (cpu_solved, cpu_bill) == (2.0, 2.0), (cpu_solved, cpu_bill)
    ctx = dict(bank, Cp=bank['wall'])
    _, wall_bill = cp.bill_point({'toy': ctx}, 'S_len', checks)
    assert abs(wall_bill - 2.2) < 1e-9, wall_bill
    # the RR order starts with t0, whose first attempt stalls: wall pays the stall, CPU does not
    rr_ctx = dict(bank, Cp=bank['wall'])
    _, rr_wall = cp.bill_point({'toy': rr_ctx}, 'RR', checks)
    assert rr_wall >= 20.0, rr_wall
    # relabel keeps every number and renames the CPU-specific keys
    lab = relabel(cp.population({'toy': ctx}, 'toy'), 'wall_seconds')
    assert lab['currency'] == 'wall_seconds'
    assert 'frontier_budget_s' in lab and 'frontier_budget_cpu_s' not in lab
    assert 'mean_s' in lab['prices']['RR'] and 'mean_cpu_s' not in lab['prices']['RR']
    # conversion on a synthetic pair table
    pairs = [('b', 2.0, 2.2, True, 'verified'), ('b', 0.0, 0.0, False, 'truncated'),
             ('b', 10.0, 10.5, False, 'lean_error')]
    conv = conversion(pairs)
    assert conv['rows_total'] == 3 and conv['rows_zero_cpu'] == 1, conv['rows_total']
    assert conv['ratio']['n'] == 2 and abs(conv['ratio']['median'] - 1.075) < 1e-9
    assert conv['totals']['wall_s'] == 12.7 and conv['failed_share']['cpu'] == 10.0 / 12.0
    print('wall_price self-test passed')


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('--out')
    ap.add_argument('--no-probe', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    res = run(out=a.out, with_probe=not a.no_probe)
    print(json.dumps(dict(gate=res['gate'], conversion=res['conversion']['ratio'],
                          fleet=res['conversion']['fleet'],
                          compare=res['compare'], probe=res['probe'],
                          compute=res['compute']), default=float)[:6000])
    return 0


if __name__ == '__main__':
    sys.exit(main())
