#!/usr/bin/env python3
"""351 post-hoc: what differs between the two directions? Descriptive only, not pre-registered.

Reads the same sealed banks as the frozen read and reports (a) proof-body length and mean agreement
per bank, (b) the per-theorem correlation between the cross-model AUROC and the reference pool's
solved share. No verdict is changed; nothing here may override PLAN.md's rule.

  python3 experiments/351-cross-pool/posthoc.py
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from leansignal.analysis.cross_pool import DIRECTIONS, load_pool, pair_auroc, theorem_rows  # noqa: E402


def corr_ci(a, b, boot=2000, seed=351):
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(a), size=(boot, len(a)))
    reps = [np.corrcoef(a[i], b[i])[0, 1] for i in idx]
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return [float(lo), float(hi)]


def main():
    pools, out = {}, {}
    for bank in DIRECTIONS:
        pools[bank] = load_pool(bank)[0]
    common = sorted(set(pools[DIRECTIONS[0]]) & set(pools[DIRECTIONS[1]]))
    for target, ref in ((DIRECTIONS[0], DIRECTIONS[1]), (DIRECTIONS[1], DIRECTIONS[0])):
        name = target.split('-')[0]
        body, cross, within, rows = [], [], [], []
        for th in common:
            pool = pools[target][th]
            if not (0 < sum(a['passed'] for a in pool.values()) < len(pool)):
                continue
            feats = theorem_rows(pool, pools[ref][th])
            ref_rate = sum(a['passed'] for a in pools[ref][th].values()) / len(pools[ref][th])
            c, p = pair_auroc(feats, 'cross')
            rows.append((c / p, ref_rate, len(pools[ref][th]), len(pool)))
            cross += [f['cross'] for f in feats]
            within += [f['within'] for f in feats]
        a = np.array([r[0] for r in rows])
        rr = np.array([r[1] for r in rows])
        out[name] = dict(theorems=len(rows), mean_cross_agree=float(np.mean(cross)),
                         mean_within_agree=float(np.mean(within)),
                         mean_body_tokens=float(np.mean([len(pools[target][t][s]['code'].split())
                                                         for t in common for s in pools[target][t]])),
                         corr_cross_auroc_vs_ref_solved=float(np.corrcoef(a, rr)[0, 1]),
                         corr_ci95=corr_ci(a, rr),
                         ref_solved_share=float(rr.mean()),
                         cross_auroc_sd=float(a.std()))
    print(json.dumps(out, indent=2))
    Path(__file__).with_name('posthoc.json').write_text(json.dumps(out, indent=2) + '\n')


if __name__ == '__main__':
    main()
