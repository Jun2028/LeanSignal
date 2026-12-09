#!/usr/bin/env python3
"""379: the first Lean error is the first printed header, not the earliest source position.

374 classifies every failed check by its first Lean error. A drift audit found that
Lean's message is not in source order, and a later change set the rule to the smallest (line,
column) position. That rule reads a nested declaration's consequence as its cause:

  a `have h : P := by` (or `suffices`, `show`, a continuation line of one) whose body
  fails prints the specific error inside the body first, and an `unsolved goals` summary
  pinned at the declaration's `by` afterwards -- the summary is emitted when the block
  closes. The summary's source position is BEFORE the error that caused it, so
  "earliest source position" picks the consequence. The converse case fixes the rule: a
  `by` block that runs to completion with goals open prints its summary first, and any
  later error is downstream of it.

For the nested-summary pattern the first printed header is the error raised first. That is
not a general law: Lean validates some tactics in an earlier phase, so a later sibling's
`unknown tactic` can print before an earlier block's deferred summary (the counterexample
fixture in `experiments/379-error-order/fixtures/`; no frozen row here has that pattern).
This record compares three rules on the frozen rows:

  printed    the first header in the saved message (the causal rule);
  earliest   the header with the smallest (line, column) (the drift-audit rule, in the merged
             census, 378 and the 386 map alignment);
  specific   the earliest header left after dropping declaration-pinned `unsolved goals`
             summaries when another header exists (the half-correction this record
             supersedes: it only differs from `printed` where the summary was printed
             first, and there the later substitute is downstream -- 21 census rows and
             41 map rows).

It measures the three on the frozen 323 refutation arms (374/378's population) and on
the frozen 386 map population, and re-reads 378's statement-level quantities. The
follow-up it named has landed: the map and the 359/360/363 localisation reads are rebuilt on `printed`. It reads
saved rows only: no draw is re-verified, no model, GPU or Lean call is made, and no
threshold or decision rule is declared.

Commands:
  run --out F     write the read (census arms, statement read, map population)
  check F         re-derive it and fail if the committed file moved
  --self-test     synthetic checks of the summary rule and the three pickers
"""
import argparse
import collections
import datetime
import glob
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from leansignal.analysis.failure_class_gap import class_of_text  # noqa: E402
from leansignal.analysis.failure_map import BANKS  # noqa: E402
from leansignal.analysis.refutation_census import (ARMS, NOT_A_FAILURE, class_of,  # noqa: E402
                                                   headers, status_of)
from leansignal.harness.rollouts import full_code, read_jsonl  # noqa: E402

SUMMARY = 'unsolved goals'
RULES = ('printed', 'earliest', 'specific')
CENSUS_CLASSES = ('syntax', 'unknown', 'type', 'goals', 'timeout', 'other')
MAP_CLASSES = ('tactic-failed', 'unsolved-goals', 'type-mismatch', 'unknown-name', 'parse',
               'other')
SUBSTANTIVE_REACH = 0.2
MAP_PAIRS = Path('work/leansignal-386/data/pairs.json')
DEFINITION = (
    'A Lean message can carry two kinds of header: a specific error at the position that '
    'failed, and a declaration-pinned `unsolved goals` summary at the `by` of a nested '
    'declaration whose body failed. In the nested-summary pattern the specific error is '
    'printed before the summary that closes its block, so the first printed header is the '
    'error raised first; that is not a general law (a later parse-phase error can print '
    'before an earlier deferred summary) and no frozen row here has that pattern. '
    '`printed` takes that header, '
    '`earliest` the smallest (line, column), and `specific` the first header left after '
    'dropping declaration-pinned summaries when another header exists. The read counts '
    'the three classes on the frozen 323 arms and the 386 map population and re-reads '
    "378's statement quantities under each rule; no draw is re-verified and no signal "
    'value is read.')


