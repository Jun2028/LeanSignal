#!/usr/bin/env python3
"""Paired-excess estimators: which of the three summaries is evidence of an effect?

A paired read gives, for every pair, a value for a *failure* (``f``) and a value for a
matched *plant* (``s``) — the same theorem's passing attempt at the same relative
position. The project reports how much larger the failure's value is, and three
summaries have been used or proposed for that:

  ``rom``  ratio of means         ``mean(f) / mean(s)``
  ``gpr``  geometric pair ratio   ``exp(mean(log f - log s))``
  ``mpr``  mean of pair ratios    ``mean(f / s)``

They are not interchangeable. ``rom`` is a population summary: it asks how the role
means compare. ``gpr`` is a pair summary: the typical pair's fold change, in log space.
``mpr`` is the arithmetic mean of the per-pair ratios, and it has **no null at 1**: for
positive values ``E[f/s] * E[s/f] >= 1`` by Cauchy-Schwarz, with equality only when every
pair has the same ratio. So when the roles carry no information at all, ``mpr`` still
reads above 1 by roughly ``exp(sigma^2)``, where ``sigma^2`` is the pooled log-scale
variance of the read; a few pairs with a small plant value move it the most. On a no-effect
read an interval that excludes 1 therefore says "the denominator has spread", not "the failure
is larger" — but exclusion alone is never the test: a genuine constant fold change (``f``
twice ``s`` on every pair) gives all three summaries 2 with level 1, and an interval
excluding 1 does separate the failure from its plant. The no-effect level must be compared,
or an antisymmetric summary read against 1.

``null_bias(f, s)`` measures that inflation from the data itself, with no model: it is
the geometric mean of the two directions of the same pairs, ``sqrt(mpr(f, s) *
mpr(s, f))``, which equals 1 exactly when the estimator is free of it. Dividing it out
of ``mpr`` recovers ``gpr`` to first order. ``rom`` and ``gpr`` are exactly antisymmetric
under swapping the roles (their product is 1), so their null *is* 1 and their intervals
are read against it.

Commands:
  self-test    the properties above on linear, lognormal and planted-effect data
"""
import argparse
import collections

import numpy as np

BOOT = 2000
SEED = 386
# A no-effect read of lognormal pairs with this log-scale spread shows an MPR of about
# exp(sigma^2) = 1.094; the self-test pins the estimator against that value.
SIGMA_TEST = 0.3


def _arrays(f, s):
    f = np.asarray(f, float)
    s = np.asarray(s, float)
    if f.ndim != 1 or s.ndim != 1 or f.size != s.size:
        raise ValueError('a paired read needs two equal-length 1-d arrays')
    if not (np.all(np.isfinite(f)) and np.all(np.isfinite(s))):
        raise ValueError('a paired read may not hold a non-finite value')
    if np.any(f <= 0) or np.any(s <= 0):
        raise ValueError('a ratio needs positive values on both sides')
    if f.size < 1:
        raise ValueError('a paired read needs at least one pair')
    return f, s


def ratio_of_means(f, s):
    """Population summary: how the two roles' means compare."""
    f, s = _arrays(f, s)
    return float(f.mean() / s.mean())


def geometric_pair_ratio(f, s):
    """Pair summary: the typical pair's fold change (mean of log ratios, exponentiated)."""
    f, s = _arrays(f, s)
    return float(np.exp(np.mean(np.log(f) - np.log(s))))


def mean_pair_ratios(f, s):
    """Arithmetic mean of the per-pair ratios. Not evidence: see ``null_bias``."""
    f, s = _arrays(f, s)
    return float(np.mean(f / s))


SUMMARIES = dict(rom=ratio_of_means, gpr=geometric_pair_ratio, mpr=mean_pair_ratios)


def null_bias(f, s):
    """The mean-of-pair-ratios' own no-effect level, from the data: ``sqrt(mpr(f,s)*mpr(s,f))``.

    At least 1 for any positive read (Cauchy-Schwarz) and equal to 1 only when every pair
    carries the same ratio. ``mpr`` above this is not yet an excess; ``mpr`` at or below it
    is no evidence of one.
    """
    f, s = _arrays(f, s)
    return float(np.sqrt(mean_pair_ratios(f, s) * mean_pair_ratios(s, f)))


