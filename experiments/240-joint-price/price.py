#!/usr/bin/env python3
"""Price generated tokens and Lean checks in one budget: where does re-formalisation reverse?

C (224) re-prices F1's (176) frozen replay in three separate currencies and the ranking flips.
This script keeps the arms, seeds, orderings, prefix charge and stop rule and gives both arms one
composite budget:

    cost_r(item) = generated + 0.3 * prefix + r * resource
    B(r)        = 16 * mean_generated_tokens + r * C's resource budget

so r = 0 is exactly C's token row and r -> infinity is exactly C's CPU-16 (or checks-16) row.
The two axes price resource as measured compile CPU-seconds (primary) and as one Lean check per
checkable candidate (secondary). The output is the curve between C's two endpoints, the price at
which its sign changes, and the join against C's published rows.

usage: price.py run --out price.json
       price.py self-test

Post hoc and descriptive: F1 already opened the sealed bank; no new label, generation or compile
happens here.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'experiments' / '224-verifier-currency'))

import currency as C  # noqa: E402  frozen C loader, sequences and input manifests
from leansignal.studies import reformalise as r1  # noqa: E402

AXES = ('cpu', 'calls')
ORDERINGS = 200
BOOT = r1.BOOT
TOKEN_BUDGET = C.TOKEN_BUDGET
CHARGE = C.TOKEN_CHARGE
CALL_BUDGET = C.CALL_BUDGETS[-1]
PRICES = np.concatenate([[0.0], np.geomspace(1.0, 1e7, 40)])
LABELS = C.LABELS
JOIN_TOKEN = 'U-fresh|tokens|%d|%g' % (TOKEN_BUDGET, CHARGE)
JOIN_RES = {'cpu': 'U-fresh|cpu|%d|0' % CALL_BUDGET, 'calls': 'U-fresh|calls|%d|0' % CALL_BUDGET}
FIELDS = ('solved', 'tokens', 'checks', 'cpu')
sha = C.sha


def trial(items, grid, axis, b0, base):
    """Vectorised F1 walk over the price grid: dict of four (len(grid),) arrays. Cost is
    generated + charge * prefix + r * resource; the walk stops before the first item that would
    exceed b0 + r * base, and at the first success."""
    n = len(items)
    g = np.fromiter((it[0] for it in items), float, n)
    pref = np.fromiter((it[1] for it in items), float, n)
    cpu = np.fromiter((it[3] for it in items), float, n)
    chk = np.fromiter((1.0 if it[4] else 0.0 for it in items), float, n)
    passed = np.fromiter((bool(it[2]) for it in items), bool, n)
    tok = g + CHARGE * pref
    res = cpu if axis == 'cpu' else chk
    cum_tok, cum_gen = np.cumsum(tok), np.cumsum(g)
    cum_res = np.cumsum(res)
    cum_cpu, cum_chk = np.cumsum(cpu), np.cumsum(chk)
    cost = cum_tok[None, :] + grid[:, None] * cum_res[None, :]
    limit = b0 + grid * base
    k = (cost <= (limit * (1 + 1e-9))[:, None]).sum(axis=1)
    # the reachable prefix is contiguous because cumulative cost is non-decreasing
    pass_cum = np.cumsum(passed)
    ok = np.zeros(len(grid), bool)
    reach = k > 0
    ok[reach] = pass_cum[np.maximum(k[reach] - 1, 0)] > 0
    first = int(np.argmax(passed)) if bool(passed.any()) else n
    end = np.where(reach, np.minimum(k - 1, first), -1)

    def gather(cum):
        out = np.zeros(len(grid))
        pos = end >= 0
        out[pos] = cum[end[pos]]
        return out
    return dict(solved=ok, tokens=gather(cum_gen), checks=gather(cum_chk), cpu=gather(cum_cpu))


def bank_scores(bank, orderings=ORDERINGS):
    """{theorem: {axis: {policy: {field: (len(PRICES),)}}}}, averaged over the seeded orderings,
    plus `_coverage` and `_mean_tokens`."""
    data, coverage, _ = C.theorem_data(bank)
    out = {}
    for name, t in sorted(data.items()):
        rng = np.random.default_rng(r1.seed_of('f1-replay', bank, name))
        b0 = TOKEN_BUDGET * (sum(t['c']) / len(t['c']))
        base = {'cpu': float(sum(t['cpu'])), 'calls': float(CALL_BUDGET)}
        acc = {axis: {pol: {f: np.zeros(len(PRICES)) for f in FIELDS}
                      for pol in ('fresh', 'U')} for axis in AXES}
        for _ in range(orderings):
            seq = C.sequences(t, rng)
            for pol in ('fresh', 'U'):
                for axis in AXES:
                    got = trial(seq[pol], PRICES, axis, b0, base[axis])
                    for f in FIELDS:
                        acc[axis][pol][f] += got[f]
        out[name] = {axis: {pol: {f: acc[axis][pol][f] / orderings for f in FIELDS}
                            for pol in ('fresh', 'U')} for axis in AXES}
    out['_coverage'] = coverage
    out['_mean_tokens'] = float(np.mean([sum(t['c']) / len(t['c']) for t in data.values()]))
    return out


def theorem_rows(per_bank, bank):
    return [t for name, t in per_bank[bank].items() if not name.startswith('_')]


def curves(per_bank, banks, axis, label):
    """Point contrast curve and its theorem-clustered paired bootstrap replicates."""
    diffs = [np.array([t[axis]['U']['solved'] - t[axis]['fresh']['solved']
                       for t in theorem_rows(per_bank, b)]) for b in banks]
    n = sum(len(d) for d in diffs)
    point = 100 * sum(d.sum(axis=0) for d in diffs) / n
    rng = np.random.default_rng(r1.seed_of('price-boot', axis, label))
    reps = np.zeros((BOOT, len(PRICES)))
    for d in diffs:
        idx = rng.integers(0, len(d), size=(BOOT, len(d)))
        reps += d[idx].sum(axis=1)
    reps *= 100.0 / n
    lo, hi = np.percentile(reps, [2.5, 97.5], axis=0)
    return point, lo, hi, reps


def stable_index(v):
    """First index at or after which v stays <= 0, or None (-1 per row); v is 1-D or 2-D."""
    neg = v <= 0
    stable = np.flip(np.logical_and.accumulate(np.flip(neg, axis=-1), axis=-1), axis=-1)
    ok = stable.any(axis=-1)
    idx = np.argmax(stable, axis=-1)
    if v.ndim == 1:
        return int(idx) if bool(ok) else None
    return np.where(ok, idx, -1)


def price_of(v, idx):
    """Interpolate the price at a stable crossing index (None / -1 = no crossing)."""
    if v.ndim == 1:
        if idx is None:
            return float('inf')
        i = idx
        if i == 0 or v[0] <= 0:
            return 0.0
        return interp(PRICES[i - 1], PRICES[i], v[i - 1], v[i])
    out = np.full(len(v), np.inf)
    for j, i in enumerate(idx):
        if i < 0:
            continue
        out[j] = 0.0 if (i == 0 or v[j][0] <= 0) else interp(PRICES[i - 1], PRICES[i],
                                                              v[j][i - 1], v[j][i])
    return out


def interp(r0, r1, p0, p1):
    t = p0 / (p0 - p1) if p0 != p1 else 0.0
    if r0 == 0:
        return float(r1 * t)
    return float(10 ** (np.log10(r0) + t * (np.log10(r1) - np.log10(r0))))


def crossing(point, lb, reps):
    """Break-even price (point curve), evidence price (95% lower bound), replicate interval."""
    i_point = stable_index(point)
    cross = price_of(reps, stable_index(reps))
    finite = cross[np.isfinite(cross)]
    return dict(
        break_even_r=price_of(point, i_point),
        break_even_lo=float(np.percentile(finite, 2.5)) if len(finite) else None,
        break_even_hi=float(np.percentile(finite, 97.5)) if len(finite) else None,
        break_even_finite_share=float(len(finite) / len(cross)),
        evidence_r=price_of(lb, stable_index(lb)),
        end_pp=float(point[-1]),
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('phase', choices=('run', 'self-test'))
    ap.add_argument('--out', default=str(HERE / 'price.json'))
    ap.add_argument('--replicates', type=int, default=ORDERINGS)
    a = ap.parse_args()
    if a.phase == 'self-test':
        return self_test()
    freeze = json.load(open(HERE / 'freeze.json'))
    want = freeze['inputs']
    gens_verify = [p for run in C.BANK_RUNS.values()
                   for sub in ('gen/test', 'verify/test')
                   for p in sorted((C.RUNS / run / sub).glob('*.jsonl'))]
    if C.manifest(C.RUNS, gens_verify)['sha256'] != want['gens_verify']['sha256']:
        raise SystemExit('the bank gen/verify rows drifted from freeze.json')
    if C.manifest(C.BLOCKS, sorted(C.BLOCKS.glob('blocks-*.jsonl')))['sha256'] != want['blocks']['sha256']:
        raise SystemExit('the reduced block rows drifted from freeze.json')
    for key in ('c_currency', 'c_code', 'reformalise', 'reformalise_f1'):
        if want[key]['sha256'] != sha(ROOT / want[key]['path'] if not want[key]['path'].startswith('/')
                                      else want[key]['path']):
            raise SystemExit('frozen code or join input drifted: ' + key)
    per_bank = {bank: bank_scores(bank, a.replicates) for bank in C.BANKS}
    published = json.load(open(C.HERE / 'currency.json'))
    out = dict(
        analysis='joint-price', date='2026-11-23', post_hoc=True,
        replicates=a.replicates, boot=BOOT,
        question="At what exchange rate between generated tokens and Lean CPU (or Lean checks) "
                 "does re-formalisation's U - Fresh advantage change sign?",
        definitions=dict(
            cost='generated + charge * prefix + r * resource',
            resource_cpu='measured compile cpu_seconds per candidate',
            resource_calls='1 per candidate that produced a checkable block, else 0',
            budget='16 * mean generated tokens + r * base_resource; base_resource = '
                   'sum(attempt cpu_seconds) for cpu, 16 for calls (C\'s published budgets)',
            grid='{0} U geomspace(1, 1e7, 40)',
            replay='F1 sequences, seed_of("f1-replay", bank, theorem), 200 orderings, charge 0.3',
            read='break-even = first price at or above which U - Fresh stays <= 0; evidence = '
                 'the same for the 95% lower bound',
        ),
        prices=[float(p) for p in PRICES],
        joins={}, curves={}, crossings={}, spend={}, implied={}, translation={},
    )
    for axis in AXES:
        out['curves'][axis], out['crossings'][axis], out['joins'][axis] = {}, {}, {}
        for label, banks in LABELS:
            point, lo, hi, reps = curves(per_bank, banks, axis, label)
            out['curves'][axis][label] = [
                dict(r=float(PRICES[i]), point_pp=float(point[i]), lo_pp=float(lo[i]),
                     hi_pp=float(hi[i])) for i in range(len(PRICES))]
            out['crossings'][axis][label] = crossing(point, lo, reps)
        for label, banks in LABELS:
            want0 = published['contrasts'][JOIN_TOKEN][label]['point_pp']
            want1 = published['contrasts'][JOIN_RES[axis]][label]['point_pp']
            got0 = out['curves'][axis][label][0]['point_pp']
            got1 = out['curves'][axis][label][-1]['point_pp']
            out['joins'][axis][label] = dict(r0=dict(got=got0, want=want0, delta=got0 - want0),
                                             inf=dict(got=got1, want=want1, delta=got1 - want1))
    out.update(spend_and_rates(per_bank, out['crossings']))
    out['inputs'] = want
    Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    for axis in AXES:
        print(axis, {k: (round(v['break_even_r'], 1), round(v['evidence_r'], 1),
                         round(v['end_pp'], 2)) for k, v in out['crossings'][axis].items()})
    print('joins', json.dumps(out['joins'], indent=1))


def spend_and_rates(per_bank, crossings):
    """Per label and axis: spend at r = 0, r* and 1e7; the local exchange rate implied by C's
    equal-token spend; and the per-check translation of the break-even price."""
    spend, implied, translation = {}, {}, {}
    for axis in AXES:
        spend[axis], implied[axis] = {}, {}
        for label, banks in LABELS:
            r_star = crossings[axis][label]['break_even_r']
            rows = {'r0': spend_at(per_bank, banks, axis, 0.0),
                    'rend': spend_at(per_bank, banks, axis, float(PRICES[-1]))}
            if np.isfinite(r_star):
                rows['rstar'] = spend_at(per_bank, banks, axis, r_star)
            spend[axis][label] = rows
            s0 = rows['r0']
            f, u = s0['fresh'], s0['U']
            dt = f['tokens'] - u['tokens']
            key = 'cpu' if axis == 'cpu' else 'checks'
            dr = u[key] - f[key]
            implied[axis][label] = dict(tokens_saved=dt, resource_spent=dr,
                                        tokens_per_resource=(dt / dr) if dr > 1e-12 else None)
        spend[axis]['coverage'] = per_bank['goedel-proofnet-test']['_coverage']
    cov = per_bank['goedel-proofnet-test']['_coverage']
    translation = dict(
        mean_cpu_per_block=cov['block_cpu_per_block'],
        mean_cpu_per_fresh_attempt=cov['fresh_cpu_per_attempt'],
        mean_attempt_tokens={b: per_bank[b]['_mean_tokens'] for b in C.BANKS},
    )
    for label, banks in LABELS:
        tokens_per_attempt = float(np.mean([per_bank[b]['_mean_tokens'] for b in banks]))
        r_cpu = crossings['cpu'][label]['break_even_r']
        if np.isfinite(r_cpu):
            per_check = r_cpu * cov['block_cpu_per_block']
            translation.setdefault('cpu_per_check', {})[label] = dict(
                tokens_per_attempt=tokens_per_attempt,
                break_even_tokens_per_check=per_check,
                share_of_attempt=per_check / tokens_per_attempt)
        r_call = crossings['calls'][label]['break_even_r']
        if np.isfinite(r_call):
            translation.setdefault('calls_per_check', {})[label] = dict(
                tokens_per_attempt=tokens_per_attempt,
                break_even_tokens_per_check=r_call,
                share_of_attempt=r_call / tokens_per_attempt)
    return dict(spend=spend, implied=implied, translation=translation)


def spend_at(per_bank, banks, axis, r):
    j = int(np.argmin(abs(PRICES - r)))
    out = {}
    for pol in ('fresh', 'U'):
        acc = dict(tokens=0.0, checks=0.0, cpu=0.0)
        n = 0
        for b in banks:
            for t in theorem_rows(per_bank, b):
                for f in acc:
                    acc[f] += t[axis][pol][f][j]
                n += 1
        out[pol] = {k: v / n for k, v in acc.items()}
    return out


def self_test():
    """Known-answer checks against C's own scalar walk and the crossing helpers; no bank row and
    no outcome is read."""
    rng = np.random.default_rng(7)
    samples = 16
    t = dict(c=[int(x) for x in rng.integers(100, 4000, samples)],
             cpu=[float(x) for x in rng.uniform(1, 9, samples)],
             check=[bool(x) for x in rng.integers(0, 2, samples)],
             y=[bool(x) for x in rng.integers(0, 2, samples)])
    t['blocks'] = {s: [(int(rng.integers(20, 500)), int(rng.integers(100, 3000)),
                        bool(rng.integers(0, 2)), float(rng.uniform(0.5, 9)),
                        bool(rng.integers(0, 2))) for _ in range(4)]
                   for s in range(samples) if not t['y'][s]}
    seq = C.sequences(t, np.random.default_rng(11))
    b0 = TOKEN_BUDGET * (sum(t['c']) / len(t['c']))
    for pol in ('fresh', 'U'):
        items = seq[pol]
        got = trial(items, np.array([0.0]), 'cpu', b0, float(sum(t['cpu'])))
        ref = C.walk(items, b0, 'tokens', CHARGE)
        assert got['solved'][0] == bool(ref[0]), (pol, got['solved'], ref)
        assert abs(got['tokens'][0] - ref[1]) < 1e-9 and abs(got['checks'][0] - ref[2]) < 1e-9 \
            and abs(got['cpu'][0] - ref[3]) < 1e-9, (pol, got, ref)
        got = trial(items, np.array([1e9]), 'calls', b0, float(CALL_BUDGET))
        assert got['solved'][0] == bool(C.walk(items, CALL_BUDGET, 'calls', 0)[0]), pol
        got = trial(items, np.array([1e9]), 'cpu', b0, float(sum(t['cpu'])))
        assert got['solved'][0] == bool(C.walk(items, float(sum(t['cpu'])), 'cpu', 0)[0]), pol
    v = np.array([3.0, 2.0, 1.0, 0.5, -0.5, -1.0])
    assert stable_index(v) == 4
    assert price_of(v, stable_index(v)) == interp(PRICES[3], PRICES[4], 0.5, -0.5)
    assert stable_index(np.array([-1.0, -2.0, -3.0])) == 0
    assert stable_index(np.array([1.0, -1.0, 1.0])) is None
    c = crossing(v, np.array([0.2, -0.1, -0.2, -0.3, -0.4, -0.5]), np.tile(v, (3, 1)))
    assert c['break_even_r'] > 0 and c['evidence_r'] > 0 and c['end_pp'] == -1.0
    print('self-test: ok')


if __name__ == '__main__':
    main()
