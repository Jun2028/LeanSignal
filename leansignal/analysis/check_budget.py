#!/usr/bin/env python3
"""The verifier's per-check budget: a cap frontier and its effect on a frozen replay (254).

The frozen verifier policy prices a Lean check by its own measured CPU seconds (016, C 224).
This module asks what a *different* per-check budget would cost and solve, holding the bank fixed:

  frontier(theorems, caps)   for each cap c: solved theorems, verifier CPU-s, CPU per solved theorem
  choose_caps(table)         the two caps the record freezes (no solution lost / half the bill)
  bill(theorems)             where the measured CPU-s go: failed checks, never-solved theorems, the tail
  cap_items(items, c)        F1/C's replay items under a cap: a pass above c becomes a failure,
                             every cost becomes min(cost, c)
  capped_budget(costs, c)    C's per-theorem CPU budget at a cap

`theorems` is a list of dicts, one per theorem, with parallel list entries per attempt:
`cost` (measured Lean CPU-s; 0 when Lean never ran), `passed` (a `True` verdict), `check`
(the row reached Lean). A row that reached Lean carries its measured cost in these banks.

Assumption, stated in the record: a recorded cost is deterministic, so a passing check above the
cap cannot finish under it. Costs are one host's measurements under the banks' policy; nothing
here re-runs Lean.

Commands:
  --self-test   hand-computed synthetic checks (no data files)
"""
import argparse
import math

CAPS = (3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 12.0, 14.0, 17.0, 20.0, 25.0, 30.0,
        40.0, 50.0, 65.0, 80.0, 100.0, 150.0, 300.0)


def rows(theorems):
    """(theorem index, cost, passed, checked) per attempt, costs clipped at 0."""
    for i, t in enumerate(theorems):
        for s, c in enumerate(t['cost']):
            yield i, max(0.0, float(c)), bool(t['passed'][s]), bool(t['check'][s])


def frontier(theorems, caps=CAPS):
    """Per cap: solved theorems, verifier CPU-s (sum of min(cost, cap)), CPU per solved theorem.

    A theorem is solved under a cap when it has a passing check whose cost is at or below it.
    `solved_share` and `cpu_share` are relative to the largest cap, the frozen policy: no recorded
    check in these banks exceeds the 300 CPU-s backstop.
    """
    caps = sorted(float(c) for c in caps)
    cap_max = caps[-1]
    per_theorem = [[(max(0.0, float(c)), bool(t['passed'][s])) for s, c in enumerate(t['cost'])]
                   for t in theorems]
    every_cost = [c for t in per_theorem for c, _ in t]
    ref_solved = sum(1 for t in per_theorem if any(ok and c <= cap_max for c, ok in t))
    ref_cpu = sum(min(c, cap_max) for c in every_cost)
    out = dict(caps=caps, theorems=len(theorems), attempts=len(every_cost),
               checks=sum(1 for t in theorems for k in t['check'] if k),
               solved=[], cpu=[], cpu_per_solved=[], solved_share=[], cpu_share=[])
    for cap in caps:
        solved = sum(1 for t in per_theorem if any(ok and c <= cap for c, ok in t))
        cpu = sum(min(c, cap) for c in every_cost)
        out['solved'].append(solved)
        out['cpu'].append(cpu)
        out['cpu_per_solved'].append(cpu / solved if solved else float('nan'))
        out['solved_share'].append(solved / ref_solved if ref_solved else float('nan'))
        out['cpu_share'].append(cpu / ref_cpu if ref_cpu else float('nan'))
    out['ref'] = dict(cap=cap_max, solved=ref_solved, cpu=ref_cpu,
                      cpu_per_solved=ref_cpu / ref_solved if ref_solved else float('nan'))
    return out


def choose_caps(table):
    """The record's two caps, from fixed rules: the smallest cap that loses no solved theorem,
    and the smallest cap whose bill is at most half the frozen policy's (None if no cap is)."""
    caps, solved, cpu = table['caps'], table['solved'], table['cpu']
    no_loss = next((c for c, n in zip(caps, solved) if n == table['ref']['solved']), caps[-1])
    half = next((c for c, b in zip(caps, cpu) if b <= 0.5 * table['ref']['cpu']), None)
    return {'no_loss': no_loss, 'half_bill': half}


