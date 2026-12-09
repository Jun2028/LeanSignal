#!/usr/bin/env python3
"""347 follow-up (post hoc, descriptive): does text5 rank attempts beyond proof length?

The frozen read found text5 AUROC 0.665 on the ProofNet# bank and the length signal (`body`,
shorter passes) 0.636, with attempt-level Spearman(text5, body) = -0.30. This script asks whether
text5 carries information beyond length: a within-theorem linear probability model of `passed` on
standardised log body and standardised text5 (theorem fixed effects removed by demeaning), with a
theorem-clustered bootstrap. It is **post hoc** and changes no frozen verdict; it runs on the
Goedel miniF2F bank as a comparator because that bank's text5 read is already public.
"""
import json
import sys

import numpy as np

from leansignal.analysis.attempt_shape import load_sealed
from leansignal.analysis.attempt_shape_pn import load as load_pn

BOOT, SEED = 4000, 347


def standardise_within(table, key):
    out = {}
    for name, rows in table.items():
        v = np.array([r[key] for r in rows], float)
        out[name] = (v - v.mean()) / (v.std() if v.std() > 0 else 1.0)
    return out


def design(table):
    zt = standardise_within(table, 'text5')
    zb = standardise_within(table, 'body_log')
    y, x = [], []
    for name, rows in table.items():
        p = np.array([1.0 if r['passed'] else 0.0 for r in rows])
        y.append(p - p.mean())
        x.append(np.column_stack([zt[name], zb[name]]))
    return np.concatenate(y), np.vstack(x)


def fit(X, y):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta


def main():
    banks = {}
    pn = load_pn()[0]
    for rows in pn.values():
        for r in rows:
            r['body_log'] = float(np.log1p(r['body']))
    banks['goedel-proofnet-test'] = pn
    mini, _ = load_sealed('goedel-minif2f-test')
    for rows in mini.values():
        for r in rows:
            r['body_log'] = float(np.log1p(r['body']))
    banks['goedel-minif2f-test'] = mini

    rng = np.random.default_rng(SEED)
    out = {}
    for name, table in banks.items():
        y, X = design(table)
        beta = fit(X, y)
        names = sorted(table)
        reps = []
        for _ in range(BOOT):
            pick = rng.choice(len(names), len(names), replace=True)
            ys, xs = [], []
            for i in pick:
                n = names[i]
                p = np.array([1.0 if r['passed'] else 0.0 for r in table[n]])
                ys.append(p - p.mean())
                t = np.array([r['text5'] for r in table[n]])
                b = np.array([r['body_log'] for r in table[n]])
                t = (t - t.mean()) / (t.std() if t.std() > 0 else 1.0)
                b = (b - b.mean()) / (b.std() if b.std() > 0 else 1.0)
                xs.append(np.column_stack([t, b]))
            reps.append(fit(np.vstack(xs), np.concatenate(ys)))
        reps = np.array(reps)
        out[name] = dict(
            mixed=len(table), attempts=int(sum(len(r) for r in table.values())),
            lpm_pp_per_sd=dict(text5=round(100 * beta[0], 1), log_body=round(100 * beta[1], 1)),
            ci95_pp=dict(text5=[round(100 * x, 1) for x in np.percentile(reps[:, 0], [2.5, 97.5])],
                         log_body=[round(100 * x, 1) for x in np.percentile(reps[:, 1], [2.5, 97.5])]))
    print(json.dumps(out, indent=2))


if __name__ == '__main__':
    sys.exit(main())
