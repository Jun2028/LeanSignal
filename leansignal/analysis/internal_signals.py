#!/usr/bin/env python3
"""Model-internal early signals on a rollout bank: within-theorem tests and replay.

Reads the `prefill-v1` teacher-forced features (per-token confidence arrays and
prefix hidden states) next to Lean labels and asks whether they say *which
attempt* of a theorem fails, not only which theorem is hard. Reuses the exact
replay, theorem-grouped folds and logistic fit of early_abort.py.

Commands:
  --self-test                       synthetic checks with hand-computed answers
  simulate --run R --out F          planted-signal power simulation (labels and lengths only, no feature)
  analyze --run R --features D --compare C --tokenizer T --out F [--verified-only] [--recheck]
                                    confidence family, probe family, decision rules, replay

Only the valid split is accepted; the test split stays sealed.
Requires Python 3.9+ and numpy.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys
import tempfile
import time

# The login node caps this account's CPU; an unbounded BLAS thread pool (one thread per core) then
# runs far slower than one thread. Override by setting the variables before launch.
for _var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '2')

import numpy as np  # noqa: E402

from leansignal.analysis import early_abort as ea

PREFIXES = ea.PREFIXES
PRIMARY_PREFIX = 4096
LAYERS = (9, 18, 27, 36)
PRIMARY_LAYER = 27
PCA_DIM = 32
L2 = 1.0
WINDOW = 2048
BOTTOM_SHARE = 0.10
TOP_P = 0.95
FEATURE_VERSION = 'prefill-v1'
FEATURE_HASH_PREFIX = '3b05d7f2f5a4'
CONF_FEATURES = ('deepconf_lowest_group', 'deepconf_tail', 'deepconf_bottom10_group', 'mean_logprob',
                 'neg_mean_entropy', 'neg_frac_outside_nucleus')
PRIMARY_CONF = 'deepconf_lowest_group'
PROBE_VARIANTS = ('pooled', 'demeaned')
PRIMARY_PROBE = ('demeaned', PRIMARY_LAYER)
OUTCOMES = ('any_failure', 'reaches_cap', 'lean_given_completed')
SIM_AUROCS = (0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95)
SIM_MIXED = (6, 18, 50, 100)
PRACTICAL_HEADROOM = 0.15
CONSISTENCY = dict(median_abs_nucleus=0.05, mean_abs_nucleus=0.10, outside_share=0.01)
BOOT = 2000
PERMS_CONF = 1000
PERMS_PROBE = 200
RELATIVE_MIN_EARLIER = 2
THEOREM_LEVEL_M = 2


def group_u(score, y, groups):
    """Per group: Mann-Whitney U of positives over negatives (ties half) and positive x negative pairs.

    groups are integer ids 0..G-1; returns (U, pairs), each of length G."""
    score, y, groups = np.asarray(score, float), np.asarray(y, bool), np.asarray(groups, int)
    G = int(groups.max()) + 1 if len(groups) else 0
    order = np.lexsort((score, groups))
    s, yy, gg = score[order], y[order], groups[order]
    n = len(s)
    if n == 0:
        return np.zeros(G), np.zeros(G)
    gstart = np.ones(n, bool)
    gstart[1:] = gg[1:] != gg[:-1]
    first = np.flatnonzero(gstart)
    gidx = np.cumsum(gstart) - 1
    new = gstart.copy()
    new[1:] |= s[1:] != s[:-1]
    block = np.cumsum(new) - 1
    r = np.arange(n) - first[gidx] + 1.0
    rank = (np.bincount(block, r) / np.bincount(block))[block]
    U, pairs = np.zeros(G), np.zeros(G)
    ids = gg[first]
    npos = np.bincount(gidx, yy.astype(float))
    ntot = np.bincount(gidx).astype(float)
    U[ids] = np.bincount(gidx, rank * yy) - npos * (npos + 1) / 2
    pairs[ids] = npos * (ntot - npos)
    return U, pairs


def group_ids(names):
    keys = {n: i for i, n in enumerate(sorted(set(names)))}
    return np.array([keys[n] for n in names], int)


def boot_weights(G, boot, seed):
    """Theorem-clustered bootstrap: multinomial resample counts of the G groups."""
    rng = np.random.default_rng(seed)
    return rng.multinomial(G, np.full(G, 1.0 / G), size=boot) if G else np.zeros((boot, 0))


def within_stats(score, y, names, boot=BOOT, seed=0):
    """Within-theorem AUROC, its theorem-clustered 95% and Bonferroni-2 (97.5%) intervals."""
    ok = ~np.isnan(np.asarray(score, float))
    score, y, names = np.asarray(score, float)[ok], np.asarray(y, bool)[ok], np.asarray(names)[ok]
    g = group_ids(list(names))
    U, P = group_u(score, y, g)
    if P.sum() == 0:
        return dict(within=None, pairs=0, mixed_theorems=0, samples=int(ok.sum()))
    W = boot_weights(len(U), boot, seed)
    num, den = W @ U, W @ P
    vals = np.where(den > 0, num / np.where(den > 0, den, 1), np.nan)
    q = lambda v: float(np.nanpercentile(vals, v))  # noqa: E731
    return dict(within=float(U.sum() / P.sum()), pairs=int(P.sum()), mixed_theorems=int((P > 0).sum()),
                samples=int(ok.sum()), positives=int(y.sum()), low95=q(2.5), high95=q(97.5),
                low_bonferroni=q(1.25), high_bonferroni=q(98.75))


def paired_within_diff(score_a, score_b, y, names, boot=BOOT, seed=0):
    """Within-theorem AUROC of a minus b on the same rows; theorem-clustered 95% interval."""
    a, b = np.asarray(score_a, float), np.asarray(score_b, float)
    ok = ~(np.isnan(a) | np.isnan(b))
    g = group_ids(list(np.asarray(names)[ok]))
    ua, p = group_u(a[ok], np.asarray(y)[ok], g)
    ub, _ = group_u(b[ok], np.asarray(y)[ok], g)
    if p.sum() == 0:
        return None
    W = boot_weights(len(p), boot, seed)
    den = W @ p
    d = np.where(den > 0, (W @ ua - W @ ub) / np.where(den > 0, den, 1), np.nan)
    return dict(diff=float((ua.sum() - ub.sum()) / p.sum()), low95=float(np.nanpercentile(d, 2.5)),
                high95=float(np.nanpercentile(d, 97.5)))


def permute_within(y, strata, rng):
    """Labels shuffled inside each stratum."""
    y = np.asarray(y)
    by = np.argsort(strata, kind='stable')
    shuffled = np.lexsort((rng.random(len(y)), strata))
    out = np.empty_like(y)
    out[by] = y[shuffled]
    return out


def confidence_features(arrays, p, window=WINDOW):
    """Confidence features of the first p output tokens; higher means 'more likely to succeed'."""
    c = -np.asarray(arrays['top20_mean_logprob'][:p], float)
    if len(c) < p:
        raise ValueError('trace shorter than prefix')
    if p >= window:
        cs = np.concatenate([[0.0], np.cumsum(c)])
        groups = (cs[window:] - cs[:-window]) / window
    else:
        groups = np.array([c.mean()])
    k = max(1, int(math.ceil(BOTTOM_SHARE * len(groups))))
    return dict(deepconf_lowest_group=float(groups.min()),
                deepconf_tail=float(c[-window:].mean()),
                deepconf_bottom10_group=float(np.sort(groups)[:k].mean()),
                mean_logprob=float(np.mean(arrays['logprob'][:p])),
                neg_mean_entropy=-float(np.mean(arrays['entropy'][:p])),
                neg_frac_outside_nucleus=-float(np.mean(np.asarray(arrays['mass_above'][:p]) >= TOP_P)))


def consistency_gate(compare):
    """Fixed before compare-valid.json is read: generation vs teacher-forced nucleus log-probabilities."""
    if compare is None:
        return dict(passed=False, reason='compare file missing')
    med = compare['abs_diff_nucleus']['quantiles']['50']
    mean = compare['abs_diff_nucleus']['mean']
    share = compare['sampled_outside_teacher_nucleus'] / max(1, compare['tokens'])
    ok = med <= CONSISTENCY['median_abs_nucleus'] and mean <= CONSISTENCY['mean_abs_nucleus'] and \
        share <= CONSISTENCY['outside_share']
    return dict(passed=bool(ok), median_abs_nucleus=med, mean_abs_nucleus=mean, outside_share=share,
                thresholds=CONSISTENCY, tokens=compare['tokens'])


def demean(x, names):
    """Centre rows within theorem (label-free; uses every at-risk sample of the theorem)."""
    g = group_ids(list(names))
    sums = np.zeros((g.max() + 1, x.shape[1]))
    np.add.at(sums, g, x)
    return x - (sums / np.bincount(g)[:, None])[g]


def pca_folds(x, names, k=5, dim=PCA_DIM):
    """Per theorem-grouped fold: in-fold PCA projections (label-free, so reused across label permutations)."""
    folds = np.array([ea.fold_of(n, k) for n in names])
    out = []
    for f in range(k):
        tr, te = folds != f, folds == f
        if not te.any() or tr.sum() < 2:
            continue
        mu = x[tr].mean(0)
        xc = x[tr] - mu
        gram = xc @ xc.T
        vals, vecs = np.linalg.eigh(gram)
        top = np.argsort(vals)[::-1][:min(dim, len(vals))]
        keep = top[vals[top] > 1e-9 * max(vals.max(), 1e-30)]
        comps = (xc.T @ vecs[:, keep]) / np.sqrt(vals[keep])
        ztr, zte = xc @ comps, (x[te] - mu) @ comps
        sd = ztr.std(0)
        sd[sd == 0] = 1
        out.append((tr, te, ztr / sd, zte / sd))
    return out


def probe_logits(cached, y, l2=L2):
    """Out-of-fold log-odds of success from L2 logistic regression on cached in-fold PCA scores."""
    y = np.asarray(y, float)
    n = len(y)
    pred = np.full(n, np.nan)
    for tr, te, ztr, zte in cached:
        if y[tr].min() == y[tr].max():
            m = min(max(y[tr].mean(), 1e-6), 1 - 1e-6)
            pred[te] = math.log(m / (1 - m))
            continue
        w = ea.fit_logistic(ztr, y[tr], l2)
        pred[te] = np.hstack([np.ones((len(zte), 1)), zte]) @ w
    return pred


def relative_scores(rows, score, min_earlier=RELATIVE_MIN_EARLIER):
    """Score minus the mean score of the theorem's earlier-drawn at-risk samples (sample-index order),
    over the pooled within-theorem SD (label-free). NaN with fewer than min_earlier earlier samples."""
    score = np.asarray(score, float)
    names = [r[0] for r in rows]
    g = group_ids(names)
    resid = score - (np.bincount(g, score) / np.bincount(g))[g]
    sd = float(np.sqrt(np.mean(resid ** 2))) or 1.0
    out = np.full(len(rows), np.nan)
    by = {}
    for i, r in enumerate(rows):
        by.setdefault(r[0], []).append(i)
    for idx in by.values():
        idx = sorted(idx, key=lambda i: rows[i][1])
        for j, i in enumerate(idx):
            if j >= min_earlier:
                out[i] = (score[i] - score[idx[:j]].mean()) / sd
    return out


def trajectory(theorem, decide, cost=ea.token_cost):
    """Infinite-budget run; decide(sample, k) -> (abort position or None, stop theorem after this sample)."""
    spent, starts, aborted = 0, [], 0
    for k, s in enumerate(theorem.samples):
        starts.append(spent)
        a, stop = decide(s, k)
        if a is not None:
            if not 0 < a < s.length:
                raise ValueError('abort position %r outside (0, %d)' % (a, s.length))
            spent += cost(s, a)
            aborted += 1
        else:
            spent += cost(s, None)
            if s.success:
                return dict(total=spent, success_at=spent, starts=starts, aborted=aborted, exhausted=False)
        if stop:
            break
    return dict(total=spent, success_at=None, starts=starts, aborted=aborted, exhausted=True)


def replay_decide(theorems, make_decide):
    trajs = [trajectory(t, make_decide(t)) for t in theorems]
    return dict(total=np.array([r['total'] for r in trajs], float),
                success_at=np.array([r['success_at'] if r['success_at'] is not None else np.inf
                                     for r in trajs], float), trajs=trajs)


def theorem_level_decide(tscores, thr, p=PRIMARY_PREFIX, m=THEOREM_LEVEL_M):
    """Stop a theorem whose first m drawn samples score as doomed. tscores[name] = mean prefix-p score of
    those of its first m samples that reach p (absent if none does). The decision is taken when the m-th
    sample reaches p (or finishes, if shorter): that sample is aborted at p and no more are drawn."""
    def make(theorem):
        ts = tscores.get(theorem.name)

        def decide(s, k):
            if k != m - 1 or ts is None or ts >= thr:
                return None, False
            return (p if s.length > p else None), True
        return decide
    return make


def scored_decide(scores, thr, p):
    """Abort a sample at p when its score is below thr (NaN or missing scores never abort)."""
    def make(theorem):
        def decide(s, k):
            v = scores.get((theorem.name, s.index), np.nan)
            return (p if (s.length > p and v < thr) else None), False
        return decide
    return make


def scored_cap_decide(scores, thr, p, cap):
    """Abort at p when the score is below thr; otherwise apply the length cap (secondary policy)."""
    def make(theorem):
        def decide(s, k):
            v = scores.get((theorem.name, s.index), np.nan)
            if cap > p and s.length > p and v < thr:
                return p, False
            return (cap if s.length > cap else None), False
        return decide
    return make


def sweep(theorems, scores, p, s_target, t_cap, levels=np.linspace(0.05, 0.95, 19), theorem_level=False, cap=None):
    """Threshold sweep at quantiles of the defined scores: T(S*) and saving against the best cap.
    With cap, samples not aborted by the score are length-capped (signal + cap policy)."""
    vals = np.array([v for v in scores.values() if not np.isnan(v)])
    out = []
    if not len(vals):
        return dict(sweep=out, best_in_sample=None)
    for q in levels:
        thr = float(np.quantile(vals, q))
        if theorem_level:
            make = theorem_level_decide(scores, thr, p)
        elif cap:
            make = scored_cap_decide(scores, thr, p, cap)
        else:
            make = scored_decide(scores, thr, p)
        r = replay_decide(theorems, make)
        t, _ = ea.tokens_at(r['total'], r['success_at'], s_target)
        out.append(dict(quantile=round(float(q), 2), threshold=thr, tokens=t,
                        vs_best_cap=1 - t / t_cap if math.isfinite(t) and t_cap > 0 else None))
    ok = [x for x in out if x['vs_best_cap'] is not None]
    return dict(sweep=out, best_in_sample=max(ok, key=lambda x: x['vs_best_cap']) if ok else None)


def bank_reference(theorems, p=PRIMARY_PREFIX):
    base = ea.replay(theorems, ea.no_abort)
    s_max = int(np.isfinite(base['success_at']).sum())
    s = ea.target_count(s_max, ea.HEADLINE_TARGET)
    caps = {c: ea.replay(theorems, ea.length_cap(c)) for c in ea.CAPS}
    t_cap, c_best = ea.cap_envelope(caps, np.arange(len(theorems)), s)
    orc = ea.replay(theorems, ea.oracle(p))
    t_o, _ = ea.tokens_at(orc['total'], orc['success_at'], s)
    return dict(s_max=s_max, target_solved=s, best_cap=c_best, best_cap_tokens=t_cap,
                oracle_tokens=t_o, oracle_headroom=1 - t_o / t_cap if t_cap > 0 and math.isfinite(t_cap) else None)


def planted(y, names, auroc_target, tau, rng):
    """Score = d*y + theorem effect (sd tau, label-free) + N(0,1): within-theorem AUROC = Phi(d / sqrt 2)."""
    from statistics import NormalDist
    d = math.sqrt(2) * NormalDist().inv_cdf(auroc_target)
    g = group_ids(list(names))
    u = rng.normal(0, tau, g.max() + 1)[g] if tau else 0.0
    return d * np.asarray(y, float) + u + rng.normal(size=len(y))


def simulate(theorems, reps_headroom=100, reps_power=200, boot=500, seed=0, p=PRIMARY_PREFIX,
             aurocs=SIM_AUROCS, mixed_sizes=SIM_MIXED, taus=(1.0, 0.0)):
    """Uses real lengths and labels; no feature. Realized headroom of planted signals at p in the replay
    (in-sample best threshold, as the analysis reports it) and power of the within-theorem decision rule
    as a function of the number of at-risk mixed theorems."""
    ref = bank_reference(theorems, p)
    rows = [(t.name, s.index, s.success) for t in theorems for s in t.samples if s.length > p]
    y = np.array([r[2] for r in rows], bool)
    names = [r[0] for r in rows]
    rng = np.random.default_rng(seed)
    out = dict(prefix=p, reference=ref, at_risk_samples=len(rows), at_risk_successes=int(y.sum()),
               headroom={}, power={}, reps_headroom=reps_headroom, reps_power=reps_power, boot=boot, seed=seed)
    for tau in taus:
        res = {}
        for a in aurocs:
            vals, wins, comb = [], [], []
            for _ in range(reps_headroom):
                sc = planted(y, names, a, tau, rng)
                scores = {(r[0], r[1]): v for r, v in zip(rows, sc)}
                b = sweep(theorems, scores, p, ref['target_solved'], ref['best_cap_tokens'])['best_in_sample']
                vals.append(b['vs_best_cap'] if b else np.nan)
                b = sweep(theorems, scores, p, ref['target_solved'], ref['best_cap_tokens'],
                          cap=ref['best_cap'])['best_in_sample']
                comb.append(b['vs_best_cap'] if b else np.nan)
                w = within_stats(sc, y, names, boot=1)['within']
                wins.append(np.nan if w is None else w)
            vals, comb = np.array(vals, float), np.array(comb, float)
            res['%.2f' % a] = dict(mean_headroom=float(np.nanmean(vals)), median=float(np.nanmedian(vals)),
                                   q10=float(np.nanpercentile(vals, 10)), q90=float(np.nanpercentile(vals, 90)),
                                   unreached=int(np.isnan(vals).sum()), realized_within_mean=float(np.nanmean(wins)),
                                   with_cap=dict(mean_headroom=float(np.nanmean(comb)),
                                                 median=float(np.nanmedian(comb)),
                                                 q10=float(np.nanpercentile(comb, 10)),
                                                 q90=float(np.nanpercentile(comb, 90))))
        out['headroom']['tau_%.1f' % tau] = res
    primary = out['headroom']['tau_%.1f' % taus[0]]
    floor = next((a for a in aurocs if a > 0.5 and primary['%.2f' % a]['mean_headroom'] >= PRACTICAL_HEADROOM), None)
    out['floor'] = dict(auroc=floor, rule='smallest planted within-theorem AUROC whose mean realized headroom '
                        '(in-sample best threshold, tau=%.1f) is >= %.2f' % (taus[0], PRACTICAL_HEADROOM),
                        null_mean_headroom=primary['0.50']['mean_headroom'] if 0.5 in aurocs else None)
    pool = {}
    for r in rows:
        pool.setdefault(r[0], []).append(r[2])
    mixed = [np.array(v, bool) for v in pool.values() if 0 < sum(v) < len(v)]
    out['pool_mixed_theorems'] = len(mixed)
    if mixed:
        for a in aurocs:
            row = {}
            for k in mixed_sizes:
                hits, lows = 0, []
                for _ in range(reps_power):
                    pick = rng.integers(0, len(mixed), k)
                    yy = np.concatenate([mixed[i] for i in pick])
                    nn = np.concatenate([np.full(len(mixed[i]), j) for j, i in enumerate(pick)]).astype(str)
                    st = within_stats(planted(yy, nn, a, 1.0, rng), yy, nn, boot=boot, seed=int(rng.integers(1 << 30)))
                    lows.append(st['low_bonferroni'])
                    hits += st['low_bonferroni'] > 0.5
                row[str(k)] = dict(power=hits / reps_power, median_low=float(np.median(lows)))
            out['power']['%.2f' % a] = row
    return out


def outcome_labels(sample, outcome):
    """(at risk for this outcome, success) for one sample."""
    if outcome == 'any_failure':
        return True, sample.success
    if outcome == 'reaches_cap':
        return True, sample.kind != 'truncated'
    if outcome == 'lean_given_completed':
        return sample.kind != 'truncated', sample.success
    raise ValueError(outcome)


def recheck_map(run):
    """016 re-check verdicts for first-pass timeouts: (name, sample) -> passed (last attempt per code)."""
    path = run / 'verify-recheck' / 'valid' / 'checks.jsonl'
    best = {}
    for r in ea.read_jsonl(path, tolerate_partial_tail=True) if path.exists() else []:
        if r.get('first_kind') != 'timeout' or r.get('passed') is None:
            continue
        for name, idx in r['samples']:
            key = (name, idx)
            if key not in best or r['attempt'] >= best[key][0]:
                best[key] = (r['attempt'], r['passed'] is True)
    return {k: v[1] for k, v in best.items()}, (ea.sha_file(path) if path.exists() else None)


def apply_recheck(theorems, mapping):
    changed = 0
    for t in theorems:
        for s in t.samples:
            if s.kind == 'timeout' and (t.name, s.index) in mapping:
                s.success = mapping[(t.name, s.index)]
                changed += 1
    return changed


def load_features(theorems, feat_dir, verified_only, prefixes=PREFIXES, layers=LAYERS):
    """Confidence features and hidden states per (theorem, sample, prefix). Token ids are checked by hash."""
    spec = json.loads((feat_dir.parent / 'features.json').read_text())
    if spec['features']['version'] != FEATURE_VERSION or not spec['hash'].startswith(FEATURE_HASH_PREFIX):
        raise SystemExit('Feature version or hash differs from prefill-v1')
    lay_idx = [spec['features']['layers'].index(L) for L in layers]
    index = {(r['name'], r['sample']): r for r in ea.read_jsonl(feat_dir / 'index.jsonl', tolerate_partial_tail=True)}
    keep, missing = [], []
    for t in theorems:
        if all((t.name, s.index) in index for s in t.samples):
            keep.append(t)
        elif verified_only:
            missing.append(t.name)
        else:
            raise SystemExit('Features missing for %s' % t.name)
    conf, hidden, bad = {}, {}, 0
    for t in keep:
        for s in t.samples:
            row = index[(t.name, s.index)]
            if row['token_ids_sha256'] != hashlib.sha256(json.dumps(s.token_ids).encode()).hexdigest():
                bad += 1
            z = np.load(feat_dir / row['file'])
            pos = list(z['positions'])
            arrays = {k: z[k][:max(prefixes)] for k in ('top20_mean_logprob', 'logprob', 'entropy', 'mass_above')}
            for p in prefixes:
                if s.length <= p:
                    break
                conf[(t.name, s.index, p)] = confidence_features(arrays, p)
                hidden[(t.name, s.index, p)] = z['hidden'][pos.index('prefix_%d' % p)][lay_idx].astype(np.float32)
    if bad:
        raise SystemExit('%d feature files do not match the saved token ids' % bad)
    return keep, conf, hidden, dict(theorems_with_features=len(keep), excluded_missing_features=missing)


def at_risk_rows(theorems, p, outcome):
    rows = []
    for t in theorems:
        for s in t.samples:
            risk, y = outcome_labels(s, outcome)
            if risk and s.length > p:
                rows.append((t.name, s.index, bool(y), s.kind, s.index))
    return rows


def strata_of(theorems, rows):
    """Permutation strata: theorem x number of prefixes the sample passes (joint across prefixes)."""
    lengths = {(t.name, s.index): s.length for t in theorems for s in t.samples}
    keys = [(r[0], sum(lengths[(r[0], r[1])] > p for p in PREFIXES)) for r in rows]
    ids = {k: i for i, k in enumerate(sorted(set(keys)))}
    return np.array([ids[k] for k in keys])


def analyze(theorems, conf, hidden, text_scores=None, boot=BOOT, perms_conf=PERMS_CONF, perms_probe=PERMS_PROBE,
            seed=0, gate_ok=True, floor=None, power_at_floor=None):
    ref = bank_reference(theorems)
    out = dict(reference=ref, signals={}, decision={})
    all_rows = at_risk_rows(theorems, 0, 'any_failure')
    key_pos = {(r[0], r[1]): i for i, r in enumerate(all_rows)}
    strata = strata_of(theorems, all_rows)
    rng = np.random.default_rng(seed)
    probe_cache, primary_scores = {}, {}

    for outcome in OUTCOMES:
        res = {}
        for p in PREFIXES:
            rows = at_risk_rows(theorems, p, outcome)
            rows = [r for r in rows if (r[0], r[1], p) in conf]
            if not rows:
                continue
            y = np.array([r[2] for r in rows], bool)
            names = [r[0] for r in rows]
            cell = dict(samples=len(rows), successes=int(y.sum()))
            if gate_ok:
                for f in CONF_FEATURES:
                    sc = np.array([conf[(r[0], r[1], p)][f] for r in rows])
                    cell[f] = dict(within=within_stats(sc, y, names, boot, seed),
                                   pooled=ea.auroc(sc, y))
                    if outcome == 'any_failure' and f == PRIMARY_CONF:
                        primary_scores[('conf', p)] = (rows, sc)
            layers = LAYERS if outcome == 'any_failure' else (PRIMARY_LAYER,)
            for li, L in enumerate(LAYERS):
                if L not in layers:
                    continue
                x = np.stack([hidden[(r[0], r[1], p)][li] for r in rows]).astype(np.float64)
                for v in PROBE_VARIANTS:
                    if outcome != 'any_failure' and v != PRIMARY_PROBE[0]:
                        continue
                    xv = demean(x, names) if v == 'demeaned' else x
                    cache = pca_folds(xv, names)
                    sc = probe_logits(cache, y)
                    cell['probe_%s_L%d' % (v, L)] = dict(within=within_stats(sc, y, names, boot, seed),
                                                         pooled=ea.auroc(sc, y))
                    if outcome == 'any_failure':
                        probe_cache[(v, L, p)] = (rows, cache)
                        primary_scores[(v, L, p)] = (rows, sc)
            if text_scores is not None and outcome == 'any_failure' and p in text_scores:
                sc = np.array([text_scores[p].get((r[0], r[1]), np.nan) for r in rows])
                cell['text_lean_probe'] = dict(within=within_stats(sc, y, names, boot, seed), pooled=ea.auroc(sc, y))
                primary_scores[('text', p)] = (rows, sc)
            res[str(p)] = cell
        out['signals'][outcome] = res

    y_all = np.array([r[2] for r in all_rows], bool)

    def maxstat(tests, perms, fit):
        obs = {}
        for key, (rows, sc_fn) in tests.items():
            idx = np.array([key_pos[(r[0], r[1])] for r in rows])
            yy = y_all[idx]
            w = within_stats(sc_fn(yy), yy, [r[0] for r in rows], boot=1)['within']
            obs[key] = (idx, rows, w)
        null = []
        for _ in range(perms):
            yp = permute_within(y_all, strata, rng)
            m = 0.0
            for key, (idx, rows, w) in obs.items():
                yy = yp[idx]
                st = within_stats(tests[key][1](yy) if fit else tests[key][1](None), yy, [r[0] for r in rows], boot=1)
                if st['within'] is not None:
                    m = max(m, abs(st['within'] - 0.5))
            null.append(m)
        null = np.array(null)
        return {('%s' % (key,)): dict(within=w, adjusted_p=float((1 + (null >= abs(w - 0.5) - 1e-12).sum()) /
                                                                (1 + perms)) if w is not None else None)
                for key, (idx, rows, w) in obs.items()}

    if gate_ok:
        tests = {}
        for p in PREFIXES:
            rows = [r for r in at_risk_rows(theorems, p, 'any_failure') if (r[0], r[1], p) in conf]
            for f in CONF_FEATURES:
                sc = np.array([conf[(r[0], r[1], p)][f] for r in rows])
                tests[(f, p)] = (rows, lambda _y, sc=sc: sc)
        out['permutation_confidence'] = dict(perms=perms_conf, results=maxstat(tests, perms_conf, False))
    tests = {k: (rows, (lambda yy, cache=cache: probe_logits(cache, yy))) for k, (rows, cache) in probe_cache.items()}
    out['permutation_probe'] = dict(perms=perms_probe, results=maxstat(tests, perms_probe, True))

    p = PRIMARY_PREFIX
    replay_out = {}
    for name, key in (('confidence_primary', ('conf', p)), ('probe_primary', PRIMARY_PROBE + (p,)),
                      ('probe_pooled_L%d' % PRIMARY_LAYER, ('pooled', PRIMARY_LAYER, p)), ('text_lean_probe', ('text', p))):
        if key not in primary_scores:
            continue
        rows, sc = primary_scores[key]
        y = np.array([r[2] for r in rows], bool)
        rel = relative_scores(rows, sc)
        scores = {(r[0], r[1]): v for r, v in zip(rows, sc)}
        rscores = {(r[0], r[1]): v for r, v in zip(rows, rel)}
        tsc = {}
        for t in theorems:
            first = [scores[(t.name, s.index)] for s in t.samples[:THEOREM_LEVEL_M] if (t.name, s.index) in scores]
            if first:
                tsc[t.name] = float(np.mean(first))
        replay_out[name] = dict(
            relative_within=within_stats(rel, y, [r[0] for r in rows], boot, seed),
            scored=sweep(theorems, scores, p, ref['target_solved'], ref['best_cap_tokens']),
            relative=sweep(theorems, rscores, p, ref['target_solved'], ref['best_cap_tokens']),
            scored_with_cap=sweep(theorems, scores, p, ref['target_solved'], ref['best_cap_tokens'], cap=ref['best_cap']),
            theorem_level=sweep(theorems, tsc, p, ref['target_solved'], ref['best_cap_tokens'], theorem_level=True))
    out['replay'] = replay_out

    prim = out['signals']['any_failure'].get(str(p), {})
    dec = {}
    for name, key in (('confidence', PRIMARY_CONF), ('probe', 'probe_%s_L%d' % PRIMARY_PROBE)):
        st = prim.get(key, {}).get('within')
        if not st or st.get('within') is None:
            dec[name] = dict(verdict='not evaluable')
            continue
        detect = st['low_bonferroni'] > 0.5
        practical = floor is not None and st['within'] >= floor
        if detect and practical:
            v = 'supported'
        elif detect:
            v = 'detected, below practical floor'
        elif power_at_floor is not None and power_at_floor < 0.8:
            v = 'inconclusive (underpowered)'
        else:
            v = 'not supported'
        dec[name] = dict(verdict=v, within=st['within'], low_bonferroni=st['low_bonferroni'], floor=floor,
                         power_at_floor=power_at_floor)
    dec['C4'] = 'supported' if 'supported' in (dec['confidence'].get('verdict'), dec['probe'].get('verdict')) \
        else 'not supported'
    if ('demeaned', PRIMARY_LAYER, p) in primary_scores:
        rows, sp = primary_scores[('demeaned', PRIMARY_LAYER, p)]
        y = np.array([r[2] for r in rows], bool)
        names = [r[0] for r in rows]
        comp = {}
        for other, key in (('deepconf', ('conf', p)), ('text_lean', ('text', p))):
            if key in primary_scores:
                comp[other] = paired_within_diff(sp, primary_scores[key][1], y, names, boot, seed)
        dec['C5_probe_minus'] = comp
        dec['C5'] = 'supported' if comp and all(c and c['low95'] > 0 for c in comp.values()) and \
            len(comp) == 2 else 'not supported'
    out['decision'] = dec
    return out


def text_lean_scores(theorems, detok):
    """006's frozen text + Lean-structure features, CV logistic (same folds), out-of-fold P(success)."""
    feats = {(t.name, s.index): ea.sample_features(detok, t, s, PREFIXES) for t in theorems for s in t.samples}
    cols = ea.TEXT_FEATURES + ea.LEAN_FEATURES
    out = {}
    for p in PREFIXES:
        rows = [(t.name, s.index, [feats[(t.name, s.index)][p][c] for c in cols], s.success)
                for t in theorems for s in t.samples if p in feats[(t.name, s.index)]]
        if rows:
            pred = ea.cv_scores(rows)
            out[p] = {(r[0], r[1]): v for r, v in zip(rows, pred)}
    return out


