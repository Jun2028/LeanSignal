#!/usr/bin/env python3
"""378: does the formalisation tax block the refutation search, or only tax it?

323 asked Goedel-ProVer-V2-8B for a proof of the negation of each of the 60
audited-false ProofNet# statements, 16 samples each; Lean verified 43 disproofs
over 10 statements. 374 classifies every failed check by the first error Lean
prints: 83.1% of the 693 known failures die at elaboration, 16.2% at a goal.
374's own reading is that the next lever is the *form* of the negation
attempt, because most checks never reach a search.

That inference moves from the check to the statement, and this module tests it
in the unit the recall is reported in. A statement has 16 checks; the question
here is whether a statement that was never refuted ever had a check whose
first error was at a goal, and how many. Three quantities follow:

  * the per-check split, restated over every draw Lean returned a verdict on
    (the verified draws belong on the goal-reaching side);
  * the per-statement count of goal-reaching checks, over refuted and
    never-refuted statements, with the statement's best goal-reaching reach as
    a severity cut (372's reach: the accepted fraction before the first error);
  * the success rate per goal-reaching check, refuted against never refuted,
    with an exact one-sided bound when a group has no verified check.

The read is descriptive and comes after the primary; it changes no count in
323 and declares no threshold. It cannot say why a check that reached a goal
failed there, and the refuted/never-refuted split is the outcome itself, so the
two groups' rates are not a test of a difference. `reach` is a first-error
position, not a distance to a counterexample.

Commands:
  run --out F     write the read for the three frozen arms
  check F         re-derive it and fail if the committed file moved
  --self-test     synthetic checks, including the 0/n bound
"""
import argparse
import datetime
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from leansignal.analysis.refutation_census import (ELABORATION_CLASSES, NOT_A_FAILURE,  # noqa: E402
                                                   load_arm)

WORK = Path('work/leansignal-323')
ARMS = dict(cued_false=WORK / 'cued-false',
            plain_false=WORK / 'plain-false',
            cued_true=WORK / 'cued-true')
N_STATEMENTS = 60
SUBSTANTIVE_REACH = (0.2, 0.5)
ELABORATION = ELABORATION_CLASSES


def one_sided_upper(k, n, alpha=0.05):
    """Exact one-sided Clopper-Pearson bound on a rate; k=0 has the closed form."""
    if n == 0:
        return None
    if k == 0:
        return 1 - alpha ** (1 / n)
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        cdf = sum(math.comb(n, i) * mid ** i * (1 - mid) ** (n - i) for i in range(k + 1))
        if cdf > alpha:
            lo = mid
        else:
            hi = mid
    return hi


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return None
    if k == 0:
        return [0.0, z * z / (n + z * z)]
    if k == n:
        return [n / (n + z * z), 1.0]
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, centre - half), min(1.0, centre + half)]


def statement_rows(rows):
    """{name: {'verified': n, 'goal_checks': n, 'elaboration': n, 'best_goal_reach': r}}."""
    out = defaultdict(lambda: dict(verified=0, goal_checks=0, elaboration=0, best_goal_reach=None))
    for row in rows:
        st = row['status']
        slot = out[row['name']]
        if st == 'verified':
            slot['verified'] += 1
        elif st == 'goals':
            slot['goal_checks'] += 1
            reach = row['reach'] or 0.0
            if slot['best_goal_reach'] is None or reach > slot['best_goal_reach']:
                slot['best_goal_reach'] = reach
        elif st in ELABORATION:
            slot['elaboration'] += 1
    return out


def group(rows, per, names):
    """One group of statements: per-check split, goal-reaching counts, success rate."""
    sub = [r for r in rows if r['name'] in names]
    status = Counter(r['status'] for r in sub)
    draws = len(sub)
    no_verdict = sum(status[s] for s in NOT_A_FAILURE if s != 'verified')
    known_failures = draws - no_verdict - status['verified']
    goal_checks = status['verified'] + status['goals']
    stats = defaultdict(list)
    for name in names:
        st = per[name]
        stats['goal_checks_per_statement'].append(st['goal_checks'])
        if st['goal_checks']:
            stats['statements_with_goal_check'].append(name)
        for cut in SUBSTANTIVE_REACH:
            if (st['best_goal_reach'] or 0.0) > cut:
                stats['statements_with_reach_gt_%g' % cut].append(name)
    verified = status['verified']
    return dict(
        statements=len(names), draws=draws, no_lean_verdict=no_verdict,
        known_failures=known_failures, verified_checks=verified,
        elaboration_share=((sum(status[s] for s in ELABORATION) / known_failures)
                           if known_failures else None),
        goal_share=(status['goals'] / known_failures if known_failures else None),
        goal_reaching_checks=goal_checks,
        goal_reaching_share=(goal_checks / (known_failures + verified)
                             if known_failures + verified else None),
        checks_per_goal_reaching_check=(((known_failures + verified) / goal_checks)
                                        if goal_checks else None),
        success_per_goal_reaching_check=(verified / goal_checks if goal_checks else None),
        success_wilson=wilson(verified, goal_checks),
        success_upper95=one_sided_upper(verified, goal_checks),
        # checks are clustered by statement, so the check-level bound is optimistic;
        # the statement-level count is 0 verified among the statements that reached a goal
        statement_upper95=one_sided_upper(0, len(stats['statements_with_goal_check']))
        if not verified and stats['statements_with_goal_check'] else None,
        statements_with_goal_check=len(stats['statements_with_goal_check']),
        statements_with_reach_gt={'gt_%g' % cut: len(stats['statements_with_reach_gt_%g' % cut])
                                  for cut in SUBSTANTIVE_REACH},
        goal_checks_with_reach_gt={'gt_%g' % cut: sum(1 for r in sub if r['status'] == 'goals'
                                                      and (r['reach'] or 0.0) > cut)
                                   for cut in SUBSTANTIVE_REACH},
        # a statement's own bound, for statements whose best goal-reaching check passed the cut
        goal_checks_in_statements_with_reach_gt={
            'gt_%g' % cut: sum(1 for r in sub
                               if r['name'] in stats['statements_with_reach_gt_%g' % cut]
                               and r['status'] in ('verified', 'goals'))
            for cut in SUBSTANTIVE_REACH},
        subset_upper95={
            'by_statement_gt_%g' % cut:
                one_sided_upper(0, sum(1 for r in sub
                                       if r['name'] in stats['statements_with_reach_gt_%g' % cut]
                                       and r['status'] in ('verified', 'goals')))
                if not verified else None
            for cut in SUBSTANTIVE_REACH},
        subset_upper95_by_check={
            'gt_%g' % cut:
                one_sided_upper(0, sum(1 for r in sub if r['status'] == 'goals'
                                       and (r['reach'] or 0.0) > cut))
                if not verified else None
            for cut in SUBSTANTIVE_REACH},
        median_goal_checks_per_statement=_median(stats['goal_checks_per_statement']),
        statuses=dict(sorted(status.items())),
    )


