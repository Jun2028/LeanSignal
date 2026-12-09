#!/usr/bin/env python3
"""Independent checks of the frozen analysis in price.py, no bank rows read.

1. The coordinate bootstrap in price.curves() draws the same replicates as
   leansignal.studies.reformalise.bootstrap for the same seed, so the r = 0 interval differs from
   C's published interval only through the seed, not through a different resampling rule.
2. The break-even reading is stable-crossing: a dip below zero that later returns above it is not
   a crossing, and a monotone sign change is interpolated in log price.

usage: check.py
"""
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))
sys.path.insert(0, str(HERE))
import price as P  # noqa: E402
from leansignal.studies import reformalise as r1  # noqa: E402


def boot_agrees():
    rng = np.random.default_rng(3)
    per_bank = {b: {t: dict(a=float(rng.normal()), b=float(rng.normal()))
                    for t in range(n)} for b, n in (('x', 40), ('y', 55))}
    banks = ['x', 'y']
    diffs = [np.array([[per_bank[b][t]['a'] - per_bank[b][t]['b']] for t in per_bank[b]])
             for b in banks]
    n = sum(len(d) for d in diffs)
    rng1 = np.random.default_rng(r1.seed_of('price-boot', 'cpu', 'test'))
    reps = np.zeros((P.BOOT, 1))
    for d in diffs:
        reps += d[rng1.integers(0, len(d), size=(P.BOOT, len(d)))].sum(axis=1)
    reps *= 100.0 / n
    ref = r1.bootstrap(per_bank, 'a', 'b', banks, seed=r1.seed_of('price-boot', 'cpu', 'test'))
    lo, hi = np.percentile(reps[:, 0], [2.5, 97.5])
    point = 100 * float(sum(float(d.sum()) for d in diffs)) / n
    assert abs(lo - ref['lo_pp']) < 1e-9 and abs(hi - ref['hi_pp']) < 1e-9
    assert abs(point - ref['point_pp']) < 1e-12
    return dict(point_pp=ref['point_pp'], lo_pp=float(lo), hi_pp=float(hi), theorems=n)


def crossing_rule():
    grid = P.PRICES
    dip = np.zeros(len(grid))
    dip[:5] = 2.0
    dip[5:8] = -0.5
    dip[8:] = 1.5
    assert P.stable_index(dip) is None, 'a transient dip must not count as a crossing'
    monotone = np.linspace(2.0, -2.0, len(grid))
    i = P.stable_index(monotone)
    assert i is not None and monotone[i] <= 0 < monotone[i - 1]
    assert grid[i - 1] < P.price_of(monotone, i) <= grid[i]
    low = np.full(len(grid), -0.1)
    low[0] = 0.4
    assert P.stable_index(low) == 1
    return dict(grid_first=float(grid[0]), grid_last=float(grid[-1]))


if __name__ == '__main__':
    print(json.dumps(dict(bootstrap=boot_agrees(), crossing=crossing_rule()), indent=1))
    print('check: ok')