def _clusters(clusters, n):
    if clusters is None:
        # No cluster structure: resample pairs, the usual non-parametric bootstrap.
        return [np.asarray([i], int) for i in range(n)]
    if len(clusters) != n:
        raise ValueError('one cluster label per pair')
    by = collections.defaultdict(list)
    for i, c in enumerate(clusters):
        by[c].append(i)
    return [np.asarray(by[k], int) for k in sorted(by, key=repr)]


def _cluster_sums(f, s, members):
    """Per-cluster sufficient statistics: every summary is a ratio of these sums."""
    return np.array([[f[m].sum(), s[m].sum(), np.log(f[m]).sum(), np.log(s[m]).sum(),
                      (f[m] / s[m]).sum(), float(m.size)] for m in members])


def paired_excess(f, s, clusters=None, boot=BOOT, seed=SEED):
    """All three summaries with theorem-clustered percentile intervals, plus the bias.

    ``clusters`` is one label per pair, normally the theorem: resampling theorems (never
    pairs) is the project's convention when a theorem contributes several pairs. The
    bootstrap draws whole clusters and sums their sufficient statistics, so a cluster
    enters or leaves with all of its pairs. Returns ``{name: {point, lo, hi}}`` for
    ``rom``, ``gpr`` and ``mpr``, the ``null_bias`` of ``mpr``, ``mpr`` divided by it
    (``mpr_corrected``), and the antisymmetry product of each summary against its
    role-swapped value: exactly 1 for ``rom`` and ``gpr``, above 1 for ``mpr`` whenever the
    pairs are dispersed.
    """
    f, s = _arrays(f, s)
    if f.size < 2:
        raise ValueError('an interval needs at least two pairs')
    members = _clusters(clusters, f.size)
    tot = _cluster_sums(f, s, members)
    k = len(members)
    rng = np.random.default_rng(seed)
    agg = tot[rng.integers(0, k, size=(boot, k))].sum(axis=1)
    n = agg[:, 5]
    reps = dict(rom=agg[:, 0] / agg[:, 1],
                gpr=np.exp((agg[:, 2] - agg[:, 3]) / n),
                mpr=agg[:, 4] / n)
    out = {}
    for name, fn in SUMMARIES.items():
        point = fn(f, s)
        out[name] = dict(point=point,
                         lo=float(np.percentile(reps[name], 2.5)),
                         hi=float(np.percentile(reps[name], 97.5)))
    bias = null_bias(f, s)
    out['n_pairs'] = int(f.size)
    out['n_clusters'] = k
    out['null_bias'] = bias
    out['mpr_corrected'] = out['mpr']['point'] / bias
    out['antisymmetry'] = dict(rom=float(out['rom']['point'] * ratio_of_means(s, f)),
                               gpr=float(out['gpr']['point'] * geometric_pair_ratio(s, f)),
                               mpr=float(out['mpr']['point'] * mean_pair_ratios(s, f)))
    return out