def _median(values):
    values = sorted(values)
    if not values:
        return None
    mid = len(values) // 2
    if len(values) % 2:
        return float(values[mid])
    return (values[mid - 1] + values[mid]) / 2


def arm_read(base, label):
    per, _diag, rows = load_arm(base)
    if len(per) != N_STATEMENTS:
        raise SystemExit('%s: expected %d statements, found %d' % (label, N_STATEMENTS, len(per)))
    read = statement_rows(rows)
    refuted = sorted(n for n in per if per[n]['verified'])
    never = sorted(n for n in per if not per[n]['verified'])
    doc = dict(statements=len(per), whole_arm=group(rows, read, sorted(per)),
               never_refuted=group(rows, read, never),
               per_statement={n: dict(verified=read[n]['verified'],
                                      goal_checks=read[n]['goal_checks'],
                                      elaboration=read[n]['elaboration'],
                                      best_goal_reach=read[n]['best_goal_reach'])
                              for n in sorted(per)})
    if refuted:
        doc['refuted'] = group(rows, read, refuted)
    return doc


def build():
    doc = dict(analysis='378-formalisation-tax', issue=553, created=_now())
    for label, base in ARMS.items():
        doc[label] = arm_read(base, label)
    return doc


def _now():
    return datetime.datetime.now().astimezone().strftime('%Y-%m-%dT%H:%M:%S%z')


def strip_time(doc):
    return {k: v for k, v in doc.items() if k != 'created'}


def run(args):
    doc = build()
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')
    never = doc['cued_false']['never_refuted']
    print('wrote %s' % args.out)
    print('never refuted: %d statements, %d goal-reaching checks, %d verified'
          % (never['statements'], never['goal_reaching_checks'], never['verified_checks']))
    print('%d of them had a goal-reaching check; %d past reach 0.2'
          % (never['statements_with_goal_check'], never['statements_with_reach_gt']['gt_0.2']))


def check(args):
    committed = json.loads(Path(args.path).read_text())
    fresh = build()
    if strip_time(committed) != strip_time(fresh):
        raise SystemExit('the read changed: %s' % args.path)
    print('ok: %s reproduces' % args.path)


def self_test():
    assert abs(one_sided_upper(0, 178) - 0.016689) < 1e-5, one_sided_upper(0, 178)
    assert abs(one_sided_upper(0, 10) - 0.258866) < 1e-4
    assert abs(one_sided_upper(43, 88) - 0.5812065) < 1e-6, one_sided_upper(43, 88)
    lo, hi = wilson(43, 88)
    assert lo < 43 / 88 < hi
    rows = [
        dict(name='a', status='verified', reach=1.0),
        dict(name='a', status='goals', reach=0.3),
        dict(name='a', status='type', reach=0.0),
        dict(name='b', status='goals', reach=0.1),
        dict(name='b', status='syntax', reach=0.0),
        dict(name='c', status='truncated', reach=None),
    ]
    per = statement_rows(rows)
    assert per['a'] == dict(verified=1, goal_checks=1, elaboration=1, best_goal_reach=0.3)
    assert per['b']['best_goal_reach'] == 0.1
    g = group(rows, per, ['a', 'b', 'c'])
    assert g['draws'] == 6 and g['no_lean_verdict'] == 1   # c's truncated draw has no verdict
    assert g['verified_checks'] == 1 and g['goal_reaching_checks'] == 3
    assert abs(g['success_per_goal_reaching_check'] - 1 / 3) < 1e-12
    assert g['statements_with_reach_gt']['gt_0.2'] == 1         # a only; b's best goal reach is 0.1
    assert g['statements_with_goal_check'] == 2
    assert abs(g['checks_per_goal_reaching_check'] - 5 / 3) < 1e-12
    assert _median([1, 2, 3, 4]) == 2.5 and _median([3]) == 3.0
    print('self-test ok')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--self-test', action='store_true')
    sub = parser.add_subparsers(dest='phase')
    p_run = sub.add_parser('run')
    p_run.add_argument('--out', required=True)
    p_run.set_defaults(func=run)
    p_check = sub.add_parser('check')
    p_check.add_argument('path')
    p_check.set_defaults(func=check)
    args = parser.parse_args()
    if args.self_test:
        self_test()
    elif getattr(args, 'func', None):
        args.func(args)
    else:
        parser.error('choose run or check, or pass --self-test')


if __name__ == '__main__':
    main()
