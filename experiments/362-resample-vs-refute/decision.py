#!/usr/bin/env python3
"""The deployment decision behind 362, and what its design can resolve.

362 measures one number the decision needs: q8, the share of audited-true-hard statements that
yield a verified proof in 8 fresh draws after failing 16. This script places the measured rates on
the failure population a loop actually sees.

At the audited false share p of the 16-check failure population, "always negate" returns
p * b_f verified disproofs per failed statement and "always resample" returns (1 - p) * q8
proofs, where b_f is the negation search's 8-check statement rate on the false class. The
break-even is p* = q8 / (b_f + q8). It also reports the resolution of the design: how small q8
would have to be before a 60-statement read can certify that negation dominates, and which
measured outcomes can certify the opposite. Those bounds are properties of the frozen design, not
of the yet-unknown read.

    python3 experiments/362-resample-vs-refute/decision.py            # design lines, no read needed
    python3 experiments/362-resample-vs-refute/decision.py --check    # exit 1 if a constant moves

With analysis.json present the script also prints the measured decision line.
"""
import argparse
import json
import math
from pathlib import Path

RECORD = Path(__file__).resolve().parent
ANALYSIS = RECORD / 'analysis.json'
# The audited failure population: 60 audit-false among 308 audited 16-check failures, the same
# counts talk/refutations.py checks and talk/refutations.md states.
AUDIT = dict(false=60, audited=308)
# 323's first-8 cued-false statement rate, the frozen B arm (experiments/323-negation).
B_F = dict(hits=8, n=60)
# The frozen A-arm design: 60 audited-true-hard statements, 8 fresh draws each.
A_T = dict(n=60, draws=8)


def cp(k, n, alpha=0.05):
    """Exact Clopper-Pearson interval, by bisection on the binomial CDF."""
    def cdf(k, n, p):
        return sum(math.comb(n, i) * p ** i * (1.0 - p) ** (n - i) for i in range(k + 1))

    def solve(f, target, increasing):
        lo, hi = 0.0, 1.0
        for _ in range(200):
            mid = (lo + hi) / 2.0
            if (f(mid) < target) == increasing:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2.0

    lower = 0.0 if k == 0 else solve(lambda p: 1.0 - cdf(k - 1, n, p), alpha / 2.0, True)
    upper = 1.0 if k == n else solve(lambda p: cdf(k, n, p), alpha / 2.0, False)
    return lower, upper


def break_even(q8, b_f, a_f=0.0, b_t=0.0, a_t=None):
    """The false share at which both actions return the same verified-result rate.

    General form over the four per-class 8-check rates; with the frozen design's structure
    (a false statement has no proof, a true statement has no disproof) it is q8 / (b_f + q8).
    """
    if a_t is None:
        a_t = q8
    gain_b = b_f - a_f
    gain_a = a_t - b_t
    if gain_b + gain_a == 0:
        return None
    return gain_a / (gain_b + gain_a)


def zero_upper(n, draws):
    """95% upper bound on the per-statement 8-check rate from n statements with zero hits."""
    per_draw = 1.0 - 0.025 ** (1.0 / (n * draws))
    return 1.0 - (1.0 - per_draw) ** draws


def resolution(p, b_f, n=A_T['n']):
    """What a 60-statement read can and cannot certify at false share p.

    A result is certified for an action when that action's point advantage survives the other
    arm's 95% interval as well as its own: negation is certified iff q8's upper bound is below
    p * b_f_low / (1 - p); resampling is certified iff q8's lower bound is above
    p * b_f_high / (1 - p).
    """
    b_lo, b_hi = cp(round(b_f * B_F['n']), B_F['n'])
    zu = zero_upper(n, A_T['draws'])
    return dict(p=p, negate_threshold=p * b_lo / (1.0 - p),
                resample_threshold=p * b_hi / (1.0 - p),
                statements_for_negation=math.ceil(
                    math.log(0.025) / math.log(1.0 - p * b_lo / (1.0 - p))),
                zero_certifies_at=zu / (b_lo + zu))