def is_summary(header, lines):
    """True for an `unsolved goals` header pinned at a nested declaration's `:= by`."""
    line, _col, text = header
    if SUMMARY not in text.lower():
        return False
    if not (0 < line <= len(lines)):
        return False
    return ':= by' in lines[line - 1]


def pick(headers_, lines, rule):
    """The header a rule calls first, or None when the message has no header."""
    if not headers_:
        return None
    if rule == 'printed':
        return headers_[0]
    if rule == 'earliest':
        return min(headers_, key=lambda h: (h[0], h[1]))
    if rule == 'specific':
        # Lean prints the specific error when it is generated inside the `by` block and the
        # summary when the block closes, so print order is the causal order here. A lone
        # summary, or one with no other header at all, is kept.
        kept = [h for h in headers_ if not is_summary(h, lines)]
        return (kept or headers_)[0]
    raise ValueError('unknown rule %r' % (rule,))


def summary_stats(message, code):
    """How a message's declaration-pinned summaries are placed relative to the other headers."""
    found = headers(message or '')
    lines = code.split('\n') if code else []
    pins = [h for h in found if is_summary(h, lines)]
    c = collections.Counter()
    if not pins:
        return c
    c['rows'] += 1
    c['first_printed'] += int(found[0] in pins)
    kept = [h for h in found if not is_summary(h, lines)]
    if not kept:
        c['summary_only'] += 1
        return c
    c['with_other_header'] += 1
    c['other_printed_before' if kept[0][0] < pins[0][0] else 'other_printed_after'] += 1
    return c


def census_class(message, code, rule):
    """374's class under one rule, with that record's syntax-first carve-out."""
    found = headers(message or '')
    if not found:
        return 'other'
    if class_of(found[0][2]) == 'syntax':
        return 'syntax'
    h = pick(found, code.split('\n') if code else [], rule)
    return class_of(h[2])


def map_class(message, code, rule):
    """The 386 map's class under one rule.

    The map's own class rule is `failure_class_gap.class_of`: the smallest `(line, column,
    text)` header, so a tie on position is broken by the message text, not by print order.
    `earliest` reproduces that rule exactly; `printed` and `specific` use the picker."""
    found = headers(message or '')
    if not found:
        return 'other'
    if rule == 'earliest':
        return class_of_text(min(found)[2])
    h = pick(found, code.split('\n') if code else [], rule)
    return class_of_text(h[2])


def arm_draws(arm):
    """(name, status, reach, message, code) for every draw of one frozen 323 arm."""
    base = ARMS[arm]
    bank = {t['name']: t for t in json.loads((base / 'bank.json').read_text())['theorems']}
    out = []
    for verify in sorted(glob.glob(str(base / 'verify' / '*' / '*.jsonl'))):
        name = os.path.basename(verify)[:-len('.jsonl')]
        gen_path = base / 'gen' / os.path.basename(os.path.dirname(verify)) / os.path.basename(verify)
        gen = {}
        if gen_path.exists():
            gen = {str(r['sample']): r for r in read_jsonl(gen_path)}
        code = bank[name]['lean4_code']
        for row in read_jsonl(Path(verify)):
            g = gen.get(str(row.get('sample')))
            reach, status = status_of(g, row, code)
            fc, _ = full_code(code, (g or {}).get('text') or '')
            out.append(dict(name=name, status=status, reach=reach,
                            message=row.get('messages') or '', code=fc))
    return out


