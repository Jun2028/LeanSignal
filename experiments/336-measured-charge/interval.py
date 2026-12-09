#!/usr/bin/env python3
"""Uncertainty on the measured prefix charge (336; critic finding 6, 364).

336 reports the prefix charge implied by 250's fitted service form as
**lambda ~= 0.007** (median over 9,556 U candidates; the 0.005-0.018 range is the *candidate*
spread, not an uncertainty on the fit). The seventh critic read the point estimate as carrying no
coefficient uncertainty. This script adds three things, all on the same 54 Goedel timed requests:

  - **request bootstrap** (4,000 resamples of the 54 request rows, refit each time);
  - **theorem-clustered bootstrap** (resample the (bank, theorem) clusters, all rows of a cluster
    together; the timing workload has few clusters, so this is the conservative interval);
  - **leave-one-request-out jackknife** (54 refits), a batch sensitivity with no sampling model.

Each refit is scored by the same statistic 336 reports: the median `lambda_eff` over the frozen
9,556 U candidates (prefix cost / generated-token price / prefix length), recomputed with the
candidate lengths fixed. Coefficient intervals (a, b, d and b/a) are reported beside it. A refit
whose coefficients are not all positive is the record's declared `arm_mean` fallback, not a price
form; those resamples are counted and excluded from the lambda distribution.

Seeds are fixed below, before any interval was read. Post hoc and descriptive; no generation, no
Lean, no GPU. Writes `interval.json` beside this script.
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from leansignal.studies import gpu_currency as gc
from leansignal.studies import measured_currency as mc

TIMED = Path('work/g3/work2/timing-goedel.jsonl')
N_BOOT = 4000
SEED_REQUEST, SEED_CLUSTER = 336001, 336002
Q = (2.5, 50.0, 97.5)


def candidates():
    """(generated, prefilled, prefix) for every U candidate 336 scores; lengths are frozen."""
    g, inp, p = [], [], []
    for bank in gc.GOEDEL:
        data, _ = gc.theorem_data(bank)
        for t in data.values():
            for blocks in t['blocks'].values():
                for gg, pp, _ok, _chk, ii in blocks:
                    if pp > 0:
                        g.append(gg)
                        inp.append(ii)
                        p.append(pp)
    return np.array(g, float), np.array(inp, float), np.array(p, float)


def lam_median(a, b, d, cand):
    g, inp, p = cand
    paid = b * p + d * g * (inp + g / 2) / 1e6
    return float(np.median((paid / a) / p))


def fit(rows):
    model = mc.fit(rows)
    return model['a'], model['b'], model['d']


def boot(rows, groups, cand, seed):
    rng = np.random.default_rng(seed)
    out = dict(a=[], b=[], d=[], lam=[], invalid=0)
    for _ in range(N_BOOT):
        pick = rng.integers(len(groups), size=len(groups))
        sample = [r for i in pick for r in groups[i]]
        a, b, d = fit(sample)
        if not (a > 0 and b > 0 and d > 0):
            out['invalid'] += 1
            continue
        out['a'].append(a)
        out['b'].append(b)
        out['d'].append(d)
        out['lam'].append(lam_median(a, b, d, cand))
    return out


def summary(v):
    v = np.array(v, float)
    lo, med, hi = np.percentile(v, Q)
    return dict(n=len(v), lo=float(lo), median=float(med), hi=float(hi),
                mean=float(v.mean()), sd=float(v.std(ddof=1)))


def main():
    rows = [json.loads(line) for line in TIMED.read_text().splitlines() if line.strip()]
    if len(rows) != 54:
        raise SystemExit('expected 54 timed requests, found %d' % len(rows))
    mc.service(rows[0])  # the metric fields must be present
    cand = candidates()
    point = fit(rows)
    point_lam = lam_median(*point, cand)

    # request-level resample: every row is its own group
    by_request = boot(rows, [[r] for r in rows], cand, SEED_REQUEST)

    # theorem-clustered resample: (bank, theorem) groups, all rows together
    clusters = {}
    for r in rows:
        clusters.setdefault((r['bank'], r['theorem']), []).append(r)
    by_cluster = boot(rows, list(clusters.values()), cand, SEED_CLUSTER)

    # leave-one-request-out: no sampling model, just the batch
    jack = []
    for i in range(len(rows)):
        a, b, d = fit(rows[:i] + rows[i + 1:])
        if a > 0 and b > 0 and d > 0:
            jack.append(lam_median(a, b, d, cand))

    names = ('a', 'b', 'd')
    result = dict(
        analysis='measured-charge-interval', post_hoc=True,
        seeds=dict(request=SEED_REQUEST, cluster=SEED_CLUSTER),
        resamples=N_BOOT, timed_requests=len(rows), clusters=len(clusters),
        candidates=int(len(cand[0])),
        point=dict(zip(names, (float(x) for x in point)), lambda_median=point_lam,
                   prefill_price_over_generated=point[1] / point[0]),
        request_bootstrap=dict(invalid=by_request['invalid'],
                               **{k: summary(by_request[k]) for k in (*names, 'lam')}),
        cluster_bootstrap=dict(invalid=by_cluster['invalid'],
                               **{k: summary(by_cluster[k]) for k in (*names, 'lam')}),
        jackknife=dict(n=len(jack), lambda_median=summary(jack)),
        reading=('The candidate spread is not a fit uncertainty: bootstrapping the 54 requests and '
                 'the theorem clusters puts the median lambda_eff in a narrow band around the point '
                 'estimate, and the qualitative claim (far below the frozen 0.1 cell) does not depend '
                 'on either interval. A point estimate is still what the record quotes; the talk '
                 'should say "descriptive" and avoid "resolved" unless it quotes these intervals.'),
    )
    (HERE / 'interval.json').write_text(json.dumps(result, indent=1, sort_keys=True) + '\n')
    print(json.dumps(result, indent=1, sort_keys=True))
    print('wrote', HERE / 'interval.json')


if __name__ == '__main__':
    main()