def self_test():
    sc = np.array([0.1, 0.4, 0.35, 0.8, 0.5, 0.5, 0.2, 0.9])
    y = np.array([0, 0, 1, 1, 0, 1, 1, 1], bool)
    g = np.array([0, 0, 0, 0, 1, 1, 2, 2])
    U, P = group_u(sc, y, g)
    assert list(P) == [4, 1, 0] and U[0] / P[0] == ea.auroc(sc[:4], y[:4]) == 0.75 and U[1] == 0.5, (U, P)
    ref = ea.auroc_split(sc, y, g)
    st = within_stats(sc, y, g.astype(str), boot=200)
    assert abs(st['within'] - ref['within']) < 1e-12 and st['mixed_theorems'] == 2 and st['pairs'] == 5
    assert st['low_bonferroni'] <= st['low95'] <= st['within'] <= st['high95'] <= st['high_bonferroni']
    rng = np.random.default_rng(1)
    s2, y2, g2 = rng.normal(size=300).round(1), rng.random(300) < 0.4, rng.integers(0, 20, 300)
    U2, P2 = group_u(s2, y2, g2)
    assert abs(U2.sum() / P2.sum() - ea.auroc_split(s2, y2, g2)['within']) < 1e-12
    strata = rng.integers(0, 7, 300)
    yp = permute_within(y2, strata, rng)
    assert all(yp[strata == k].sum() == y2[strata == k].sum() for k in range(7)) and (yp != y2).any()
    arr = dict(top20_mean_logprob=np.array([-1., -2., -3., -1., -5., -1., -9.]), logprob=np.zeros(7) - 0.5,
               entropy=np.ones(7), mass_above=np.array([0, 0.96, 0, 0, 0, 0, 0.99]))
    f = confidence_features(arr, 6, window=2)
    assert f['deepconf_lowest_group'] == 1.5 and f['deepconf_tail'] == 3.0 and f['deepconf_bottom10_group'] == 1.5
    assert f['mean_logprob'] == -0.5 and f['neg_mean_entropy'] == -1 and abs(f['neg_frac_outside_nucleus'] + 1 / 6) < 1e-12
    assert confidence_features(arr, 1, window=2)['deepconf_lowest_group'] == 1.0
    good = dict(tokens=1000, sampled_outside_teacher_nucleus=2, abs_diff_nucleus=dict(mean=0.02, quantiles={'50': 0.0}))
    assert consistency_gate(good)['passed'] and not consistency_gate(None)['passed']
    bad = dict(good, sampled_outside_teacher_nucleus=50)
    assert not consistency_gate(bad)['passed']
    x = np.array([[1., 2.], [3., 4.], [10., 10.]])
    assert np.allclose(demean(x, ['a', 'a', 'b']), [[-1, -1], [1, 1], [0, 0]])
    rows = [('a', 0), ('a', 3), ('a', 1), ('a', 2), ('b', 0)]
    rel = relative_scores(rows, np.array([1., 10., 3., 5., 7.]), min_earlier=2)
    resid = np.array([1 - 4.75, 10 - 4.75, 3 - 4.75, 5 - 4.75, 0.0])
    sd = np.sqrt(np.mean(resid ** 2))
    assert np.isnan(rel[0]) and np.isnan(rel[2]) and np.isnan(rel[4])
    assert abs(rel[3] - (5 - 2) / sd) < 1e-12 and abs(rel[1] - (10 - 3) / sd) < 1e-12
    n, d = 400, 50
    names = ['t%d' % (i // 8) for i in range(n)]
    yy = rng.random(n) < 0.5
    xx = rng.normal(size=(n, d))
    xx[:, 0] += 2.0 * yy
    cache = pca_folds(xx, names, dim=8)
    lo = probe_logits(cache, yy)
    assert not np.isnan(lo).any() and ea.auroc(lo, yy) > 0.8
    th = np.repeat(rng.normal(0, 5, n // 8), 8)
    x3 = np.column_stack([th + 0.3 * yy + rng.normal(0, 0.3, n), rng.normal(0, 0.1, size=(n, 5))])
    y3 = yy
    w_dm = within_stats(probe_logits(pca_folds(demean(x3, names), names, dim=4), y3), y3, names, boot=1)['within']
    w_pool = within_stats(probe_logits(pca_folds(x3, names, dim=4), y3), y3, names, boot=1)['within']
    assert w_dm > 0.65 and w_dm > w_pool, (w_dm, w_pool)
    bank = ea.synthetic()
    r = replay_decide(bank, theorem_level_decide({'A': 0.0, 'B': 0.0}, 0.5, p=4, m=2))
    assert list(r['total']) == [14, 15, 6] and np.isinf(r['success_at'][0]) and r['success_at'][2] == 6
    r = replay_decide(bank, theorem_level_decide({'A': 0.9}, 0.5, p=4, m=2))
    assert list(r['total']) == [30, 15, 6]
    r = replay_decide(bank, scored_decide({('A', 0): 0.1, ('A', 1): 0.9}, 0.5, 4))
    base = ea.replay(bank, ea.scored({('A', 0): {4: 0.1}, ('A', 1): {4: 0.9}}, {4: 0.5}))
    assert list(r['total']) == list(base['total']) == [24, 15, 6]
    r = replay_decide(bank, scored_cap_decide({('A', 0): 0.1}, 0.5, 4, 8))
    assert list(r['total']) == [4 + 8 + 5, 8 + 3, 6] and r['success_at'][0] == 17
    ny = np.tile([True, False, False, False], 2000)
    nn = np.repeat(np.arange(400), 20).astype(str)
    w = within_stats(planted(ny, nn, 0.7, 1.0, rng), ny, nn, boot=1)['within']
    assert abs(w - 0.7) < 0.02, w
    S = ea.Sample
    sim_bank = [ea.Theorem('T%d' % i, [S(j, 3000 + 700 * ((i * 7 + j * 3) % 9), (i + j) % 5 == 0) for j in range(8)])
                for i in range(12)]
    sm = simulate(sim_bank, reps_headroom=3, reps_power=5, boot=50, p=4096, aurocs=(0.5, 0.8), mixed_sizes=(6,))
    assert sm['pool_mixed_theorems'] > 0 and '0.80' in sm['power'] and sm['at_risk_samples'] > 0
    s_tr, s_le = S(0, 10, False, 'truncated'), S(1, 10, False, 'lean_error')
    assert outcome_labels(s_tr, 'reaches_cap') == (True, False) and outcome_labels(s_le, 'reaches_cap') == (True, True)
    assert outcome_labels(s_tr, 'lean_given_completed')[0] is False
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp)
        (run / 'verify-recheck' / 'valid').mkdir(parents=True)
        (run / 'verify-recheck' / 'valid' / 'checks.jsonl').write_text(
            json.dumps(dict(first_kind='timeout', attempt=1, passed=False, samples=[['A', 0]])) + '\n' +
            json.dumps(dict(first_kind='timeout', attempt=2, passed=True, samples=[['A', 0], ['B', 1]])) + '\n' +
            json.dumps(dict(first_kind='timeout', attempt=3, passed=None, samples=[['B', 1]])) + '\n')
        m, _ = recheck_map(run)
        assert m == {('A', 0): True, ('B', 1): True}, m
        bank2 = [ea.Theorem('A', [S(0, 5, False, 'timeout'), S(1, 5, False, 'lean_error')])]
        assert apply_recheck(bank2, m) == 1 and bank2[0].samples[0].success
    with tempfile.TemporaryDirectory() as tmp:
        fd = Path(tmp) / 'bank' / 'valid'
        fd.mkdir(parents=True)
        (fd.parent / 'features.json').write_text(json.dumps(dict(
            hash=FEATURE_HASH_PREFIX + '0' * 52, features=dict(version=FEATURE_VERSION, layers=list(LAYERS)))))
        theorems, index = [], []
        for i in range(10):
            smp = []
            for j in range(8):
                L = 4097 + 1500 * ((i + j) % 4) + (13000 if j % 3 == 0 else 0)
                ok = (i * 3 + j) % 4 == 0 and i % 5 != 0
                ids = [int(v) for v in rng.integers(0, 50, L)]
                smp.append(S(j, L, ok, 'verified' if ok else ('truncated' if j % 3 == 0 else 'lean_error'), ids))
                c = rng.normal(-1, 0.3, L) - (0.4 if ok else 0.0)
                tok = dict(top20_mean_logprob=c.astype(np.float32), logprob=c.astype(np.float32),
                           entropy=(-c).astype(np.float32), mass_above=np.zeros(L, np.float32))
                labels = ['prompt_last'] + ['prefix_%d' % p for p in PREFIXES if p <= L] + ['end']
                hid = rng.normal(size=(len(labels), len(LAYERS), 6)).astype(np.float32)
                hid[:, 2, 0] += 1.5 * ok
                fn = 'T%d.%d.npz' % (i, j)
                np.savez(fd / fn, hidden=hid, positions=np.asarray(labels), **tok)
                index.append(dict(name='T%d' % i, sample=j, file=fn,
                                  token_ids_sha256=hashlib.sha256(json.dumps(ids).encode()).hexdigest()))
            theorems.append(ea.Theorem('T%d' % i, smp))
        (fd / 'index.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in index))
        keep, conf, hidden, rep = load_features(theorems, fd, False)
        assert len(keep) == 10 and (('T1', 0, 16384) in conf) == (theorems[1].samples[0].length > 16384)
        res = analyze(keep, conf, hidden, boot=50, perms_conf=5, perms_probe=3, floor=0.6, power_at_floor=0.9)
        w = res['signals']['any_failure']['4096'][PRIMARY_CONF]['within']['within']
        assert w > 0.8, w
        assert res['signals']['any_failure']['4096']['probe_demeaned_L27']['within']['within'] > 0.7
        assert res['decision']['confidence']['verdict'] in ('supported', 'inconclusive (underpowered)',
                                                           'detected, below practical floor', 'not supported')
        assert 'confidence_primary' in res['replay'] and res['permutation_probe']['perms'] == 3
        index[0]['token_ids_sha256'] = 'x'
        (fd / 'index.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in index))
        try:
            load_features(theorems, fd, False)
            raise AssertionError('accepted a token-id mismatch')
        except SystemExit:
            pass
    try:
        ea.load_bank(Path('/nonexistent'), 'test', 16)
        raise AssertionError('accepted the test split')
    except SystemExit:
        pass
    print('self-test passed')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('command', nargs='?', choices=('simulate', 'analyze'))
    ap.add_argument('--run', type=Path)
    ap.add_argument('--split', default='valid')
    ap.add_argument('--pool', type=int, default=16)
    ap.add_argument('--out', type=Path)
    ap.add_argument('--features', type=Path, help='feature split directory, e.g. <features>/bank/valid')
    ap.add_argument('--compare', type=Path, help='compare-valid.json from the consistency check')
    ap.add_argument('--tokenizer', type=Path)
    ap.add_argument('--simulation', type=Path, help='output of simulate on the same bank (floor and power)')
    ap.add_argument('--verified-only', action='store_true', help='pilot: skip theorems not fully verified/extracted')
    ap.add_argument('--recheck', action='store_true', help='sensitivity: replace first-pass timeouts by 016 re-checks')
    ap.add_argument('--boot', type=int, default=BOOT)
    ap.add_argument('--family', help='keep only bank rows of this family (e.g. proofnet)')
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return
    if a.split != 'valid':
        raise SystemExit('Only the valid split is accepted; the test split is sealed')
    if not (a.command and a.run and a.out):
        ap.error('a command, --run and --out are required')
    started, cpu0 = time.monotonic(), time.process_time()
    theorems, bank = ea.load_bank(a.run, a.split, a.pool, keep_tokens=(a.command == 'analyze'),
                                  verified_only=a.verified_only, family=a.family)
    result = dict(script='leansignal/analysis/internal_signals.py', command=a.command, split=a.split, pilot=a.verified_only,
                  bank=bank)
    if a.recheck:
        mapping, h = recheck_map(a.run)
        result['recheck'] = dict(changed=apply_recheck(theorems, mapping), checks_sha256=h)
    if a.command == 'simulate':
        result['simulation'] = simulate(theorems)
    else:
        keep, conf, hidden, frep = load_features(theorems, a.features, a.verified_only)
        result['features'] = dict(frep, dir=str(a.features), index_sha256=ea.sha_file(a.features / 'index.jsonl'))
        compare = json.loads(a.compare.read_text()) if a.compare and a.compare.exists() else None
        result['consistency_gate'] = consistency_gate(compare)
        sim = json.loads(a.simulation.read_text())['simulation'] if a.simulation else None
        floor = sim['floor']['auroc'] if sim else None
        power = None
        if sim and floor is not None:
            mixed = None
            rows = at_risk_rows(keep, PRIMARY_PREFIX, 'any_failure')
            per = {}
            for r in rows:
                per.setdefault(r[0], []).append(r[2])
            mixed = sum(0 < sum(v) < len(v) for v in per.values())
            sizes = sorted(int(k) for k in sim['power']['%.2f' % floor])
            nearest = min(sizes, key=lambda k: abs(k - mixed))
            power = sim['power']['%.2f' % floor][str(nearest)]['power']
            result['power_lookup'] = dict(mixed_at_risk=mixed, nearest_simulated=nearest, power=power)
        text = None
        if a.tokenizer:
            result['tokenizer_sha256'] = ea.sha_file(a.tokenizer)
            text = text_lean_scores(keep, ea.Detokenizer(a.tokenizer))
        result['analysis'] = analyze(keep, conf, hidden, text, boot=a.boot,
                                     gate_ok=result['consistency_gate']['passed'], floor=floor, power_at_floor=power)
        if a.verified_only:
            result['analysis']['decision']['note'] = 'pilot: descriptive only, no C4/C5 verdict'
    result['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                             cpu_seconds=time.process_time() - cpu0,
                             peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                             gpu_seconds=0, api_calls=0, lean_processes=0)
    a.out.write_text(json.dumps(result, indent=1, default=float) + '\n')
    print(json.dumps(dict(command=a.command, theorems=bank['theorems'], compute=result['compute']), indent=1))


if __name__ == '__main__':
    sys.exit(main())
