#!/usr/bin/env python3
"""085: between-theorem discrimination under alternative targets (valid splits only).

  scores   --run R --features F --encoder E --statement 053/statement.json
           [--pn-run P --pn-features PF] --out scores.json
      053's out-of-fold H:pca, STE:cv, S:cv on miniF2F-valid; H:pca and STE:cv refit with 053's
      code under 064's five other fold prefixes (prefix '' must reproduce 053); H:pca and STE:cv
      out of fold on ProofNet# valid (053's fold rule). Needs torch/transformers (encoder).
  analyze  --run R --scores scores.json [--pn-run P] --out targets.json
      never-within-k AUROC (exact average over all C(16,k) subsets), pass-rate Spearman and
      Spearman with minus the expected output tokens to the first verified proof, theorem
      bootstrap with paired H minus baselines.
  --self-test  checks with known answers.
"""
import argparse
import json
from math import comb
import os
from pathlib import Path
import resource
import sys
import time

for _var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '1')

import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import early_abort as ea  # noqa: E402

N = 16
KS = (1, 2, 4, 8, 16)
REF = 'H:pca'
BOOT = 2000
DRAWS = 200
PREFIXES = [''] + ['foldseed%d:' % j for j in range(1, 6)]


# ------------------------------------------------------------------ targets
def q_within(s, k, n=N):
    """P(at least one verified sample among k drawn without replacement from n with s verified)."""
    return np.array([1 - comb(n - int(x), k) / comb(n, k) for x in s])


def expected_cost(lengths, success):
    """Expected output tokens to the first verified sample under a uniformly random order;
    all tokens if none verifies (censored at the full cost)."""
    L, ok = np.asarray(lengths, float), np.asarray(success, bool)
    s = ok.sum()
    if s == 0:
        return float(L.sum())
    return float(L[~ok].sum() / (s + 1) + L[ok].sum() / s)


def soft_auroc(score, q, unit=None):
    """Ratio-of-expectations AUROC for 'solved' (prob q) vs 'not solved' (1 - q), independent theorems;
    pairs of copies of the same unit (bootstrap duplicates) are excluded, as hard labels would."""
    score, q = np.asarray(score, float), np.asarray(q, float)
    unit = np.arange(len(q)) if unit is None else np.asarray(unit)
    c = (score[None, :] > score[:, None]) + 0.5 * (score[None, :] == score[:, None])  # c[i, j]: j above i
    w = (1 - q)[:, None] * q[None, :] * (unit[:, None] != unit[None, :])
    den = w.sum()
    return float((w * c).sum() / den) if den > 0 else None


def spearman(a, b):
    def rank(v):
        v = np.asarray(v, float)
        order = np.argsort(v, kind='mergesort')
        r = np.empty(len(v))
        r[order] = np.arange(len(v), dtype=float)
        _, inv = np.unique(v, return_inverse=True)
        return (np.bincount(inv, r) / np.bincount(inv))[inv]
    ra, rb = rank(a), rank(b)
    if ra.std() == 0 or rb.std() == 0:
        return None
    return float(np.corrcoef(ra, rb)[0, 1])


def metrics(score, s, cost, unit=None):
    out = {'auroc_k%d' % k: soft_auroc(score, q_within(s, k), unit) for k in KS}
    out['spearman_pass_rate'] = spearman(score, s / N)
    out['spearman_neg_cost'] = spearman(score, -cost)
    m = s > 0
    out['spearman_neg_cost_solvable'] = spearman(score[m], -cost[m])
    return out


def boot(scores, s, cost, seed=0, n=BOOT):
    rng = np.random.default_rng(seed)
    idx = [rng.integers(0, len(s), len(s)) for _ in range(n)]
    pts = {name: metrics(v, s, cost) for name, v in scores.items()}
    reps = {name: [metrics(v[i], s[i], cost[i], i) for i in idx] for name, v in scores.items()}
    out = {}
    for name in scores:
        cell = {}
        for m, val in pts[name].items():
            vals = np.array([r[m] for r in reps[name] if r[m] is not None])
            cell[m] = dict(point=val, low95=float(np.percentile(vals, 2.5)), high95=float(np.percentile(vals, 97.5)))
            if name != REF:
                d = np.array([a[m] - b[m] for a, b in zip(reps[REF], reps[name])
                              if a[m] is not None and b[m] is not None])
                cell[m]['ref_minus'] = dict(point=pts[REF][m] - val, low95=float(np.percentile(d, 2.5)),
                                            high95=float(np.percentile(d, 97.5)))
        out[name] = cell
    return out


def seeded_draws(scores, success, seed=0, draws=DRAWS):
    """Check of the exact scheme: mean ordinary AUROC over seeded draws (first k of a random order)."""
    rng = np.random.default_rng(seed)
    acc = {name: {k: [] for k in KS} for name in scores}
    for _ in range(draws):
        perm = np.stack([rng.permutation(N) for _ in success])
        drawn = np.take_along_axis(success, perm, 1)
        for k in KS:
            y = drawn[:, :k].any(1)
            for name, v in scores.items():
                a = ea.auroc(v, y)
                if a is not None:
                    acc[name][k].append(a)
    return {name: {'auroc_k%d' % k: dict(mean=float(np.mean(v)), draws=len(v)) for k, v in d.items()}
            for name, d in acc.items()}


