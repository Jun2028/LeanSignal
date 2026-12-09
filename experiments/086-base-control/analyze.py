#!/usr/bin/env python3
"""086: Goedel-Prover-V2-8B's prompt state against its base model's (Qwen/Qwen3-8B), miniF2F-valid only.

053's M1 pipeline, out of fold on 045's theorem folds: PCA-32 L2 = 1 logistic on s/16
(dissociation.fit_pca_head), theorem bootstrap 2,000 (seed 0), paired differences.
Also the power of B4 (lower 95% bound of Goedel minus base > 0) by resampling out-of-fold
scores, as 051's between_power.

  python3 analyze.py --run R --features D --encoder E --qwen Q.npz --goedel G.npz --out F
"""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import numpy as np  # noqa: E402
import early_abort as ea  # noqa: E402
import dissociation as ds  # noqa: E402
import dissociation_test as dt  # noqa: E402
import allocation as al  # noqa: E402


def load_states(path, names):
    z = np.load(path)
    pos = {n: i for i, n in enumerate(z['names'])}
    if set(pos) != set(names):
        raise SystemExit('%s does not cover the bank' % path)
    idx = [pos[n] for n in names]
    return {int(L): z['hidden'][idx, j].astype(float) for j, L in enumerate(z['layers'])}


def b4_power(sc, never, sizes, reps=300, boot=500, seed=0, pool=None):
    """Share of resamples (nested bootstrap) whose lower 95% bound of Goedel minus base AUROC exceeds 0,
    and whose interval excludes 0 in either direction."""
    rng = np.random.default_rng(seed)
    n_all = len(never)
    out = {}
    for n in sizes:
        hits = two = 0
        for _ in range(reps):
            pick = rng.integers(0, n_all, n) if pool is None else rng.choice(pool, n)
            W = np.vstack([np.ones(n), al.boot_matrix(n, boot, int(rng.integers(1 << 30)))])
            a = dt.auroc_boot({k: v[pick] for k, v in sc.items()}, never[pick], W)
            d = (a['goedel'] - a['base'])[1:]
            lo, hi = np.nanpercentile(d, 2.5), np.nanpercentile(d, 97.5)
            hits += lo > 0
            two += (lo > 0) or (hi < 0)
        out[str(n)] = dict(goedel_above_base=hits / reps, interval_excludes_0=two / reps)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--run', type=Path, required=True)
    ap.add_argument('--features', type=Path, required=True)
    ap.add_argument('--encoder', type=Path, required=True)
    ap.add_argument('--qwen', type=Path, required=True)
    ap.add_argument('--goedel', type=Path, required=True, help='Goedel prompt-only states from this pipeline')
    ap.add_argument('--exclude', type=Path, help="051's public-solutions list (power on unlisted theorems)")
    ap.add_argument('--boot', type=int, default=ds.BOOT)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    started, cpu0 = time.monotonic(), time.process_time()
    theorems, rep = ea.load_bank(a.run, 'valid', 16, keep_tokens=True)
    names = [t.name for t in theorems]
    s = np.array([sum(x.success for x in t.samples) for t in theorems])
    k = 16
    rate, never = s / k, s == 0
    folds = np.array([ea.fold_of(n, ds.FOLDS) for n in names])
    inner = np.array([ea.fold_of('inner:' + n, ds.FOLDS) for n in names])
    H, frep = ds.load_prompt_hidden(theorems, a.features)
    Q = load_states(a.qwen, names)
    G = load_states(a.goedel, names)
    bank = json.loads((a.run / 'bank.json').read_text())
    prompts = {t['name']: t['prompt'] for t in bank['theorems'] if t['split'] == 'valid'}
    texts = [ds.statement_text(prompts[n]) for n in names]
    toks = [ds.lean_tokens(x) for x in texts]
    emb, _ = ds.encode(texts, a.encoder)
    S = ds.statement_features(names, np.array([t.prompt_chars for t in theorems], float))

    def tfidf_block(tr):
        return ('tfidf', ds.tfidf_apply(ds.tfidf_fit([toks[i] for i in np.flatnonzero(tr)]), toks))

    reps = {'H:pca': (lambda tr: [('dense', H)], 'pca'),
            'G27:pca': (lambda tr: [('dense', G[27])], 'pca'),
            'Q27:pca': (lambda tr: [('dense', Q[27])], 'pca'),
            'Q9:pca': (lambda tr: [('dense', Q[9])], 'pca'),
            'Q18:pca': (lambda tr: [('dense', Q[18])], 'pca'),
            'Q36:pca': (lambda tr: [('dense', Q[36])], 'pca'),
            'H:cv': (lambda tr: [('dense', H)], 'cv'),
            'Q27:cv': (lambda tr: [('dense', Q[27])], 'cv'),
            'H+Q27:pca': (lambda tr: [('dense', H), ('dense', Q[27])], 'pca'),
            'S:pca': (lambda tr: [('dense', S)], 'pca'),
            'STE:cv': (lambda tr: [('dense', S), tfidf_block(tr), ('dense', emb)], 'cv')}
    scores, chosen = {}, {}
    for name, (fn, head) in reps.items():
        pred, cs = ds.oof_scores(fn, rate, never, folds, inner, head)
        scores[name] = pred
        if cs:
            chosen[name] = cs
    vs_goedel = ds.boot_metrics(scores, s, k, 'H:pca', boot=a.boot, seed=0)
    vs_base = ds.boot_metrics(scores, s, k, 'Q27:pca', boot=a.boot, seed=0)   # same resamples (same seed)
    # Pipeline check: cached GPU states against this script's CPU states for Goedel itself.
    cos = [float(u @ v / np.linalg.norm(u) / np.linalg.norm(v)) for u, v in zip(H, G[27])]
    # B4 power: 051's rate_model (stage 1) out of fold, higher score = never solved.
    sc = dict(goedel=np.zeros(len(names)), base=np.zeros(len(names)))
    for f in range(5):
        tr, te = folds != f, folds == f
        sc['goedel'][te] = -dt.rate_model(H[tr], rate[tr], True)(H[te])
        sc['base'][te] = -dt.rate_model(Q[27][tr], rate[tr], True)(Q[27][te])
    power = dict(oof_auroc={k2: ea.auroc(v, never) for k2, v in sc.items()},
                 sizes=b4_power(sc, never, (244, 160, 122)))
    if a.exclude:
        listed = dt.load_exclude(a.exclude, 'valid')
        pool = np.array([i for i, n in enumerate(names) if n not in listed])
        power['unlisted'] = dict(pool=len(pool), sizes=b4_power(sc, never, (160,), seed=3, pool=pool))
    out = dict(script='experiments/086-base-control/analyze.py', bank=dict(theorems=rep['theorems'],
               input_sha256=rep['input_sha256']), features=frep, qwen=str(a.qwen), goedel_recomputed=str(a.goedel),
               qwen_sha256=ea.sha_file(a.qwen), goedel_recomputed_sha256=ea.sha_file(a.goedel),
               counts=dict(theorems=len(s), never=int(never.sum()), mixed=int(((s > 0) & (s < k)).sum()),
                           always=int((s == k).sum())),
               metrics_ref_goedel=vs_goedel, metrics_ref_base=vs_base, chosen_C=chosen,
               pipeline_check=dict(cosine_layer27=dict(min=min(cos), median=float(np.median(cos)))),
               b4_power=power,
               oof_scores={n: dict(zip(names, map(float, v))) for n, v in scores.items()})
    out['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                          cpu_seconds=time.process_time() - cpu0,
                          peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                          gpu_seconds=0, api_calls=0, lean_processes=0, tokens_generated=0)
    a.out.write_text(json.dumps(out, default=float) + '\n')
    for n in scores:
        m = vs_goedel[n]['never_vs_solvable']
        print('%-10s %.3f (%.3f-%.3f)  H-minus %s  Q27-minus %s' % (
            n, m['point'], m['low95'], m['high95'],
            m.get('ref_minus') and '%+.3f (%.3f..%.3f)' % tuple(m['ref_minus'][x] for x in ('point', 'low95', 'high95')),
            vs_base[n]['never_vs_solvable'].get('ref_minus') and '%+.3f (%.3f..%.3f)' % tuple(
                vs_base[n]['never_vs_solvable']['ref_minus'][x] for x in ('point', 'low95', 'high95'))))
    print(json.dumps(dict(pipeline_check=out['pipeline_check'], b4_power=power, compute=out['compute']), indent=1))


if __name__ == '__main__':
    sys.exit(main())