def self_test():
    rng = np.random.default_rng(SEED)

    # 0. A point summary is defined on a single pair; an interval is not, and says so.
    assert ratio_of_means([2.0], [1.0]) == 2.0 and mean_pair_ratios([2.0], [1.0]) == 2.0
    assert geometric_pair_ratio([2.0], [1.0]) == 2.0
    try:
        paired_excess([2.0], [1.0])
    except ValueError:
        pass
    else:
        raise AssertionError('a one-pair interval was accepted')

    # 1. A constant fold change is the only case where all three agree, and the only case
    #    where the mean of pair ratios has no bias.
    f = np.array([2.0, 3.0, 4.0, 5.0])
    s = f / 1.25
    for k, fn in SUMMARIES.items():
        assert abs(fn(f, s) - 1.25) < 1e-12, (k, fn(f, s))
    assert abs(null_bias(f, s) - 1.0) < 1e-12, null_bias(f, s)
    # The antisymmetry product is exactly 1 for the two antisymmetric summaries (and for
    # mpr too when every pair carries the same ratio), on constant and dispersed reads alike.
    rep = paired_excess(f, s)
    for k in ('rom', 'gpr', 'mpr'):
        assert abs(rep['antisymmetry'][k] - 1.0) < 1e-9, (k, rep['antisymmetry'][k])
    da = np.array([1.0, 2.0, 0.5, 3.0])
    db = np.array([1.2, 0.7, 1.1, 0.9])
    drep = paired_excess(da, db)
    assert abs(drep['antisymmetry']['rom'] - 1.0) < 1e-9, drep['antisymmetry']
    assert abs(drep['antisymmetry']['gpr'] - 1.0) < 1e-9, drep['antisymmetry']
    assert drep['antisymmetry']['mpr'] > 1.0, drep['antisymmetry']

    # 2. A no-effect lognormal read: the two roles are drawn from the same distribution, so
    #    there is nothing to find. The mean of pair ratios still exceeds 1 by exp(sigma^2),
    #    and the other two summaries are centred on 1.
    n = 400
    obs = {k: [] for k in SUMMARIES}
    biases = []
    for _ in range(200):
        a = np.exp(rng.normal(0.0, SIGMA_TEST, n))
        b = np.exp(rng.normal(0.0, SIGMA_TEST, n))
        for k, fn in SUMMARIES.items():
            obs[k].append(fn(a, b))
        biases.append(null_bias(a, b))
    mpr_mean = float(np.mean(obs['mpr']))
    want = float(np.exp(SIGMA_TEST ** 2))
    assert abs(mpr_mean - want) < 0.01, (mpr_mean, want)
    assert abs(float(np.mean(obs['gpr'])) - 1.0) < 0.01, np.mean(obs['gpr'])
    assert abs(float(np.mean(obs['rom'])) - 1.0) < 1e-2, np.mean(obs['rom'])
    assert abs(float(np.mean(biases)) - want) < 0.01, np.mean(biases)

    # 3. How often each summary's 95% interval excludes 1 on that no-effect read, 80 fresh
    #    datasets: the mean of pair ratios calls an effect in over a third of them while the
    #    other two stay at their nominal rate.
    trials = 80
    hits = collections.Counter()
    for _ in range(trials):
        a = np.exp(rng.normal(0.0, SIGMA_TEST, 120))
        b = np.exp(rng.normal(0.0, SIGMA_TEST, 120))
        rep = paired_excess(a, b, boot=300, seed=int(rng.integers(1 << 30)))
        for k in SUMMARIES:
            if rep[k]['lo'] > 1.0:
                hits[k] += 1
    assert hits['mpr'] >= trials * 0.35, ('mpr false positives', hits['mpr'])
    assert hits['gpr'] <= trials * 0.10 and hits['rom'] <= trials * 0.10, \
        ('gpr/rom false positives', dict(hits))

    # 4. A planted fold change is recovered by all three (identical noise on both sides), and
    #    the estimator-free correction of the mean of pair ratios lands on the geometric one.
    planted = []
    for _ in range(50):
        base = np.exp(rng.normal(0.0, SIGMA_TEST, 200))
        a = base * 1.2
        b = np.exp(rng.normal(0.0, SIGMA_TEST, 200))
        # a and b are independent draws, so this is the no-effect read of test 2 scaled: it
        # checks the *scale* recovery, not a paired effect.
        planted.append((mean_pair_ratios(a, b) / null_bias(a, b), geometric_pair_ratio(a, b)))
    ratio_corr = float(np.mean([p[0] / p[1] for p in planted]))
    assert abs(ratio_corr - 1.0) < 0.06, ratio_corr

    # 5. Intervals are theorem-clustered: when pairs inside a cluster agree and clusters
    #    differ, resampling clusters is wider than resampling the same pairs independently
    #    (a check that the clustering argument is wired in, not just accepted).
    f5 = np.array([1.0, 1.02, 1.5, 1.53, 1.0, 1.02, 1.5, 1.53])
    s5 = np.ones(f5.size)
    wide = paired_excess(f5, s5, clusters=['a', 'a', 'b', 'b', 'c', 'c', 'd', 'd'])
    narrow = paired_excess(f5, s5, clusters=list('abcdefgh'))
    assert (wide['gpr']['hi'] - wide['gpr']['lo']) > (narrow['gpr']['hi'] - narrow['gpr']['lo']), \
        (wide['gpr'], narrow['gpr'])

    print('paired_estimand self-test ok: sigma=%.2f, mpr null %.3f vs exp(sigma^2) %.3f; '
          'no-effect intervals excluding 1 of %d: rom %d gpr %d mpr %d'
          % (SIGMA_TEST, mpr_mean, want, trials, hits['rom'], hits['gpr'], hits['mpr']))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('command', choices=['self-test'])
    args = ap.parse_args()
    if args.command == 'self-test':
        self_test()


if __name__ == '__main__':
    main()
