#!/usr/bin/env python3
"""367: what the audited 16-check outcomes predict for the frozen equal-budget resample arm.

The decisive read (362) draws 8 fresh samples for each of 60 audited-true ProofNet#
statements that failed all 16 existing samples, and asks whether that resample rate q8 is
below the audited break-even (3.23% at the 19.5% false share). This module forecasts q8
from data that already exist: the per-statement pass counts out of 16 for the whole
audited-true population (305 statements, 248 of them 0/16), in
`experiments/197-misformalisation/labels.json`.

Model: each statement has a latent per-draw pass probability q; its 16 draws are
independent Bernoulli(q); across statements q ~ Beta(a, b). The Beta-binomial MLE of
(a, b) is fit to the full 17-bin pass-count histogram. The forecast for a random 0/16
statement is

    q8 = 1 - E[(1 - q)^8 | 0/16] = 1 - B(a, b+24) / B(a, b+16),

and the 60 guard statements' hit count is Binomial(60, q8) conditional on (a, b), so the
predictive distribution integrates that binomial over a flat-in-log-space posterior of
(a, b). A zero-inflated Beta (mass pi at q=0 plus Beta(a, b) on (0,1)) is the sensitivity
fit. The design's pre-declared decision thresholds (362 DECISION.md) are re-derived from
the same numbers, not copied: b_f = 8/60 and its exact Clopper-Pearson interval, the
audited false share 60/308, and the counts at which resampling or negation is certifiable.

This is a model-based forecast, not a measurement. The fresh read is the measurement, and
`validate` compares the two once 362's `analysis.json` exists.

Commands:
  freeze --out F                    hashes this module, the plan and the label table
  analyse --freeze F --out O        the one declared forecast; refuses without the freeze
  validate --forecast O --read R --out V   compare with the read once it lands
  self-test                         hand-computable synthetic checks

Requires Python 3.9+ and numpy. CPU only; no GPU, Lean, generation, API or model call.
"""
import argparse
import datetime
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
LABELS = ROOT / 'experiments/197-misformalisation/labels.json'
PLAN = ROOT / 'experiments/367-resample-forecast/PLAN.md'
DECISION = ROOT / 'experiments/362-resample-vs-refute/DECISION.md'
N_TRIALS = 16
FRESH = 8
GUARDS = 60
BF_HITS, BF_N = 8, 60
P_HITS, P_N = 60, 308
ALPHA = 0.05
# posterior grid: uniform prior in log10(a), log10(b)
LOG10A = (-5.0, 1.0, 241)
LOG10B = (-3.0, 2.0, 241)


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def betaln(a, b):
    return math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)


def binom_logpmf(k, n, p):
    if p <= 0.0:
        return 0.0 if k == 0 else -math.inf
    if p >= 1.0:
        return 0.0 if k == n else -math.inf
    return (math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
            + k * math.log(p) + (n - k) * math.log1p(-p))


def binom_cdf(k, n, p):
    return math.fsum(math.exp(binom_logpmf(j, n, p)) for j in range(0, k + 1))


def cp_interval(k, n, alpha=ALPHA):
    """Exact Clopper-Pearson interval: lower solves P(X >= k) = alpha/2, upper P(X <= k)."""
    if k == 0:
        lower = 0.0
    else:
        lo, hi = 0.0, k / n
        for _ in range(200):
            mid = (lo + hi) / 2.0
            if 1.0 - binom_cdf(k - 1, n, mid) > alpha / 2.0:
                hi = mid
            else:
                lo = mid
        lower = (lo + hi) / 2.0
    if k == n:
        upper = 1.0
    else:
        lo, hi = k / n, 1.0
        for _ in range(200):
            mid = (lo + hi) / 2.0
            if binom_cdf(k, n, mid) > alpha / 2.0:
                lo = mid
            else:
                hi = mid
        upper = (lo + hi) / 2.0
    return [lower, upper]