def census_read(arm):
    """Class counts under the three rules, and the statement-level read under two of them."""
    draws = arm_draws(arm)
    counts = {rule: collections.Counter() for rule in RULES}
    summaries = collections.Counter()
    known = 0
    per = collections.defaultdict(lambda: dict(verified=0))
    for d in draws:
        st = d['status']
        slot = per[d['name']]
        if st == 'verified':
            slot['verified'] += 1
            continue
        if st in NOT_A_FAILURE:
            continue
        known += 1
        summaries.update(summary_stats(d['message'], d['code']))
        for rule in RULES:
            counts[rule][census_class(d['message'], d['code'], rule)] += 1
        for rule in RULES:
            cls = census_class(d['message'], d['code'], rule)
            slot[rule] = slot.get(rule, 0) + int(cls == 'goals')
            if cls == 'goals':
                key = 'reach_' + rule
                slot[key] = max(slot.get(key, 0.0), d['reach'] or 0.0)
    refuted = {n for n, v in per.items() if v['verified']}
    never = {n: v for n, v in per.items() if n not in refuted}
    statements = {}
    for label, names in (('refuted', sorted(refuted)), ('never_refuted', sorted(never))):
        row = {}
        for rule in RULES:
            have = [n for n in names if per[n].get(rule, 0) > 0]
            row[rule] = dict(statements=len(names), with_goal_check=len(have),
                             goal_checks=sum(per[n].get(rule, 0) for n in names),
                             with_reach_gt=sum(1 for n in have
                                                if per[n].get('reach_' + rule, 0.0) > SUBSTANTIVE_REACH))
        statements[label] = row
    return dict(draws=len(draws), known_failures=known, summaries=dict(summaries),
                classes={rule: {c: counts[rule][c] for c in CENSUS_CLASSES} for rule in RULES},
                statements=statements)


def bound_zero(n):
    """Exact one-sided 95% upper bound on a rate when zero of n were observed."""
    return None if not n else 1 - 0.05 ** (1.0 / n)


def map_read():
    """The 386 map population: class mix under the three rules and the rows they move."""
    spec = json.loads(MAP_PAIRS.read_text())
    counts = {rule: collections.Counter() for rule in RULES}
    moved = collections.Counter()
    y = {}
    included = 0
    for bank in BANKS:
        cfg = BANKS[bank]
        run, split = Path(cfg['run']), cfg['split']
        names = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
        ver, gens = {}, {}
        for p in sorted((run / 'verify' / split).glob('*.jsonl')):
            for r in read_jsonl(p):
                ver[(p.stem, str(r['sample']))] = r
        for p in sorted((run / 'gen' / split).glob('*.jsonl')):
            for g in read_jsonl(p):
                gens[(p.stem, str(g['sample']))] = g
        for f in spec['banks'][bank]['failures']:
            name, sample = f['name'], str(f['sample'])
            v, g = ver.get((name, sample)), gens.get((name, sample))
            if v is None or g is None:
                continue
            code, _ = full_code(names[name]['lean4_code'], g['text'])
            msg = v.get('messages') or ''
            found = headers(msg)
            if not found:
                continue
            included += 1
            by_rule = {rule: map_class(msg, code, rule) for rule in RULES}
            for rule in RULES:
                counts[rule][by_rule[rule]] += 1
            if by_rule['printed'] != by_rule['earliest']:
                moved[(by_rule['earliest'], by_rule['printed'])] += 1
            h_printed = pick(found, code.split('\n') if code else [], 'printed')
            h_earliest = pick(found, code.split('\n') if code else [], 'earliest')
            # the map aligns on the line boundary, so a same-line header at a different
            # column does not move it; count both so the two quantities cannot be confused
            if (h_printed[0], h_printed[1]) != (h_earliest[0], h_earliest[1]):
                y['header_moved'] = y.get('header_moved', 0) + 1
                if h_printed[0] != h_earliest[0]:
                    y['line_moved'] = y.get('line_moved', 0) + 1
                else:
                    y['column_only'] = y.get('column_only', 0) + 1
    return dict(included=included,
                classes={rule: {c: counts[rule][c] for c in MAP_CLASSES} for rule in RULES},
                moved_earliest_to_printed=[
                    dict(**{'from': a, 'to': b}, n=n) for (a, b), n in
                    sorted(moved.items(), key=lambda kv: -kv[1])],
                n_moved=sum(moved.values()), n_line_moved=y.get('line_moved', 0),
                n_header_moved=y.get('header_moved', 0),
                n_column_only=y.get('column_only', 0))