# ------------------------------------------------------------------ inputs
def load(run, family=None):
    theorems, rep = ea.load_bank(run, 'valid', N, family=family)
    names = [t.name for t in theorems]
    success = np.array([[x.success for x in t.samples] for t in theorems], bool)
    lengths = np.array([[x.length for x in t.samples] for t in theorems], float)
    cost = np.array([expected_cost(L, ok) for L, ok in zip(lengths, success)])
    return names, success, cost, rep


def cmd_scores(a):
    import dissociation as dz
    st = json.loads(a.statement.read_text())
    want_enc = st['encoder']['files_sha256']
    enc_files = {f.name: ea.sha_file(f) for f in sorted(a.encoder.iterdir()) if f.is_file()}
    if enc_files != want_enc:
        raise SystemExit('Encoder files differ from 053')

    def inputs(run, feat, family):
        theorems, rep = ea.load_bank(run, 'valid', N, keep_tokens=True, family=family)
        bank = json.loads((run / 'bank.json').read_text())
        prompts = {t['name']: t['prompt'] for t in bank['theorems']
                   if t['split'] == 'valid' and (family is None or t.get('family') == family)}
        names = [t.name for t in theorems]
        texts = [dz.statement_text(prompts[n]) for n in names]
        toks = [dz.lean_tokens(t) for t in texts]
        hidden, frep = dz.load_prompt_hidden(theorems, feat)
        emb, trunc = dz.encode(texts, a.encoder)
        S = dz.statement_features(names, np.array([t.prompt_chars for t in theorems], float))
        s = np.array([sum(x.success for x in t.samples) for t in theorems])

        def tfidf_block(tr):
            return ('tfidf', dz.tfidf_apply(dz.tfidf_fit([toks[i] for i in np.flatnonzero(tr)]), toks))

        reps = {'H:pca': (lambda tr: [('dense', hidden)], 'pca'),
                'STE:cv': (lambda tr: [('dense', S), tfidf_block(tr), ('dense', emb)], 'cv')}
        return names, s, reps, rep, dict(frep, dir=str(feat), encoder_truncated=trunc)

    def fit(names, s, reps, prefix):
        folds = np.array([ea.fold_of(prefix + n, dz.FOLDS) for n in names])
        inner = np.array([ea.fold_of(prefix + 'inner:' + n, dz.FOLDS) for n in names])
        out, chosen = {}, {}
        for r, (fn, head) in reps.items():
            out[r], c = dz.oof_scores(fn, s / N, s == 0, folds, inner, head)
            if c:
                chosen[r] = c
        return out, chosen

    names, s, reps, rep, frep = inputs(a.run, a.features, None)
    if rep['input_sha256'] != st['bank']['input_sha256']:
        raise SystemExit('Bank input hashes differ from 053')
    valid = {}
    for pre in PREFIXES:
        sc, chosen = fit(names, s, reps, pre)
        if pre == '':
            for r, v in sc.items():
                ref = np.array([st['oof_scores'][r][x] for x in names])
                if np.max(np.abs(v - ref)) > 1e-6:
                    raise SystemExit('Fold prefix "" does not reproduce 053 for %s' % r)
            sc['S:cv'] = np.array([st['oof_scores']['S:cv'][x] for x in names])
        valid[pre] = dict(chosen_C=chosen, scores={r: dict(zip(names, map(float, v))) for r, v in sc.items()})
    res = dict(valid=dict(bank_input_sha256_equals_053=True, features=frep, fold_prefixes=valid,
                          reproduces_053=True))
    if a.pn_run:
        names, s, reps, rep, frep = inputs(a.pn_run, a.pn_features, 'proofnet')
        sc, chosen = fit(names, s, reps, '')
        res['proofnet'] = dict(bank_input_sha256=rep['input_sha256'], features=frep, chosen_C=chosen,
                               scores={r: dict(zip(names, map(float, v))) for r, v in sc.items()})
    res['encoder_files_sha256'] = enc_files
    res['statement_sha256'] = ea.sha_file(a.statement)
    return res


def summarise(names, success, cost, score_sets, seeded=True):
    s = success.sum(1)
    out = dict(counts=dict(theorems=len(s), never=int((s == 0).sum()), mixed=int(((s > 0) & (s < N)).sum()),
                           always=int((s == N).sum())),
               expected_never_within_k={str(k): float((1 - q_within(s, k)).sum()) for k in KS},
               cost=dict(mean_all=float(cost.mean()), mean_solvable=float(cost[s > 0].mean())))
    for key, sc in score_sets.items():
        arrs = {r: np.array([v[n] for n in names]) for r, v in sc.items()}
        cell = dict(bootstrap=boot(arrs, s, cost))
        if seeded:
            cell['seeded_draws_check'] = seeded_draws(arrs, success)
        out[key] = cell
    return out