def beta_logpmf(k, a, b):
    return (math.lgamma(N_TRIALS + 1) - math.lgamma(k + 1) - math.lgamma(N_TRIALS - k + 1)
            + betaln(a + k, b + N_TRIALS - k) - betaln(a, b))


def zib_logpmf(k, pi, a, b):
    if k == 0:
        p0 = pi + (1.0 - pi) * math.exp(beta_logpmf(0, a, b))
        return math.log(max(p0, 1e-300))
    return math.log(max(1.0 - pi, 1e-300)) + beta_logpmf(k, a, b)


def histogram(rows):
    return np.bincount(np.array([r['solved16'] for r in rows], dtype=int), minlength=N_TRIALS + 1)


def nll(hist, logpmf):
    return -math.fsum(int(hist[k]) * logpmf(k) for k in range(N_TRIALS + 1))


def fit_beta(hist):
    """Global coarse search then local refinement; no hand seed, so the optimum is not start-dependent."""
    best = (math.inf, None, None)
    for la in np.linspace(-4.0, 0.5, 46):
        for lb in np.linspace(-3.0, 1.5, 46):
            a, b = 10.0 ** la, 10.0 ** lb
            v = nll(hist, lambda k: beta_logpmf(k, a, b))
            if v < best[0]:
                best = (v, a, b)
    for step in (0.6, 0.25, 0.1, 0.04, 0.015, 0.006):
        a0, b0 = best[1], best[2]
        for la in np.linspace(math.log10(a0) - step, math.log10(a0) + step, 21):
            for lb in np.linspace(math.log10(b0) - step, math.log10(b0) + step, 21):
                a, b = 10.0 ** la, 10.0 ** lb
                v = nll(hist, lambda k: beta_logpmf(k, a, b))
                if v < best[0]:
                    best = (v, a, b)
    return best


def fit_zib(hist):
    best = (math.inf, None, None, None)
    for pi in np.linspace(0.0, 0.9, 19):
        for la in np.linspace(-2.5, 0.3, 13):
            for lb in np.linspace(-2.5, 0.3, 13):
                a, b = 10.0 ** la, 10.0 ** lb
                v = nll(hist, lambda k: zib_logpmf(k, pi, a, b))
                if v < best[0]:
                    best = (v, pi, a, b)
    for step in (0.2, 0.08, 0.03, 0.01):
        _, pi, a, b = best
        for p in np.linspace(max(0.0, pi - step), min(0.95, pi + step), 11):
            for la in np.linspace(math.log10(a) - step, math.log10(a) + step, 11):
                for lb in np.linspace(math.log10(b) - step, math.log10(b) + step, 11):
                    aa, bb = 10.0 ** la, 10.0 ** lb
                    v = nll(hist, lambda k: zib_logpmf(k, p, aa, bb))
                    if v < best[0]:
                        best = (v, p, aa, bb)
    return best


def q8_beta(a, b):
    return 1.0 - math.exp(betaln(a, b + N_TRIALS + FRESH) - betaln(a, b + N_TRIALS))


def q8_zib(pi, a, b):
    p0 = pi + (1.0 - pi) * math.exp(betaln(a, b + N_TRIALS) - betaln(a, b))
    num = (1.0 - pi) * (math.exp(betaln(a, b + N_TRIALS) - betaln(a, b))
                        - math.exp(betaln(a, b + N_TRIALS + FRESH) - betaln(a, b)))
    return num / p0


def posterior(hist):
    la = np.linspace(*LOG10A)
    lb = np.linspace(*LOG10B)
    logpost = np.empty((len(la), len(lb)))
    for i, x in enumerate(la):
        a = 10.0 ** x
        for j, y in enumerate(lb):
            b = 10.0 ** y
            logpost[i, j] = -nll(hist, lambda k: beta_logpmf(k, a, b))
    logpost -= logpost.max()
    post = np.exp(logpost)
    post /= post.sum()
    return la, lb, post