def bill(theorems, tail=0.1):
    """Where the measured verifier CPU-s go (exploratory in the record, not confirmatory)."""
    all_rows = list(rows(theorems))
    total = sum(c for _, c, _, _ in all_rows)
    failed = sum(c for _, c, passed, _ in all_rows if not passed)
    never = sum(c for i, c, _, _ in all_rows
                if not any(bool(p) for p in theorems[i]['passed']))
    costs = sorted((c for _, c, _, _ in all_rows), reverse=True)
    k = max(1, int(math.ceil(tail * len(costs)))) if costs else 0
    top = sum(costs[:k])
    return dict(cpu_total=total, checks=len(costs), theorems=len(theorems),
                zero_cost_checks=sum(1 for c in costs if c == 0.0),
                checks_over_60s=sum(1 for c in costs if c > 60.0),
                cpu_failed=failed,
                cpu_failed_share=failed / total if total else 0.0,
                cpu_never_solved=never,
                cpu_never_solved_share=never / total if total else 0.0,
                tail_fraction=k / len(costs) if costs else 0.0,
                cpu_top_tail=top, cpu_top_tail_share=top / total if total else 0.0)


def quantiles(values, qs=(0.1, 0.5, 0.9)):
    """Nearest-rank quantiles of a list (empty -> NaN)."""
    vals = sorted(float(v) for v in values)
    out = {}
    for q in qs:
        key = 'p%d' % round(100 * q)
        out[key] = (float('nan') if not vals
                    else vals[min(len(vals) - 1, max(0, int(math.ceil(q * len(vals))) - 1))])
    return out


def cap_items(items, cap):
    """C's replay items (generated, prefix, passed, cpu, checkable) under a per-check cap."""
    cap = float(cap)
    return [(g, p, bool(ok) and float(cpu) <= cap, min(float(cpu), cap), chk)
            for g, p, ok, cpu, chk in items]


def capped_budget(costs, cap, equivalents=16, samples=16):
    """C's per-theorem CPU budget at a cap: `equivalents` x the theorem's mean capped fresh check."""
    capped = [min(max(0.0, float(c)), float(cap)) for c in costs]
    return (sum(capped) * equivalents / samples) if capped else 0.0


def bootstrap_frontier(theorems, caps=CAPS, reps=2000, seed=0):
    """Theorem-clustered percentile intervals for solved_share and cpu_share at every cap.

    The per-theorem indicators are built once (`S` solved-at-cap, `C` capped CPU at cap); a resample
    is then one index pass over them, which is the same estimator as resampling the theorems and
    replaying the frontier, at a fraction of the cost.
    """
    import numpy as np

    caps = sorted(float(c) for c in caps)
    n = len(theorems)
    S = np.zeros((n, len(caps)))
    C = np.zeros((n, len(caps)))
    for i, t in enumerate(theorems):
        cost = np.array([max(0.0, float(c)) for c in t['cost']], float)
        passed = np.array([bool(p) for p in t['passed']], bool)
        for j, cap in enumerate(caps):
            S[i, j] = 1.0 if bool((passed & (cost <= cap)).any()) else 0.0
            C[i, j] = float(np.minimum(cost, cap).sum())
    rng = np.random.default_rng(seed)
    shares_s, shares_c = [], []
    chunk = 200
    for _ in range(0, reps, chunk):
        idx = rng.integers(0, n, size=(min(chunk, reps - _), n))
        s = S[idx].sum(axis=1)                     # (rows, caps)
        c = C[idx].sum(axis=1)
        with np.errstate(invalid='ignore', divide='ignore'):
            shares_s.append(s / s[:, -1:])
            shares_c.append(c / c[:, -1:])
    ss = np.vstack(shares_s)
    cs = np.vstack(shares_c)
    # A replicate whose top-cap totals are empty carries no share; it is dropped by nanpercentile.
    slo, shi = np.nanpercentile(ss, [2.5, 97.5], axis=0)
    clo, chi = np.nanpercentile(cs, [2.5, 97.5], axis=0)
    return dict(caps=caps, reps=reps, solved_share_lo=slo.tolist(), solved_share_hi=shi.tolist(),
                cpu_share_lo=clo.tolist(), cpu_share_hi=chi.tolist())


def _bootstrap_reference(theorems, caps=CAPS, reps=2000, seed=0):
    """The slow resample-and-replay the vectorised estimator must agree with (self-test only)."""
    import numpy as np

    caps = sorted(float(c) for c in caps)
    n = len(theorems)
    cost = [[max(0.0, float(c)) for c in t['cost']] for t in theorems]
    passed = [[bool(p) for p in t['passed']] for t in theorems]
    rng = np.random.default_rng(seed)
    ss = np.zeros((reps, len(caps)))
    cs = np.zeros((reps, len(caps)))
    for r in range(reps):
        idx = rng.integers(0, n, n)
        ref = sum(1 for i in idx if any(p and c <= caps[-1] for c, p in zip(cost[i], passed[i])))
        tot = sum(min(c, caps[-1]) for i in idx for c in cost[i]) or 1.0
        for j, cap in enumerate(caps):
            sol = sum(1 for i in idx if any(p and c <= cap for c, p in zip(cost[i], passed[i])))
            ss[r, j] = sol / ref if ref else np.nan
            cs[r, j] = sum(min(c, cap) for i in idx for c in cost[i]) / tot
    return (np.nanpercentile(ss, [2.5, 97.5], axis=0), np.nanpercentile(cs, [2.5, 97.5], axis=0))


