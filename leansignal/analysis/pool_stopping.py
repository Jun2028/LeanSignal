#!/usr/bin/env python3
"""346: can the pool's agreement tell the loop when to stop sampling?

340 showed that keeping the attempt whose proof text agrees most with its siblings (mean Jaccard
of 5-word shingles, `text5`) solves more mixed theorems than a uniform pick. 341 priced the pool
size; 342 probed prefix-pick stability. This module reads, per pool size k, whether the prefix's
agreement level or margin predicts (a) whether the prefix pick is the full-pool pick and (b)
whether the prefix pick solves. A stopping rule would need a threshold; this probe reports the raw
conditional curves and selects no head. Descriptive only: no hypothesis test, no GO.

Commands:
  analyse --freeze F --out O
  freeze --out F
  self-test

Requires Python 3.9+ and numpy. CPU only; no GPU, Lean, API, generation or model call.
"""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import sys

import numpy as np

from leansignal.analysis.attempt_consensus import shingles
from leansignal.analysis.attempt_shape import BANKS, interval
from leansignal.harness.rollouts import full_code, read_jsonl

SPLIT = 'test'
KS16 = (2, 3, 4, 5, 6, 8, 12, 16)
KS8 = (2, 3, 4, 5, 6, 8)
SUBSETS = 2000
BOOT = 2000
SEED = 345
RUN_LW = Path('data/129-lean-workbook/bank')
PLAN = Path(__file__).resolve().parents[2] / 'experiments' / '346-pool-stopping' / 'PLAN.md'
DEFINITION = ('prefix = a random k-subset of the pool; pick = argmax mean-Jaccard to the other '
              'members; leader = top mean-Jaccard; margin = top1 - top2; stable = pick is the '
              'full-pool pick; solved = the prefix pick passed; the theorem-level AUROC labels a theorem stable when most of its k-subset picks equal the full-pool pick; descriptive, no GO, no head')


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_tables(run, split=SPLIT):
    """{theorem: (J, y)} for mixed theorems: pairwise proof-text Jaccard and the verdicts.

    The same frozen population as 341/340: finish_reason stop, code restorable, sha256 equal
    to the verifier row's code_sha256; only theorems with both outcomes are kept.
    """
    run = Path(run)
    theorems = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    verdict = {}
    for p in sorted((run / 'verify' / split).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    out = {}
    for gen_path in sorted((run / 'gen' / split).glob('*.jsonl')):
        name = gen_path.stem
        if theorems[name]['split'] != split:
            raise SystemExit('refusing a non-sealed theorem: ' + name)
        sh, passed, bad = {}, {}, 0
        for g in read_jsonl(gen_path):
            s = str(g['sample'])
            v = verdict[(name, s)]
            if g['finish_reason'] != 'stop':
                continue
            code, _ = full_code(theorems[name]['lean4_code'], g['text'])
            if code is None:
                continue
            if v.get('code_sha256') != sha_text(code):
                bad += 1
                continue
            sh[s] = shingles(code)
            passed[s] = v.get('passed') is True
        if bad:
            raise SystemExit('%d attempts of %s do not hash to the verifier row' % (bad, name))
        samples = sorted(sh)
        if len(samples) < 2:
            continue
        J = np.zeros((len(samples), len(samples)))
        np.fill_diagonal(J, 1.0)
        for i in range(len(samples)):
            for j in range(i + 1, len(samples)):
                a, b = sh[samples[i]], sh[samples[j]]
                J[i, j] = J[j, i] = (len(a & b) / len(a | b)) if (a and b) else 0.0
        y = np.array([passed[s] for s in samples], float)
        if 0 < y.sum() < len(y):
            out[name] = (J, y)
    return out


def subsets(n, k, seed):
    total = 1
    for i in range(k):
        total = total * (n - i) // (i + 1)
    if total <= SUBSETS:
        return np.array(list(itertools.combinations(range(n), k)))
    rng = np.random.default_rng(seed)
    return np.array([rng.choice(n, size=k, replace=False) for _ in range(SUBSETS)])


def auroc(x, y):
    """Within-bank AUROC of score x for binary label y, ties 1/2."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    n1 = float(y.sum())
    n0 = float(len(y) - n1)
    if n1 == 0 or n0 == 0:
        return float('nan')
    order = np.argsort(x, kind='stable')
    ranks = np.empty(len(x))
    xv = x[order]
    i = 0
    while i < len(x):
        j = i
        while j + 1 < len(x) and xv[j + 1] == xv[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2.0 + 1.0
        i = j + 1
    return float((ranks[y == 1].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0))


def probe(tables, ks):
    """Per (bank, k): stability curve, leader/margin AUROCs, quartile conditional rates."""
    # Per theorem observations: leader/margin/stable/solved means per k, plus
    # per-theorem leader-quartile sums for the conditional rates at k = 4 and 8.
    rows = {}
    for k in ks:
        per_name = []
        leader_all = []
        for name, (J, y) in tables.items():
            n = len(y)
            kk = min(k, n)
            if kk < 2:
                continue
            scores_full = (J.sum(axis=1) - 1.0) / (n - 1)
            full_pick = int(np.argmax(scores_full))
            subs = subsets(n, kk, SEED + k)
            leader = np.zeros(len(subs))
            margin = np.zeros(len(subs))
            stable = np.zeros(len(subs))
            solved = np.zeros(len(subs))
            for t, s in enumerate(subs):
                js = J[np.ix_(s, s)]
                sc = (js.sum(axis=1) - 1.0) / (kk - 1)
                order = np.argsort(-sc, kind='stable')
                pick = int(s[order[0]])
                leader[t] = sc[order[0]]
                margin[t] = sc[order[0]] - sc[order[1]]
                stable[t] = 1.0 if pick == full_pick else 0.0
                solved[t] = y[pick]
            leader_all.append(leader)
            per_name.append((name, leader, margin, stable, solved))
        if not per_name:
            continue
        q = np.quantile(np.concatenate(leader_all), [0.25, 0.5, 0.75])
        # Per-theorem means for the curve and the theorem-level AUROCs.
        mean_stable = np.array([p[3].mean() for p in per_name])
        mean_leader = np.array([p[1].mean() for p in per_name])
        mean_margin = np.array([p[2].mean() for p in per_name])
        mean_solved = np.array([p[4].mean() for p in per_name])
        n_thm = len(per_name)
        rng = np.random.default_rng(SEED)
        W = rng.multinomial(n_thm, np.full(n_thm, 1 / n_thm), size=BOOT).astype(float)
        curve_reps = (W @ mean_stable) / n_thm
        # Conditional rates by leader quartile (subset level, theorem-weighted).
        cond = {}
        for k_report in (4, 8):
            if k_report != k:
                continue
            # Per-theorem quartile sums: [count, sum stable, sum solved] per quartile.
            per_q = []
            for name, leader, margin, stable, solved in per_name:
                idx = np.digitize(leader, q)
                mat = np.zeros((4, 3))
                for qi in range(4):
                    m = idx == qi
                    mat[qi] = [m.sum(), stable[m].sum(), solved[m].sum()]
                per_q.append(mat)
            M = np.array([m.T for m in per_q])            # (theorems, 3, 4)
            cnt = W @ M[:, 0, :]
            stb = W @ M[:, 1, :]
            slv = W @ M[:, 2, :]
            rates = []
            for qi in range(4):
                sums = np.sum([m[qi] for m in per_q], axis=0)
                r_stb = (stb[:, qi] / cnt[:, qi])
                r_slv = (slv[:, qi] / cnt[:, qi])
                rates.append(dict(
                    stable=float(sums[1] / sums[0]) if sums[0] else float('nan'),
                    stable_ci95=[float(x) for x in interval(r_stb, 95)],
                    solved=float(sums[2] / sums[0]) if sums[0] else float('nan'),
                    solved_ci95=[float(x) for x in interval(r_slv, 95)],
                    n=int(sums[0])))
            cond[str(k_report)] = rates
        label = (mean_stable > 0.5).astype(float)
        rows[str(k)] = dict(
            stability=float(mean_stable.mean()),
            ci95=list(interval(curve_reps, 95)),
            solved=float(mean_solved.mean()),
            n_stable_majority=int(label.sum()),
            leader_auroc=auroc(mean_leader, label) if 0 < label.sum() < n_thm else None,
            margin_auroc=auroc(mean_margin, label) if 0 < label.sum() < n_thm else None,
            theorems=n_thm,
            quartiles=cond,
        )
    return rows


def analyse(args):
    check_freeze(args.freeze)
    banks = {
        'goedel-minif2f-test': (load_tables(BANKS['goedel-minif2f-test']), KS16),
        'deepseek-minif2f-test': (load_tables(BANKS['deepseek-minif2f-test']), KS16),
        'leanworkbook-test': (load_tables(RUN_LW), KS8),
    }
    out = {}
    for bank, (tables, ks) in banks.items():
        out[bank] = dict(mixed_theorems=len(tables), curve=probe(tables, ks))
    result = dict(definition=DEFINITION, split=SPLIT, subsets=SUBSETS, banks=out)
    Path(args.out).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    return 0


def bank_digests():
    out = {}
    for bank, run in ((b, BANKS[b]) for b in BANKS):
        run = Path(run)
        files = sorted((run / 'gen' / SPLIT).glob('*.jsonl')) + sorted((run / 'verify' / SPLIT).glob('*.jsonl'))
        h = hashlib.sha256()
        for p in files:
            h.update(p.name.encode())
            h.update(sha_file(p).encode())
        out[bank] = dict(files=len(files), digest=h.hexdigest(), bank_json=sha_file(run / 'bank.json'))
    run = RUN_LW
    files = sorted((run / 'gen' / SPLIT).glob('*.jsonl')) + sorted((run / 'verify' / SPLIT).glob('*.jsonl'))
    h = hashlib.sha256()
    for p in files:
        h.update(p.name.encode())
        h.update(sha_file(p).encode())
    out['leanworkbook-test'] = dict(files=len(files), digest=h.hexdigest(), bank_json=sha_file(run / 'bank.json'))
    return out


def freeze(args):
    doc = dict(module='leansignal/analysis/pool_stopping.py', module_sha=sha_file(__file__),
               plan='experiments/346-pool-stopping/PLAN.md', plan_sha=sha_file(PLAN),
               split=SPLIT, ks16=list(KS16), ks8=list(KS8), subsets=SUBSETS, boot=BOOT, seed=SEED,
               banks=bank_digests())
    Path(args.out).write_text(json.dumps(doc, indent=2) + '\n')
    print(json.dumps(doc, indent=2))
    return 0


def check_freeze(path):
    doc = json.loads(Path(path).read_text())
    if doc['module_sha'] != sha_file(__file__):
        raise SystemExit('freeze mismatch: module changed')
    if doc['plan_sha'] != sha_file(PLAN):
        raise SystemExit('freeze mismatch: plan changed')
    if doc['banks'] != bank_digests():
        raise SystemExit('freeze mismatch: sealed inputs changed')


def self_test():
    # Full pool: the leader picks attempt 1 (highest mean-Jaccard) and passes.
    J = np.array([[1.0, 0.5, 0.0], [0.5, 1.0, 0.1], [0.0, 0.1, 1.0]])
    y = np.array([0.0, 1.0, 0.0])
    rows = probe({'t': (J, y)}, (2, 3))
    # k=3 is the whole pool: stability must be exactly 1 and the pick solves.
    assert abs(rows['3']['stability'] - 1.0) < 1e-12, rows
    assert abs(rows['3']['solved'] - 1.0) < 1e-12, rows
    # k=2: subsets {0,1}: tie 0.5, argmax picks 0 (unstable, fails); {0,2}: tie 0,
    # argmax picks 0 (unstable); {1,2}: tie 0.1 picks 1 (stable).
    assert abs(rows['2']['stability'] - 1 / 3) < 1e-12, rows
    assert abs(rows['2']['solved'] - 1 / 3) < 1e-12, rows
    # AUROC: a perfect ranker gives 1, chance 0.5 with ties, reversed 0.
    assert abs(auroc([0.1, 0.9], [0, 1]) - 1.0) < 1e-12
    assert abs(auroc([0.5, 0.5], [0, 1]) - 0.5) < 1e-12
    assert abs(auroc([0.9, 0.1], [0, 1]) - 0.0) < 1e-12
    print('pool_stopping self-test passed')


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd', required=True)
    q = sub.add_parser('analyse'); q.add_argument('--freeze', required=True); q.add_argument('--out', required=True)
    q = sub.add_parser('freeze'); q.add_argument('--out', required=True)
    sub.add_parser('self-test')
    args = p.parse_args()
    if args.cmd == 'analyse':
        return analyse(args)
    if args.cmd == 'freeze':
        return freeze(args)
    self_test()
    return 0


if __name__ == '__main__':
    sys.exit(main())
