#!/usr/bin/env python3
"""348: what do the "keep the shortest/longest attempt" policies actually solve?

The sealed attempt-shape records (340, 344) read `body` (proof-body length) two ways: the
within-theorem AUROC negates it (shorter passes more often), while `policy()` keeps the attempt with
the **maximum** raw body value. The prose in 340/344/paper says the reported solved counts
are for "keeping the shortest"; they are the keep-longest counts. This script recomputes both
directions on the banks that already exist and reports the same theorem-clustered bootstrap.

Post hoc and descriptive: every bank has been read before, no result of 340/344 changes, and this
script makes no new frozen claim. It exists to correct which policy a number describes.
"""
import json
import sys
from pathlib import Path

import numpy as np

from leansignal.analysis.attempt_shape import auroc, boot_mean, interval, load_sealed
from leansignal.analysis.attempt_shape_lw import load as load_lw
from leansignal.analysis.attempt_shape_pn import load as load_pn

BOOT, SEED = 4000, 348
BANKS = {
    'goedel-minif2f-test': lambda: load_sealed('goedel-minif2f-test')[0],
    'deepseek-minif2f-test': lambda: load_sealed('deepseek-minif2f-test')[0],
    'lean-workbook-test': lambda: load_lw()[0],
    'proofnet-test': lambda: load_pn()[0],
}


def direction(table, pick_min):
    diffs = {}
    solved = expected = 0.0
    for name, rows in table.items():
        rate = sum(1 for r in rows if r['passed']) / len(rows)
        fn = min if pick_min else max
        s = 1.0 if fn(rows, key=lambda r: r['body'])['passed'] else 0.0
        diffs[name] = (s - rate, 1.0)
        solved += s
        expected += rate
    reps = boot_mean(diffs, boot=BOOT, seed=SEED)
    lo, hi = interval(reps)
    return dict(solved=solved, expected=round(expected, 3), mixed=len(table),
                gain_pp=round(100 * float(np.mean([d[0] for d in diffs.values()])), 1),
                ci95_pp=[round(100 * lo, 1), round(100 * hi, 1)])


def main():
    out = {}
    for name, loader in BANKS.items():
        table = loader()
        a = auroc(table, 'body')
        out[name] = dict(mixed=len(table), body_auroc=dict(point=round(a['point'], 3),
                                                           ci95=[round(x, 3) for x in a['ci95']],
                                                           pairs=a['pairs']),
                         keep_longest=direction(table, pick_min=False),
                         keep_shortest=direction(table, pick_min=True))
    print(json.dumps(out, indent=2))


if __name__ == '__main__':
    sys.exit(main())