def self_test():
    """Hand-computed synthetic cases, including the one that would catch an unflipped verdict."""
    # Three theorems, four attempts each. T1 solves twice (1.5 s, 12 s); T2 never; T3 solves late (25 s).
    th = [
        dict(cost=[1.5, 12.0, 3.0, 0.0], passed=[True, False, False, False],
             check=[True, True, True, False]),
        dict(cost=[4.0, 40.0, 100.0, 7.0], passed=[False, False, False, False],
             check=[True, True, True, True]),
        dict(cost=[25.0, 2.0, 60.0, 5.0], passed=[True, False, False, False],
             check=[True, True, True, True]),
    ]
    t = frontier(th, caps=(10.0, 20.0, 300.0))
    # cap 10: T1 solves (1.5), T2 no, T3 no (25 > 10) -> 1; cpu = min sums = 1.5+10+3+0 +4+10+10+7 +10+2+10+5
    assert t['solved'] == [1, 1, 2], t['solved']
    assert abs(t['cpu'][0] - (1.5 + 10 + 3 + 0 + 4 + 10 + 10 + 7 + 10 + 2 + 10 + 5)) < 1e-9, t['cpu']
    # cap 20: T1 solves; T3 still 25 > 20 -> 1. The bill moves on 12.0 (+2), 40.0, 100.0, 25.0
    # and 60.0 (+10 each) as each clip rises from 10 to 20.
    assert abs(t['cpu'][1] - (t['cpu'][0] + 2 + 10 + 10 + 10 + 10)) < 1e-9, t['cpu']
    # ref (300): T1 and T3 solved; cpu = total measured cost
    assert t['ref']['solved'] == 2 and abs(t['ref']['cpu'] - sum(th[0]['cost'] + th[1]['cost'] + th[2]['cost'])) < 1e-9
    assert choose_caps(t)['no_loss'] == 300.0
    assert choose_caps(dict(t, cpu=[t['ref']['cpu'] * 0.4, t['ref']['cpu'] * 0.6, t['ref']['cpu']],
                            caps=[10.0, 20.0, 300.0]))['half_bill'] == 10.0
    # bill: failed checks are every row but the two passes (1.5 and 25)
    b = bill(th)
    total = sum(th[0]['cost']) + sum(th[1]['cost']) + sum(th[2]['cost'])
    assert abs(b['cpu_total'] - total) < 1e-9
    assert abs(b['cpu_failed'] - (total - 1.5 - 25.0)) < 1e-9
    assert abs(b['cpu_never_solved'] - sum(th[1]['cost'])) < 1e-9
    assert b['zero_cost_checks'] == 1 and b['checks'] == 12
    # cap_items flips a pass whose cost is above the cap and leaves a failure a failure
    items = [(100, 0, True, 25.0, True), (50, 0, False, 40.0, True), (0, 0, False, 0.0, False)]
    got = cap_items(items, 20.0)
    assert got[0][2] is False and got[0][3] == 20.0
    assert got[1][2] is False and got[1][3] == 20.0
    assert got[2] == (0, 0, False, 0.0, False)
    assert abs(capped_budget([25.0, 2.0, 60.0, 5.0], 20.0) - (20 + 2 + 20 + 5)) < 1e-9
    assert quantiles([1.0, 2.0, 3.0, 4.0]) == {'p10': 1.0, 'p50': 2.0, 'p90': 4.0}
    ci = bootstrap_frontier(th, caps=(10.0, 300.0), reps=40, seed=7)
    assert ci['solved_share_lo'][1] == 1.0 and ci['cpu_share_hi'][1] == 1.0
    # The vectorised estimator must be the slow resample-and-replay, not an approximation of it.
    import numpy as np
    rng = np.random.default_rng(11)
    bank = [dict(cost=list(np.round(rng.lognormal(1.0, 0.8, 16), 3)),
                 passed=[bool(x) for x in rng.random(16) < 0.35],
                 check=[True] * 16) for _ in range(30)]
    grid = (5.0, 15.0, 300.0)
    fast = bootstrap_frontier(bank, caps=grid, reps=60, seed=3)
    (slo, shi), (clo, chi) = _bootstrap_reference(bank, caps=grid, reps=60, seed=3)
    for a, b in ((fast['solved_share_lo'], slo), (fast['solved_share_hi'], shi),
                 (fast['cpu_share_lo'], clo), (fast['cpu_share_hi'], chi)):
        assert np.allclose(a, b, atol=1e-9), (a, b)
    print('check_budget self-test: ok')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args(argv)
    if args.self_test:
        self_test()
        return 0
    parser.print_help()
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
