#!/usr/bin/env python3
"""361 length control: does the pre-error hidden-state score track proof length?

Descriptive post-read control for `experiments/361-step-states`. The frozen primary compares
a failed attempt's centered state delta with the same theorem's passing sibling at the same
relative position; a failed attempt is also longer (length-only AUROC 0.634 Goedel / 0.593
DeepSeek in the sealed population), so a positive primary could be length. This script reads
the *already decided* primary and prices that confound; it changes no verdict and reads no
new outcome.

Commands:
  analyse --data D --features F --freeze Z --out O
  self-test

Requires Python 3.9+ and numpy. CPU only; no GPU, Lean or model call.
"""
import argparse
import collections
import json
from pathlib import Path

import numpy as np

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from leansignal.features.error_states import (DEV_BANKS, TEST_BANKS, boot_auroc,
                                              collect_rows, fit_direction)


def auroc(scores, labels):
    s = np.asarray(scores, float)
    y = np.asarray(labels, int)
    pos, neg = int(y.sum()), len(y) - int(y.sum())
    if pos == 0 or neg == 0:
        return None
    order = sorted(range(len(s)), key=lambda i: (s[i], i))
    ranks = [0.0] * len(s)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and s[order[j + 1]] == s[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    rsum = sum(ranks[i] for i in range(len(s)) if y[i] == 1)
    return float((rsum - pos * (pos + 1) / 2.0) / (pos * neg))


def residual_auroc(scores, lengths, labels):
    """AUROC of scores after a linear fit on log length over the same rows (no labels used)."""
    x = np.asarray(lengths, float)
    if len(set(np.round(x, 6))) < 3:
        return None
    design = np.stack([np.ones_like(x), np.log(x)], axis=1)
    coef, *_ = np.linalg.lstsq(design, np.asarray(scores, float), rcond=None)
    return auroc(np.asarray(scores, float) - design @ coef, labels)


def analyse(args):
    spec = json.loads((Path(args.data) / 'pairs.json').read_text())
    freeze = json.loads(Path(args.freeze).read_text())
    if freeze['pairs_sha256'] != spec['pairs_sha256']:
        raise SystemExit('pairs do not match the freeze')
    dev = collect_rows(spec, DEV_BANKS, Path(args.features))
    out = dict(pairs_sha256=spec['pairs_sha256'], families={})
    for fam in ('goedel', 'deepseek'):
        direction, _ = fit_direction([r for r in dev if r['family'] == fam])
        if direction is None:
            continue
        rows = collect_rows(spec, TEST_BANKS, Path(args.features))
        rows = [r for r in rows if r['family'] == fam]
        if not rows:
            continue
        spec_rows = {}
        for bank in TEST_BANKS:
            for r in spec['banks'][bank]['pairs']:
                spec_rows[(bank, r['name'], str(r['sample']))] = r
        scores, lens, labels = [], [], []
        for r in rows:
            sr = spec_rows[(r['bank'], r['name'], str(r['sample']))]
            scores.append(float(np.dot(r['delta'], direction)))
            lens.append(sr['n'])
            labels.append(1)
            assert len(r['sibs']) == len(sr['sibs']), (r['name'], r['sample'])
            for s, ss in zip(r['sibs'], sr['sibs']):
                scores.append(float(np.dot(s, direction)))
                lens.append(ss['n'])
                labels.append(0)
        # length-matched read: keep a failure only if at least one of its plants is
        # within the tolerance; keep only the matching plants. The score and direction
        # are unchanged (this is the already-decided primary, not a new feature).
        rows_by_name = collections.defaultdict(list)
        for r in rows:
            sr = spec_rows[(r['bank'], r['name'], str(r['sample']))]
            rows_by_name[r['name']].append(dict(
                f=float(np.dot(r['delta'], direction)), flen=sr['n'],
                sibs=[(float(np.dot(x, direction)), ss['n'])
                      for x, ss in zip(r['sibs'], sr['sibs'])]))
        matched = {}
        for tol in (0.05, 0.10, 0.20):
            items, n_fail, n_plants = [], 0, 0
            for name, rws in rows_by_name.items():
                for r in rws:
                    keep = [(sc, ln) for sc, ln in r['sibs']
                            if abs(ln - r['flen']) <= tol * r['flen']]
                    if not keep:
                        continue
                    n_fail += 1
                    items.append((name, r['f'], 1))
                    for sc, ln in keep:
                        items.append((name, sc, 0))
                        n_plants += 1
            if items:
                matched['tol_%02d' % int(tol * 100)] = dict(
                    failures=n_fail, plants=n_plants, auroc=boot_auroc(items))
        out['families'][fam] = dict(
            n=len(labels),
            length_only=auroc(lens, labels),
            hidden_state=auroc(scores, labels),
            hidden_state_length_adjusted=residual_auroc(scores, lens, labels),
            length_matched=matched)
    if out['families']:
        out['note'] = ('length_only separates failed from matched sibling attempts; the adjusted '
                       'number is the primary score with a linear log-length component removed over '
                       'the same rows, no labels used in the fit. Descriptive: it changes no frozen '
                       'verdict.')
    Path(args.out).write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps(out, indent=1))


def self_test():
    assert auroc([2, 1], [1, 0]) == 1.0 and auroc([1, 1], [1, 0]) == 0.5
    rng = np.random.default_rng(1)
    n = 600
    lens = rng.integers(100, 800, n).astype(float)
    labels = (lens + rng.normal(0, 70, n) > 520).astype(int)
    scores = 0.6 * np.log(lens) + rng.normal(0, 0.7, n)
    raw = auroc(scores, labels)
    adj = residual_auroc(scores, lens, labels)
    assert raw > 0.62, raw                                       # the synthetic confound is real
    assert adj is not None and abs(adj - 0.5) < 0.08, (raw, adj)  # and the adjustment removes it
    print('self-test passed raw=%.3f adjusted=%.3f' % (raw, adj))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='phase', required=True)
    q = sub.add_parser('analyse')
    q.add_argument('--data', type=Path, required=True)
    q.add_argument('--features', type=Path, required=True)
    q.add_argument('--freeze', type=Path, required=True)
    q.add_argument('--out', type=Path, required=True)
    sub.add_parser('self-test')
    a = p.parse_args()
    if a.phase == 'analyse':
        return analyse(a)
    return self_test()


if __name__ == '__main__':
    main()