def cmd_analyze(a):
    sc = json.loads(a.scores.read_text())
    names, success, cost, rep = load(a.run)
    res = dict(scores_sha256=ea.sha_file(a.scores), valid_bank_input_sha256=rep['input_sha256'],
               valid=summarise(names, success, cost,
                               {('prefix:' + p): v['scores'] for p, v in sc['valid']['fold_prefixes'].items()},
                               seeded=False))
    res['valid']['seeded_draws_check_053_folds'] = seeded_draws(
        {r: np.array([v[n] for n in names]) for r, v in sc['valid']['fold_prefixes']['']['scores'].items()}, success)
    if a.pn_run and 'proofnet' in sc:
        names, success, cost, rep = load(a.pn_run, 'proofnet')
        res['proofnet'] = summarise(names, success, cost, {'prefix:': sc['proofnet']['scores']})
        res['proofnet_bank_input_sha256'] = rep['input_sha256']
    return res


def self_test():
    # q_within: s = 1, k = 1 -> 1/16; s = 0 -> 0; s = 16 -> 1; k = 16 -> indicator
    assert abs(q_within([1], 1)[0] - 1 / 16) < 1e-12 and q_within([0], 8)[0] == 0 and q_within([16], 1)[0] == 1
    assert list(q_within([0, 1, 5], 16)) == [0, 1, 1]
    # q_within by enumeration over all subsets for s = 3, k = 4
    from itertools import combinations
    succ = [1, 1, 1] + [0] * 13
    hit = np.mean([any(succ[i] for i in c) for c in combinations(range(N), 4)])
    assert abs(q_within([3], 4)[0] - hit) < 1e-12
    # expected cost by enumeration over all orders of a small case (n = 4, 2 verified)
    from itertools import permutations
    L, ok = [10, 20, 30, 40], [True, False, True, False]
    tot = []
    for p in permutations(range(4)):
        c = 0
        for i in p:
            c += L[i]
            if ok[i]:
                break
        tot.append(c)
    assert abs(expected_cost(L, ok) - np.mean(tot)) < 1e-9
    assert expected_cost(L, [False] * 4) == 100
    # soft AUROC equals ordinary AUROC on hard labels, ties included
    rng = np.random.default_rng(1)
    sc = rng.integers(0, 5, 50).astype(float)
    y = rng.random(50) < 0.4
    assert abs(soft_auroc(sc, y.astype(float)) - ea.auroc(sc, y)) < 1e-12
    # soft AUROC equals the brute-force ratio of expectations over all joint labelings (4 theorems)
    from itertools import product
    sc4, q4 = np.array([0.1, 0.4, 0.4, 0.9]), np.array([0.2, 0.5, 0.7, 0.9])
    num = den = 0.0
    for lab in product([0, 1], repeat=4):
        p = np.prod([q if l else 1 - q for q, l in zip(q4, lab)])
        for i in range(4):
            for j in range(4):
                if i != j and lab[i] == 0 and lab[j] == 1:
                    den += p
                    num += p * (1.0 if sc4[j] > sc4[i] else 0.5 if sc4[j] == sc4[i] else 0.0)
    assert abs(soft_auroc(sc4, q4) - num / den) < 1e-12
    # seeded draws track the exact scheme on a synthetic bank
    s = rng.integers(0, 17, 120)
    success = np.array([rng.permutation([True] * x + [False] * (N - x)) for x in s])
    score = s + rng.normal(0, 3, len(s))
    chk = seeded_draws({'x': score}, success, draws=300)
    for k in (1, 4):
        assert abs(chk['x']['auroc_k%d' % k]['mean'] - soft_auroc(score, q_within(s, k))) < 0.01
    print('self-test passed')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('command', nargs='?', choices=('scores', 'analyze'))
    ap.add_argument('--run', type=Path)
    ap.add_argument('--features', type=Path)
    ap.add_argument('--encoder', type=Path)
    ap.add_argument('--statement', type=Path)
    ap.add_argument('--pn-run', type=Path)
    ap.add_argument('--pn-features', type=Path)
    ap.add_argument('--scores', type=Path)
    ap.add_argument('--out', type=Path)
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return
    started, cpu0 = time.monotonic(), time.process_time()
    res = cmd_scores(a) if a.command == 'scores' else cmd_analyze(a)
    res['script'] = 'experiments/085-target-dependence/targets.py'
    res['command'] = a.command
    res['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                          cpu_seconds=time.process_time() - cpu0,
                          peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                          gpu_seconds=0, api_calls=0, lean_processes=0, tokens_generated=0)
    a.out.write_text(json.dumps(res, indent=1, default=float) + '\n')
    print(json.dumps(res['compute']))


if __name__ == '__main__':
    sys.exit(main())