def table():
    p = AUDIT['false'] / AUDIT['audited']
    p_lo, p_hi = cp(AUDIT['false'], AUDIT['audited'])
    b_f = B_F['hits'] / B_F['n']
    b_lo, b_hi = cp(B_F['hits'], B_F['n'])
    q_be = p * b_f / (1.0 - p)
    res = resolution(p, b_f)
    zu = zero_upper(A_T['n'], A_T['draws'])
    out = []
    out.append('audited false share p = %d/%d = %.1f%% (95%% %.1f-%.1f)'
               % (AUDIT['false'], AUDIT['audited'], 100 * p, 100 * p_lo, 100 * p_hi))
    out.append('negation 8-check rate b_f = %d/%d = %.1f%% (95%% %.1f-%.1f)'
               % (B_F['hits'], B_F['n'], 100 * b_f, 100 * b_lo, 100 * b_hi))
    out.append('at p = %.1f%%, negation beats resampling iff q8 < %.2f%% '
               '(%.2f-%.2f%% across the 95%% interval of b_f)'
               % (100 * p, 100 * q_be, 100 * res['negate_threshold'],
                  100 * res['resample_threshold']))
    for q in (0.01, 0.02, q_be, 0.05, 0.10):
        out.append('  q8 = %5.2f%% -> break-even p* = %5.1f%%'
                   % (100 * q, 100 * break_even(q, b_f)))
    out.append('resolution with %d true-hard statements x %d fresh draws (%.0f draws): a zero '
               'result gives q8 <= %.2f%% (95%%), inside the break-even band above, so it does '
               'not certify negation'
               % (A_T['n'], A_T['draws'], A_T['n'] * A_T['draws'], 100 * zu))
    out.append('  negation would be certified at p = %.1f%% only by a q8 upper bound below '
               '%.2f%%: about %d zero-hit statements (%.0f draws), far beyond this design'
               % (100 * p, 100 * res['negate_threshold'],
                  res['statements_for_negation'],
                  res['statements_for_negation'] * A_T['draws']))
    out.append('  even a zero result certifies negation only at a false share above %.1f%% '
               '(the audited share is %.1f%%)' % (100 * res['zero_certifies_at'], 100 * p))
    out.append('')
    out.append('what each possible A result licenses at p = %.1f%% (both arms\' intervals):'
               % (100 * p))
    out.append('  negation certified iff q8 upper < %.2f%%; resampling certified iff q8 lower '
               '> %.2f%%' % (100 * res['negate_threshold'], 100 * res['resample_threshold']))
    for k in (0, 1, 2, 3, 5, 8, 9, 12, 15):
        lo, hi = cp(k, A_T['n'])
        if hi < res['negate_threshold']:
            verdict = 'NEGATION certified'
        elif lo > res['resample_threshold']:
            verdict = 'RESAMPLE certified'
        else:
            verdict = 'unresolved'
        out.append('  A %2d/%d = %5.1f%% (95%% %4.1f-%5.1f%%) -> %s'
                   % (k, A_T['n'], 100 * k / A_T['n'], 100 * lo, 100 * hi, verdict))
    return out


def measured(path):
    doc = json.loads(Path(path).read_text())
    if doc.get('analysis') != '362-resample-vs-refute':
        raise SystemExit('%s is not the 362 analysis' % path)
    false, true_hard = doc['primary']['false'], doc['primary']['true_hard']
    if false['n'] != 60 or true_hard['n'] != 60:
        raise SystemExit('the analysis is not the frozen 60 + 60 population')
    p = AUDIT['false'] / AUDIT['audited']
    a_f = false['a']['hits'] / false['n']
    b_f = false['b']['hits'] / false['n']
    a_t = true_hard['a']['hits'] / true_hard['n']
    b_t = true_hard['b']['hits'] / true_hard['n']
    negate = p * b_f + (1 - p) * b_t
    resample = p * a_f + (1 - p) * a_t
    return dict(a_t=true_hard['a']['hits'], a_t_ci=true_hard['a']['ci'], p=p,
                negate=100 * negate, resample=100 * resample, diff=100 * (negate - resample),
                break_even=break_even(a_t, b_f, a_f, b_t))


def check():
    """The design constants behind DECISION.md; fail if the arithmetic moves."""
    assert [round(x, 4) for x in cp(60, 308)] == [0.1521, 0.2435]
    assert [round(x, 4) for x in cp(0, 60)] == [0.0, 0.0596]
    assert abs(zero_upper(60, 8) - 0.0596) < 5e-4
    p = AUDIT['false'] / AUDIT['audited']
    b_f = B_F['hits'] / B_F['n']
    assert abs(break_even(p * b_f / (1 - p), b_f) - p) < 1e-12
    assert abs(100 * (p * B_F['hits'] / B_F['n'] / (1 - p)) - 3.23) < 0.01
    res = resolution(p, B_F['hits'] / B_F['n'])
    assert abs(100 * res['negate_threshold'] - 1.43) < 0.02
    assert abs(100 * res['resample_threshold'] - 5.96) < 0.02
    assert res['statements_for_negation'] == 255, res['statements_for_negation']
    assert res['statements_for_negation'] * A_T['draws'] == 2040
    print('decision self-check passed')


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--analysis', type=Path, default=ANALYSIS,
                    help='the frozen 362 analysis.json (measured line only)')
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    if args.check:
        check()
    for line in table():
        print(line)
    if args.analysis.is_file():
        m = measured(args.analysis)
        print('')
        print('measured A arm: %d/60 = %.1f%% (95%% %.1f-%.1f)'
              % (m['a_t'], 100 * m['a_t'] / 60, m['a_t_ci'][0], m['a_t_ci'][1]))
        print('at the audited p = %.1f%%: negation %.2f%%, resample %.2f%% -> %s '
              '(break-even false share %.1f%%)'
              % (100 * m['p'], m['negate'], m['resample'],
                 'negation' if m['diff'] > 0 else 'resample', 100 * (m['break_even'] or 0.0)))
    else:
        print('')
        print('the measured line waits on the frozen 362 read (%s is absent)' % args.analysis)


if __name__ == '__main__':
    main()