def predictive_count(post, la, lb, guards=GUARDS):
    ps = np.empty_like(post)
    for i, x in enumerate(la):
        a = 10.0 ** x
        for j, y in enumerate(lb):
            ps[i, j] = q8_beta(a, 10.0 ** y)
    flat_p = ps.ravel()
    flat_w = post.ravel()
    out = np.zeros(guards + 1)
    for k in range(guards + 1):
        out[k] = float(np.dot(flat_w, np.exp(np.array([binom_logpmf(k, guards, p) for p in flat_p]))))
    return out, ps, flat_w


def weighted_quantile(values, weights, qs):
    order = np.argsort(values)
    v = np.asarray(values)[order]
    w = np.asarray(weights)[order]
    c = np.cumsum(w)
    return [float(v[min(len(v) - 1, int(np.searchsorted(c, q)))]) for q in qs]


def load_rows():
    doc = json.loads(LABELS.read_text())
    rows = [r for r in doc['rows'] if r['q3'] == 'true' and r['solved16'] is not None]
    return doc, rows


def thresholds():
    bf = BF_HITS / BF_N
    bf_ci = cp_interval(BF_HITS, BF_N)
    p = P_HITS / P_N
    p_ci = cp_interval(P_HITS, P_N)
    q8_be = p / (1.0 - p) * bf
    q8_be_upper = p / (1.0 - p) * bf_ci[1]
    q8_be_lower = p / (1.0 - p) * bf_ci[0]
    cert_resample = None
    for k in range(GUARDS + 1):
        if cp_interval(k, GUARDS)[0] > q8_be_upper:
            cert_resample = k
            break
    zero_hits = None
    for n in range(1, 2000):
        if cp_interval(0, n)[1] < q8_be_lower:
            zero_hits = n
            break
    return dict(bf=bf, bf_ci=bf_ci, p=p, p_ci=p_ci, q8_break_even=q8_be,
                q8_break_even_conservative=q8_be_upper,
                q8_break_even_lower=q8_be_lower,
                certify_resample_min_hits=cert_resample,
                certify_negation_min_zero_hits=zero_hits)


def freeze(args):
    doc = dict(
        created=datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
        module=dict(path='leansignal/analysis/resample_forecast.py',
                    sha=sha_file(__file__)),
        plan=dict(path='experiments/367-resample-forecast/PLAN.md', sha=sha_file(PLAN)),
        decision=dict(path='experiments/362-resample-vs-refute/DECISION.md', sha=sha_file(DECISION)),
        input=dict(path='experiments/197-misformalisation/labels.json', sha=sha_file(LABELS)),
        design=dict(n_trials=N_TRIALS, fresh=FRESH, guards=GUARDS, bf=[BF_HITS, BF_N],
                    audited=[P_HITS, P_N], alpha=ALPHA,
                    posterior_grid=dict(log10a=LOG10A, log10b=LOG10B)),
    )
    Path(args.out).write_text(json.dumps(doc, indent=2) + '\n')
    print(json.dumps(doc, indent=2))
    return 0


def check_freeze(path):
    doc = json.loads(Path(path).read_text())
    pairs = [(doc['module']['path'], doc['module']['sha']),
             (doc['plan']['path'], doc['plan']['sha']),
             (doc['decision']['path'], doc['decision']['sha']),
             (doc['input']['path'], doc['input']['sha'])]
    for rel, want in pairs:
        got = sha_file(ROOT / rel)
        if got != want:
            raise SystemExit(f'freeze mismatch: {rel}')
    want = doc['design']
    if want['n_trials'] != N_TRIALS or want['fresh'] != FRESH or want['guards'] != GUARDS:
        raise SystemExit('freeze design mismatch')
    return doc


