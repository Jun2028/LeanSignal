#!/usr/bin/env python3
"""323 post-hoc budget read: how much of the 16-sample recall an early stop would keep.

The frozen plan fixes the primary at 16 samples and asks for the cumulative curve over the
samples in their seed order (PLAN.md reading 1). That curve is one ordering of the draws; a
loop that stopped after k samples would have a random k-subset, not the first k seeds. This
script reports both, from the same frozen verify rows and without any new generation:

  * the seed-order curve the frozen analysis reports (for comparison), and
  * the exchangeable curve: for a theorem with h verified disproofs among its N draws, the
    number of hits in a uniformly random k-subset is hypergeometric, so
    P(at least one) = 1 - C(N-h, k) / C(N, k), and the expected number of the split's
    statements caught at budget k is the sum over statements.

The second curve is a *descriptive* subsampling read: it assumes the per-theorem samples are
exchangeable (they are seeded iid draws), and it conditions on the observed hit counts. It is
not the 16-sample primary, it does not touch the test split, and it adds no compute. Reading
it costs CPU only.

  python3 experiments/323-negation/budget_read.py                        # valid half, writes json
  python3 experiments/323-negation/budget_read.py --split test --print   # once the test half is read
  python3 experiments/323-negation/budget_read.py --run cued-true        # guard arm, same read

The work folder is outside Git (`work/leansignal-323`); nothing here is committed
except this script and its small `budget_read.json`.
"""
import argparse
import json
import math
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from leansignal.studies import negation  # noqa: E402

OUT = REPO / 'experiments/323-negation/budget_read.json'
BUDGETS = (1, 2, 4, 6, 8, 10, 12, 14, 16)


def p_hit(h, k, n):
    """P(at least one hit) in a uniform k-subset of a theorem's n draws with h hits."""
    if h <= 0:
        return 0.0
    return 1.0 - math.comb(n - h, k) / math.comb(n, k)


def poisson_binomial(probs):
    """Exact count distribution of independent Bernoulli(probs)."""
    dist = [1.0]
    for p in probs:
        nxt = [0.0] * (len(dist) + 1)
        for i, d in enumerate(dist):
            nxt[i] += d * (1.0 - p)
            nxt[i + 1] += d * p
        dist = nxt
    return dist


def interval(dist):
    lo = hi = None
    acc = 0.0
    for i, d in enumerate(dist):
        acc += d
        if lo is None and acc >= 0.025:
            lo = i
    acc = 0.0
    for i in range(len(dist) - 1, -1, -1):
        acc += dist[i]
        if hi is None and acc >= 0.025:
            hi = i
    return [lo, hi]


def build(work, run, split):
    rows = negation.verified_by_statement(work / run)
    rows = {name: r for name, r in rows.items() if split in ('all', r['split'])}
    if not rows:
        raise SystemExit('%s/%s: no rows' % (run, split))
    n = negation.SAMPLES[run]
    partial = [name for name, r in rows.items() if len(r['seen']) != n]
    if partial:
        raise SystemExit('%s/%s: %d of %d statements have fewer than %d verified draws (first %r); '
                         'the budget read needs the complete arm' % (
                             run, split, len(partial), len(rows), n, partial[0]))
    hits = {name: sorted(r['hits']) for name, r in rows.items()}
    total = len(rows)
    verified = sum(1 for r in rows.values() if r['verified'])

    seed = [sum(1 for r in rows.values() if any(s < k for s in r['hits'])) for k in range(1, n + 1)]
    expected = []
    for k in range(1, n + 1):
        probs = [p_hit(len(r['hits']), k, n) for r in rows.values()]
        dist = poisson_binomial(probs)
        mean = sum(p * i for i, p in enumerate(dist))
        expected.append(dict(k=k, statements=mean, rate=100.0 * mean / total,
                             ci95=[interval(dist)[0], interval(dist)[1]],
                             seed_order_statements=seed[k - 1]))
    if abs(expected[-1]['statements'] - verified) > 1e-9:
        raise SystemExit('internal check failed: expected %r statements at k=%d, verified %r' % (
            expected[-1]['statements'], n, verified))

    table = {b: next(e for e in expected if e['k'] == b) for b in BUDGETS if b <= n}
    return dict(
        issue=323, run=run, split=split, primary_k=n, statements=total, verified_statements=verified,
        method=('descriptive post-hoc subsampling read of the frozen verify rows; samples are '
                'exchangeable within a theorem, so a k-sample budget catches a theorem with '
                'probability 1 - C(N-h,k)/C(N,k); the interval is the exact Poisson-binomial '
                '95% interval conditional on the observed per-theorem hit counts'),
        budgets=table,
        curve=expected,
        per_theorem={r['original']: dict(hits=len(r['hits']), samples=len(r['seen']),
                                        hit_at_8=round(p_hit(len(r['hits']), 8, n), 4),
                                        hit_at_16=round(p_hit(len(r['hits']), 16, n), 4))
                     for r in rows.values()},
        half_budget=dict(
            k=n // 2,
            share_of_full_recall=100.0 * expected[n // 2 - 1]['statements'] / verified if verified else None,
            statements_lost=verified - expected[n // 2 - 1]['statements']),
        note=('the frozen analysis reports the seed-order curve; this file adds the exchangeable '
              'curve for a stopping budget. Neither is a verdict on the study; the 16-sample '
              'statement rate remains the primary.'),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--work', type=Path, default=negation.WORK)
    p.add_argument('--run', default='cued-false', choices=list(negation.RUNS))
    p.add_argument('--split', default='valid', choices=['valid', 'test', 'all'])
    p.add_argument('--print', dest='print_only', action='store_true')
    args = p.parse_args()
    doc = build(args.work, args.run, args.split)
    text = json.dumps(doc, indent=1) + '\n'
    if args.print_only:
        print(text, end='')
        return
    OUT.write_text(text)
    b = doc['budgets']
    print('wrote %s: %s/%s, %d statements, %d verified at k=%d' % (
        OUT.relative_to(REPO), doc['run'], doc['split'], doc['statements'],
        doc['verified_statements'], doc['primary_k']))
    for k in (4, 8, 12, 16):
        if k in b:
            print('  k=%2d: %.2f statements (%.1f%%), exact 95%% [%d, %d], seed order %d' % (
                k, b[k]['statements'], b[k]['rate'], b[k]['ci95'][0], b[k]['ci95'][1],
                b[k]['seed_order_statements']))
    print('  half budget: %.1f%% of the full recall kept, %.2f statements lost' % (
        doc['half_budget']['share_of_full_recall'], doc['half_budget']['statements_lost']))


if __name__ == '__main__':
    main()