def now():
    return datetime.datetime.now().astimezone().strftime('%Y-%m-%dT%H:%M:%S%z')


def run(args):
    doc = dict(analysis='379-error-order', created=now(), definition=DEFINITION,
               rules=list(RULES), substantive_reach=SUBSTANTIVE_REACH,
               census={}, map=None)
    for arm in ('cued_false', 'plain_false', 'cued_true'):
        doc['census'][arm] = census_read(arm)
        for rule in RULES:
            print(arm, rule, doc['census'][arm]['classes'][rule], flush=True)
    doc['map'] = map_read()
    doc['map']['summary_bound'] = bound_zero(doc['map']['included'])
    never = doc['census']['cued_false']['statements']['never_refuted']
    doc['bounds'] = {rule + '_check': bound_zero(never[rule]['goal_checks']) for rule in RULES}
    doc['bounds'].update({rule + '_statement': bound_zero(never[rule]['with_goal_check'])
                          for rule in RULES})
    out = Path(args.out)
    out.write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')
    print('map', doc['map']['classes'], flush=True)
    print('wrote', out, flush=True)
    return doc


def check(args):
    import tempfile
    want = json.loads(Path(args.analysis).read_text())
    with tempfile.TemporaryDirectory() as tmp:
        got = run(argparse.Namespace(out=os.path.join(tmp, 'analysis.json')))
    for doc in (want, got):
        doc.pop('created', None)
    if got != want:
        raise SystemExit('analysis does not reproduce')
    print('check: the read reproduces (ignoring the created stamp)')


def self_test():
    lines = ['theorem t : True := by', '  have h : False := by', '    exact x', '  exact h.elim']
    specific = (3, 5, 'type mismatch')
    summary = (2, 18, 'unsolved goals')
    assert is_summary(summary, lines) and not is_summary(specific, lines)
    assert not is_summary((4, 3, 'unsolved goals'), lines)      # not a declaration line
    assert not is_summary((2, 18, 'unknown identifier'), lines)  # not the summary text
    assert pick([specific, summary], lines, 'printed') == specific
    assert pick([specific, summary], lines, 'earliest') == summary
    assert pick([specific, summary], lines, 'specific') == specific
    assert pick([summary], lines, 'specific') == summary          # a lone summary is kept
    # a summary printed first stays first under `printed`; `specific` drops it only if a
    # non-summary header exists
    assert pick([summary, specific], lines, 'printed') == summary
    assert pick([summary, specific], lines, 'specific') == specific
    # the syntax-first carve-out belongs to the checks, not to `pick`
    # causal direction: when the specific error prints first, `printed` takes it; when the
    # summary prints first, `printed` keeps the summary (the later error is downstream)
    code = 'theorem t : True := by\n  have h : False := by\n    exact x\n  exact h.elim\n'
    assert census_class('Candidate.lean:3:5: error: type mismatch\n'
                        'Candidate.lean:2:18: error: unsolved goals', code, 'printed') == 'type'
    assert census_class('Candidate.lean:2:18: error: unsolved goals\n'
                        'Candidate.lean:4:2: error: type mismatch', code, 'printed') == 'goals'
    assert census_class('Candidate.lean:1:1: error: unexpected token', '', 'earliest') == 'syntax'
    assert census_class('', '', 'specific') == 'other'
    print('error_order self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='phase', required=True)
    q = sub.add_parser('run')
    q.add_argument('--out', type=Path, required=True)
    q.set_defaults(fn=run)
    q = sub.add_parser('check')
    q.add_argument('--analysis', type=Path, required=True)
    q.set_defaults(fn=check)
    sub.add_parser('self-test').set_defaults(fn=lambda a: self_test())
    args = p.parse_args()
    args.fn(args)


if __name__ == '__main__':
    main()