def analyse(args):
    check_freeze(args.freeze)
    _, rows = load_rows()
    hist = histogram(rows)
    beta_nll, a, b = fit_beta(hist)
    zib_nll, pi, za, zb = fit_zib(hist)
    la, lb, post = posterior(hist)
    pa, ps, w = predictive_count(post, la, lb)
    flat_q8 = ps.ravel()
    q8_mean = float(np.dot(w, flat_q8))
    q8_ci = weighted_quantile(flat_q8, w, [0.025, 0.5, 0.975])
    cum = np.cumsum(pa)
    lo = int(np.searchsorted(cum, 0.025))
    hi = int(np.searchsorted(cum, 0.975))
    t = thresholds()
    p_star = [float(q / (t['bf'] + q)) for q in q8_ci]
    split = {}
    for name in ('valid', 'test'):
        sub = [r for r in rows if r['split'] == name]
        h = histogram(sub)
        _, sa, sb = fit_beta(h)
        split[name] = dict(statements=len(sub), hits=int((h * np.arange(len(h))).sum()),
                           zeros=int(h[0]), beta=[sa, sb], q8=q8_beta(sa, sb))
    out = dict(
        forecast='model-based, before the fresh read',
        population=dict(statements=len(rows), zeros=int(hist[0]),
                        hits=int((hist * np.arange(len(hist))).sum()),
                        pass16=float((hist[1:].sum()) / len(rows)),
                        per_draw_rate=float((hist * np.arange(len(hist))).sum() / (len(rows) * N_TRIALS))),
        fit=dict(beta=dict(a=a, b=b, nll=beta_nll, mean_q=a / (a + b)),
                 zib=dict(pi=pi, a=za, b=zb, nll=zib_nll),
                 split=split),
        forecast_q8=dict(beta=q8_beta(a, b), zib=q8_zib(pi, za, zb),
                         posterior_mean=q8_mean, credible=[q8_ci[0], q8_ci[2]],
                         median=q8_ci[1]),
        break_even=dict(q8_at_audited=t['q8_break_even'],
                        q8_at_audited_conservative=t['q8_break_even_conservative'],
                        bf=t['bf'], bf_ci=t['bf_ci'], p=t['p'], p_ci=t['p_ci'],
                        p_star_at_forecast=p_star),
        predictive_A=dict(probabilities=[float(x) for x in pa], mean=float(sum(k * pa[k] for k in range(GUARDS + 1))),
                          interval95=[lo, hi], p_zero=float(pa[0]),
                          p_at_most_2=float(pa[:3].sum()),
                          p_certify_resampling=float(pa[t['certify_resample_min_hits']:].sum()),
                          certify_resample_min_hits=t['certify_resample_min_hits'],
                          certify_negation_min_zero_hits=t['certify_negation_min_zero_hits']),
        validation='pending: run validate when experiments/362-resample-vs-refute/analysis.json exists',
        compute=dict(cpu_only=True, gpu_seconds=0, lean_seconds=0, model_calls=0,
                     api_calls=0, note='CPU arithmetic on a committed JSON table; no GPU, Lean, generation or model call'),
    )
    Path(args.out).write_text(json.dumps(out, indent=2) + '\n')
    print(json.dumps({k: out[k] for k in ('forecast_q8', 'predictive_A', 'break_even')}, indent=2))
    return 0


def validate(args):
    f = json.loads(Path(args.forecast).read_text())
    read = json.loads(Path(args.read).read_text())
    cell = read['primary']['true_hard']
    a_hits = int(cell['a']['hits'])
    total = int(cell['n'])
    pa = f['predictive_A']['probabilities']
    p_le = float(sum(pa[:a_hits + 1]))
    p_ge = float(sum(pa[a_hits:]))
    p_two = min(1.0, 2.0 * min(p_le, p_ge))
    inside = f['predictive_A']['interval95'][0] <= a_hits <= f['predictive_A']['interval95'][1]
    outcome = 'resampling certified' if a_hits >= f['predictive_A']['certify_resample_min_hits'] else 'unresolved'
    q8 = a_hits / total
    point = f['forecast_q8']['posterior_mean']
    p_star = q8 / (f['break_even']['bf'] + q8) if q8 > 0 else 0.0
    out = dict(observed=dict(a_hits=a_hits, statements=total, rate=q8,
                             cp95=cp_interval(a_hits, total)),
               forecast=dict(q8_point=point, q8_credible=f['forecast_q8']['credible'],
                             A_mean=f['predictive_A']['mean'],
                             A_interval95=f['predictive_A']['interval95']),
               predictive_check=dict(p_two_sided=p_two, inside_interval=inside,
                                     verdict='consistent' if inside else 'model rejected'),
               decision=dict(outcome=outcome,
                             point_estimate_p_star=p_star,
                             audited_p=f['break_even']['p'],
                             point_estimate_favours='negation' if q8 < f['break_even']['q8_at_audited'] else 'resampling'),
               compute=dict(cpu_only=True, gpu_seconds=0, lean_seconds=0, model_calls=0, api_calls=0))
    Path(args.out).write_text(json.dumps(out, indent=2) + '\n')
    print(json.dumps(out, indent=2))
    return 0


def self_test():
    # 1. both mixture pmfs normalise
    for a, b in ((0.042, 0.439), (2.0, 3.0), (0.5, 0.5)):
        assert abs(math.fsum(math.exp(beta_logpmf(k, a, b)) for k in range(17)) - 1.0) < 1e-9
        assert abs(math.fsum(math.exp(zib_logpmf(k, 0.3, a, b)) for k in range(17)) - 1.0) < 1e-9
    # 2. the q8 closed form equals a numeric Beta integral
    a, b = 2.0, 3.0
    grid = np.linspace(0.0, 1.0, 200001)
    lw = (a - 1) * np.log(np.maximum(grid, 1e-12)) + (b - 1) * np.log(np.maximum(1 - grid, 1e-12))
    w = np.exp(lw - lw.max() + math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b))
    trapezoid = getattr(np, 'trapezoid', None) or np.trapz  # NumPy 2 removed trapz
    num = trapezoid(w * (1 - grid) ** N_TRIALS * (1 - (1 - grid) ** FRESH), grid)
    den = trapezoid(w * (1 - grid) ** N_TRIALS, grid)
    assert abs(num / den - q8_beta(a, b)) < 1e-6
    # 3. exact intervals
    assert abs(cp_interval(0, 60)[1] - (1.0 - 0.025 ** (1.0 / 60))) < 1e-9
    lo, hi = cp_interval(8, 60)
    assert 0.05 < lo < 0.06 and 0.24 < hi < 0.25
    # 4. the coarse search reaches the known optimum on the real histogram; a purely local
    #    search from (1, 5) is known to stall at 318.8, so this pins the global search
    fake = histogram_toy()
    v, a, b = fit_beta(fake)
    assert abs(v - 304.026) < 0.01
    assert 0.02 < a < 0.07 and 0.3 < b < 0.6
    local = nll(fake, lambda k: beta_logpmf(k, 0.5, 1.0))
    assert local > v
    # 5. the predictive distribution normalises on a small grid
    la, lb, post = np.linspace(-2, 0, 41), np.linspace(-1, 1, 41), None
    logpost = np.zeros((41, 41))
    for i, x in enumerate(la):
        for j, y in enumerate(lb):
            logpost[i, j] = -nll(histogram_toy(), lambda k: beta_logpmf(k, 10 ** x, 10 ** y))
    logpost -= logpost.max()
    post = np.exp(logpost)
    post /= post.sum()
    pa, _, _ = predictive_count(post, la, lb, guards=10)
    assert abs(pa.sum() - 1.0) < 1e-9
    print('self-test ok')


def histogram_toy():
    return np.array([248, 8, 3, 4, 5, 2, 1, 2, 5, 2, 2, 5, 2, 3, 2, 6, 5])


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    f = sub.add_parser('freeze')
    f.add_argument('--out', required=True)
    f.set_defaults(func=freeze)
    a = sub.add_parser('analyse')
    a.add_argument('--freeze', required=True)
    a.add_argument('--out', required=True)
    a.set_defaults(func=analyse)
    v = sub.add_parser('validate')
    v.add_argument('--forecast', required=True)
    v.add_argument('--read', required=True)
    v.add_argument('--out', required=True)
    v.set_defaults(func=validate)
    s = sub.add_parser('self-test')
    s.set_defaults(func=lambda _: self_test())
    args = ap.parse_args()
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())
